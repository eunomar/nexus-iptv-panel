from __future__ import annotations

from fastapi import APIRouter, Depends

from ..config import settings
from ..dependencies import get_current_admin
from ..models import AdminUser
from ..schemas import SystemInfo
from .dashboard import system_info_dict

router = APIRouter(prefix="/api/system", tags=["Sistema"])


@router.get("/info", response_model=SystemInfo)
def info(_admin: AdminUser = Depends(get_current_admin)) -> SystemInfo:
    return SystemInfo(**system_info_dict())


@router.get("/health")
def health() -> dict:
    return {"status": "ok", "version": settings.app_version}
