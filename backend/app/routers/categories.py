from __future__ import annotations

from fastapi import APIRouter, Depends, HTTPException, status
from sqlalchemy import func, select
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from ..database import get_db
from ..dependencies import get_current_admin
from ..models import AdminUser, Category, Channel
from ..schemas import CategoryCreate, CategoryOut, CategoryPage, CategoryUpdate, MessageResponse
from ..serializers import category_dict

router = APIRouter(prefix="/api/categories", tags=["Categorias"])


def _duplicate_name(db: Session, name: str, exclude_id: int | None = None) -> bool:
    query = select(Category.id).where(func.lower(Category.name) == name.strip().lower())
    if exclude_id is not None:
        query = query.where(Category.id != exclude_id)
    return db.scalar(query) is not None


@router.get("", response_model=CategoryPage)
def list_categories(
    _admin: AdminUser = Depends(get_current_admin),
    db: Session = Depends(get_db),
) -> CategoryPage:
    rows = db.execute(
        select(Category, func.count(Channel.id))
        .outerjoin(Channel, Channel.category_id == Category.id)
        .group_by(Category.id, Category.name)
        .order_by(Category.sort_order, Category.name)
    ).all()
    items = [
        CategoryOut(**category_dict(category, count))
        for category, count in rows
    ]
    return CategoryPage(items=items, total=len(items))


@router.post("", response_model=CategoryOut, status_code=status.HTTP_201_CREATED)
def create_category(
    payload: CategoryCreate,
    _admin: AdminUser = Depends(get_current_admin),
    db: Session = Depends(get_db),
) -> CategoryOut:
    if _duplicate_name(db, payload.name):
        raise HTTPException(status_code=409, detail="Já existe uma categoria com esse nome")

    category = Category(**payload.model_dump())
    db.add(category)
    try:
        db.commit()
    except IntegrityError as exc:
        db.rollback()
        raise HTTPException(status_code=409, detail="Já existe uma categoria com esse nome") from exc
    db.refresh(category)
    return CategoryOut(**category_dict(category, 0))


@router.patch("/{category_id}", response_model=CategoryOut)
def update_category(
    category_id: int,
    payload: CategoryUpdate,
    _admin: AdminUser = Depends(get_current_admin),
    db: Session = Depends(get_db),
) -> CategoryOut:
    category = db.get(Category, category_id)
    if category is None:
        raise HTTPException(status_code=404, detail="Categoria não encontrada")

    changes = payload.model_dump(exclude_unset=True)
    if changes.get("name") and _duplicate_name(db, changes["name"], exclude_id=category_id):
        raise HTTPException(status_code=409, detail="Já existe uma categoria com esse nome")

    for key, value in changes.items():
        if value is None and key != "description":
            continue
        setattr(category, key, value)
    try:
        db.commit()
    except IntegrityError as exc:
        db.rollback()
        raise HTTPException(status_code=409, detail="Já existe uma categoria com esse nome") from exc
    db.refresh(category)
    channel_count = db.scalar(
        select(func.count(Channel.id)).where(Channel.category_id == category.id)
    ) or 0
    return CategoryOut(**category_dict(category, channel_count))


@router.delete("/{category_id}", response_model=MessageResponse)
def delete_category(
    category_id: int,
    _admin: AdminUser = Depends(get_current_admin),
    db: Session = Depends(get_db),
) -> MessageResponse:
    category = db.get(Category, category_id)
    if category is None:
        raise HTTPException(status_code=404, detail="Categoria não encontrada")

    channel_count = db.scalar(
        select(func.count(Channel.id)).where(Channel.category_id == category_id)
    ) or 0
    if channel_count:
        raise HTTPException(
            status_code=409,
            detail=f"Esta categoria possui {channel_count} canal(is). Mova-os antes de excluir.",
        )

    db.delete(category)
    db.commit()
    return MessageResponse(message="Categoria excluída")
