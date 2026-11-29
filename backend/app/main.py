from __future__ import annotations

import asyncio
import logging
from contextlib import asynccontextmanager, suppress
from collections.abc import AsyncIterator

import httpx
from fastapi import FastAPI, Request
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import JSONResponse

from .config import settings
from .database import SessionLocal, create_tables
from .routers import (
    auth,
    bouquets,
    categories,
    channels,
    clients,
    dashboard,
    logs,
    media,
    reseller,
    resellers,
    system,
    xtream,
)
from .services.media_scheduler import media_scheduler_loop
from .services.media_sync import mark_interrupted_syncs, media_storage_path
from .services.seed import seed_admin

logging.basicConfig(
    level=logging.DEBUG if settings.debug else logging.INFO,
    format="%(asctime)s | %(levelname)-8s | %(name)s | %(message)s",
)
logger = logging.getLogger(__name__)


@asynccontextmanager
async def lifespan(app: FastAPI) -> AsyncIterator[None]:
    create_tables()
    with SessionLocal() as db:
        seed_admin(db)
    media_storage_path()
    mark_interrupted_syncs()

    if settings.uses_default_secret:
        logger.warning("SECRET_KEY is using the development default. Set a strong SECRET_KEY.")
    if settings.stream_mode == "redirect":
        logger.info("Stream mode: redirect (302). Max connections cannot be strictly enforced.")
    else:
        logger.info("Stream mode: proxy. Max connections enforced in-process.")

    app.state.http_client = httpx.AsyncClient(
        timeout=httpx.Timeout(
            connect=settings.stream_connect_timeout,
            read=settings.stream_read_timeout,
            write=30.0,
            pool=10.0,
        ),
        limits=httpx.Limits(max_connections=200, max_keepalive_connections=30),
        follow_redirects=False,
    )
    scheduler_task = (
        asyncio.create_task(media_scheduler_loop())
        if settings.media_scheduler_enabled
        else None
    )
    try:
        yield
    finally:
        if scheduler_task is not None:
            scheduler_task.cancel()
            with suppress(asyncio.CancelledError):
                await scheduler_task
        await app.state.http_client.aclose()


app = FastAPI(
    title=settings.app_name,
    version=settings.app_version,
    description=(
        "Painel administrativo e API compatível com Xtream Codes para orquestração de IPTV. "
        "O servidor não hospeda mídia: os streams são redirecionados ou proxiados para a origem."
    ),
    lifespan=lifespan,
    docs_url="/docs",
    redoc_url="/redoc",
    openapi_url="/openapi.json",
)

app.add_middleware(
    CORSMiddleware,
    allow_origins=settings.cors_origin_list,
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)


@app.middleware("http")
async def security_headers(request: Request, call_next):
    response = await call_next(request)
    response.headers.setdefault("X-Content-Type-Options", "nosniff")
    response.headers.setdefault("X-Frame-Options", "DENY")
    response.headers.setdefault("Referrer-Policy", "no-referrer")
    return response


app.include_router(auth.router)
app.include_router(dashboard.router)
app.include_router(categories.router)
app.include_router(bouquets.router)
app.include_router(channels.router)
app.include_router(clients.router)
app.include_router(logs.router)
app.include_router(resellers.router)
app.include_router(reseller.router)
app.include_router(media.router)
app.include_router(system.router)
app.include_router(xtream.router)


@app.get("/api/health", tags=["Sistema"])
def health() -> dict:
    return {"status": "ok", "version": settings.app_version}


@app.get("/", include_in_schema=False)
def root() -> JSONResponse:
    return JSONResponse(
        {
            "name": settings.app_name,
            "version": settings.app_version,
            "docs": "/docs",
            "panel": "Use the web frontend to access the admin panel.",
        }
    )
