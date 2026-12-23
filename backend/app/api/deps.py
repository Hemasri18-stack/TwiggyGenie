from fastapi import Header, HTTPException

from app.core.config import get_settings
from app.services.commerce import OrderAuthorizationService


def current_user_id(x_user_id: str | None = Header(default=None, alias="X-User-ID")) -> str:
    settings = get_settings()
    if settings.app_env.lower() != "development" or not settings.dev_auth_enabled:
        raise HTTPException(401, "Authentication provider is not configured.")
    if not x_user_id or len(x_user_id) > 200:
        raise HTTPException(401, "A development X-User-ID header is required.")
    return x_user_id


def get_order_authorization() -> OrderAuthorizationService:
    """Part 4 override point; default denies all order commits."""
    return OrderAuthorizationService()
