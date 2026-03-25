"""
认证流程测试
测试登录、注册、Token 刷新、权限验证
"""
from __future__ import annotations

import asyncio
from datetime import datetime, timedelta
from uuid import uuid4

import pytest
from sqlalchemy.orm import Session
from fastapi.testclient import TestClient

from backend.api.main import app
from backend.api.routes.auth import (
    create_token,
    hash_password,
    verify_password,
    _get_user_by_username,
)
from backend.settings import JWT_EXPIRE_SECONDS
from database import SessionLocal, User, Base, engine


# ==================== Test Fixtures ====================

@pytest.fixture(scope="function")
def db_session():
    """创建测试数据库会话"""
    # 创建所有表
    Base.metadata.create_all(bind=engine)
    db = SessionLocal()
    try:
        yield db
    finally:
        # 清理测试数据
        db.query(User).delete()
        db.commit()
        db.close()
        # 删除所有表
        Base.metadata.drop_all(bind=engine)


@pytest.fixture(scope="function")
def test_user(db_session: Session):
    """创建测试用户"""
    user = User(
        id=str(uuid4()),
        username="testuser",
        password_hash=hash_password("password123"),
        role="operator",
        permissions={"email": "test@example.com"},
    )
    db_session.add(user)
    db_session.commit()
    return user


@pytest.fixture(scope="function")
def admin_user(db_session: Session):
    """创建管理员用户"""
    user = User(
        id=str(uuid4()),
        username="admin",
        password_hash=hash_password("admin123"),
        role="admin",
        permissions={"self_host": True},
    )
    db_session.add(user)
    db_session.commit()
    return user


@pytest.fixture(scope="function")
def client(db_session):
    """创建测试客户端"""
    return TestClient(app)


def auth_headers(token: str) -> dict:
    """生成认证头"""
    return {"Authorization": f"Bearer {token}"}


# ==================== 登录 API 测试 ====================

class TestLoginAPI:
    """登录 API 测试套件"""

    def test_login_success(self, client: TestClient, test_user: User):
        """测试成功登录"""
        response = client.post(
            "/api/v1/auth/login",
            json={"username": "testuser", "password": "password123"}
        )

        assert response.status_code == 200
        data = response.json()
        assert "access_token" in data
        assert data["token_type"] == "bearer"

        # 验证 token 可以解码
        import jwt
        from backend.settings import JWT_SECRET_KEY
        payload = jwt.decode(data["access_token"], JWT_SECRET_KEY, algorithms=["HS256"])
        assert payload["username"] == "testuser"
        assert payload["role"] == "operator"

    def test_login_wrong_username(self, client: TestClient):
        """测试错误用户名"""
        response = client.post(
            "/api/v1/auth/login",
            json={"username": "nonexistent", "password": "password123"}
        )

        assert response.status_code == 401
        assert "用户名或密码错误" in response.json()["detail"]

    def test_login_wrong_password(self, client: TestClient, test_user: User):
        """测试错误密码"""
        response = client.post(
            "/api/v1/auth/login",
            json={"username": "testuser", "password": "wrongpassword"}
        )

        assert response.status_code == 401
        assert "用户名或密码错误" in response.json()["detail"]

    def test_login_empty_credentials(self, client: TestClient):
        """测试空凭证"""
        response = client.post(
            "/api/v1/auth/login",
            json={"username": "", "password": ""}
        )

        assert response.status_code == 401

    def test_login_updates_last_login(self, client: TestClient, test_user: User, db_session: Session):
        """测试登录更新最后登录时间"""
        # 记录登录前的时间
        before_login = datetime.utcnow()

        response = client.post(
            "/api/v1/auth/login",
            json={"username": "testuser", "password": "password123"}
        )
        assert response.status_code == 200

        # 刷新数据库数据
        db_session.refresh(test_user)
        assert test_user.last_login is not None
        assert test_user.last_login >= before_login


# ==================== 注册 API 测试 ====================

class TestRegisterAPI:
    """注册 API 测试套件"""

    def test_register_first_user(self, client: TestClient, db_session: Session):
        """测试第一个用户注册（自动成为管理员）"""
        response = client.post(
            "/api/v1/auth/register",
            json={
                "username": "firstuser",
                "password": "password123",
                "email": "first@example.com"
            }
        )

        assert response.status_code == 200
        data = response.json()
        assert data["message"] == "注册成功"
        assert data["role"] == "admin"
        assert "user_id" in data

        # 验证用户已创建
        user = _get_user_by_username(db_session, "firstuser")
        assert user is not None
        assert user.role == "admin"

    def test_register_duplicate_username(self, client: TestClient, test_user: User):
        """测试重复用户名"""
        response = client.post(
            "/api/v1/auth/register",
            json={
                "username": "testuser",
                "password": "password123",
            }
        )

        assert response.status_code == 400
        assert "用户名已存在" in response.json()["detail"]

    def test_register_without_auth(self, client: TestClient, admin_user: User):
        """测试非管理员尝试注册（应失败）"""
        response = client.post(
            "/api/v1/auth/register",
            json={
                "username": "newuser",
                "password": "password123",
            }
        )

        assert response.status_code == 403
        assert "仅允许管理员创建新账号" in response.json()["detail"]

    def test_register_with_admin_auth(self, client: TestClient, admin_user: User):
        """测试管理员权限注册新用户"""
        admin_token = create_token(admin_user.id, admin_user.username, admin_user.role)

        response = client.post(
            "/api/v1/auth/register",
            json={
                "username": "newoperator",
                "password": "password123",
                "email": "operator@example.com"
            },
            headers=auth_headers(admin_token)
        )

        assert response.status_code == 200
        data = response.json()
        assert data["message"] == "注册成功"
        assert data["role"] == "operator"  # 非首个用户，应为 operator

    def test_register_with_operator_auth(self, client: TestClient, test_user: User):
        """测试操作员权限尝试注册（应失败）"""
        operator_token = create_token(test_user.id, test_user.username, test_user.role)

        response = client.post(
            "/api/v1/auth/register",
            json={
                "username": "newuser",
                "password": "password123",
            },
            headers=auth_headers(operator_token)
        )

        assert response.status_code == 403
        assert "仅允许管理员创建新账号" in response.json()["detail"]


# ==================== Token 刷新测试 ====================

class TestTokenRefresh:
    """Token 相关测试"""

    def test_create_token(self):
        """测试创建 token"""
        token = create_token("user123", "testuser", "operator")
        assert token is not None
        assert isinstance(token, str)

        # 验证可以解码
        import jwt
        from backend.settings import JWT_SECRET_KEY
        payload = jwt.decode(token, JWT_SECRET_KEY, algorithms=["HS256"])
        assert payload["user_id"] == "user123"
        assert payload["username"] == "testuser"
        assert payload["role"] == "operator"

    def test_token_expiration(self):
        """测试 token 过期时间"""
        token = create_token("user123", "testuser", "operator")

        import jwt
        from backend.settings import JWT_SECRET_KEY
        payload = jwt.decode(token, JWT_SECRET_KEY, algorithms=["HS256"])

        # 验证过期时间
        import time
        expected_exp = int(time.time()) + JWT_EXPIRE_SECONDS
        assert abs(payload["exp"] - expected_exp) <= 2  # 允许 2 秒误差

    def test_token_decode_invalid(self):
        """测试解码无效 token"""
        from backend.api.auth_utils import decode_token

        with pytest.raises(Exception) as exc_info:
            decode_token("invalid_token")

        assert "无效的 Token" in str(exc_info.value)

    def test_token_decode_expired(self):
        """测试解码过期 token"""
        from backend.api.auth_utils import decode_token
        import jwt
        from backend.settings import JWT_SECRET_KEY

        # 创建过期的 token
        expired_payload = {
            "user_id": "user123",
            "username": "testuser",
            "role": "operator",
            "exp": int(datetime.utcnow().timestamp()) - 3600  # 1 小时前过期
        }
        expired_token = jwt.encode(expired_payload, JWT_SECRET_KEY, algorithm="HS256")

        with pytest.raises(Exception) as exc_info:
            decode_token(expired_token)

        assert "Token 已过期" in str(exc_info.value)


# ==================== 权限验证测试 ====================

class TestAuthorization:
    """权限验证测试套件"""

    def test_public_path_no_auth(self, client: TestClient):
        """测试公开路径无需认证"""
        # 健康检查
        response = client.get("/health")
        assert response.status_code == 200

        # API 文档
        response = client.get("/docs")
        assert response.status_code == 200

    def test_protected_path_without_auth(self, client: TestClient):
        """测试受保护路径无认证时应失败"""
        response = client.get("/api/v1/auth/profile")

        assert response.status_code == 401

    def test_protected_path_with_valid_token(self, client: TestClient, test_user: User):
        """测试受保护路径有效 token"""
        token = create_token(test_user.id, test_user.username, test_user.role)

        response = client.get(
            "/api/v1/auth/profile",
            headers=auth_headers(token)
        )

        assert response.status_code == 200
        data = response.json()
        assert data["username"] == "testuser"
        assert data["role"] == "operator"

    def test_protected_path_with_invalid_token(self, client: TestClient):
        """测试受保护路径无效 token"""
        response = client.get(
            "/api/v1/auth/profile",
            headers=auth_headers("invalid_token")
        )

        assert response.status_code == 401

    def test_protected_path_with_expired_token(self, client: TestClient, test_user: User):
        """测试受保护路径过期 token"""
        import jwt
        from backend.settings import JWT_SECRET_KEY

        # 创建过期的 token
        expired_payload = {
            "user_id": test_user.id,
            "username": test_user.username,
            "role": test_user.role,
            "exp": int(datetime.utcnow().timestamp()) - 3600  # 1 小时前过期
        }
        expired_token = jwt.encode(expired_payload, JWT_SECRET_KEY, algorithm="HS256")

        response = client.get(
            "/api/v1/auth/profile",
            headers=auth_headers(expired_token)
        )

        assert response.status_code == 401

    def test_bearer_token_format(self, client: TestClient):
        """测试 Bearer token 格式"""
        # 缺少 Authorization 头
        response = client.get("/api/v1/auth/profile")
        assert response.status_code == 401

        # 错误的格式（没有 Bearer）
        response = client.get(
            "/api/v1/auth/profile",
            headers={"Authorization": "invalid_token"}
        )
        assert response.status_code == 401


# ==================== 密码验证测试 ====================

class TestPasswordValidation:
    """密码验证测试"""

    def test_hash_password(self):
        """测试密码哈希"""
        password = "password123"
        hashed = hash_password(password)

        assert hashed != password
        assert isinstance(hashed, str)
        assert len(hashed) > 20  # pbkdf2_sha256 哈希长度

    def test_verify_password_correct(self):
        """测试验证正确密码"""
        password = "password123"
        hashed = hash_password(password)

        assert verify_password(password, hashed) is True

    def test_verify_password_wrong(self):
        """测试验证错误密码"""
        password = "password123"
        hashed = hash_password(password)

        assert verify_password("wrongpassword", hashed) is False

    def test_password_hash_unique(self):
        """测试相同密码生成不同哈希（salt）"""
        password = "password123"
        hash1 = hash_password(password)
        hash2 = hash_password(password)

        # 相同密码应生成不同哈希（因为 salt）
        assert hash1 != hash2
        # 但都应能验证成功
        assert verify_password(password, hash1) is True
        assert verify_password(password, hash2) is True


# ==================== 用户信息测试 ====================

class TestUserProfile:
    """用户信息测试"""

    def test_get_profile_success(self, client: TestClient, test_user: User):
        """测试获取用户信息成功"""
        token = create_token(test_user.id, test_user.username, test_user.role)

        response = client.get(
            "/api/v1/auth/profile",
            headers=auth_headers(token)
        )

        assert response.status_code == 200
        data = response.json()
        assert data["id"] == test_user.id
        assert data["username"] == "testuser"
        assert data["role"] == "operator"
        assert data["email"] == "test@example.com"

    def test_get_profile_nonexistent_user(self, client: TestClient):
        """测试获取不存在的用户信息"""
        token = create_token("nonexistent_id", "ghost", "operator")

        response = client.get(
            "/api/v1/auth/profile",
            headers=auth_headers(token)
        )

        assert response.status_code == 404
        assert "用户不存在" in response.json()["detail"]


# ==================== 登出测试 ====================

class TestLogout:
    """登出测试"""

    def test_logout_success(self, client: TestClient, test_user: User):
        """测试登出成功"""
        token = create_token(test_user.id, test_user.username, test_user.role)
        response = client.post(
            "/api/v1/auth/logout",
            headers=auth_headers(token)
        )

        assert response.status_code == 200
        data = response.json()
        assert data["message"] == "登出成功"

    def test_logout_without_auth(self, client: TestClient):
        """测试未认证时登出应失败"""
        response = client.post("/api/v1/auth/logout")
        assert response.status_code == 401


# ==================== 集成测试 ====================

class TestAuthIntegration:
    """认证流程集成测试"""

    def test_full_auth_flow(self, client: TestClient, db_session: Session):
        """测试完整认证流程"""
        # 1. 注册第一个用户
        response = client.post(
            "/api/v1/auth/register",
            json={
                "username": "integration_user",
                "password": "password123",
                "email": "integration@example.com"
            }
        )
        assert response.status_code == 200
        user_id = response.json()["user_id"]

        # 2. 登录
        response = client.post(
            "/api/v1/auth/login",
            json={"username": "integration_user", "password": "password123"}
        )
        assert response.status_code == 200
        token = response.json()["access_token"]

        # 3. 访问受保护资源
        response = client.get(
            "/api/v1/auth/profile",
            headers=auth_headers(token)
        )
        assert response.status_code == 200
        profile = response.json()
        assert profile["username"] == "integration_user"
        assert profile["email"] == "integration@example.com"

        # 4. 登出（需要认证）
        response = client.post(
            "/api/v1/auth/logout",
            headers=auth_headers(token)
        )
        assert response.status_code == 200

    def test_admin_creates_operator(self, client: TestClient, db_session: Session):
        """测试管理员创建操作员流程"""
        # 1. 注册第一个用户（管理员）
        response = client.post(
            "/api/v1/auth/register",
            json={"username": "admin", "password": "admin123"}
        )
        assert response.status_code == 200
        admin_token = create_token(
            response.json()["user_id"],
            "admin",
            "admin"
        )

        # 2. 管理员创建操作员
        response = client.post(
            "/api/v1/auth/register",
            json={
                "username": "operator",
                "password": "operator123",
                "email": "operator@example.com"
            },
            headers=auth_headers(admin_token)
        )
        assert response.status_code == 200
        data = response.json()
        assert data["role"] == "operator"

        # 3. 操作员登录
        response = client.post(
            "/api/v1/auth/login",
            json={"username": "operator", "password": "operator123"}
        )
        assert response.status_code == 200
        operator_token = response.json()["access_token"]

        # 4. 操作员访问受保护资源
        response = client.get(
            "/api/v1/auth/profile",
            headers=auth_headers(operator_token)
        )
        assert response.status_code == 200
        assert response.json()["username"] == "operator"
