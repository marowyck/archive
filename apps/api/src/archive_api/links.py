"""Signed addresses for original files. They expire, and carry no account."""

from __future__ import annotations

import base64
import hashlib
import hmac
import time
import uuid

from .settings import get_settings


def _sign(payload: str) -> str:
    key = hashlib.sha256(b"archive-links|" + get_settings().secret_key.get_secret_value().encode())
    mac = hmac.new(key.digest(), payload.encode(), hashlib.sha256).digest()
    return base64.urlsafe_b64encode(mac).decode().rstrip("=")


def create(version_id: uuid.UUID) -> str:
    payload = f"{version_id.hex}.{int(time.time()) + get_settings().download_link_seconds}"
    return f"/api/v1/files/{payload}.{_sign(payload)}"


def verify(token: str) -> uuid.UUID | None:
    version, _, rest = token.partition(".")
    expires, _, signature = rest.partition(".")
    if not hmac.compare_digest(_sign(f"{version}.{expires}").encode(), signature.encode()):
        return None
    return uuid.UUID(version) if int(expires) >= time.time() else None
