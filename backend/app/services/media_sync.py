from __future__ import annotations

import logging
import time
from pathlib import Path

import httpx
from sqlalchemy import delete, func, insert, select
from sqlalchemy.orm import Session

from ..config import settings
from ..database import SessionLocal
from ..models import Episode, MediaCategory, MediaSource, Movie, Series
from ..utils import utcnow
from .m3u_media import ParsedMedia, ParsedSeries, normalize_name, parse_m3u_media

logger = logging.getLogger(__name__)


def media_storage_path() -> Path:
    path = Path(settings.media_storage_dir)
    path.mkdir(parents=True, exist_ok=True)
    return path


def _chunks(items: list[dict], size: int = 5000):
    for start in range(0, len(items), size):
        yield items[start : start + size]


def _download_playlist(url: str, destination: Path) -> None:
    max_bytes = settings.max_media_upload_mb * 1024 * 1024
    timeout = httpx.Timeout(connect=30.0, read=300.0, write=60.0, pool=60.0)
    with httpx.Client(follow_redirects=True, timeout=timeout) as client:
        with client.stream(
            "GET",
            url,
            headers={
                "User-Agent": settings.media_playlist_user_agent or settings.upstream_user_agent,
                "Accept": "*/*",
                "Connection": "keep-alive",
            },
        ) as response:
            response.raise_for_status()
            declared_size = response.headers.get("content-length")
            if declared_size and int(declared_size) > max_bytes:
                raise ValueError(
                    f"Playlist maior que o limite de {settings.max_media_upload_mb} MB"
                )
            total = 0
            with destination.open("wb") as output:
                for chunk in response.iter_bytes(1024 * 1024):
                    total += len(chunk)
                    if total > max_bytes:
                        raise ValueError(
                            f"Playlist maior que o limite de {settings.max_media_upload_mb} MB"
                        )
                    output.write(chunk)
    if destination.stat().st_size == 0:
        raise ValueError("A playlist baixada está vazia")


def _validate_m3u(path: Path) -> None:
    with path.open("rb") as handle:
        for raw_line in handle:
            try:
                line = raw_line.decode("utf-8-sig")
            except UnicodeDecodeError:
                line = raw_line.decode("cp1252", errors="replace")
            line = line.strip()
            if not line:
                continue
            if not line.upper().startswith("#EXTM3U"):
                raise ValueError("O arquivo não parece ser uma playlist M3U válida")
            return
    raise ValueError("A playlist está vazia")


def _prepare_source_file(source: MediaSource) -> tuple[Path, bool]:
    if source.source_type == "upload":
        if not source.file_path:
            raise ValueError("Arquivo da playlist não encontrado")
        path = Path(source.file_path)
        if not path.exists():
            raise ValueError("Arquivo da playlist não existe mais no servidor")
        return path, False

    if not source.url:
        raise ValueError("Fonte sem URL de playlist")
    temp_path = media_storage_path() / f".sync-{source.id}-{int(time.time())}.m3u"
    try:
        _download_playlist(source.url, temp_path)
    except Exception:
        temp_path.unlink(missing_ok=True)
        raise
    return temp_path, True


def _category_names(parsed: ParsedMedia) -> tuple[list[str], list[str]]:
    movie_names = sorted({item.category for item in parsed.movies}, key=str.casefold)
    series_names = sorted({item.category for item in parsed.series}, key=str.casefold)
    return movie_names, series_names


def _replace_media(db: Session, source: MediaSource, parsed: ParsedMedia) -> None:
    # Remove only imported content. Manual items are preserved even when they
    # were assigned to a category that came from this source.
    old_imported_series_ids = select(Series.id).where(
        Series.source_id == source.id, Series.is_manual.is_(False)
    )
    db.execute(delete(Episode).where(Episode.series_id.in_(old_imported_series_ids)))
    db.execute(
        delete(Series).where(Series.source_id == source.id, Series.is_manual.is_(False))
    )
    db.execute(
        delete(Movie).where(Movie.source_id == source.id, Movie.is_manual.is_(False))
    )
    db.flush()

    existing_categories = list(
        db.scalars(select(MediaCategory).where(MediaCategory.source_id == source.id))
    )
    existing_by_key = {
        (category.kind, category.normalized_name): category
        for category in existing_categories
    }
    category_ids: dict[tuple[str, str], int] = {}
    keep_category_ids: set[int] = set()
    sort_order = 0
    movie_category_names, series_category_names = _category_names(parsed)
    for kind, names in (("movie", movie_category_names), ("series", series_category_names)):
        for raw_name in names:
            name = (raw_name or "Sem categoria").strip()[:160] or "Sem categoria"
            normalized = normalize_name(name)[:160]
            category = existing_by_key.get((kind, normalized))
            if category is None:
                category = MediaCategory(
                    source_id=source.id,
                    kind=kind,
                    name=name,
                    normalized_name=normalized,
                    sort_order=sort_order,
                )
                db.add(category)
                db.flush()
                existing_by_key[(kind, normalized)] = category
            else:
                category.name = name
                category.sort_order = sort_order
                category.is_active = True
            keep_category_ids.add(category.id)
            category_ids[(kind, normalized)] = category.id
            sort_order += 1

    # A category disappears only when it no longer exists in the playlist and
    # has no manual movie/series attached to it.
    for category in existing_categories:
        if category.id in keep_category_ids:
            continue
        manual_movies = (
            db.scalar(
                select(func.count(Movie.id)).where(
                    Movie.category_id == category.id, Movie.is_manual.is_(True)
                )
            )
            or 0
        )
        manual_series = (
            db.scalar(
                select(func.count(Series.id)).where(
                    Series.category_id == category.id, Series.is_manual.is_(True)
                )
            )
            or 0
        )
        if not manual_movies and not manual_series:
            db.delete(category)
    db.flush()

    movie_rows: list[dict] = []
    for movie in parsed.movies:
        category_id = category_ids.get(("movie", normalize_name(movie.category)[:160]))
        if category_id is None:
            continue
        movie_rows.append(
            {
                "source_id": source.id,
                "category_id": category_id,
                "external_id": movie.external_id,
                "name": movie.name[:255],
                "normalized_name": movie.normalized_name[:255],
                "year": movie.year,
                "cover": (movie.cover or "")[:1024] or None,
                "stream_url": movie.stream_url,
                "container_extension": movie.container_extension,
                "is_manual": False,
                "is_active": True,
            }
        )
    for batch in _chunks(movie_rows):
        db.execute(insert(Movie), batch)

    series_objects: list[Series] = []
    for parsed_series in parsed.series:
        category_id = category_ids.get(("series", normalize_name(parsed_series.category)[:160]))
        if category_id is None:
            continue
        seasons = {episode.season for episode in parsed_series.episodes}
        series_objects.append(
            Series(
                source_id=source.id,
                category_id=category_id,
                external_id=parsed_series.external_id,
                name=parsed_series.name[:255],
                normalized_name=parsed_series.normalized_name[:255],
                cover=(parsed_series.cover or "")[:1024] or None,
                episode_count=len(parsed_series.episodes),
                season_count=len(seasons),
                is_manual=False,
                is_active=True,
            )
        )
    if series_objects:
        db.add_all(series_objects)
        db.flush()
    series_ids = {item.external_id: item.id for item in series_objects}

    episode_rows: list[dict] = []
    for parsed_series in parsed.series:
        series_id = series_ids.get(parsed_series.external_id)
        if series_id is None:
            continue
        for episode in parsed_series.episodes:
            episode_rows.append(
                {
                    "series_id": series_id,
                    "external_id": episode.external_id,
                    "season": episode.season,
                    "episode": episode.episode,
                    "title": episode.title[:255],
                    "stream_url": episode.stream_url,
                    "container_extension": episode.container_extension,
                    "is_active": True,
                }
            )
        if len(episode_rows) >= 5000:
            db.execute(insert(Episode), episode_rows)
            episode_rows = []
    if episode_rows:
        db.execute(insert(Episode), episode_rows)

    source.movie_count = (
        db.scalar(select(func.count(Movie.id)).where(Movie.source_id == source.id)) or 0
    )
    source.series_count = (
        db.scalar(select(func.count(Series.id)).where(Series.source_id == source.id)) or 0
    )
    source.episode_count = (
        db.scalar(
            select(func.count(Episode.id)).join(
                Series, Episode.series_id == Series.id
            ).where(Series.source_id == source.id)
        )
        or 0
    )


def sync_media_source(source_id: int) -> None:
    """Download/parse an M3U and atomically replace the source media catalog."""
    started = time.monotonic()
    started_at = utcnow()
    temp_path: Path | None = None

    with SessionLocal() as db:
        source = db.get(MediaSource, source_id)
        if source is None:
            return
        source.last_sync_status = "syncing"
        source.last_sync_error = None
        source.last_sync_started_at = started_at
        db.commit()

    try:
        with SessionLocal() as db:
            source = db.get(MediaSource, source_id)
            if source is None:
                return
            path, temporary = _prepare_source_file(source)
            if temporary:
                temp_path = path
            _validate_m3u(path)
            parsed = parse_m3u_media(path)
            if parsed.stats.movies == 0 and parsed.stats.series == 0:
                raise ValueError("Nenhum filme ou série foi encontrado na playlist")
            logger.info(
                "Parsed source %s: %s movies, %s series, %s episodes, %s skipped",
                source_id,
                parsed.stats.movies,
                parsed.stats.series,
                parsed.stats.episodes,
                parsed.stats.skipped,
            )
            _replace_media(db, source, parsed)
            finished_at = utcnow()
            source.last_sync_status = "success"
            source.last_sync_error = None
            source.last_sync_finished_at = finished_at
            source.sync_duration_seconds = max(0, int(time.monotonic() - started))
            db.commit()
    except Exception as exc:  # noqa: BLE001
        logger.exception("Media source %s sync failed", source_id)
        with SessionLocal() as db:
            source = db.get(MediaSource, source_id)
            if source is not None:
                source.last_sync_status = "error"
                source.last_sync_error = str(exc)[:2000]
                source.last_sync_finished_at = utcnow()
                source.sync_duration_seconds = max(0, int(time.monotonic() - started))
                db.commit()
    finally:
        if temp_path is not None:
            temp_path.unlink(missing_ok=True)


def mark_interrupted_syncs() -> None:
    with SessionLocal() as db:
        sources = list(
            db.scalars(select(MediaSource).where(MediaSource.last_sync_status == "syncing"))
        )
        for source in sources:
            source.last_sync_status = "error"
            source.last_sync_error = "Sincronização interrompida por reinício do servidor"
            source.last_sync_finished_at = utcnow()
        if sources:
            db.commit()
            logger.warning("Marked %s interrupted media sync(s) as failed", len(sources))
