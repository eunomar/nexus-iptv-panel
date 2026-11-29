from __future__ import annotations

import html
import xml.etree.ElementTree as ET
from datetime import datetime
from urllib.parse import quote, urlparse
from zoneinfo import ZoneInfo, ZoneInfoNotFoundError

from fastapi import Request
from sqlalchemy import select
from sqlalchemy.orm import Session

from ..config import settings
from ..models import Category, Channel, Client
from ..security import decrypt_client_password, verify_client_password
from ..utils import as_utc, stream_extension, to_unix, utcnow

XTREAM_ACTIVE = "active"
XTREAM_EXPIRED = "expired"
XTREAM_DISABLED = "disabled"


def client_status(client: Client) -> str:
    if not client.is_active:
        return XTREAM_DISABLED
    expires_at = as_utc(client.expires_at)
    if expires_at is None or expires_at <= utcnow():
        return XTREAM_EXPIRED
    return XTREAM_ACTIVE


def is_client_active(client: Client) -> bool:
    return client_status(client) == XTREAM_ACTIVE


def xtream_status_label(status: str) -> str:
    return {XTREAM_ACTIVE: "Active", XTREAM_EXPIRED: "Expired", XTREAM_DISABLED: "Disabled"}.get(
        status, "Disabled"
    )


def authenticate_client(
    db: Session, username: str, password: str
) -> tuple[Client | None, str | None, str | None]:
    """Return (client, error_code, human_message)."""
    username = (username or "").strip()
    password = password or ""
    if not username or not password:
        return None, "invalid_credentials", "Usuário e senha são obrigatórios"

    client = db.scalar(select(Client).where(Client.username == username))
    if client is None or not verify_client_password(password, client.password_encrypted):
        return None, "invalid_credentials", "Usuário ou senha inválidos"

    status = client_status(client)
    if status == XTREAM_DISABLED:
        return client, "disabled", "Conta desativada pelo administrador"
    if status == XTREAM_EXPIRED:
        return client, "expired", "Assinatura expirada"
    return client, None, None


def client_bouquet_ids(client: Client) -> set[int]:
    return {bouquet.id for bouquet in client.bouquets}


def accessible_categories(db: Session, client: Client) -> list[Category]:
    """No bouquet assigned = full access. Assigned bouquets restrict categories."""
    if not client.bouquets:
        return list(
            db.scalars(
                select(Category)
                .where(Category.is_active.is_(True))
                .order_by(Category.sort_order, Category.name)
            )
        )

    category_map: dict[int, Category] = {}
    for bouquet in client.bouquets:
        if not bouquet.is_active:
            continue
        for category in bouquet.categories:
            if category.is_active:
                category_map[category.id] = category
    return sorted(category_map.values(), key=lambda item: (item.sort_order, item.name.lower()))


def accessible_category_ids(db: Session, client: Client) -> set[int]:
    return {category.id for category in accessible_categories(db, client)}


def accessible_channels(db: Session, client: Client) -> list[Channel]:
    category_ids = accessible_category_ids(db, client)
    if not category_ids:
        return []
    return list(
        db.scalars(
            select(Channel)
            .join(Category, Channel.category_id == Category.id)
            .where(
                Channel.is_active.is_(True),
                Category.is_active.is_(True),
                Channel.category_id.in_(category_ids),
            )
            .order_by(Category.sort_order, Category.name, Channel.sort_order, Channel.name)
        )
    )


def accessible_channel(db: Session, client: Client, stream_id: int) -> Channel | None:
    category_ids = accessible_category_ids(db, client)
    if not category_ids:
        return None
    return db.scalar(
        select(Channel)
        .join(Category, Channel.category_id == Category.id)
        .where(
            Channel.id == stream_id,
            Channel.is_active.is_(True),
            Category.is_active.is_(True),
            Channel.category_id.in_(category_ids),
        )
    )


def base_url(request: Request) -> str:
    if settings.public_base_url:
        return settings.public_base_url
    forwarded_proto = request.headers.get("x-forwarded-proto", "").split(",")[0].strip()
    proto = forwarded_proto or request.url.scheme or "http"
    host = (
        request.headers.get("x-forwarded-host")
        or request.headers.get("host")
        or request.url.netloc
    )
    return f"{proto}://{host}".rstrip("/")


def stream_url_for(
    request: Request, client: Client, channel: Channel, extension: str | None = None
) -> str:
    password = decrypt_client_password(client.password_encrypted)
    ext = extension or stream_extension(channel.stream_url)
    return (
        f"{base_url(request)}/live/{quote(client.username, safe='')}/"
        f"{quote(password, safe='')}/{channel.id}.{ext}"
    )


def m3u_playlist(request: Request, db: Session, client: Client, playlist_type: str = "m3u_plus") -> str:
    del playlist_type  # the same complete playlist is served for m3u/m3u_plus
    channels = accessible_channels(db, client)
    by_category: dict[int, list[Channel]] = {}
    for channel in channels:
        by_category.setdefault(channel.category_id, []).append(channel)

    lines = ["#EXTM3U"]
    for category in accessible_categories(db, client):
        category_channels = by_category.get(category.id, [])
        if not category_channels:
            continue
        for channel in category_channels:
            attributes = [
                f'tvg-id="{html.escape(channel.epg_id or "", quote=True)}"',
                f'tvg-name="{html.escape(channel.name, quote=True)}"',
            ]
            if channel.logo:
                attributes.append(f'tvg-logo="{html.escape(channel.logo, quote=True)}"')
            attributes.append(f'group-title="{html.escape(category.name, quote=True)}"')
            lines.append(f'#EXTINF:-1 {" ".join(attributes)},{channel.name}')
            lines.append(stream_url_for(request, client, channel))
    lines.append("")
    return "\n".join(lines)


def xmltv_epg(db: Session, client: Client) -> bytes:
    root = ET.Element("tv", {"generator-info-name": f"{settings.app_name} {settings.app_version}"})
    seen: set[str] = set()
    for channel in accessible_channels(db, client):
        channel_id = channel.epg_id or f"channel-{channel.id}"
        if channel_id in seen:
            continue
        seen.add(channel_id)
        node = ET.SubElement(root, "channel", {"id": channel_id})
        ET.SubElement(node, "display-name", {"lang": "pt"}).text = channel.name
        if channel.logo:
            ET.SubElement(node, "icon", {"src": channel.logo})
    return ET.tostring(root, encoding="utf-8", xml_declaration=True)


def _server_info(request: Request) -> dict:
    base = base_url(request)
    parsed = urlparse(base)
    hostname = parsed.hostname or "localhost"
    secure = parsed.scheme == "https"
    port = parsed.port or (443 if secure else 80)
    try:
        ZoneInfo(settings.timezone)
        timezone_name = settings.timezone
    except ZoneInfoNotFoundError:
        timezone_name = "UTC"
    now = datetime.now(ZoneInfo(timezone_name))
    return {
        "url": hostname,
        "port": str(port),
        "https_port": str(port) if secure else "443",
        "server_protocol": "https" if secure else "http",
        "rtmp_port": "25500",
        "timezone": timezone_name,
        "timestamp_now": int(now.timestamp()),
        "time_now": now.strftime("%Y-%m-%d %H:%M:%S"),
        "process": True,
    }


def user_info(client: Client, active_connections: int = 0) -> dict:
    status = client_status(client)
    return {
        "username": client.username,
        "password": decrypt_client_password(client.password_encrypted),
        "message": "Bem-vindo ao painel" if status == XTREAM_ACTIVE else xtream_status_label(status),
        "auth": 1 if status == XTREAM_ACTIVE else 0,
        "status": xtream_status_label(status),
        "exp_date": str(to_unix(client.expires_at) or ""),
        "is_trial": "1" if client.is_trial else "0",
        "active_cons": str(active_connections),
        "created_at": str(to_unix(client.created_at) or ""),
        "max_connections": str(client.max_connections),
        "allowed_output_formats": ["ts", "m3u8"],
    }


def auth_success_payload(
    request: Request, client: Client, active_connections: int = 0
) -> dict:
    return {
        "user_info": user_info(client, active_connections),
        "server_info": _server_info(request),
    }


def auth_error_payload(
    request: Request,
    username: str,
    message: str,
    client: Client | None = None,
    active_connections: int = 0,
) -> dict:
    if client is not None:
        info = user_info(client, active_connections)
        info["message"] = message
        info["auth"] = 0
    else:
        info = {
            "username": username,
            "password": "",
            "message": message,
            "auth": 0,
            "status": "Invalid",
            "exp_date": "",
            "is_trial": "0",
            "active_cons": "0",
            "created_at": "",
            "max_connections": "0",
            "allowed_output_formats": ["ts", "m3u8"],
        }
    return {"user_info": info, "server_info": _server_info(request)}


def live_categories(db: Session, client: Client) -> list[dict]:
    category_ids_with_channels = set(
        db.scalars(
            select(Channel.category_id)
            .join(Category, Channel.category_id == Category.id)
            .where(Channel.is_active.is_(True), Category.is_active.is_(True))
            .distinct()
        )
    )
    return [
        {"category_id": str(category.id), "category_name": category.name, "parent_id": 0}
        for category in accessible_categories(db, client)
        if category.id in category_ids_with_channels
    ]


def live_streams(db: Session, client: Client, category_id: str | None = None) -> list[dict]:
    channels = accessible_channels(db, client)
    if category_id and category_id != "0":
        try:
            selected_category = int(category_id)
        except (TypeError, ValueError):
            return []
        channels = [channel for channel in channels if channel.category_id == selected_category]

    result: list[dict] = []
    for index, channel in enumerate(channels, start=1):
        result.append(
            {
                "num": index,
                "name": channel.name,
                "stream_type": "live",
                "stream_id": channel.id,
                "stream_icon": channel.logo or "",
                "epg_channel_id": channel.epg_id or "",
                "added": str(to_unix(channel.created_at) or ""),
                "category_id": str(channel.category_id),
                "custom_sid": "",
                "tv_archive": 0,
                "direct_source": "",
                "tv_archive_duration": 0,
            }
        )
    return result


def client_links(request: Request, client: Client) -> dict:
    base = base_url(request)
    username = quote(client.username, safe="")
    password = quote(decrypt_client_password(client.password_encrypted), safe="")
    return {
        "server_url": base,
        "username": client.username,
        "password": decrypt_client_password(client.password_encrypted),
        "m3u_url": f"{base}/get.php?username={username}&password={password}&type=m3u_plus&output=ts",
        "player_api_url": f"{base}/player_api.php?username={username}&password={password}",
        "xmltv_url": f"{base}/xmltv.php?username={username}&password={password}",
        "stream_mode": settings.stream_mode,
    }
