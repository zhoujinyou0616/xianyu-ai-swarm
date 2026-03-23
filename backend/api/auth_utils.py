"""Shared authentication helpers."""
from __future__ import annotations

from typing import Optional

from fastapi import Header, HTTPException
import jwt

from backend.settings import JWT_SECRET_KEY


def decode_token(token: str) -> dict:
    try:
        return jwt.decode(token, JWT_SECRET_KEY, algorithms=["HS256"])
    except jwt.ExpiredSignatureError as exc:
        raise HTTPException(status_code=401, detail="Token 已过期") from exc
    except jwt.InvalidTokenError as exc:
        raise HTTPException(status_code=401, detail="无效的 Token") from exc


def extract_bearer_token(authorization: Optional[str]) -> str:
    if not authorization:
        raise HTTPException(status_code=401, detail="缺少 Authorization 头")
    scheme, _, token = authorization.partition(" ")
    if scheme.lower() != "bearer" or not token:
        raise HTTPException(status_code=401, detail="Authorization 格式错误")
    return token


def get_current_claims(authorization: Optional[str] = Header(default=None)) -> dict:
    return decode_token(extract_bearer_token(authorization))
