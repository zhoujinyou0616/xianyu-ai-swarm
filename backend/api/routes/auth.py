"""
认证路由 - 登录/注册/登出
"""
from fastapi import APIRouter, HTTPException, Depends
from pydantic import BaseModel
from typing import Optional
import hashlib
import time
import jwt

router = APIRouter()

# 临时密钥（生产环境应该从环境变量读取）
SECRET_KEY = "xianyu-ai-secret-key-2026"

# 临时用户存储（生产环境应该用数据库）
fake_users_db = {}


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
    id: int
    username: str
    email: Optional[str] = None


def hash_password(password: str) -> str:
    """密码哈希"""
    return hashlib.sha256(password.encode()).hexdigest()


def create_token(user_id: int, username: str) -> str:
    """创建 JWT Token"""
    payload = {
        "user_id": user_id,
        "username": username,
        "exp": int(time.time()) + 7 * 24 * 3600  # 7 天过期
    }
    return jwt.encode(payload, SECRET_KEY, algorithm="HS256")


def verify_token(token: str) -> dict:
    """验证 JWT Token"""
    try:
        payload = jwt.decode(token, SECRET_KEY, algorithms=["HS256"])
        return payload
    except jwt.ExpiredSignatureError:
        raise HTTPException(status_code=401, detail="Token 已过期")
    except jwt.InvalidTokenError:
        raise HTTPException(status_code=401, detail="无效的 Token")


@router.post("/login", response_model=Token)
async def login(user: UserLogin):
    """用户登录"""
    if user.username not in fake_users_db:
        raise HTTPException(status_code=401, detail="用户名或密码错误")
    
    stored_user = fake_users_db[user.username]
    if stored_user["password"] != hash_password(user.password):
        raise HTTPException(status_code=401, detail="用户名或密码错误")
    
    token = create_token(stored_user["id"], user.username)
    return {"access_token": token, "token_type": "bearer"}


@router.post("/register")
async def register(user: UserRegister):
    """用户注册"""
    if user.username in fake_users_db:
        raise HTTPException(status_code=400, detail="用户名已存在")
    
    user_id = len(fake_users_db) + 1
    fake_users_db[user.username] = {
        "id": user_id,
        "username": user.username,
        "password": hash_password(user.password),
        "email": user.email
    }
    
    return {"message": "注册成功", "user_id": user_id}


@router.post("/logout")
async def logout():
    """用户登出"""
    return {"message": "登出成功"}


@router.get("/profile", response_model=UserInfo)
async def get_profile():
    """获取用户信息（需要认证）"""
    # TODO: 从 Token 获取用户信息
    # 临时返回测试数据
    return {
        "id": 1,
        "username": "test_user",
        "email": "test@example.com"
    }
