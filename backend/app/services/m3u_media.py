from __future__ import annotations

import hashlib
import html
import re
import unicodedata
from dataclasses import dataclass, field
from pathlib import Path
from urllib.parse import unquote, urlparse

ATTRIBUTE_RE = re.compile(r'([A-Za-z0-9_-]+)="([^"]*)"')
SEASON_EPISODE_PATTERNS = (
    re.compile(r"(?i)\bS(\d{1,2})\s*E(\d{1,4})\b"),
    re.compile(r"(?i)\bT(\d{1,2})\s*E(\d{1,4})\b"),
    re.compile(r"\b(\d{1,2})x(\d{1,3})\b"),
)
YEAR_RE = re.compile(r"\((\d{4})\)")
EXTENSION_RE = re.compile(r"^[A-Za-z0-9]{1,8}$")


def normalize_name(value: str) -> str:
    value = unicodedata.normalize("NFKC", value or "").strip().casefold()
    return re.sub(r"\s+", " ", value)


def media_external_key(category: str, title: str) -> str:
    material = f"{normalize_name(category)}|{normalize_name(title)}".encode("utf-8")
    return hashlib.sha1(material).hexdigest()


def _first_comma_outside_quotes(line: str) -> int:
    in_quotes = False
    escaped = False
    for index, char in enumerate(line):
        if escaped:
            escaped = False
            continue
        if char == "\\":
            escaped = True
        elif char == '"':
            in_quotes = not in_quotes
        elif char == "," and not in_quotes:
            return index
    return -1


def _parse_extinf(line: str) -> tuple[dict[str, str], str] | None:
    if not line.startswith("#EXTINF"):
        return None
    comma = _first_comma_outside_quotes(line)
    if comma < 0:
        return None
    header = line[:comma]
    display_name = html.unescape(line[comma + 1 :].strip())
    attributes = {
        key.lower(): html.unescape(value.strip())
        for key, value in ATTRIBUTE_RE.findall(header)
    }
    return attributes, display_name


def _decode_line(raw: bytes) -> str:
    """Accept UTF-8 playlists and older Windows-1252 exports line by line."""
    try:
        return raw.decode("utf-8-sig")
    except UnicodeDecodeError:
        return raw.decode("cp1252", errors="replace")


def _stream_external_id(url: str) -> str:
    path = unquote(urlparse(url).path)
    filename = path.rsplit("/", 1)[-1]
    stem = filename.rsplit(".", 1)[0] if "." in filename else filename
    if stem:
        return stem[:64]
    return hashlib.sha1(url.encode("utf-8")).hexdigest()


def _container_extension(url: str) -> str:
    suffix = Path(urlparse(url).path).suffix.lower().lstrip(".")
    return suffix if EXTENSION_RE.fullmatch(suffix) else "mp4"


def _normalize_cover(url: str | None) -> str | None:
    if not url:
        return None
    if url.startswith("http://image.tmdb.org/"):
        return "https://" + url[len("http://") :]
    return url


def _movie_year(title: str) -> int | None:
    matches = YEAR_RE.findall(title)
    if not matches:
        return None
    year = int(matches[-1])
    return year if 1880 <= year <= 2100 else None


def _detect_series_marker(title: str) -> re.Match[str] | None:
    for pattern in SEASON_EPISODE_PATTERNS:
        match = pattern.search(title)
        if match:
            return match
    return None


@dataclass(slots=True)
class ParsedMovie:
    external_id: str
    name: str
    normalized_name: str
    year: int | None
    category: str
    cover: str | None
    stream_url: str
    container_extension: str


@dataclass(slots=True)
class ParsedEpisode:
    external_id: str
    season: int
    episode: int
    title: str
    stream_url: str
    container_extension: str


@dataclass(slots=True)
class ParsedSeries:
    external_id: str
    name: str
    normalized_name: str
    category: str
    cover: str | None
    episodes: list[ParsedEpisode] = field(default_factory=list)


@dataclass(slots=True)
class ParseStats:
    entries: int = 0
    movies: int = 0
    series: int = 0
    episodes: int = 0
    skipped: int = 0
    duplicates: int = 0


@dataclass(slots=True)
class ParsedMedia:
    movies: list[ParsedMovie]
    series: list[ParsedSeries]
    stats: ParseStats


def parse_m3u_media(path: str | Path) -> ParsedMedia:
    """Stream a (possibly huge) M3U and group series episodes by title/category."""
    movies: list[ParsedMovie] = []
    series_map: dict[str, ParsedSeries] = {}
    seen_movie_ids: set[str] = set()
    seen_episode_ids: dict[str, set[str]] = {}
    stats = ParseStats()
    pending: dict[str, object] | None = None
    pending_group: str | None = None

    with open(path, "rb") as handle:
        for raw_line in handle:
            line = _decode_line(raw_line).strip()
            if not line:
                continue
            if line.startswith("#EXTINF"):
                parsed = _parse_extinf(line)
                if parsed:
                    attributes, display_name = parsed
                    pending = {"attributes": attributes, "name": display_name}
                    pending_group = attributes.get("group-title")
                continue
            if line.upper().startswith("#EXTGRP:") and pending is not None:
                pending_group = line.split(":", 1)[1].strip()
                continue
            if line.startswith("#"):
                continue
            if pending is None:
                continue

            attributes = pending["attributes"]
            display_name = str(pending["name"] or "").strip()
            stream_url = line
            parsed_url = urlparse(stream_url)
            if parsed_url.scheme not in {"http", "https"} or not parsed_url.netloc:
                stats.skipped += 1
                pending = None
                continue

            group = (
                str(attributes.get("group-title") or pending_group or "").strip()
                or (attributes.get("tvg-name") or "").strip()
                or "Sem categoria"
            )
            title = display_name or str(attributes.get("tvg-name") or "").strip()
            cover = _normalize_cover(str(attributes.get("tvg-logo") or "").strip() or None)
            path_lower = parsed_url.path.lower()
            is_movie = "/movie/" in path_lower
            is_series = "/series/" in path_lower
            if not is_movie and not is_series:
                group_lower = group.casefold()
                if group_lower.startswith(("filmes", "coleç", "colec", "shows")):
                    is_movie = True
                elif group_lower.startswith(("series", "séries", "novelas", "cursos")):
                    is_series = True

            stats.entries += 1
            external_id = _stream_external_id(stream_url)
            extension = _container_extension(stream_url)

            if is_movie:
                if not title:
                    stats.skipped += 1
                elif external_id in seen_movie_ids:
                    stats.duplicates += 1
                else:
                    seen_movie_ids.add(external_id)
                    movies.append(
                        ParsedMovie(
                            external_id=external_id,
                            name=title,
                            normalized_name=normalize_name(title),
                            year=_movie_year(title),
                            category=group,
                            cover=cover,
                            stream_url=stream_url,
                            container_extension=extension,
                        )
                    )
                    stats.movies += 1
            elif is_series:
                match = _detect_series_marker(title)
                if match is None:
                    stats.skipped += 1
                else:
                    series_title = re.sub(r"\s+", " ", title[: match.start()].strip(" -–—._"))
                    if not series_title:
                        series_title = "Série sem título"
                    key = media_external_key(group, series_title)
                    serie = series_map.get(key)
                    if serie is None:
                        serie = ParsedSeries(
                            external_id=key,
                            name=series_title,
                            normalized_name=normalize_name(series_title),
                            category=group,
                            cover=cover,
                        )
                        series_map[key] = serie
                        seen_episode_ids[key] = set()
                    elif not serie.cover and cover:
                        serie.cover = cover

                    ids = seen_episode_ids[key]
                    if external_id in ids:
                        stats.duplicates += 1
                    else:
                        ids.add(external_id)
                        serie.episodes.append(
                            ParsedEpisode(
                                external_id=external_id,
                                season=int(match.group(1)),
                                episode=int(match.group(2)),
                                title=title,
                                stream_url=stream_url,
                                container_extension=extension,
                            )
                        )
                        stats.episodes += 1
            else:
                stats.skipped += 1
            pending = None

    for serie in series_map.values():
        serie.episodes.sort(key=lambda item: (item.season, item.episode, item.external_id))

    movies.sort(key=lambda item: item.normalized_name)
    series = sorted(series_map.values(), key=lambda item: item.normalized_name)
    stats.series = len(series)
    return ParsedMedia(movies=movies, series=series, stats=stats)
