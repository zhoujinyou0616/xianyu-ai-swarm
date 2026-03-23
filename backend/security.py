"""Security helpers for encrypting merchant-managed secrets."""
from __future__ import annotations

import base64
import hashlib

from cryptography.fernet import Fernet

from backend.settings import JWT_SECRET_KEY


def _build_fernet() -> Fernet:
    digest = hashlib.sha256(JWT_SECRET_KEY.encode("utf-8")).digest()
    key = base64.urlsafe_b64encode(digest)
    return Fernet(key)


def encrypt_secret(value: str) -> str:
    if not value:
        return ""
    return _build_fernet().encrypt(value.encode("utf-8")).decode("utf-8")


def decrypt_secret(value: str) -> str:
    if not value:
        return ""
    return _build_fernet().decrypt(value.encode("utf-8")).decode("utf-8")

