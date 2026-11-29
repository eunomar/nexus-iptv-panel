from __future__ import annotations

import uuid
from collections import defaultdict
from datetime import timedelta
from pathlib import Path
from urllib.parse import urlparse

from fastapi import APIRouter, BackgroundTasks, Depends, File, Form, HTTPException, Query, UploadFile
from sqlalchemy import delete, func, or_, select
from sqlalchemy.orm import Session, joinedload

from ..config import settings
from ..database import get_db
from ..dependencies import get_current_admin
from ..models import AdminUser, Episode, MediaCategory, MediaSource, Movie, Series
from ..schemas import (
    EpisodeOut,
    MediaCategoryOut,
    MediaOverview,
    MediaSourceCreate,
    MediaSourceOut,
    MediaSourcePage,
    MediaSourceUpdate,
    MessageResponse,
    ManualCategoryCreate,
    ManualCategoryUpdate,
    ManualEpisodeCreate,
    ManualEpisodeUpdate,
    ManualMovieCreate,
    ManualMovieUpdate,
    ManualSeriesCreate,
    ManualSeriesUpdate,
    MovieOut,
    MoviePage,
    SeasonOut,
    SeriesDetail,
    SeriesOut,
    SeriesPage,
)
from ..serializers import (
    episode_dict,
    media_category_dict,
    media_source_dict,
    movie_dict,
    series_dict,
)
from ..services.m3u_media import normalize_name
from ..services.media_sync import mark_interrupted_syncs, media_storage_path, sync_media_source
from ..utils import utcnow

router = APIRouter(prefix="/api/media", tags=["Filmes e Séries"])

MANUAL_SOURCE_NAME = "Catálogo manual"


def _source_or_404(db: Session, source_id: int) -> MediaSource:
    source = db.get(MediaSource, source_id)
    if source is None:
        raise HTTPException(status_code=404, detail="Fonte de mídia não encontrada")
    return source


def _get_manual_source(db: Session, create: bool = True) -> MediaSource | None:
    source = db.scalar(select(MediaSource).where(MediaSource.source_type == "manual"))
    if source is None and create:
        source = MediaSource(
            name=MANUAL_SOURCE_NAME,
            source_type="manual",
            is_active=True,
            last_sync_status="idle",
        )
        db.add(source)
        db.flush()
    return source


def _manual_category(db: Session, category_id: int, kind: str) -> MediaCategory:
    category = db.get(MediaCategory, category_id)
    if category is None:
        raise HTTPException(status_code=400, detail="Categoria não encontrada")
    source = db.get(MediaSource, category.source_id)
    if source is None or source.source_type != "manual" or category.kind != kind:
        raise HTTPException(
            status_code=400,
            detail=f"Selecione uma categoria manual de {'filmes' if kind == 'movie' else 'séries'}",
        )
    return category


def _category_for_source(
    db: Session, category_id: int, source_id: int, kind: str
) -> MediaCategory:
    category = db.get(MediaCategory, category_id)
    if category is None:
        raise HTTPException(status_code=400, detail="Categoria não encontrada")
    if category.source_id != source_id or category.kind != kind:
        raise HTTPException(
            status_code=400,
            detail=f"Selecione uma categoria de {'filmes' if kind == 'movie' else 'séries'} da mesma fonte",
        )
    return category


def _any_category_of_kind(db: Session, category_id: int, kind: str) -> MediaCategory:
    category = db.get(MediaCategory, category_id)
    if category is None:
        raise HTTPException(status_code=400, detail="Categoria não encontrada")
    if category.kind != kind:
        raise HTTPException(
            status_code=400,
            detail=f"Selecione uma categoria de {'filmes' if kind == 'movie' else 'séries'}",
        )
    return category


def _manual_category_count(db: Session, category: MediaCategory) -> int:
    if category.kind == "movie":
        return db.scalar(select(func.count(Movie.id)).where(Movie.category_id == category.id)) or 0
    return db.scalar(select(func.count(Series.id)).where(Series.category_id == category.id)) or 0


def _manual_extension(stream_url: str) -> str:
    suffix = Path(urlparse(stream_url).path).suffix.lower().lstrip(".")
    return suffix if suffix in {"mp4", "mkv", "avi", "mov", "m4v", "webm"} else "mp4"


def _manual_movie_or_404(db: Session, movie_id: int) -> Movie:
    movie = db.get(Movie, movie_id)
    if movie is None:
        raise HTTPException(status_code=404, detail="Filme não encontrado")
    if not movie.is_manual:
        raise HTTPException(status_code=400, detail="Somente filmes manuais podem ser alterados aqui")
    return movie


def _manual_series_or_404(db: Session, series_id: int) -> Series:
    series = db.get(Series, series_id)
    if series is None:
        raise HTTPException(status_code=404, detail="Série não encontrada")
    if not series.is_manual:
        raise HTTPException(status_code=400, detail="Somente séries manuais podem ser alteradas aqui")
    return series


def _refresh_series_counts(db: Session, series: Series) -> None:
    episodes = list(
        db.scalars(
            select(Episode).where(Episode.series_id == series.id, Episode.is_active.is_(True))
        )
    )
    series.episode_count = len(episodes)
    series.season_count = len({episode.season for episode in episodes})


def _media_category_counts(db: Session, kind: str) -> list[dict]:
    if kind == "movie":
        rows = db.execute(
            select(MediaCategory, func.count(Movie.id))
            .outerjoin(Movie, Movie.category_id == MediaCategory.id)
            .where(
                MediaCategory.kind == "movie",
                MediaCategory.is_active.is_(True),
                or_(Movie.id.is_(None), Movie.is_active.is_(True)),
            )
            .group_by(MediaCategory.id, MediaCategory.name)
            .order_by(MediaCategory.sort_order, MediaCategory.name)
        ).all()
    else:
        rows = db.execute(
            select(MediaCategory, func.count(Series.id))
            .outerjoin(Series, Series.category_id == MediaCategory.id)
            .where(
                MediaCategory.kind == "series",
                MediaCategory.is_active.is_(True),
                or_(Series.id.is_(None), Series.is_active.is_(True)),
            )
            .group_by(MediaCategory.id, MediaCategory.name)
            .order_by(MediaCategory.sort_order, MediaCategory.name)
        ).all()
    return [media_category_dict(category, count) for category, count in rows if count]


def _all_vod_category_counts(db: Session, kind: str) -> list[dict]:
    content_model = Movie if kind == "movie" else Series
    rows = db.execute(
        select(MediaCategory, func.count(content_model.id))
        .outerjoin(content_model, content_model.category_id == MediaCategory.id)
        .where(MediaCategory.kind == kind)
        .group_by(MediaCategory.id)
        .order_by(MediaCategory.sort_order, MediaCategory.name)
    ).all()
    return [media_category_dict(category, count) for category, count in rows]


@router.get("/overview", response_model=MediaOverview)
def overview(
    _admin: AdminUser = Depends(get_current_admin),
    db: Session = Depends(get_db),
) -> MediaOverview:
    return MediaOverview(
        movies=db.scalar(select(func.count(Movie.id)).where(Movie.is_active.is_(True))) or 0,
        series=db.scalar(select(func.count(Series.id)).where(Series.is_active.is_(True))) or 0,
        episodes=db.scalar(select(func.count(Episode.id)).where(Episode.is_active.is_(True))) or 0,
        sources=db.scalar(
            select(func.count(MediaSource.id)).where(MediaSource.source_type != "manual")
        )
        or 0,
        syncing_sources=db.scalar(
            select(func.count(MediaSource.id)).where(
                MediaSource.last_sync_status == "syncing",
                MediaSource.source_type != "manual",
            )
        )
        or 0,
        movie_categories=len(_media_category_counts(db, "movie")),
        series_categories=len(_media_category_counts(db, "series")),
    )


@router.get("/sources", response_model=MediaSourcePage)
def list_sources(
    _admin: AdminUser = Depends(get_current_admin),
    db: Session = Depends(get_db),
) -> MediaSourcePage:
    sources = list(
        db.scalars(
            select(MediaSource)
            .where(MediaSource.source_type != "manual")
            .order_by(MediaSource.created_at.desc())
        )
    )
    return MediaSourcePage(
        items=[MediaSourceOut(**media_source_dict(source)) for source in sources],
        total=len(sources),
    )


@router.post("/sources", response_model=MediaSourceOut, status_code=201)
def create_source(
    payload: MediaSourceCreate,
    _admin: AdminUser = Depends(get_current_admin),
    db: Session = Depends(get_db),
) -> MediaSourceOut:
    now = utcnow()
    source = MediaSource(
        name=payload.name,
        source_type="url",
        url=payload.url,
        is_active=payload.is_active,
        last_sync_status="idle",
        auto_sync_enabled=payload.auto_sync_enabled,
        sync_interval_minutes=payload.sync_interval_minutes,
        next_sync_at=(
            now + timedelta(minutes=payload.sync_interval_minutes)
            if payload.auto_sync_enabled
            else None
        ),
    )
    db.add(source)
    db.commit()
    db.refresh(source)
    return MediaSourceOut(**media_source_dict(source))


@router.post("/sources/upload", response_model=MediaSourceOut, status_code=201)
async def upload_source(
    name: str = Form(..., min_length=2, max_length=160),
    file: UploadFile = File(...),
    _admin: AdminUser = Depends(get_current_admin),
    db: Session = Depends(get_db),
) -> MediaSourceOut:
    filename = (file.filename or "").lower()
    if not filename.endswith((".m3u", ".m3u8", ".txt")):
        raise HTTPException(status_code=400, detail="Envie um arquivo .m3u ou .m3u8")

    max_bytes = settings.max_media_upload_mb * 1024 * 1024
    destination = media_storage_path() / f"source-{uuid.uuid4().hex}.m3u"
    total = 0
    try:
        with destination.open("wb") as output:
            while True:
                chunk = await file.read(1024 * 1024)
                if not chunk:
                    break
                total += len(chunk)
                if total > max_bytes:
                    raise HTTPException(
                        status_code=413,
                        detail=f"Arquivo maior que o limite de {settings.max_media_upload_mb} MB",
                    )
                output.write(chunk)
        if total == 0:
            raise HTTPException(status_code=400, detail="O arquivo enviado está vazio")
    except Exception:
        destination.unlink(missing_ok=True)
        raise
    finally:
        await file.close()

    source = MediaSource(
        name=name.strip(),
        source_type="upload",
        file_path=str(destination),
        is_active=True,
        last_sync_status="idle",
        auto_sync_enabled=False,
        sync_interval_minutes=360,
        next_sync_at=None,
    )
    db.add(source)
    db.commit()
    db.refresh(source)
    return MediaSourceOut(**media_source_dict(source))


@router.patch("/sources/{source_id}", response_model=MediaSourceOut)
def update_source(
    source_id: int,
    payload: MediaSourceUpdate,
    _admin: AdminUser = Depends(get_current_admin),
    db: Session = Depends(get_db),
) -> MediaSourceOut:
    source = _source_or_404(db, source_id)
    changes = payload.model_dump(exclude_unset=True)
    if source.source_type == "upload" and changes.get("auto_sync_enabled"):
        raise HTTPException(
            status_code=400, detail="Fontes por upload não possuem sincronização automática"
        )

    old_auto = source.auto_sync_enabled
    old_interval = source.sync_interval_minutes
    for key in ("name", "is_active", "url"):
        if key in changes and changes[key] is not None:
            setattr(source, key, changes[key])
    if changes.get("url"):
        source.source_type = "url"

    if "sync_interval_minutes" in changes and changes["sync_interval_minutes"] is not None:
        source.sync_interval_minutes = changes["sync_interval_minutes"]
    if "auto_sync_enabled" in changes and changes["auto_sync_enabled"] is not None:
        source.auto_sync_enabled = changes["auto_sync_enabled"]

    schedule_changed = (
        source.auto_sync_enabled != old_auto
        or source.sync_interval_minutes != old_interval
    )
    if source.source_type == "url" and source.auto_sync_enabled:
        if schedule_changed or source.next_sync_at is None:
            source.next_sync_at = utcnow() + timedelta(
                minutes=max(5, source.sync_interval_minutes or 360)
            )
    else:
        source.next_sync_at = None
    db.commit()
    db.refresh(source)
    return MediaSourceOut(**media_source_dict(source))


@router.delete("/sources/{source_id}", response_model=MessageResponse)
def delete_source(
    source_id: int,
    _admin: AdminUser = Depends(get_current_admin),
    db: Session = Depends(get_db),
) -> MessageResponse:
    source = _source_or_404(db, source_id)
    if source.source_type == "manual":
        raise HTTPException(status_code=400, detail="O catálogo manual não pode ser excluído")
    if source.last_sync_status == "syncing":
        raise HTTPException(status_code=409, detail="Aguarde a sincronização terminar")

    series_ids = select(Series.id).where(Series.source_id == source.id)
    db.execute(delete(Episode).where(Episode.series_id.in_(series_ids)))
    db.execute(delete(Series).where(Series.source_id == source.id))
    db.execute(delete(Movie).where(Movie.source_id == source.id))
    db.execute(delete(MediaCategory).where(MediaCategory.source_id == source.id))
    if source.file_path:
        try:
            path = Path(source.file_path).resolve()
            storage = media_storage_path().resolve()
            if storage in path.parents:
                path.unlink(missing_ok=True)
        except OSError:
            pass
    db.delete(source)
    db.commit()
    return MessageResponse(message="Fonte e catálogo removidos")


@router.post("/sources/{source_id}/sync", response_model=MediaSourceOut, status_code=202)
def sync_source(
    source_id: int,
    background_tasks: BackgroundTasks,
    _admin: AdminUser = Depends(get_current_admin),
    db: Session = Depends(get_db),
) -> MediaSourceOut:
    source = _source_or_404(db, source_id)
    if source.source_type == "manual":
        raise HTTPException(status_code=400, detail="O catálogo manual não possui sincronização")
    if source.last_sync_status == "syncing":
        raise HTTPException(status_code=409, detail="Esta fonte já está sincronizando")
    now = utcnow()
    source.last_sync_status = "syncing"
    source.last_sync_started_at = now
    source.last_sync_error = None
    if source.auto_sync_enabled and source.source_type == "url":
        source.next_sync_at = now + timedelta(
            minutes=max(5, source.sync_interval_minutes or 360)
        )
    db.commit()
    db.refresh(source)
    background_tasks.add_task(sync_media_source, source.id)
    return MediaSourceOut(**media_source_dict(source))


@router.get("/categories", response_model=list[MediaCategoryOut])
def list_categories(
    kind: str = Query(default="movie", pattern="^(movie|series)$"),
    _admin: AdminUser = Depends(get_current_admin),
    db: Session = Depends(get_db),
) -> list[MediaCategoryOut]:
    return [MediaCategoryOut(**item) for item in _media_category_counts(db, kind)]


@router.get("/categories/all", response_model=list[MediaCategoryOut])
def list_all_vod_categories(
    kind: str = Query(default="movie", pattern="^(movie|series)$"),
    _admin: AdminUser = Depends(get_current_admin),
    db: Session = Depends(get_db),
) -> list[MediaCategoryOut]:
    return [MediaCategoryOut(**item) for item in _all_vod_category_counts(db, kind)]


@router.patch("/categories/{category_id}", response_model=MediaCategoryOut)
def update_vod_category(
    category_id: int,
    payload: ManualCategoryUpdate,
    _admin: AdminUser = Depends(get_current_admin),
    db: Session = Depends(get_db),
) -> MediaCategoryOut:
    category = db.get(MediaCategory, category_id)
    if category is None:
        raise HTTPException(status_code=404, detail="Categoria não encontrada")
    changes = payload.model_dump(exclude_unset=True)
    if changes.get("name"):
        normalized = normalize_name(changes["name"])
        duplicate = db.scalar(
            select(MediaCategory.id).where(
                MediaCategory.source_id == category.source_id,
                MediaCategory.kind == category.kind,
                MediaCategory.normalized_name == normalized,
                MediaCategory.id != category.id,
            )
        )
        if duplicate is not None:
            raise HTTPException(status_code=409, detail="Já existe uma categoria com esse nome")
        category.name = changes["name"].strip()
        category.normalized_name = normalized[:160]
    if changes.get("sort_order") is not None:
        category.sort_order = changes["sort_order"]
    if changes.get("is_active") is not None:
        category.is_active = changes["is_active"]
    db.commit()
    db.refresh(category)
    return MediaCategoryOut(
        **media_category_dict(category, _manual_category_count(db, category))
    )


@router.delete("/categories/{category_id}", response_model=MessageResponse)
def delete_vod_category(
    category_id: int,
    _admin: AdminUser = Depends(get_current_admin),
    db: Session = Depends(get_db),
) -> MessageResponse:
    category = db.get(MediaCategory, category_id)
    if category is None:
        raise HTTPException(status_code=404, detail="Categoria não encontrada")
    count = _manual_category_count(db, category)
    if count:
        raise HTTPException(
            status_code=409,
            detail=f"Esta categoria possui {count} item(ns). Remova ou mova antes de excluir.",
        )
    db.delete(category)
    db.commit()
    return MessageResponse(message="Categoria excluída")


@router.get("/manual/categories", response_model=list[MediaCategoryOut])
def list_manual_categories(
    kind: str = Query(default="movie", pattern="^(movie|series)$"),
    _admin: AdminUser = Depends(get_current_admin),
    db: Session = Depends(get_db),
) -> list[MediaCategoryOut]:
    source = _get_manual_source(db, create=False)
    if source is None:
        return []
    categories = list(
        db.scalars(
            select(MediaCategory)
            .where(MediaCategory.source_id == source.id, MediaCategory.kind == kind)
            .order_by(MediaCategory.sort_order, MediaCategory.name)
        )
    )
    return [
        MediaCategoryOut(**media_category_dict(category, _manual_category_count(db, category)))
        for category in categories
    ]


@router.post("/manual/categories", response_model=MediaCategoryOut, status_code=201)
def create_manual_category(
    payload: ManualCategoryCreate,
    _admin: AdminUser = Depends(get_current_admin),
    db: Session = Depends(get_db),
) -> MediaCategoryOut:
    source = _get_manual_source(db)
    normalized = normalize_name(payload.name)
    exists = db.scalar(
        select(MediaCategory.id).where(
            MediaCategory.source_id == source.id,
            MediaCategory.kind == payload.kind,
            MediaCategory.normalized_name == normalized,
        )
    )
    if exists is not None:
        raise HTTPException(status_code=409, detail="Já existe uma categoria manual com esse nome")
    category = MediaCategory(
        source_id=source.id,
        kind=payload.kind,
        name=payload.name.strip(),
        normalized_name=normalized[:160],
        sort_order=payload.sort_order,
        is_active=payload.is_active,
    )
    db.add(category)
    db.commit()
    db.refresh(category)
    return MediaCategoryOut(**media_category_dict(category, 0))


@router.patch("/manual/categories/{category_id}", response_model=MediaCategoryOut)
def update_manual_category(
    category_id: int,
    payload: ManualCategoryUpdate,
    _admin: AdminUser = Depends(get_current_admin),
    db: Session = Depends(get_db),
) -> MediaCategoryOut:
    category = db.get(MediaCategory, category_id)
    if category is None:
        raise HTTPException(status_code=404, detail="Categoria não encontrada")
    source = db.get(MediaSource, category.source_id)
    if source is None or source.source_type != "manual":
        raise HTTPException(status_code=400, detail="Esta não é uma categoria manual")
    changes = payload.model_dump(exclude_unset=True)
    if changes.get("name"):
        normalized = normalize_name(changes["name"])
        exists = db.scalar(
            select(MediaCategory.id).where(
                MediaCategory.source_id == source.id,
                MediaCategory.kind == category.kind,
                MediaCategory.normalized_name == normalized,
                MediaCategory.id != category.id,
            )
        )
        if exists is not None:
            raise HTTPException(status_code=409, detail="Já existe uma categoria manual com esse nome")
        category.name = changes["name"].strip()
        category.normalized_name = normalized[:160]
    if changes.get("sort_order") is not None:
        category.sort_order = changes["sort_order"]
    if changes.get("is_active") is not None:
        category.is_active = changes["is_active"]
    db.commit()
    db.refresh(category)
    return MediaCategoryOut(
        **media_category_dict(category, _manual_category_count(db, category))
    )


@router.delete("/manual/categories/{category_id}", response_model=MessageResponse)
def delete_manual_category(
    category_id: int,
    _admin: AdminUser = Depends(get_current_admin),
    db: Session = Depends(get_db),
) -> MessageResponse:
    category = db.get(MediaCategory, category_id)
    if category is None:
        raise HTTPException(status_code=404, detail="Categoria não encontrada")
    source = db.get(MediaSource, category.source_id)
    if source is None or source.source_type != "manual":
        raise HTTPException(status_code=400, detail="Esta não é uma categoria manual")
    count = _manual_category_count(db, category)
    if count:
        raise HTTPException(
            status_code=409,
            detail=f"Esta categoria possui {count} item(ns). Remova ou mova antes de excluir.",
        )
    db.delete(category)
    db.commit()
    return MessageResponse(message="Categoria manual excluída")


@router.post("/manual/movies", response_model=MovieOut, status_code=201)
def create_manual_movie(
    payload: ManualMovieCreate,
    _admin: AdminUser = Depends(get_current_admin),
    db: Session = Depends(get_db),
) -> MovieOut:
    category = _any_category_of_kind(db, payload.category_id, "movie")
    movie = Movie(
        source_id=category.source_id,
        category_id=category.id,
        external_id=f"manual-{uuid.uuid4().hex}",
        name=payload.name,
        normalized_name=normalize_name(payload.name)[:255],
        year=payload.year,
        cover=payload.cover or None,
        stream_url=payload.stream_url,
        container_extension=_manual_extension(payload.stream_url),
        is_manual=True,
        is_active=payload.is_active,
    )
    db.add(movie)
    db.commit()
    db.refresh(movie)
    return MovieOut(**movie_dict(movie))


@router.patch("/manual/movies/{movie_id}", response_model=MovieOut)
def update_manual_movie(
    movie_id: int,
    payload: ManualMovieUpdate,
    _admin: AdminUser = Depends(get_current_admin),
    db: Session = Depends(get_db),
) -> MovieOut:
    movie = _manual_movie_or_404(db, movie_id)
    changes = payload.model_dump(exclude_unset=True)
    if changes.get("category_id") is not None:
        category = _any_category_of_kind(db, changes["category_id"], "movie")
        movie.category_id = category.id
        movie.source_id = category.source_id
    if changes.get("name"):
        movie.name = changes["name"]
        movie.normalized_name = normalize_name(changes["name"])[:255]
    if changes.get("stream_url"):
        movie.stream_url = changes["stream_url"]
        movie.container_extension = _manual_extension(changes["stream_url"])
    for key in ("cover", "year", "is_active"):
        if key in changes:
            setattr(movie, key, changes[key])
    db.commit()
    db.refresh(movie)
    return MovieOut(**movie_dict(movie))


@router.delete("/manual/movies/{movie_id}", response_model=MessageResponse)
def delete_manual_movie(
    movie_id: int,
    _admin: AdminUser = Depends(get_current_admin),
    db: Session = Depends(get_db),
) -> MessageResponse:
    movie = _manual_movie_or_404(db, movie_id)
    db.delete(movie)
    db.commit()
    return MessageResponse(message="Filme manual excluído")


@router.post("/manual/series", response_model=SeriesOut, status_code=201)
def create_manual_series(
    payload: ManualSeriesCreate,
    _admin: AdminUser = Depends(get_current_admin),
    db: Session = Depends(get_db),
) -> SeriesOut:
    category = _any_category_of_kind(db, payload.category_id, "series")
    series = Series(
        source_id=category.source_id,
        category_id=category.id,
        external_id=f"manual-{uuid.uuid4().hex}",
        name=payload.name,
        normalized_name=normalize_name(payload.name)[:255],
        cover=payload.cover or None,
        plot=(payload.plot or "").strip() or None,
        year=payload.year,
        rating=payload.rating,
        episode_count=0,
        season_count=0,
        is_manual=True,
        is_active=payload.is_active,
    )
    db.add(series)
    db.commit()
    db.refresh(series)
    return SeriesOut(**series_dict(series))


@router.patch("/manual/series/{series_id}", response_model=SeriesOut)
def update_manual_series(
    series_id: int,
    payload: ManualSeriesUpdate,
    _admin: AdminUser = Depends(get_current_admin),
    db: Session = Depends(get_db),
) -> SeriesOut:
    series = _manual_series_or_404(db, series_id)
    changes = payload.model_dump(exclude_unset=True)
    if changes.get("category_id") is not None:
        category = _any_category_of_kind(db, changes["category_id"], "series")
        series.category_id = category.id
        series.source_id = category.source_id
    if changes.get("name"):
        series.name = changes["name"]
        series.normalized_name = normalize_name(changes["name"])[:255]
    for key in ("cover", "plot", "year", "rating", "is_active"):
        if key in changes:
            setattr(series, key, changes[key])
    db.commit()
    db.refresh(series)
    return SeriesOut(**series_dict(series))


@router.delete("/manual/series/{series_id}", response_model=MessageResponse)
def delete_manual_series(
    series_id: int,
    _admin: AdminUser = Depends(get_current_admin),
    db: Session = Depends(get_db),
) -> MessageResponse:
    series = _manual_series_or_404(db, series_id)
    db.delete(series)
    db.commit()
    return MessageResponse(message="Série manual excluída")


@router.post(
    "/manual/series/{series_id}/episodes",
    response_model=EpisodeOut,
    status_code=201,
)
def create_manual_episode(
    series_id: int,
    payload: ManualEpisodeCreate,
    _admin: AdminUser = Depends(get_current_admin),
    db: Session = Depends(get_db),
) -> EpisodeOut:
    series = _manual_series_or_404(db, series_id)
    exists = db.scalar(
        select(Episode.id).where(
            Episode.series_id == series.id,
            Episode.season == payload.season,
            Episode.episode == payload.episode,
        )
    )
    if exists is not None:
        raise HTTPException(
            status_code=409,
            detail=f"Já existe o episódio T{payload.season}E{payload.episode} nesta série",
        )
    episode = Episode(
        series_id=series.id,
        external_id=f"manual-{uuid.uuid4().hex}",
        season=payload.season,
        episode=payload.episode,
        title=payload.title,
        stream_url=payload.stream_url,
        container_extension=_manual_extension(payload.stream_url),
        is_active=payload.is_active,
    )
    db.add(episode)
    db.flush()
    _refresh_series_counts(db, series)
    db.commit()
    db.refresh(episode)
    return EpisodeOut(**episode_dict(episode))


@router.patch(
    "/manual/series/{series_id}/episodes/{episode_id}",
    response_model=EpisodeOut,
)
def update_manual_episode(
    series_id: int,
    episode_id: int,
    payload: ManualEpisodeUpdate,
    _admin: AdminUser = Depends(get_current_admin),
    db: Session = Depends(get_db),
) -> EpisodeOut:
    series = _manual_series_or_404(db, series_id)
    episode = db.get(Episode, episode_id)
    if episode is None or episode.series_id != series.id:
        raise HTTPException(status_code=404, detail="Episódio não encontrado")
    changes = payload.model_dump(exclude_unset=True)
    season = changes.get("season", episode.season)
    number = changes.get("episode", episode.episode)
    exists = db.scalar(
        select(Episode.id).where(
            Episode.series_id == series.id,
            Episode.season == season,
            Episode.episode == number,
            Episode.id != episode.id,
        )
    )
    if exists is not None:
        raise HTTPException(
            status_code=409,
            detail=f"Já existe o episódio T{season}E{number} nesta série",
        )
    episode.season = season
    episode.episode = number
    if changes.get("title"):
        episode.title = changes["title"]
    if changes.get("stream_url"):
        episode.stream_url = changes["stream_url"]
        episode.container_extension = _manual_extension(changes["stream_url"])
    if "is_active" in changes:
        episode.is_active = changes["is_active"]
    _refresh_series_counts(db, series)
    db.commit()
    db.refresh(episode)
    return EpisodeOut(**episode_dict(episode))


@router.delete(
    "/manual/series/{series_id}/episodes/{episode_id}",
    response_model=MessageResponse,
)
def delete_manual_episode(
    series_id: int,
    episode_id: int,
    _admin: AdminUser = Depends(get_current_admin),
    db: Session = Depends(get_db),
) -> MessageResponse:
    series = _manual_series_or_404(db, series_id)
    episode = db.get(Episode, episode_id)
    if episode is None or episode.series_id != series.id:
        raise HTTPException(status_code=404, detail="Episódio não encontrado")
    db.delete(episode)
    db.flush()
    _refresh_series_counts(db, series)
    db.commit()
    return MessageResponse(message="Episódio excluído")


@router.post("/series/{series_id}/episodes", response_model=EpisodeOut, status_code=201)
def create_any_episode(
    series_id: int,
    payload: ManualEpisodeCreate,
    _admin: AdminUser = Depends(get_current_admin),
    db: Session = Depends(get_db),
) -> EpisodeOut:
    series = db.get(Series, series_id)
    if series is None:
        raise HTTPException(status_code=404, detail="Série não encontrada")
    exists = db.scalar(
        select(Episode.id).where(
            Episode.series_id == series.id,
            Episode.season == payload.season,
            Episode.episode == payload.episode,
        )
    )
    if exists is not None:
        raise HTTPException(
            status_code=409,
            detail=f"Já existe o episódio T{payload.season}E{payload.episode} nesta série",
        )
    episode = Episode(
        series_id=series.id,
        external_id=f"manual-{uuid.uuid4().hex}",
        season=payload.season,
        episode=payload.episode,
        title=payload.title,
        stream_url=payload.stream_url,
        container_extension=_manual_extension(payload.stream_url),
        is_active=payload.is_active,
    )
    db.add(episode)
    db.flush()
    _refresh_series_counts(db, series)
    db.commit()
    db.refresh(episode)
    return EpisodeOut(**episode_dict(episode))


@router.patch(
    "/series/{series_id}/episodes/{episode_id}",
    response_model=EpisodeOut,
)
def update_any_episode(
    series_id: int,
    episode_id: int,
    payload: ManualEpisodeUpdate,
    _admin: AdminUser = Depends(get_current_admin),
    db: Session = Depends(get_db),
) -> EpisodeOut:
    series = db.get(Series, series_id)
    if series is None:
        raise HTTPException(status_code=404, detail="Série não encontrada")
    episode = db.get(Episode, episode_id)
    if episode is None or episode.series_id != series.id:
        raise HTTPException(status_code=404, detail="Episódio não encontrado")
    changes = payload.model_dump(exclude_unset=True)
    season = changes.get("season", episode.season)
    number = changes.get("episode", episode.episode)
    exists = db.scalar(
        select(Episode.id).where(
            Episode.series_id == series.id,
            Episode.season == season,
            Episode.episode == number,
            Episode.id != episode.id,
        )
    )
    if exists is not None:
        raise HTTPException(
            status_code=409,
            detail=f"Já existe o episódio T{season}E{number} nesta série",
        )
    episode.season = season
    episode.episode = number
    if changes.get("title"):
        episode.title = changes["title"]
    if changes.get("stream_url"):
        episode.stream_url = changes["stream_url"]
        episode.container_extension = _manual_extension(changes["stream_url"])
    if "is_active" in changes:
        episode.is_active = changes["is_active"]
    _refresh_series_counts(db, series)
    db.commit()
    db.refresh(episode)
    return EpisodeOut(**episode_dict(episode))


@router.delete("/series/{series_id}/episodes/{episode_id}", response_model=MessageResponse)
def delete_any_episode(
    series_id: int,
    episode_id: int,
    _admin: AdminUser = Depends(get_current_admin),
    db: Session = Depends(get_db),
) -> MessageResponse:
    series = db.get(Series, series_id)
    if series is None:
        raise HTTPException(status_code=404, detail="Série não encontrada")
    episode = db.get(Episode, episode_id)
    if episode is None or episode.series_id != series.id:
        raise HTTPException(status_code=404, detail="Episódio não encontrado")
    db.delete(episode)
    db.flush()
    _refresh_series_counts(db, series)
    db.commit()
    return MessageResponse(message="Episódio excluído")


@router.get("/movies", response_model=MoviePage)
def list_movies(
    search: str | None = Query(default=None, max_length=120),
    category_id: int | None = Query(default=None),
    source_id: int | None = Query(default=None),
    page: int = Query(default=1, ge=1),
    page_size: int = Query(default=24, ge=1, le=100),
    _admin: AdminUser = Depends(get_current_admin),
    db: Session = Depends(get_db),
) -> MoviePage:
    conditions = [Movie.is_active.is_(True)]
    if search:
        term = f"%{search.strip()}%"
        conditions.append(or_(Movie.name.ilike(term), Movie.normalized_name.ilike(term)))
    if category_id:
        conditions.append(Movie.category_id == category_id)
    if source_id:
        conditions.append(Movie.source_id == source_id)
    total = db.scalar(select(func.count(Movie.id)).where(*conditions)) or 0
    movies = list(
        db.scalars(
            select(Movie)
            .options(joinedload(Movie.source), joinedload(Movie.category))
            .where(*conditions)
            .order_by(Movie.name)
            .offset((page - 1) * page_size)
            .limit(page_size)
        )
    )
    return MoviePage(
        items=[MovieOut(**movie_dict(movie)) for movie in movies],
        total=total,
        page=page,
        page_size=page_size,
    )


@router.patch("/movies/{movie_id}", response_model=MovieOut)
def update_any_movie(
    movie_id: int,
    payload: ManualMovieUpdate,
    _admin: AdminUser = Depends(get_current_admin),
    db: Session = Depends(get_db),
) -> MovieOut:
    movie = db.get(Movie, movie_id)
    if movie is None:
        raise HTTPException(status_code=404, detail="Filme não encontrado")
    changes = payload.model_dump(exclude_unset=True)
    if changes.get("category_id") is not None:
        if movie.is_manual:
            category = _any_category_of_kind(db, changes["category_id"], "movie")
            movie.source_id = category.source_id
            movie.category_id = category.id
        else:
            movie.category_id = _category_for_source(
                db, changes["category_id"], movie.source_id, "movie"
            ).id
    if changes.get("name"):
        movie.name = changes["name"]
        movie.normalized_name = normalize_name(changes["name"])[:255]
    if changes.get("stream_url"):
        movie.stream_url = changes["stream_url"]
        movie.container_extension = _manual_extension(changes["stream_url"])
    for key in ("cover", "year", "is_active"):
        if key in changes:
            setattr(movie, key, changes[key])
    db.commit()
    db.refresh(movie)
    return MovieOut(**movie_dict(movie))


@router.delete("/movies/{movie_id}", response_model=MessageResponse)
def delete_any_movie(
    movie_id: int,
    _admin: AdminUser = Depends(get_current_admin),
    db: Session = Depends(get_db),
) -> MessageResponse:
    movie = db.get(Movie, movie_id)
    if movie is None:
        raise HTTPException(status_code=404, detail="Filme não encontrado")
    db.delete(movie)
    db.commit()
    return MessageResponse(message="Filme excluído")


@router.delete("/series/{series_id}", response_model=MessageResponse)
def delete_any_series(
    series_id: int,
    _admin: AdminUser = Depends(get_current_admin),
    db: Session = Depends(get_db),
) -> MessageResponse:
    series = db.get(Series, series_id)
    if series is None:
        raise HTTPException(status_code=404, detail="Série não encontrada")
    db.delete(series)
    db.commit()
    return MessageResponse(message="Série excluída")


@router.patch("/series/{series_id}", response_model=SeriesOut)
def update_any_series(
    series_id: int,
    payload: ManualSeriesUpdate,
    _admin: AdminUser = Depends(get_current_admin),
    db: Session = Depends(get_db),
) -> SeriesOut:
    series = db.get(Series, series_id)
    if series is None:
        raise HTTPException(status_code=404, detail="Série não encontrada")
    changes = payload.model_dump(exclude_unset=True)
    if changes.get("category_id") is not None:
        if series.is_manual:
            category = _any_category_of_kind(db, changes["category_id"], "series")
            series.source_id = category.source_id
            series.category_id = category.id
        else:
            series.category_id = _category_for_source(
                db, changes["category_id"], series.source_id, "series"
            ).id
    if changes.get("name"):
        series.name = changes["name"]
        series.normalized_name = normalize_name(changes["name"])[:255]
    for key in ("cover", "plot", "year", "rating", "is_active"):
        if key in changes:
            setattr(series, key, changes[key])
    db.commit()
    db.refresh(series)
    return SeriesOut(**series_dict(series))


@router.get("/series", response_model=SeriesPage)
def list_series(
    search: str | None = Query(default=None, max_length=120),
    category_id: int | None = Query(default=None),
    source_id: int | None = Query(default=None),
    page: int = Query(default=1, ge=1),
    page_size: int = Query(default=24, ge=1, le=100),
    _admin: AdminUser = Depends(get_current_admin),
    db: Session = Depends(get_db),
) -> SeriesPage:
    conditions = [Series.is_active.is_(True)]
    if search:
        term = f"%{search.strip()}%"
        conditions.append(or_(Series.name.ilike(term), Series.normalized_name.ilike(term)))
    if category_id:
        conditions.append(Series.category_id == category_id)
    if source_id:
        conditions.append(Series.source_id == source_id)
    total = db.scalar(select(func.count(Series.id)).where(*conditions)) or 0
    series_items = list(
        db.scalars(
            select(Series)
            .options(joinedload(Series.source), joinedload(Series.category))
            .where(*conditions)
            .order_by(Series.name)
            .offset((page - 1) * page_size)
            .limit(page_size)
        )
    )
    return SeriesPage(
        items=[SeriesOut(**series_dict(series)) for series in series_items],
        total=total,
        page=page,
        page_size=page_size,
    )


@router.get("/series/{series_id}", response_model=SeriesDetail)
def series_detail(
    series_id: int,
    _admin: AdminUser = Depends(get_current_admin),
    db: Session = Depends(get_db),
) -> SeriesDetail:
    series = db.scalar(
        select(Series)
        .options(joinedload(Series.source), joinedload(Series.category), joinedload(Series.episodes))
        .where(Series.id == series_id)
    )
    if series is None:
        raise HTTPException(status_code=404, detail="Série não encontrada")

    grouped: dict[int, list[Episode]] = defaultdict(list)
    for episode in series.episodes:
        if episode.is_active:
            grouped[episode.season].append(episode)
    seasons = []
    for season_number in sorted(grouped):
        episodes = sorted(grouped[season_number], key=lambda item: (item.episode, item.id))
        seasons.append(
            SeasonOut(
                season=season_number,
                name=f"Temporada {season_number}",
                episode_count=len(episodes),
                episodes=[EpisodeOut(**episode_dict(episode)) for episode in episodes],
            )
        )
    payload = series_dict(series)
    payload["seasons"] = [season.model_dump() for season in seasons]
    return SeriesDetail(**payload)


@router.post("/maintenance/recover-syncs", response_model=MessageResponse)
def recover_syncs(
    _admin: AdminUser = Depends(get_current_admin),
) -> MessageResponse:
    mark_interrupted_syncs()
    return MessageResponse(message="Sincronizações interrompidas marcadas como erro")
