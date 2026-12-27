from fastapi import Header, HTTPException

from app.core.config import get_settings
from app.services.commerce import OrderAuthorizationService
from app.services.identity import verify_token


def current_user_id(authorization: str | None = Header(default=None)) -> str:
    if not authorization or not authorization.startswith("Bearer "):
        raise HTTPException(401, "Bearer token required.", headers={"WWW-Authenticate": "Bearer"})
    return verify_token(authorization[7:])["sub"]


def current_user_claims(authorization: str | None = Header(default=None)) -> dict:
    if not authorization or not authorization.startswith("Bearer "):
        raise HTTPException(401, "Bearer token required.", headers={"WWW-Authenticate": "Bearer"})
    return verify_token(authorization[7:])


def get_order_authorization() -> OrderAuthorizationService:
    """Part 4 override point; default denies all order commits."""
    return OrderAuthorizationService()
