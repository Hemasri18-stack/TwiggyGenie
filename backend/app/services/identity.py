"""Signed, expiring evaluation bearer tokens. No third-party identity provider is implied."""
import base64
import binascii
import hashlib
import hmac
import json
import secrets
import time
from uuid import uuid4

from fastapi import HTTPException

from app.core.config import get_settings


def _b64(data: bytes) -> str:
    return base64.urlsafe_b64encode(data).rstrip(b"=").decode("ascii")


def issue_token(profile: dict) -> tuple[str, str]:
    settings = get_settings()
    if len(settings.token_signing_secret.encode()) < 32:
        raise HTTPException(503, "Bearer token signing is not configured securely.")
    now = int(time.time())
    claims = {"sub": str(uuid4()), "iat": now, "exp": now + settings.token_ttl_seconds,
              "jti": secrets.token_urlsafe(18), "profile": profile}
    payload = _b64(json.dumps(claims, separators=(",", ":"), sort_keys=True).encode())
    signature = _b64(hmac.new(settings.token_signing_secret.encode(), payload.encode(), hashlib.sha256).digest())
    return f"{payload}.{signature}", claims["sub"]


def verify_token(token: str) -> dict:
    settings = get_settings()
    if len(settings.token_signing_secret.encode()) < 32:
        raise HTTPException(401, "Authentication is not configured.", headers={"WWW-Authenticate": "Bearer"})
    try:
        payload, signature = token.split(".", 1)
        expected = _b64(hmac.new(settings.token_signing_secret.encode(), payload.encode(), hashlib.sha256).digest())
        if not hmac.compare_digest(signature, expected):
            raise ValueError("signature")
        claims = json.loads(base64.urlsafe_b64decode(payload + "=" * (-len(payload) % 4)))
        if not isinstance(claims.get("sub"), str) or int(claims["exp"]) <= int(time.time()):
            raise ValueError("expiry")
        return claims
    except (ValueError, TypeError, KeyError, json.JSONDecodeError, binascii.Error, UnicodeDecodeError, OverflowError):
        raise HTTPException(401, "Invalid or expired bearer token.", headers={"WWW-Authenticate": "Bearer"})
