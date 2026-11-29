from __future__ import annotations

import csv
import io
import re
from datetime import date

from sqlalchemy import func, select
from sqlalchemy.orm import Session

from ..models import Category, Channel

CSV_HEADERS = [
    "categoria",
    "categoria_ativa",
    "ordem_categoria",
    "nome",
    "url",
    "logo",
    "epg_id",
    "ativo",
    "ordem_canal",
]

_TRUE_VALUES = {"1", "true", "sim", "yes", "y", "on", "ativo"}
_FALSE_VALUES = {"0", "false", "nao", "não", "no", "n", "off", "inativo"}


def _bool(value: str | None, default: bool = True) -> bool:
    if value is None:
        return default
    normalized = value.strip().lower()
    if normalized in _TRUE_VALUES:
        return True
    if normalized in _FALSE_VALUES:
        return False
    return default


def _int(value: str | None, default: int = 0) -> int:
    try:
        return int((value or "").strip())
    except (TypeError, ValueError):
        return default


def _clean(value: str | None) -> str:
    return (value or "").strip()


def decode_text(content: bytes) -> str:
    try:
        return content.decode("utf-8-sig")
    except UnicodeDecodeError:
        return content.decode("cp1252", errors="replace")


def export_channels_csv(db: Session) -> str:
    output = io.StringIO()
    writer = csv.writer(output, lineterminator="\n")
    writer.writerow(CSV_HEADERS)
    rows = db.execute(
        select(Channel, Category)
        .join(Category, Channel.category_id == Category.id)
        .order_by(Category.sort_order, Category.name, Channel.sort_order, Channel.name)
    ).all()
    for channel, category in rows:
        writer.writerow(
            [
                category.name,
                "sim" if category.is_active else "nao",
                category.sort_order,
                channel.name,
                channel.stream_url,
                channel.logo or "",
                channel.epg_id or "",
                "sim" if channel.is_active else "nao",
                channel.sort_order,
            ]
        )
    return output.getvalue()


def _load_categories(db: Session) -> dict[str, Category]:
    categories = list(db.scalars(select(Category)))
    return {category.name.strip().lower(): category for category in categories if category.name}


def _category(
    db: Session,
    cache: dict[str, Category],
    name: str,
    active: bool,
    sort_order: int,
    result: dict[str, int],
    origin: str = "painel",
) -> Category:
    key = name.strip().lower()
    category = cache.get(key)
    if category is not None:
        changed = False
        if category.is_active != active:
            category.is_active = active
            changed = True
        if sort_order and category.sort_order != sort_order:
            category.sort_order = sort_order
            changed = True
        if changed:
            result["categories_updated"] += 1
        return category
    category = Category(
        name=name.strip(),
        is_active=active,
        sort_order=sort_order,
        description=f"Importado via {origin}",
    )
    db.add(category)
    db.flush()
    cache[key] = category
    result["categories_created"] += 1
    return category


def _upsert_channel(
    db: Session,
    category: Category,
    name: str,
    stream_url: str,
    logo: str | None,
    epg_id: str | None,
    active: bool,
    sort_order: int,
    seen_urls: set[str],
    result: dict[str, int],
) -> None:
    if not stream_url or stream_url in seen_urls:
        result["channels_skipped"] += 1
        return
    seen_urls.add(stream_url)
    existing = db.scalar(select(Channel).where(Channel.stream_url == stream_url))
    if existing is not None:
        existing.name = name
        existing.category_id = category.id
        existing.logo = logo or None
        existing.epg_id = epg_id or None
        existing.is_active = active
        existing.sort_order = sort_order
        result["channels_updated"] += 1
        return
    db.add(
        Channel(
            name=name,
            stream_url=stream_url,
            category_id=category.id,
            logo=logo or None,
            epg_id=epg_id or None,
            is_active=active,
            sort_order=sort_order,
        )
    )
    result["channels_created"] += 1


def _result() -> dict[str, int]:
    return {
        "categories_created": 0,
        "categories_updated": 0,
        "channels_created": 0,
        "channels_updated": 0,
        "channels_skipped": 0,
        "vod_skipped": 0,
    }


def import_channels_csv(db: Session, content: bytes) -> dict[str, int]:
    text = decode_text(content)
    if not text.strip():
        raise ValueError("O arquivo CSV está vazio")

    try:
        dialect = csv.Sniffer().sniff(text[:8192], delimiters=",;")
    except csv.Error:
        dialect = csv.excel
    reader = csv.DictReader(io.StringIO(text), dialect=dialect)
    if not reader.fieldnames:
        raise ValueError("O arquivo CSV não possui cabeçalho")

    aliases = {
        "categoria": {"categoria", "category", "grupo", "group"},
        "categoria_ativa": {"categoria_ativa", "category_active", "grupo_ativo"},
        "ordem_categoria": {"ordem_categoria", "category_sort_order", "ordem_grupo"},
        "nome": {"nome", "name", "canal", "channel"},
        "url": {"url", "stream_url", "link"},
        "logo": {"logo", "tvg_logo", "tvg-logo", "icone"},
        "epg_id": {"epg_id", "epg", "tvg_id", "tvg-id"},
        "ativo": {"ativo", "is_active", "active", "status"},
        "ordem_canal": {"ordem_canal", "sort_order", "ordem"},
    }
    normalized_headers = {(name or "").strip().lower(): name for name in reader.fieldnames}

    def field(row: dict, key: str) -> str | None:
        for alias in aliases[key]:
            original = normalized_headers.get(alias)
            if original is not None:
                return row.get(original)
        return None

    cache = _load_categories(db)
    result = _result()
    seen_urls: set[str] = set()
    for row_number, row in enumerate(reader, start=2):
        try:
            category_name = _clean(field(row, "categoria")) or "Canais"
            name = _clean(field(row, "nome"))
            stream_url = _clean(field(row, "url"))
            if not name or not stream_url:
                result["channels_skipped"] += 1
                continue
            category = _category(
                db,
                cache,
                category_name,
                _bool(field(row, "categoria_ativa"), True),
                _int(field(row, "ordem_categoria"), 0),
                result,
                origin="CSV",
            )
            _upsert_channel(
                db,
                category,
                name,
                stream_url,
                _clean(field(row, "logo")) or None,
                _clean(field(row, "epg_id")) or None,
                _bool(field(row, "ativo"), True),
                _int(field(row, "ordem_canal"), 0),
                seen_urls,
                result,
            )
        except Exception as exc:  # noqa: BLE001
            raise ValueError(f"Erro na linha {row_number} do CSV: {exc}") from exc

    db.commit()
    return result


_EXTINF_RE = re.compile(r"^#EXTINF:(?P<duration>[^,]*),(?P<title>.*)$", re.IGNORECASE)
_ATTR_RE = re.compile(r'([A-Za-z0-9_-]+)="([^"]*)"')


def _extinf(line: str) -> tuple[str, dict[str, str]]:
    match = _EXTINF_RE.match(line)
    if not match:
        return "", {}
    title = match.group("title").strip()
    attrs = {key.lower(): value.strip() for key, value in _ATTR_RE.findall(line)}
    return title, attrs


def import_channels_m3u(db: Session, content: bytes) -> dict[str, int]:
    raw_lines = content.splitlines()
    if not raw_lines:
        raise ValueError("O arquivo M3U está vazio")

    cache = _load_categories(db)
    result = _result()
    seen_urls: set[str] = set()
    pending: tuple[str, dict[str, str]] | None = None
    entries = 0

    def add_pending(url: str) -> None:
        nonlocal pending
        if pending is None:
            return
        title, attrs = pending
        pending = None
        name = (attrs.get("tvg-name") or title or "").strip()
        if not name:
            result["channels_skipped"] += 1
            return
        if "/movie/" in url.lower() or "/series/" in url.lower():
            result["vod_skipped"] += 1
            return
        category_name = (attrs.get("group-title") or "Canais").strip() or "Canais"
        category = _category(db, cache, category_name, True, 0, result, origin="M3U")
        _upsert_channel(
            db,
            category,
            name,
            url,
            attrs.get("tvg-logo"),
            attrs.get("tvg-id"),
            True,
            0,
            seen_urls,
            result,
        )

    for raw_line in raw_lines:
        try:
            line = raw_line.decode("utf-8")
        except UnicodeDecodeError:
            line = raw_line.decode("cp1252", errors="replace")
        line = line.lstrip("\ufeff").strip()
        if not line:
            continue
        if line.upper().startswith("#EXTINF"):
            entries += 1
            pending = _extinf(line)
            continue
        if line.startswith("#"):
            continue
        if pending is not None:
            add_pending(line)

    if entries == 0:
        raise ValueError("Nenhuma entrada #EXTINF encontrada na playlist")
    db.commit()
    return result


def export_filename() -> str:
    return f"canais-{date.today().isoformat()}.csv"
