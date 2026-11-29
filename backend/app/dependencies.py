from __future__ import annotations

from fastapi import Depends, HTTPException, status
from fastapi.security import HTTPAuthorizationCredentials, HTTPBearer
from sqlalchemy.orm import Session

from .database import get_db
from .models import AdminUser
from .security import decode_access_token

bearer_scheme = HTTPBearer(auto_error=False)


def _current_account(
    credentials: HTTPAuthorizationCredentials | None,
    db: Session,
    expected_role: str | None = None,
) -> AdminUser:
    if credentials is None or credentials.scheme.lower() != "bearer":
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Não autenticado",
            headers={"WWW-Authenticate": "Bearer"},
        )

    payload = decode_access_token(credentials.credentials)
    if payload is None:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Token inválido ou expirado",
            headers={"WWW-Authenticate": "Bearer"},
        )
    if expected_role is not None and payload.get("role") != expected_role:
        raise HTTPException(status_code=403, detail="Acesso restrito")

    try:
        account_id = int(payload["sub"])
    except (KeyError, TypeError, ValueError) as exc:
        raise HTTPException(status_code=401, detail="Token inválido") from exc

    account = db.get(AdminUser, account_id)
    if account is None or not account.is_active:
        raise HTTPException(status_code=401, detail="Conta inválida ou desativada")
    if expected_role is not None and account.role != expected_role:
        raise HTTPException(status_code=403, detail="Acesso restrito")
    return account


def get_current_admin(
    credentials: HTTPAuthorizationCredentials | None = Depends(bearer_scheme),
    db: Session = Depends(get_db),
) -> AdminUser:
    return _current_account(credentials, db, "admin")


def get_current_reseller(
    credentials: HTTPAuthorizationCredentials | None = Depends(bearer_scheme),
    db: Session = Depends(get_db),
) -> AdminUser:
    return _current_account(credentials, db, "reseller")


def get_current_account(
    credentials: HTTPAuthorizationCredentials | None = Depends(bearer_scheme),
    db: Session = Depends(get_db),
) -> AdminUser:
    return _current_account(credentials, db)
