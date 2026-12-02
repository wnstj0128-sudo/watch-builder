import secrets

from fastapi import Depends, Header, HTTPException, status
from fastapi.security import HTTPBasic, HTTPBasicCredentials

from app.core.config import get_settings


def require_admin_key(x_admin_key: str = Header(default="")) -> None:
    configured_key = get_settings().admin_api_key
    if not configured_key or not secrets.compare_digest(x_admin_key, configured_key):
        raise HTTPException(status_code=status.HTTP_401_UNAUTHORIZED, detail="Invalid admin API key")


admin_basic = HTTPBasic()


def require_admin_basic(
    credentials: HTTPBasicCredentials = Depends(admin_basic),
) -> None:
    settings = get_settings()
    valid_user = secrets.compare_digest(credentials.username, settings.admin_username)
    valid_password = secrets.compare_digest(credentials.password, settings.admin_password)
    if not (settings.admin_username and settings.admin_password and valid_user and valid_password):
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Invalid admin credentials",
            headers={"WWW-Authenticate": "Basic"},
        )
