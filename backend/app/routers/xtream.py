from __future__ import annotations

import json
import re
from urllib.parse import urlparse

from fastapi import APIRouter, Depends, Query, Request
from fastapi.responses import JSONResponse as _BaseJSONResponse
from fastapi.responses import PlainTextResponse, RedirectResponse, Response
from sqlalchemy import select
from sqlalchemy.orm import Session, joinedload

from ..config import settings
from ..database import get_db
from ..models import (
    Channel,
    Client,
    Episode,
    MediaCategory,
    MediaSource,
    Movie,
    Series,
)
from ..services.activity import record_access, touch_client
from ..services.media_xtream import (
    series_categories,
    series_info,
    series_list,
    vod_categories,
    vod_info,
    vod_streams,
)
from ..services.stream import connection_manager, open_proxy_response, proxied_stream
from ..services.xtream import (
    accessible_channel,
    accessible_channels,
    auth_error_payload,
    auth_success_payload,
    authenticate_client,
    live_categories,
    live_streams,
    m3u_playlist,
    xmltv_epg,
)
from ..utils import stream_extension

class XtreamJSONResponse(_BaseJSONResponse):
    """ASCII-safe, explicit UTF-8 JSON for legacy/Android IPTV players."""

    media_type = "application/json; charset=utf-8"

    def render(self, content) -> bytes:
        return json.dumps(
            content,
            ensure_ascii=True,
            allow_nan=False,
            indent=None,
            separators=(",", ":"),
        ).encode("utf-8")


# Keep every Xtream endpoint using the compatibility response class.
JSONResponse = XtreamJSONResponse

router = APIRouter(tags=["API Xtream"])


def _auth_failure(
    db: Session,
    request: Request,
    username: str,
    error: str,
    message: str,
    client: Client | None,
    *,
    event: str = "login",
) -> None:
    record_access(
        db,
        event=event,
        request=request,
        success=False,
        username=username,
        client=client,
        detail=error,
    )


def _client_active_connections(client: Client) -> int:
    return connection_manager.count(client.id)


def _stream_id(stream_ref: str) -> int | None:
    match = re.fullmatch(r"(\d+)(?:\.[A-Za-z0-9]+)?", stream_ref)
    return int(match.group(1)) if match else None


async def _deliver_stream_url(
    request: Request,
    db: Session,
    client: Client,
    source_url: str,
    *,
    event: str,
    content_name: str,
    channel: Channel | None = None,
):
    source_host = urlparse(source_url).hostname or "origem"
    if settings.stream_mode == "redirect":
        record_access(
            db,
            event=event,
            request=request,
            success=True,
            client=client,
            channel=channel,
            content_name=content_name,
            detail=f"redirect 302 ({source_host})",
        )
        touch_client(db, client)
        return RedirectResponse(
            url=source_url,
            status_code=302,
            headers={"Cache-Control": "no-store"},
        )

    lease = await connection_manager.acquire(client.id, client.max_connections)
    if lease is None:
        record_access(
            db,
            event=event,
            request=request,
            success=False,
            client=client,
            channel=channel,
            content_name=content_name,
            detail=f"limite de {client.max_connections} conexão(ões) atingido",
        )
        return PlainTextResponse(
            f"Limite de {client.max_connections} conexão(ões) simultânea(s) atingido",
            status_code=429,
        )

    http_client = getattr(request.app.state, "http_client", None)
    if http_client is None:
        await connection_manager.release(client.id, lease)
        return PlainTextResponse("Proxy indisponível", status_code=503)

    try:
        upstream = await open_proxy_response(
            http_client,
            source_url,
            range_header=request.headers.get("range"),
        )
    except Exception as exc:
        await connection_manager.release(client.id, lease)
        record_access(
            db,
            event=event,
            request=request,
            success=False,
            client=client,
            channel=channel,
            content_name=content_name,
            detail=f"proxy falhou: {getattr(exc, 'detail', str(exc))}",
        )
        raise

    record_access(
        db,
        event=event,
        request=request,
        success=True,
        client=client,
        channel=channel,
        content_name=content_name,
        detail=f"proxy ({source_host}, {stream_extension(source_url)})",
    )
    touch_client(db, client)
    return proxied_stream(upstream, client_id=client.id, lease=lease)


@router.get("/player_api.php")
@router.get("/panel_api.php")
def player_api(
    request: Request,
    username: str = Query(default=""),
    password: str = Query(default=""),
    action: str | None = Query(default=None),
    category_id: str | None = Query(default=None),
    stream_id: str | None = Query(default=None),
    vod_id: str | None = Query(default=None),
    series_id: str | None = Query(default=None),
    limit: int = Query(default=10, ge=0, le=100),
    db: Session = Depends(get_db),
):
    del limit  # accepted for Xtream compatibility
    client, error, message = authenticate_client(db, username, password)
    if error or client is None:
        _auth_failure(db, request, username, error or "invalid_credentials", message or "", client)
        return JSONResponse(
            auth_error_payload(request, username, message or "Acesso negado", client),
            status_code=200,
        )

    active_connections = _client_active_connections(client)
    normalized_action = (action or "").strip().lower()

    if not normalized_action:
        record_access(
            db,
            event="login",
            request=request,
            success=True,
            client=client,
            detail="player_api login",
        )
        touch_client(db, client)
        return JSONResponse(auth_success_payload(request, client, active_connections))

    if normalized_action == "get_live_categories":
        return JSONResponse(live_categories(db, client))

    if normalized_action == "get_live_streams":
        return JSONResponse(live_streams(db, client, category_id))

    if normalized_action in {"get_short_epg", "get_simple_data_table", "get_epg"}:
        return JSONResponse({"epg_listings": []})

    if normalized_action == "get_vod_categories":
        return JSONResponse(vod_categories(db))

    if normalized_action == "get_vod_streams":
        return JSONResponse(vod_streams(db, category_id))

    if normalized_action == "get_vod_info":
        return JSONResponse(vod_info(db, vod_id or stream_id))

    if normalized_action == "get_series_categories":
        return JSONResponse(series_categories(db))

    if normalized_action == "get_series":
        return JSONResponse(series_list(db, category_id))

    if normalized_action == "get_series_info":
        return JSONResponse(series_info(db, series_id))

    # Unknown/unsupported actions must return a valid empty payload, not an HTML error.
    return JSONResponse([])


@router.get("/get.php")
def get_playlist(
    request: Request,
    username: str = Query(default=""),
    password: str = Query(default=""),
    type: str = Query(default="m3u_plus"),
    output: str = Query(default="ts"),
    db: Session = Depends(get_db),
):
    del type, output  # accepted for Xtream compatibility; extension follows the source URL
    client, error, message = authenticate_client(db, username, password)
    if error or client is None:
        _auth_failure(
            db,
            request,
            username,
            error or "invalid_credentials",
            message or "",
            client,
            event="auth_failed",
        )
        return PlainTextResponse("Credenciais inválidas ou assinatura inativa", status_code=401)

    playlist = m3u_playlist(request, db, client)
    channel_count = len(accessible_channels(db, client))
    record_access(
        db,
        event="playlist",
        request=request,
        success=True,
        client=client,
        detail=f"m3u gerada com {channel_count} canal(is)",
    )
    touch_client(db, client)
    filename = re.sub(r"[^A-Za-z0-9_.-]", "_", client.username)
    return Response(
        content=playlist.encode("utf-8"),
        media_type="audio/x-mpegurl; charset=utf-8",
        headers={
            # Opening get.php in a browser downloads the playlist instead of
            # rendering raw text. IPTV players ignore this header and consume
            # the response normally.
            "Content-Disposition": f'attachment; filename="{filename}.m3u"',
            "Cache-Control": "no-store",
            "X-Download-Options": "noopen",
        },
    )


@router.get("/xmltv.php")
def xmltv(
    request: Request,
    username: str = Query(default=""),
    password: str = Query(default=""),
    db: Session = Depends(get_db),
):
    client, error, message = authenticate_client(db, username, password)
    if error or client is None:
        _auth_failure(
            db,
            request,
            username,
            error or "invalid_credentials",
            message or "",
            client,
            event="auth_failed",
        )
        return PlainTextResponse("Credenciais inválidas ou assinatura inativa", status_code=401)

    payload = xmltv_epg(db, client)
    record_access(
        db,
        event="epg",
        request=request,
        success=True,
        client=client,
        detail="xmltv solicitado",
    )
    return Response(
        content=payload,
        media_type="application/xml; charset=utf-8",
        headers={"Cache-Control": "no-cache"},
    )


@router.get("/live/{username}/{password}/{stream_ref}")
async def live_stream(
    request: Request,
    username: str,
    password: str,
    stream_ref: str,
    db: Session = Depends(get_db),
):
    match = re.fullmatch(r"(\d+)(?:\.[A-Za-z0-9]+)?", stream_ref)
    if match is None:
        return PlainTextResponse("Stream inválido", status_code=404)
    channel_id = int(match.group(1))

    client, error, message = authenticate_client(db, username, password)
    if error or client is None:
        _auth_failure(
            db,
            request,
            username,
            error or "invalid_credentials",
            message or "",
            client,
            event="auth_failed",
        )
        return PlainTextResponse(message or "Acesso negado", status_code=403)

    channel = accessible_channel(db, client, channel_id)
    if channel is None:
        record_access(
            db,
            event="stream",
            request=request,
            success=False,
            client=client,
            detail=f"canal {channel_id} indisponível ou fora do bouquet",
        )
        return PlainTextResponse("Canal não encontrado", status_code=404)

    return await _deliver_stream_url(
        request,
        db,
        client,
        channel.stream_url,
        event="stream",
        content_name=channel.name,
        channel=channel,
    )


@router.get("/movie/{username}/{password}/{stream_ref}")
async def movie_stream(
    request: Request,
    username: str,
    password: str,
    stream_ref: str,
    db: Session = Depends(get_db),
):
    movie_id = _stream_id(stream_ref)
    if movie_id is None:
        return PlainTextResponse("Filme inválido", status_code=404)
    client, error, message = authenticate_client(db, username, password)
    if error or client is None:
        _auth_failure(
            db,
            request,
            username,
            error or "invalid_credentials",
            message or "",
            client,
            event="auth_failed",
        )
        return PlainTextResponse(message or "Acesso negado", status_code=403)

    movie = db.scalar(
        select(Movie)
        .options(joinedload(Movie.category), joinedload(Movie.source))
        .join(Movie.source)
        .join(Movie.category)
        .where(
            Movie.id == movie_id,
            Movie.is_active.is_(True),
            MediaSource.is_active.is_(True),
            MediaCategory.is_active.is_(True),
        )
    )
    if movie is None:
        record_access(
            db,
            event="vod",
            request=request,
            success=False,
            client=client,
            detail=f"filme {movie_id} indisponível",
        )
        return PlainTextResponse("Filme não encontrado", status_code=404)

    return await _deliver_stream_url(
        request,
        db,
        client,
        movie.stream_url,
        event="vod",
        content_name=movie.name,
    )


@router.get("/series/{username}/{password}/{stream_ref}")
async def episode_stream(
    request: Request,
    username: str,
    password: str,
    stream_ref: str,
    db: Session = Depends(get_db),
):
    episode_id = _stream_id(stream_ref)
    if episode_id is None:
        return PlainTextResponse("Episódio inválido", status_code=404)
    client, error, message = authenticate_client(db, username, password)
    if error or client is None:
        _auth_failure(
            db,
            request,
            username,
            error or "invalid_credentials",
            message or "",
            client,
            event="auth_failed",
        )
        return PlainTextResponse(message or "Acesso negado", status_code=403)

    episode = db.scalar(
        select(Episode)
        .options(joinedload(Episode.series))
        .join(Episode.series)
        .join(Series.source)
        .join(Series.category)
        .where(
            Episode.id == episode_id,
            Episode.is_active.is_(True),
            Series.is_active.is_(True),
            MediaSource.is_active.is_(True),
            MediaCategory.is_active.is_(True),
        )
    )
    if episode is None:
        record_access(
            db,
            event="episode",
            request=request,
            success=False,
            client=client,
            detail=f"episódio {episode_id} indisponível",
        )
        return PlainTextResponse("Episódio não encontrado", status_code=404)

    return await _deliver_stream_url(
        request,
        db,
        client,
        episode.stream_url,
        event="episode",
        content_name=episode.series.name,
    )
