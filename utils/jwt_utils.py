from __future__ import annotations

from datetime import datetime, timedelta, timezone

import jwt
from flask import current_app


def generate_token(user_id: int, username: str) -> str:
    expires_at = datetime.now(timezone.utc) + timedelta(hours=current_app.config["JWT_EXPIRATION_HOURS"])
    payload = {"user_id": user_id, "username": username, "exp": expires_at}
    return jwt.encode(payload, current_app.config["SECRET_KEY"], algorithm="HS256")


def verify_token(token: str) -> dict:
    return jwt.decode(token, current_app.config["SECRET_KEY"], algorithms=["HS256"])
