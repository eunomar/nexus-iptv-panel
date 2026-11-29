from __future__ import annotations

from datetime import timedelta, timezone

from fastapi import APIRouter, Depends, HTTPException, Query, Request, status
from sqlalchemy import func, or_, select
from sqlalchemy.orm import Session

from ..database import get_db
from ..dependencies import get_current_admin
from ..models import AdminUser, Bouquet, Client
from ..schemas import (
    ClientCreate,
    ClientLinks,
    ClientOut,
    ClientPage,
    ClientRenewRequest,
    ClientTrialCreate,
    ClientUpdate,
    MessageResponse,
)
from ..security import (
    encrypt_client_password,
    generate_client_password,
    generate_username,
)
from ..serializers import client_dict
from ..services.stream import connection_manager
from ..services.xtream import client_links
from ..utils import add_months, as_utc, utcnow

router = APIRouter(prefix="/api/clients", tags=["Clientes"])


def _resolve_bouquets(db: Session, bouquet_ids: list[int]) -> list[Bouquet]:
    if not bouquet_ids:
        return []
    bouquets = list(db.scalars(select(Bouquet).where(Bouquet.id.in_(bouquet_ids))))
    if len(bouquets) != len(set(bouquet_ids)):
        raise HTTPException(status_code=400, detail="Um ou mais bouquets não foram encontrados")
    by_id = {bouquet.id: bouquet for bouquet in bouquets}
    return [by_id[bouquet_id] for bouquet_id in dict.fromkeys(bouquet_ids)]


def _unique_username(db: Session, desired: str | None, prefix: str = "user") -> str:
    if desired:
        if db.scalar(select(Client.id).where(Client.username == desired)) is not None:
            raise HTTPException(status_code=409, detail="Este nome de usuário já está em uso")
        return desired

    for _ in range(30):
        candidate = generate_username(prefix)
        if db.scalar(select(Client.id).where(Client.username == candidate)) is None:
            return candidate
    raise HTTPException(status_code=500, detail="Não foi possível gerar um usuário único")


def _get_client_or_404(db: Session, client_id: int) -> Client:
    client = db.get(Client, client_id)
    if client is None:
        raise HTTPException(status_code=404, detail="Cliente não encontrado")
    return client


@router.get("", response_model=ClientPage)
def list_clients(
    search: str | None = Query(default=None, max_length=100),
    status_filter: str | None = Query(default=None, alias="status", pattern="^(active|expired|disabled)$"),
    page: int = Query(default=1, ge=1),
    page_size: int = Query(default=20, ge=1, le=100),
    _admin: AdminUser = Depends(get_current_admin),
    db: Session = Depends(get_db),
) -> ClientPage:
    now = utcnow()
    conditions = []
    if search:
        term = f"%{search.strip()}%"
        conditions.append(
            or_(
                Client.username.ilike(term),
                Client.full_name.ilike(term),
                Client.email.ilike(term),
            )
        )
    if status_filter == "active":
        conditions.extend([Client.is_active.is_(True), Client.expires_at > now])
    elif status_filter == "expired":
        conditions.extend([Client.is_active.is_(True), Client.expires_at <= now])
    elif status_filter == "disabled":
        conditions.append(Client.is_active.is_(False))

    total = db.scalar(select(func.count(Client.id)).where(*conditions)) or 0
    clients = list(
        db.scalars(
            select(Client)
            .where(*conditions)
            .order_by(Client.created_at.desc(), Client.id.desc())
            .offset((page - 1) * page_size)
            .limit(page_size)
        )
    )
    return ClientPage(
        items=[
            ClientOut(
                **client_dict(
                    db,
                    client,
                    active_connections=connection_manager.count(client.id),
                )
            )
            for client in clients
        ],
        total=total,
        page=page,
        page_size=page_size,
    )


@router.get("/{client_id}", response_model=ClientOut)
def get_client(
    client_id: int,
    _admin: AdminUser = Depends(get_current_admin),
    db: Session = Depends(get_db),
) -> ClientOut:
    client = _get_client_or_404(db, client_id)
    return ClientOut(
        **client_dict(db, client, active_connections=connection_manager.count(client.id))
    )


@router.post("", response_model=ClientOut, status_code=status.HTTP_201_CREATED)
def create_client(
    payload: ClientCreate,
    _admin: AdminUser = Depends(get_current_admin),
    db: Session = Depends(get_db),
) -> ClientOut:
    username = _unique_username(db, payload.username)
    password = payload.password or generate_client_password()
    expires_at = payload.expires_at or (utcnow() + timedelta(days=30))
    bouquets = _resolve_bouquets(db, payload.bouquet_ids)

    client = Client(
        username=username,
        password_encrypted=encrypt_client_password(password),
        full_name=(payload.full_name or "").strip() or None,
        email=(payload.email or "").strip() or None,
        notes=(payload.notes or "").strip() or None,
        max_connections=payload.max_connections,
        expires_at=expires_at,
        is_active=payload.is_active,
        bouquets=bouquets,
    )
    db.add(client)
    db.commit()
    db.refresh(client)
    return ClientOut(**client_dict(db, client))


@router.post("/trial", response_model=ClientOut, status_code=status.HTTP_201_CREATED)
def create_trial(
    payload: ClientTrialCreate,
    _admin: AdminUser = Depends(get_current_admin),
    db: Session = Depends(get_db),
) -> ClientOut:
    """Create a short-lived trial. The API enforces a 6-hour ceiling."""
    now = utcnow()
    username = _unique_username(db, None, prefix="trial")
    client = Client(
        username=username,
        password_encrypted=encrypt_client_password(generate_client_password()),
        full_name=(payload.full_name or "").strip() or "Teste",
        notes=f"Cliente de teste criado para {payload.duration_minutes} minutos",
        max_connections=1,
        expires_at=now + timedelta(minutes=payload.duration_minutes),
        is_trial=True,
        is_active=True,
        bouquets=_resolve_bouquets(db, payload.bouquet_ids),
    )
    db.add(client)
    db.commit()
    db.refresh(client)
    return ClientOut(**client_dict(db, client))


@router.patch("/{client_id}", response_model=ClientOut)
def update_client(
    client_id: int,
    payload: ClientUpdate,
    _admin: AdminUser = Depends(get_current_admin),
    db: Session = Depends(get_db),
) -> ClientOut:
    client = _get_client_or_404(db, client_id)
    changes = payload.model_dump(exclude_unset=True)

    if "username" in changes and changes["username"]:
        new_username = changes.pop("username")
        if new_username != client.username:
            exists = db.scalar(select(Client.id).where(Client.username == new_username))
            if exists is not None:
                raise HTTPException(status_code=409, detail="Este nome de usuário já está em uso")
            client.username = new_username
    else:
        changes.pop("username", None)

    password = changes.pop("password", None)
    if password:
        client.password_encrypted = encrypt_client_password(password)

    bouquet_ids = changes.pop("bouquet_ids", None)
    if bouquet_ids is not None:
        client.bouquets = _resolve_bouquets(db, bouquet_ids)

    if "expires_at" in changes and changes["expires_at"] is None:
        changes.pop("expires_at")
    if client.is_trial and "expires_at" in changes:
        created_at = as_utc(client.created_at) or utcnow()
        ceiling = created_at + timedelta(hours=6)
        if changes["expires_at"] > ceiling:
            raise HTTPException(
                status_code=400,
                detail="A validade de um cliente de teste não pode ultrapassar 6 horas",
            )
    for key, value in changes.items():
        if value is None and key not in {"full_name", "email", "notes"}:
            continue
        if key in {"full_name", "email", "notes"}:
            value = value.strip() if isinstance(value, str) else value
            value = value or None
        setattr(client, key, value)

    db.commit()
    db.refresh(client)
    return ClientOut(
        **client_dict(db, client, active_connections=connection_manager.count(client.id))
    )


@router.post("/{client_id}/renew", response_model=ClientOut)
def renew_client(
    client_id: int,
    payload: ClientRenewRequest,
    _admin: AdminUser = Depends(get_current_admin),
    db: Session = Depends(get_db),
) -> ClientOut:
    client = _get_client_or_404(db, client_id)
    if client.is_trial:
        raise HTTPException(
            status_code=409,
            detail="Clientes de teste não podem ser renovados. Crie um cliente normal.",
        )
    current_expiry = as_utc(client.expires_at) or utcnow()
    base = max(current_expiry, utcnow())
    client.expires_at = add_months(base, payload.months).replace(tzinfo=timezone.utc)
    db.commit()
    db.refresh(client)
    return ClientOut(
        **client_dict(db, client, active_connections=connection_manager.count(client.id))
    )


@router.get("/{client_id}/links", response_model=ClientLinks)
def get_client_links(
    client_id: int,
    request: Request,
    _admin: AdminUser = Depends(get_current_admin),
    db: Session = Depends(get_db),
) -> ClientLinks:
    client = _get_client_or_404(db, client_id)
    return ClientLinks(**client_links(request, client))


@router.delete("/{client_id}", response_model=MessageResponse)
def delete_client(
    client_id: int,
    _admin: AdminUser = Depends(get_current_admin),
    db: Session = Depends(get_db),
) -> MessageResponse:
    client = _get_client_or_404(db, client_id)
    db.delete(client)
    db.commit()
    return MessageResponse(message="Cliente excluído")
