import base64
import hashlib
from datetime import datetime, timedelta, timezone
from typing import Any

import jwt

from app.core.config import settings
from app.core.errors import AppError


def mint_livekit_token(
    *,
    room_name: str,
    identity: str,
    display_name: str,
    is_host: bool = False,
    can_publish: bool = True,
) -> str:
    """Create a standard LiveKit HS256 access token without exposing the secret."""
    now = datetime.now(timezone.utc)
    exp = now + timedelta(minutes=settings.livekit_token_ttl_minutes)
    payload: dict[str, Any] = {
        "iss": settings.livekit_api_key,
        "sub": identity,
        "name": display_name,
        "nbf": int(now.timestamp()),
        "exp": int(exp.timestamp()),
        "video": {
            "roomJoin": True,
            "room": room_name,
            "canPublish": can_publish,
            "canSubscribe": True,
            "canPublishData": True,
            "roomAdmin": is_host,
        },
    }
    return jwt.encode(payload, settings.livekit_api_secret, algorithm="HS256")


def verify_livekit_webhook(raw_body: bytes, auth_header: str | None) -> None:
    """Verify LiveKit webhook JWT signature and SHA-256 body digest."""
    if not auth_header:
        raise AppError("Missing webhook Authorization header.", status_code=401, code="invalid_webhook_auth")
    token = auth_header.strip()
    if token.lower().startswith("bearer "):
        token = token.split(" ", 1)[1].strip()
    try:
        claims = jwt.decode(
            token,
            settings.livekit_api_secret,
            algorithms=["HS256"],
            options={"verify_aud": False},
        )
    except jwt.PyJWTError:
        raise AppError("Invalid webhook signature.", status_code=401, code="invalid_webhook_signature")

    if claims.get("iss") != settings.livekit_api_key:
        raise AppError("Invalid webhook issuer.", status_code=401, code="invalid_webhook_issuer")

    expected_sha = claims.get("sha256")
    if expected_sha:
        actual_sha = base64.b64encode(hashlib.sha256(raw_body).digest()).decode("utf-8")
        if expected_sha != actual_sha:
            raise AppError("Webhook body checksum mismatch.", status_code=401, code="webhook_checksum_mismatch")
