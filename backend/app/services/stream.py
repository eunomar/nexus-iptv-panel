from __future__ import annotations

import asyncio
import logging
import uuid
from collections.abc import AsyncIterator

import httpx
from fastapi import HTTPException
from starlette.responses import StreamingResponse

from ..config import settings

logger = logging.getLogger(__name__)

HOP_BY_HOP_HEADERS = {
    "connection",
    "keep-alive",
    "proxy-authenticate",
    "proxy-authorization",
    "te",
    "trailers",
    "transfer-encoding",
    "upgrade",
}


class ConnectionManager:
    """In-process connection leases for proxy mode.

    Redirect mode cannot know when a player disconnects, so strict connection
    limits are only enforceable while proxying. For multi-instance deployments
    this registry would need to live in Redis.
    """

    def __init__(self) -> None:
        self._connections: dict[int, dict[str, float]] = {}
        self._lock = asyncio.Lock()

    async def acquire(self, client_id: int, limit: int) -> str | None:
        async with self._lock:
            active = self._connections.setdefault(client_id, {})
            if len(active) >= limit:
                return None
            token = uuid.uuid4().hex
            active[token] = asyncio.get_running_loop().time()
            return token

    async def release(self, client_id: int, token: str) -> None:
        async with self._lock:
            active = self._connections.get(client_id)
            if not active:
                return
            active.pop(token, None)
            if not active:
                self._connections.pop(client_id, None)

    def count(self, client_id: int) -> int:
        return len(self._connections.get(client_id, {}))

    def total(self) -> int:
        return sum(len(entries) for entries in self._connections.values())


connection_manager = ConnectionManager()


def _forward_headers(upstream: httpx.Response) -> dict[str, str]:
    headers = {
        key: value
        for key, value in upstream.headers.items()
        if key.lower() not in HOP_BY_HOP_HEADERS
    }
    headers.setdefault("Cache-Control", "no-store")
    headers.setdefault("Access-Control-Allow-Origin", "*")
    return headers


async def open_proxy_response(
    http_client: httpx.AsyncClient,
    source_url: str,
    *,
    range_header: str | None,
) -> httpx.Response:
    headers = {
        "User-Agent": settings.upstream_user_agent,
        "Accept": "*/*",
        "Accept-Encoding": "identity",
    }
    if range_header:
        headers["Range"] = range_header

    request = http_client.build_request("GET", source_url, headers=headers)
    try:
        upstream = await http_client.send(request, stream=True, follow_redirects=True)
    except httpx.TimeoutException as exc:
        raise HTTPException(status_code=504, detail="Tempo esgotado ao conectar na origem") from exc
    except httpx.HTTPError as exc:
        raise HTTPException(status_code=502, detail="Falha ao conectar na origem do canal") from exc

    if upstream.status_code >= 400:
        status = upstream.status_code
        await upstream.aclose()
        if status in {401, 403, 404}:
            raise HTTPException(status_code=502, detail="A origem recusou ou não encontrou o stream")
        raise HTTPException(status_code=502, detail="A origem retornou um erro")
    return upstream


def proxied_stream(
    upstream: httpx.Response,
    *,
    client_id: int,
    lease: str,
) -> StreamingResponse:
    async def body() -> AsyncIterator[bytes]:
        try:
            async for chunk in upstream.aiter_raw(chunk_size=settings.proxy_chunk_size):
                if chunk:
                    yield chunk
        except (httpx.HTTPError, asyncio.CancelledError):
            logger.debug("Proxy stream interrupted for client %s", client_id)
        finally:
            await upstream.aclose()
            await connection_manager.release(client_id, lease)

    return StreamingResponse(
        body(),
        status_code=upstream.status_code,
        headers=_forward_headers(upstream),
    )
