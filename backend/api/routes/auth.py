"""认证路由 - 登录/注册/登出"""
from __future__ import annotations

from datetime import datetime
import time
from uuid import uuid4
from loguru import logger

from fastapi import APIRouter, Depends, Header, HTTPException
from pydantic import BaseModel
from typing import Optional
import jwt
from passlib.context import CryptContext
from sqlalchemy.orm import Session

from backend.api.auth_utils import decode_token, extract_bearer_token, get_current_claims
from backend.settings import (
    BOOTSTRAP_ADMIN_PASSWORD,
    BOOTSTRAP_ADMIN_USERNAME,
    JWT_EXPIRE_SECONDS,
    JWT_SECRET_KEY,
)
from database import SessionLocal, User

router = APIRouter()

pwd_context = CryptContext(schemes=["pbkdf2_sha256"], deprecated="auto")


def get_db():
    db = SessionLocal()
    try:
        yield db
    finally:
        db.close()


class UserLogin(BaseModel):
    username: str
    password: str


class UserRegister(BaseModel):
    username: str
    password: str
    email: Optional[str] = None


class Token(BaseModel):
    access_token: str
    token_type: str


class UserInfo(BaseModel):
    id: str
    username: str
    role: str
    email: Optional[str] = None


def hash_password(password: str) -> str:
    return pwd_context.hash(password)


def verify_password(password: str, hashed_password: str) -> bool:
    return pwd_context.verify(password, hashed_password)


def create_token(user_id: str, username: str, role: str) -> str:
    payload = {
        "user_id": user_id,
        "username": username,
        "role": role,
        "exp": int(time.time()) + JWT_EXPIRE_SECONDS,
    }
    return jwt.encode(payload, JWT_SECRET_KEY, algorithm="HS256")


def _get_user_by_username(db: Session, username: str) -> Optional[User]:
    return db.query(User).filter(User.username == username).first()


def ensure_bootstrap_admin() -> None:
    if not BOOTSTRAP_ADMIN_USERNAME or not BOOTSTRAP_ADMIN_PASSWORD:
        return

    db = SessionLocal()
    try:
        existing = _get_user_by_username(db, BOOTSTRAP_ADMIN_USERNAME)
        if existing:
            return

        bootstrap_user = User(
            id=str(uuid4()),
            username=BOOTSTRAP_ADMIN_USERNAME,
            password_hash=hash_password(BOOTSTRAP_ADMIN_PASSWORD),
            role="admin",
            permissions={"self_host": True},
        )
        db.add(bootstrap_user)
        db.commit()
    finally:
        db.close()


@router.post("/login", response_model=Token)
async def login(user: UserLogin, db: Session = Depends(get_db)):
    logger.info(f"收到登录请求: username={user.username}")
    ensure_bootstrap_admin()
    stored_user = _get_user_by_username(db, user.username)
    if not stored_user:
        logger.warning(f"用户不存在: {user.username}")
        raise HTTPException(status_code=401, detail="用户名或密码错误")

    if not verify_password(user.password, stored_user.password_hash):
        logger.warning(f"密码错误: {user.username}")
        raise HTTPException(status_code=401, detail="用户名或密码错误")

    stored_user.last_login = datetime.utcnow()
    db.commit()

    token = create_token(stored_user.id, stored_user.username, stored_user.role)
    logger.info(f"登录成功: {user.username}")
    return {"access_token": token, "token_type": "bearer"}


@router.post("/register")
async def register(
    user: UserRegister,
    authorization: Optional[str] = Header(default=None),
    db: Session = Depends(get_db),
):
    ensure_bootstrap_admin()
    if _get_user_by_username(db, user.username):
        raise HTTPException(status_code=400, detail="用户名已存在")

    is_first_user = db.query(User).count() == 0
    if not is_first_user:
        if not authorization:
            raise HTTPException(status_code=403, detail="仅允许管理员创建新账号")
        claims = decode_token(extract_bearer_token(authorization))
        if claims.get("role") not in {"admin", "super_admin"}:
            raise HTTPException(status_code=403, detail="仅允许管理员创建新账号")

    record = User(
        id=str(uuid4()),
        username=user.username,
        password_hash=hash_password(user.password),
        role="admin" if is_first_user else "operator",
        permissions={"email": user.email} if user.email else {},
    )
    db.add(record)
    db.commit()

    return {
        "message": "注册成功",
        "user_id": record.id,
        "role": record.role,
    }


@router.post("/logout")
async def logout():
    """用户登出"""
    return {"message": "登出成功"}


@router.get("/profile", response_model=UserInfo)
async def get_profile(
    claims: dict = Depends(get_current_claims),
    db: Session = Depends(get_db),
):
    user = db.query(User).filter(User.id == claims["user_id"]).first()
    if not user:
        raise HTTPException(status_code=404, detail="用户不存在")

    return {
        "id": user.id,
        "username": user.username,
        "role": user.role,
        "email": (user.permissions or {}).get("email"),
    }
