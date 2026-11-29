from __future__ import annotations

from fastapi import APIRouter, Depends, HTTPException, status
from sqlalchemy import func, select
from sqlalchemy.orm import Session

from ..database import get_db
from ..dependencies import get_current_admin
from ..models import AdminUser, Client
from ..schemas import (
    MessageResponse,
    ResellerCreate,
    ResellerCreditRequest,
    ResellerOut,
    ResellerPage,
    ResellerUpdate,
)
from ..security import hash_password
from ..utils import as_utc, utcnow

router = APIRouter(prefix="/api/resellers", tags=["Revendas"])


def _get_reseller_or_404(db: Session, reseller_id: int) -> AdminUser:
    reseller = db.scalar(
        select(AdminUser).where(AdminUser.id == reseller_id, AdminUser.role == "reseller")
    )
    if reseller is None:
        raise HTTPException(status_code=404, detail="Revendedor não encontrado")
    return reseller


def _counts(db: Session) -> tuple[dict[int, int], dict[int, int], dict[int, int]]:
    regular = dict(
        db.execute(
            select(Client.reseller_id, func.count(Client.id))
            .where(Client.reseller_id.is_not(None), Client.is_trial.is_(False))
            .group_by(Client.reseller_id)
        ).all()
    )
    trials = dict(
        db.execute(
            select(Client.reseller_id, func.count(Client.id))
            .where(Client.reseller_id.is_not(None), Client.is_trial.is_(True))
            .group_by(Client.reseller_id)
        ).all()
    )
    active = dict(
        db.execute(
            select(Client.reseller_id, func.count(Client.id))
            .where(
                Client.reseller_id.is_not(None),
                Client.is_trial.is_(False),
                Client.is_active.is_(True),
                Client.expires_at > utcnow(),
            )
            .group_by(Client.reseller_id)
        ).all()
    )
    return regular, trials, active


def _out(
    reseller: AdminUser,
    regular: dict[int, int],
    trials: dict[int, int],
    active: dict[int, int],
) -> ResellerOut:
    client_count = regular.get(reseller.id, 0)
    return ResellerOut(
        id=reseller.id,
        username=reseller.username,
        full_name=reseller.full_name,
        login_credits=reseller.login_credits,
        is_active=reseller.is_active,
        created_at=as_utc(reseller.created_at),
        last_login_at=as_utc(reseller.last_login_at),
        client_count=client_count,
        trial_count=trials.get(reseller.id, 0),
        active_count=active.get(reseller.id, 0),
    )


def _username_in_use(db: Session, username: str, exclude_id: int | None = None) -> bool:
    query = select(AdminUser.id).where(AdminUser.username == username)
    if exclude_id is not None:
        query = query.where(AdminUser.id != exclude_id)
    return db.scalar(query) is not None


@router.get("", response_model=ResellerPage)
def list_resellers(
    _admin: AdminUser = Depends(get_current_admin),
    db: Session = Depends(get_db),
) -> ResellerPage:
    regular, trials, active = _counts(db)
    resellers = list(
        db.scalars(
            select(AdminUser)
            .where(AdminUser.role == "reseller")
            .order_by(AdminUser.created_at.desc(), AdminUser.id.desc())
        )
    )
    return ResellerPage(
        items=[_out(reseller, regular, trials, active) for reseller in resellers],
        total=len(resellers),
    )


@router.post("", response_model=ResellerOut, status_code=status.HTTP_201_CREATED)
def create_reseller(
    payload: ResellerCreate,
    _admin: AdminUser = Depends(get_current_admin),
    db: Session = Depends(get_db),
) -> ResellerOut:
    username = payload.username.strip()
    if _username_in_use(db, username):
        raise HTTPException(status_code=409, detail="Este nome de usuário já está em uso")
    reseller = AdminUser(
        username=username,
        password_hash=hash_password(payload.password),
        role="reseller",
        full_name=(payload.full_name or "").strip() or None,
        max_clients=0,
        login_credits=payload.login_credits,
        is_active=payload.is_active,
    )
    db.add(reseller)
    db.commit()
    db.refresh(reseller)
    return _out(reseller, {}, {}, {})


@router.patch("/{reseller_id}", response_model=ResellerOut)
def update_reseller(
    reseller_id: int,
    payload: ResellerUpdate,
    _admin: AdminUser = Depends(get_current_admin),
    db: Session = Depends(get_db),
) -> ResellerOut:
    reseller = _get_reseller_or_404(db, reseller_id)
    changes = payload.model_dump(exclude_unset=True)
    if "username" in changes and changes["username"]:
        username = changes["username"].strip()
        if _username_in_use(db, username, exclude_id=reseller.id):
            raise HTTPException(status_code=409, detail="Este nome de usuário já está em uso")
        reseller.username = username
    if changes.get("password"):
        reseller.password_hash = hash_password(changes["password"])
    if "full_name" in changes:
        reseller.full_name = (changes["full_name"] or "").strip() or None
    if changes.get("is_active") is not None:
        reseller.is_active = changes["is_active"]
    db.commit()
    db.refresh(reseller)
    regular, trials, active = _counts(db)
    return _out(reseller, regular, trials, active)


@router.post("/{reseller_id}/credits", response_model=ResellerOut)
def add_login_credits(
    reseller_id: int,
    payload: ResellerCreditRequest,
    _admin: AdminUser = Depends(get_current_admin),
    db: Session = Depends(get_db),
) -> ResellerOut:
    reseller = _get_reseller_or_404(db, reseller_id)
    reseller.login_credits += payload.amount
    db.commit()
    db.refresh(reseller)
    regular, trials, active = _counts(db)
    return _out(reseller, regular, trials, active)


@router.delete("/{reseller_id}", response_model=MessageResponse)
def delete_reseller(
    reseller_id: int,
    _admin: AdminUser = Depends(get_current_admin),
    db: Session = Depends(get_db),
) -> MessageResponse:
    reseller = _get_reseller_or_404(db, reseller_id)
    client_count = (
        db.scalar(select(func.count(Client.id)).where(Client.reseller_id == reseller.id)) or 0
    )
    if client_count:
        raise HTTPException(
            status_code=409,
            detail="Este revendedor ainda possui clientes. Exclua ou transfira os clientes antes.",
        )
    db.delete(reseller)
    db.commit()
    return MessageResponse(message="Revendedor removido")
