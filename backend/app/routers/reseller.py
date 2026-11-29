from __future__ import annotations

from datetime import timedelta, timezone

from fastapi import APIRouter, Depends, HTTPException, Query, Request, status
from sqlalchemy import func, or_, select
from sqlalchemy.orm import Session

from ..database import get_db
from ..dependencies import get_current_reseller
from ..models import AdminUser, Bouquet, Client
from ..schemas import (
    BouquetOut,
    BouquetPage,
    ClientCreate,
    ClientLinks,
    ClientOut,
    ClientPage,
    ClientRenewRequest,
    ClientTrialCreate,
    ClientUpdate,
    MessageResponse,
    ResellerOverview,
)
from ..security import encrypt_client_password, generate_client_password
from ..serializers import bouquet_dict, client_dict
from ..services.stream import connection_manager
from ..services.xtream import client_links
from ..utils import add_months, as_utc, utcnow
from .clients import _resolve_bouquets, _unique_username

router = APIRouter(prefix="/api/reseller", tags=["Revenda"])


def _owned_client(db: Session, reseller: AdminUser, client_id: int) -> Client:
    client = db.scalar(
        select(Client).where(Client.id == client_id, Client.reseller_id == reseller.id)
    )
    if client is None:
        raise HTTPException(status_code=404, detail="Cliente não encontrado")
    return client


def _regular_count(db: Session, reseller: AdminUser) -> int:
    return (
        db.scalar(
            select(func.count(Client.id)).where(
                Client.reseller_id == reseller.id,
                Client.is_trial.is_(False),
            )
        )
        or 0
    )


def _trial_count(db: Session, reseller: AdminUser) -> int:
    return (
        db.scalar(
            select(func.count(Client.id)).where(
                Client.reseller_id == reseller.id,
                Client.is_trial.is_(True),
            )
        )
        or 0
    )


def _overview(db: Session, reseller: AdminUser) -> ResellerOverview:
    regular = _regular_count(db, reseller)
    trials = _trial_count(db, reseller)
    active = (
        db.scalar(
            select(func.count(Client.id)).where(
                Client.reseller_id == reseller.id,
                Client.is_trial.is_(False),
                Client.is_active.is_(True),
                Client.expires_at > utcnow(),
            )
        )
        or 0
    )
    return ResellerOverview(
        username=reseller.username,
        full_name=reseller.full_name,
        login_credits=reseller.login_credits,
        client_count=regular,
        trial_count=trials,
        active_count=active,
    )


@router.get("/overview", response_model=ResellerOverview)
def overview(
    reseller: AdminUser = Depends(get_current_reseller),
    db: Session = Depends(get_db),
) -> ResellerOverview:
    return _overview(db, reseller)


@router.get("/bouquets", response_model=BouquetPage)
def reseller_bouquets(
    _reseller: AdminUser = Depends(get_current_reseller),
    db: Session = Depends(get_db),
) -> BouquetPage:
    bouquets = list(
        db.scalars(
            select(Bouquet)
            .where(Bouquet.is_active.is_(True))
            .order_by(Bouquet.sort_order, Bouquet.name)
        )
    )
    return BouquetPage(
        items=[BouquetOut(**bouquet_dict(bouquet, 0)) for bouquet in bouquets],
        total=len(bouquets),
    )


@router.get("/clients", response_model=ClientPage)
def list_owned_clients(
    search: str | None = Query(default=None, max_length=100),
    status_filter: str | None = Query(
        default=None, alias="status", pattern="^(active|expired|disabled)$"
    ),
    page: int = Query(default=1, ge=1),
    page_size: int = Query(default=20, ge=1, le=100),
    reseller: AdminUser = Depends(get_current_reseller),
    db: Session = Depends(get_db),
) -> ClientPage:
    now = utcnow()
    conditions = [Client.reseller_id == reseller.id]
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
                **client_dict(db, client, connection_manager.count(client.id))
            )
            for client in clients
        ],
        total=total,
        page=page,
        page_size=page_size,
    )


@router.get("/clients/{client_id}", response_model=ClientOut)
def get_owned_client(
    client_id: int,
    reseller: AdminUser = Depends(get_current_reseller),
    db: Session = Depends(get_db),
) -> ClientOut:
    client = _owned_client(db, reseller, client_id)
    return ClientOut(
        **client_dict(db, client, connection_manager.count(client.id))
    )


@router.post("/clients", response_model=ClientOut, status_code=status.HTTP_201_CREATED)
def create_owned_client(
    payload: ClientCreate,
    reseller: AdminUser = Depends(get_current_reseller),
    db: Session = Depends(get_db),
) -> ClientOut:
    username = _unique_username(db, payload.username)
    password = payload.password or generate_client_password()
    expires_at = payload.expires_at or (utcnow() + timedelta(days=30))
    bouquets = _resolve_bouquets(db, payload.bouquet_ids)
    if reseller.login_credits <= 0:
        raise HTTPException(
            status_code=403,
            detail="Sem créditos de login disponíveis. Solicite créditos ao administrador.",
        )
    reseller.login_credits -= 1
    client = Client(
        username=username,
        password_encrypted=encrypt_client_password(password),
        full_name=(payload.full_name or "").strip() or None,
        email=(payload.email or "").strip() or None,
        notes=(payload.notes or "").strip() or None,
        reseller_id=reseller.id,
        max_connections=payload.max_connections,
        expires_at=expires_at,
        is_active=payload.is_active,
        bouquets=bouquets,
    )
    db.add(client)
    db.commit()
    db.refresh(client)
    return ClientOut(**client_dict(db, client))


@router.post("/clients/trial", response_model=ClientOut, status_code=status.HTTP_201_CREATED)
def create_owned_trial(
    payload: ClientTrialCreate,
    reseller: AdminUser = Depends(get_current_reseller),
    db: Session = Depends(get_db),
) -> ClientOut:
    client = Client(
        username=_unique_username(db, None, prefix="trial"),
        password_encrypted=encrypt_client_password(generate_client_password()),
        full_name=(payload.full_name or "").strip() or "Teste",
        notes=f"Teste de revenda ({reseller.username}) por {payload.duration_minutes} minutos",
        reseller_id=reseller.id,
        max_connections=1,
        expires_at=utcnow() + timedelta(minutes=payload.duration_minutes),
        is_trial=True,
        is_active=True,
        bouquets=_resolve_bouquets(db, payload.bouquet_ids),
    )
    db.add(client)
    db.commit()
    db.refresh(client)
    return ClientOut(**client_dict(db, client))


@router.patch("/clients/{client_id}", response_model=ClientOut)
def update_owned_client(
    client_id: int,
    payload: ClientUpdate,
    reseller: AdminUser = Depends(get_current_reseller),
    db: Session = Depends(get_db),
) -> ClientOut:
    client = _owned_client(db, reseller, client_id)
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
        ceiling = (as_utc(client.created_at) or utcnow()) + timedelta(hours=6)
        if changes["expires_at"] > ceiling:
            raise HTTPException(
                status_code=400,
                detail="A validade de um teste não pode ultrapassar 6 horas",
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
        **client_dict(db, client, connection_manager.count(client.id))
    )


@router.post("/clients/{client_id}/renew", response_model=ClientOut)
def renew_owned_client(
    client_id: int,
    payload: ClientRenewRequest,
    reseller: AdminUser = Depends(get_current_reseller),
    db: Session = Depends(get_db),
) -> ClientOut:
    client = _owned_client(db, reseller, client_id)
    if client.is_trial:
        raise HTTPException(status_code=409, detail="Testes não podem ser renovados")
    current = as_utc(client.expires_at) or utcnow()
    base = max(current, utcnow())
    client.expires_at = add_months(base, payload.months).replace(tzinfo=timezone.utc)
    db.commit()
    db.refresh(client)
    return ClientOut(
        **client_dict(db, client, connection_manager.count(client.id))
    )


@router.get("/clients/{client_id}/links", response_model=ClientLinks)
def owned_client_links(
    client_id: int,
    request: Request,
    reseller: AdminUser = Depends(get_current_reseller),
    db: Session = Depends(get_db),
) -> ClientLinks:
    client = _owned_client(db, reseller, client_id)
    return ClientLinks(**client_links(request, client))


@router.delete("/clients/{client_id}", response_model=MessageResponse)
def delete_owned_client(
    client_id: int,
    reseller: AdminUser = Depends(get_current_reseller),
    db: Session = Depends(get_db),
) -> MessageResponse:
    client = _owned_client(db, reseller, client_id)
    db.delete(client)
    db.commit()
    return MessageResponse(message="Cliente excluído")
