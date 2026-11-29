from __future__ import annotations

import httpx
from fastapi import APIRouter, Depends, File, HTTPException, Query, UploadFile, status
from fastapi.responses import Response
from sqlalchemy import delete, func, or_, select
from sqlalchemy.orm import Session

from ..config import settings
from ..database import get_db
from ..dependencies import get_current_admin
from ..models import AdminUser, Category, Channel
from ..schemas import (
    ChannelBulkDeleteResult,
    ChannelCreate,
    ChannelImportResult,
    ChannelOut,
    ChannelPage,
    ChannelUpdate,
    M3UUrlImport,
    MessageResponse,
)
from ..serializers import channel_dict
from ..services.channel_transfer import (
    export_channels_csv,
    export_filename,
    import_channels_csv,
    import_channels_m3u,
)

router = APIRouter(prefix="/api/channels", tags=["Canais"])


def _get_category_or_404(db: Session, category_id: int) -> Category:
    category = db.get(Category, category_id)
    if category is None:
        raise HTTPException(status_code=400, detail="Categoria não encontrada")
    return category


def _filters(search: str | None, category_id: int | None, is_active: bool | None):
    conditions = []
    if search:
        term = f"%{search.strip()}%"
        conditions.append(
            or_(Channel.name.ilike(term), Channel.epg_id.ilike(term), Channel.stream_url.ilike(term))
        )
    if category_id is not None:
        conditions.append(Channel.category_id == category_id)
    if is_active is not None:
        conditions.append(Channel.is_active.is_(is_active))
    return conditions


@router.get("", response_model=ChannelPage)
def list_channels(
    search: str | None = Query(default=None, max_length=100),
    category_id: int | None = Query(default=None),
    is_active: bool | None = Query(default=None),
    page: int = Query(default=1, ge=1),
    page_size: int = Query(default=20, ge=1, le=100),
    _admin: AdminUser = Depends(get_current_admin),
    db: Session = Depends(get_db),
) -> ChannelPage:
    conditions = _filters(search, category_id, is_active)
    total = db.scalar(select(func.count(Channel.id)).where(*conditions)) or 0
    channels = list(
        db.scalars(
            select(Channel)
            .join(Category, Channel.category_id == Category.id)
            .where(*conditions)
            .order_by(Category.sort_order, Category.name, Channel.sort_order, Channel.name)
            .offset((page - 1) * page_size)
            .limit(page_size)
        )
    )
    return ChannelPage(
        items=[ChannelOut(**channel_dict(channel)) for channel in channels],
        total=total,
        page=page,
        page_size=page_size,
    )


MAX_CHANNEL_IMPORT_BYTES = 100 * 1024 * 1024


async def _read_channel_file(file: UploadFile, allowed: tuple[str, ...], label: str) -> bytes:
    filename = (file.filename or "").lower()
    if not filename.endswith(allowed):
        raise HTTPException(status_code=400, detail=f"Envie um arquivo {label}")
    content = await file.read()
    await file.close()
    if not content:
        raise HTTPException(status_code=400, detail="O arquivo está vazio")
    if len(content) > MAX_CHANNEL_IMPORT_BYTES:
        raise HTTPException(status_code=413, detail="Arquivo maior que 100 MB")
    return content


@router.get("/export")
def export_channels(
    _admin: AdminUser = Depends(get_current_admin),
    db: Session = Depends(get_db),
) -> Response:
    content = export_channels_csv(db).encode("utf-8-sig")
    return Response(
        content=content,
        media_type="text/csv; charset=utf-8",
        headers={
            "Content-Disposition": f'attachment; filename="{export_filename()}"',
            "Cache-Control": "no-store",
        },
    )


@router.post("/import/csv", response_model=ChannelImportResult)
async def import_csv(
    file: UploadFile = File(...),
    _admin: AdminUser = Depends(get_current_admin),
    db: Session = Depends(get_db),
) -> ChannelImportResult:
    content = await _read_channel_file(file, (".csv",), ".csv")
    try:
        return ChannelImportResult(**import_channels_csv(db, content))
    except ValueError as exc:
        raise HTTPException(status_code=400, detail=str(exc)) from exc


@router.post("/import/m3u", response_model=ChannelImportResult)
async def import_m3u_file(
    file: UploadFile = File(...),
    _admin: AdminUser = Depends(get_current_admin),
    db: Session = Depends(get_db),
) -> ChannelImportResult:
    content = await _read_channel_file(file, (".m3u", ".m3u8", ".txt"), ".m3u ou .m3u8")
    try:
        return ChannelImportResult(**import_channels_m3u(db, content))
    except ValueError as exc:
        raise HTTPException(status_code=400, detail=str(exc)) from exc


@router.post("/import/m3u-url", response_model=ChannelImportResult)
def import_m3u_url(
    payload: M3UUrlImport,
    _admin: AdminUser = Depends(get_current_admin),
    db: Session = Depends(get_db),
) -> ChannelImportResult:
    try:
        with httpx.Client(
            timeout=httpx.Timeout(15.0, read=90.0),
            follow_redirects=True,
            headers={
                "User-Agent": settings.media_playlist_user_agent,
                "Accept": "*/*",
                "Connection": "keep-alive",
            },
        ) as client:
            response = client.get(payload.url)
            response.raise_for_status()
            content = response.content
    except httpx.HTTPError as exc:
        raise HTTPException(
            status_code=400, detail=f"Não foi possível baixar a lista M3U: {exc}"
        ) from exc
    if len(content) > MAX_CHANNEL_IMPORT_BYTES:
        raise HTTPException(status_code=413, detail="Playlist maior que 100 MB")
    try:
        return ChannelImportResult(**import_channels_m3u(db, content))
    except ValueError as exc:
        raise HTTPException(status_code=400, detail=str(exc)) from exc


@router.delete("/all", response_model=ChannelBulkDeleteResult)
def delete_all_channels_and_categories(
    _admin: AdminUser = Depends(get_current_admin),
    db: Session = Depends(get_db),
) -> ChannelBulkDeleteResult:
    channels_deleted = db.scalar(select(func.count(Channel.id))) or 0
    categories_deleted = db.scalar(select(func.count(Category.id))) or 0
    db.execute(delete(Channel))
    db.execute(delete(Category))
    db.commit()
    return ChannelBulkDeleteResult(
        message=(
            f"{channels_deleted} canal(is) e {categories_deleted} categoria(s) removidos"
        ),
        channels_deleted=channels_deleted,
        categories_deleted=categories_deleted,
    )


@router.get("/{channel_id}", response_model=ChannelOut)
def get_channel(
    channel_id: int,
    _admin: AdminUser = Depends(get_current_admin),
    db: Session = Depends(get_db),
) -> ChannelOut:
    channel = db.get(Channel, channel_id)
    if channel is None:
        raise HTTPException(status_code=404, detail="Canal não encontrado")
    return ChannelOut(**channel_dict(channel))


@router.post("", response_model=ChannelOut, status_code=status.HTTP_201_CREATED)
def create_channel(
    payload: ChannelCreate,
    _admin: AdminUser = Depends(get_current_admin),
    db: Session = Depends(get_db),
) -> ChannelOut:
    _get_category_or_404(db, payload.category_id)
    channel = Channel(**payload.model_dump())
    db.add(channel)
    db.commit()
    db.refresh(channel)
    return ChannelOut(**channel_dict(channel))


@router.patch("/{channel_id}", response_model=ChannelOut)
def update_channel(
    channel_id: int,
    payload: ChannelUpdate,
    _admin: AdminUser = Depends(get_current_admin),
    db: Session = Depends(get_db),
) -> ChannelOut:
    channel = db.get(Channel, channel_id)
    if channel is None:
        raise HTTPException(status_code=404, detail="Canal não encontrado")

    changes = payload.model_dump(exclude_unset=True)
    if changes.get("category_id") is not None:
        _get_category_or_404(db, changes["category_id"])
    if changes.get("name"):
        changes["name"] = changes["name"].strip()
    if "epg_id" in changes and changes["epg_id"] is not None:
        changes["epg_id"] = changes["epg_id"].strip() or None

    for key, value in changes.items():
        if value is None and key not in {"logo", "epg_id"}:
            continue
        setattr(channel, key, value)
    db.commit()
    db.refresh(channel)
    return ChannelOut(**channel_dict(channel))


@router.delete("/{channel_id}", response_model=MessageResponse)
def delete_channel(
    channel_id: int,
    _admin: AdminUser = Depends(get_current_admin),
    db: Session = Depends(get_db),
) -> MessageResponse:
    channel = db.get(Channel, channel_id)
    if channel is None:
        raise HTTPException(status_code=404, detail="Canal não encontrado")
    db.delete(channel)
    db.commit()
    return MessageResponse(message="Canal excluído")
