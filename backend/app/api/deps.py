import secrets

from fastapi import Depends, Header, HTTPException

from app.core.config import Settings, get_settings


def require_admin(
    x_api_key: str | None = Header(default=None), settings: Settings = Depends(get_settings)
) -> None:
    expected = settings.admin_api_key
    if not expected:
        raise HTTPException(503, "endpoint administrativo desabilitado (ADMIN_API_KEY não configurada)")
    if not x_api_key or not secrets.compare_digest(x_api_key, expected):
        raise HTTPException(401, "chave de administrador ausente ou inválida")
