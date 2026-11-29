from __future__ import annotations

from fastapi import APIRouter, Depends, HTTPException, status
from sqlalchemy import func, select
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from ..database import get_db
from ..dependencies import get_current_admin
from ..models import AdminUser, Bouquet, Category, client_bouquets
from ..schemas import BouquetCreate, BouquetOut, BouquetPage, BouquetUpdate, MessageResponse
from ..serializers import bouquet_dict

router = APIRouter(prefix="/api/bouquets", tags=["Bouquets"])


def _client_counts(db: Session) -> dict[int, int]:
    rows = db.execute(
        select(client_bouquets.c.bouquet_id, func.count(client_bouquets.c.client_id)).group_by(
            client_bouquets.c.bouquet_id
        )
    ).all()
    return {bouquet_id: count for bouquet_id, count in rows}


def _resolve_categories(db: Session, category_ids: list[int]) -> list[Category]:
    if not category_ids:
        return []
    categories = list(db.scalars(select(Category).where(Category.id.in_(category_ids))))
    if len(categories) != len(set(category_ids)):
        raise HTTPException(status_code=400, detail="Uma ou mais categorias não foram encontradas")
    by_id = {category.id: category for category in categories}
    return [by_id[category_id] for category_id in dict.fromkeys(category_ids)]


def _duplicate_name(db: Session, name: str, exclude_id: int | None = None) -> bool:
    query = select(Bouquet.id).where(func.lower(Bouquet.name) == name.strip().lower())
    if exclude_id is not None:
        query = query.where(Bouquet.id != exclude_id)
    return db.scalar(query) is not None


@router.get("", response_model=BouquetPage)
def list_bouquets(
    _admin: AdminUser = Depends(get_current_admin),
    db: Session = Depends(get_db),
) -> BouquetPage:
    counts = _client_counts(db)
    bouquets = list(db.scalars(select(Bouquet).order_by(Bouquet.sort_order, Bouquet.name)))
    items = [BouquetOut(**bouquet_dict(bouquet, counts.get(bouquet.id, 0))) for bouquet in bouquets]
    return BouquetPage(items=items, total=len(items))


@router.post("", response_model=BouquetOut, status_code=status.HTTP_201_CREATED)
def create_bouquet(
    payload: BouquetCreate,
    _admin: AdminUser = Depends(get_current_admin),
    db: Session = Depends(get_db),
) -> BouquetOut:
    if _duplicate_name(db, payload.name):
        raise HTTPException(status_code=409, detail="Já existe um bouquet com esse nome")

    data = payload.model_dump(exclude={"category_ids"})
    bouquet = Bouquet(**data)
    bouquet.categories = _resolve_categories(db, payload.category_ids)
    db.add(bouquet)
    try:
        db.commit()
    except IntegrityError as exc:
        db.rollback()
        raise HTTPException(status_code=409, detail="Já existe um bouquet com esse nome") from exc
    db.refresh(bouquet)
    return BouquetOut(**bouquet_dict(bouquet, 0))


@router.patch("/{bouquet_id}", response_model=BouquetOut)
def update_bouquet(
    bouquet_id: int,
    payload: BouquetUpdate,
    _admin: AdminUser = Depends(get_current_admin),
    db: Session = Depends(get_db),
) -> BouquetOut:
    bouquet = db.get(Bouquet, bouquet_id)
    if bouquet is None:
        raise HTTPException(status_code=404, detail="Bouquet não encontrado")

    changes = payload.model_dump(exclude_unset=True, exclude={"category_ids"})
    if changes.get("name") and _duplicate_name(db, changes["name"], exclude_id=bouquet_id):
        raise HTTPException(status_code=409, detail="Já existe um bouquet com esse nome")

    for key, value in changes.items():
        if value is None and key != "description":
            continue
        setattr(bouquet, key, value)
    if payload.category_ids is not None:
        bouquet.categories = _resolve_categories(db, payload.category_ids)

    try:
        db.commit()
    except IntegrityError as exc:
        db.rollback()
        raise HTTPException(status_code=409, detail="Já existe um bouquet com esse nome") from exc
    db.refresh(bouquet)
    count = db.scalar(
        select(func.count(client_bouquets.c.client_id)).where(
            client_bouquets.c.bouquet_id == bouquet_id
        )
    ) or 0
    return BouquetOut(**bouquet_dict(bouquet, count))


@router.delete("/{bouquet_id}", response_model=MessageResponse)
def delete_bouquet(
    bouquet_id: int,
    _admin: AdminUser = Depends(get_current_admin),
    db: Session = Depends(get_db),
) -> MessageResponse:
    bouquet = db.get(Bouquet, bouquet_id)
    if bouquet is None:
        raise HTTPException(status_code=404, detail="Bouquet não encontrado")

    client_count = db.scalar(
        select(func.count(client_bouquets.c.client_id)).where(
            client_bouquets.c.bouquet_id == bouquet_id
        )
    ) or 0
    if client_count:
        raise HTTPException(
            status_code=409,
            detail=(
                f"Este bouquet está vinculado a {client_count} cliente(s). "
                "Remova o vínculo antes de excluir."
            ),
        )

    db.delete(bouquet)
    db.commit()
    return MessageResponse(message="Bouquet excluído")
