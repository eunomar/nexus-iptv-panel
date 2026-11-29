from __future__ import annotations

from fastapi import APIRouter, Depends, HTTPException, status
from sqlalchemy import select
from sqlalchemy.orm import Session

from ..database import get_db
from ..dependencies import get_current_account
from ..models import AdminUser
from ..schemas import (
    AdminOut,
    ChangePasswordRequest,
    LoginRequest,
    MessageResponse,
    TokenResponse,
)
from ..security import create_access_token, hash_password, verify_password
from ..utils import as_utc, utcnow

router = APIRouter(prefix="/api/auth", tags=["Autenticação"])


def _admin_out(admin: AdminUser) -> AdminOut:
    return AdminOut(
        id=admin.id,
        username=admin.username,
        full_name=admin.full_name,
        role=admin.role,
        login_credits=admin.login_credits,
        last_login_at=as_utc(admin.last_login_at),
    )


@router.post("/login", response_model=TokenResponse)
def login(payload: LoginRequest, db: Session = Depends(get_db)) -> TokenResponse:
    username = payload.username.strip()
    admin = db.scalar(select(AdminUser).where(AdminUser.username == username))
    if admin is None or not admin.is_active or not verify_password(payload.password, admin.password_hash):
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Usuário ou senha incorretos",
        )

    token, expires_in = create_access_token(admin.id, admin.username, admin.role)
    admin.last_login_at = utcnow()
    db.add(admin)
    db.commit()
    db.refresh(admin)
    return TokenResponse(access_token=token, expires_in=expires_in, admin=_admin_out(admin))


@router.get("/me", response_model=AdminOut)
def me(admin: AdminUser = Depends(get_current_account)) -> AdminOut:
    return _admin_out(admin)


@router.post("/change-password", response_model=MessageResponse)
def change_password(
    payload: ChangePasswordRequest,
    admin: AdminUser = Depends(get_current_account),
    db: Session = Depends(get_db),
) -> MessageResponse:
    if not verify_password(payload.current_password, admin.password_hash):
        raise HTTPException(status_code=400, detail="Senha atual incorreta")
    if payload.current_password == payload.new_password:
        raise HTTPException(status_code=400, detail="A nova senha deve ser diferente da atual")

    admin.password_hash = hash_password(payload.new_password)
    db.add(admin)
    db.commit()
    return MessageResponse(message="Senha alterada com sucesso")
