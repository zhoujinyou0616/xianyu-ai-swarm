"""
HTTP API - FastAPI REST API

提供 25+ REST 端点，供 Skill 和 App 调用。
"""

import json
from datetime import datetime, timezone, timedelta
from typing import Any

from fastapi import Depends, FastAPI, HTTPException, Query
from fastapi.security import HTTPAuthorizationCredentials, HTTPBearer
from fastapi.staticfiles import StaticFiles
from fastapi.responses import FileResponse
from loguru import logger
from pathlib import Path
from pydantic import BaseModel
from sqlalchemy import create_engine
from sqlalchemy.orm import Session
import json
import os

from .config import get_settings
from .db import (
    Account, Customer, Message, Negotiation, PendingEvent, Product,
    init_db,
)
from .utils import redact_cookie


# ========== 认证 ==========

security = HTTPBearer()
settings = get_settings()


async def verify_token(
    credentials: HTTPAuthorizationCredentials = Depends(security),
) -> bool:
    """
    验证 Bearer Token

    Args:
        credentials: HTTP 认证凭据

    Returns:
        bool: 认证成功
    """
    if credentials.credentials != settings.bridge_secret:
        raise HTTPException(status_code=401, detail="Invalid token")
    return True


# ========== 请求模型 ==========

class CreateAccountRequest(BaseModel):
    """创建账号请求"""
    raw_cookie: str
    nickname: str | None = None


class UpdateAccountRequest(BaseModel):
    """更新账号请求"""
    raw_cookie: str | None = None
    auto_mode: str | None = None
    negotiation_strategy: str | None = None
    nickname: str | None = None


class CreateProductRequest(BaseModel):
    """创建商品请求"""
    account_id: str
    item_id: str | None = None
    title: str
    price: float | None = None
    original_price: float | None = None
    cost_price: float | None = None
    description: str | None = None
    category: str | None = None
    knowledge: str | None = None


class UpdateCustomerRequest(BaseModel):
    """更新客户请求"""
    tags: str | None = None
    notes: str | None = None


class SendMessageRequest(BaseModel):
    """发送消息请求"""
    account_id: str
    conversation_id: str
    peer_user_id: str
    content: str


class SetStrategyRequest(BaseModel):
    """设置策略请求"""
    account_id: str
    auto_mode: str | None = None  # auto/semi/manual
    negotiation_strategy: str | None = None  # gentle/moderate/strict/none
    strategy: str | None = None  # 兼容旧字段


class ToggleModeRequest(BaseModel):
    """切换模式请求"""
    account_id: str | None = None  # None = 全部账号


# ========== 响应模型 ==========

class HealthResponse(BaseModel):
    """健康检查响应"""
    status: str
    version: str


class AccountStatusResponse(BaseModel):
    """账号状态响应"""
    account_id: str
    xianyu_id: str | None
    nickname: str | None
    status: str
    auto_mode: str
    connected: bool
    live_active: bool


# ========== FastAPI 应用 ==========

def create_app(db_engine: create_engine, account_manager, pipeline) -> FastAPI:
    """
    创建 FastAPI 应用

    Args:
        db_engine: 数据库引擎
        account_manager: 账号管理器
        pipeline: 消息流水线

    Returns:
        FastAPI: 应用实例
    """
    app = FastAPI(
        title="xianyu-bridge API",
        description="闲鱼 AI 自动化运营系统 API",
        version="2.0.0",
    )

    # 挂载管理面板静态文件
    _static_dir = os.path.join(os.path.dirname(__file__), "..", "static")
    if os.path.isdir(_static_dir):
        app.mount("/static", StaticFiles(directory=_static_dir), name="static")

        @app.get("/panel")
        async def panel():
            """管理面板入口"""
            return FileResponse(os.path.join(_static_dir, "index.html"))

        @app.get("/")
        async def root():
            """根路径重定向到管理面板"""
            return FileResponse(os.path.join(_static_dir, "index.html"))

    # 全局依赖
    app.dependency_overrides[verify_token] = verify_token

    # 数据库会话依赖
    def get_db():
        with Session(db_engine) as db:
            yield db

    # ========== 健康检查 ==========

    @app.get("/health", response_model=dict)
    async def health_check():
        """健康检查"""
        return {
            "status": "ok",
            "version": "2.0.0",
            "timestamp": datetime.now(timezone.utc).isoformat(),
        }

    # ========== 账号管理 ==========

    @app.get("/api/accounts")
    async def list_accounts(
        db: Session = Depends(get_db),
        _: bool = Depends(verify_token),
    ):
        """获取所有账号"""
        accounts = db.query(Account).all()
        return {
            "total": len(accounts),
            "accounts": [
                {
                    "id": a.id,
                    "xianyu_id": a.xianyu_id,
                    "nickname": a.nickname,
                    "status": a.status,
                    "auto_mode": a.auto_mode,
                    "negotiation_strategy": a.negotiation_strategy,
                    "created_at": a.created_at.isoformat() if a.created_at else None,
                    "connected": account_manager.slots.get(a.id, None) is not None and account_manager.slots[a.id].ws is not None and not account_manager.slots[a.id].ws._should_stop.is_set(),
                    "last_error": account_manager._last_errors.get(a.id, ""),
                }
                for a in accounts
            ],
        }

    @app.post("/api/accounts")
    async def create_account(
        request: CreateAccountRequest,
        db: Session = Depends(get_db),
        _: bool = Depends(verify_token),
    ):
        """创建账号"""
        # 基础 Cookie 校验
        from .cookie_guard import CookieGuard, CookieStatus

        guard = CookieGuard()
        health = guard.validate_cookie(request.raw_cookie)
        if health.status == CookieStatus.INVALID:
            raise HTTPException(status_code=400, detail=f"Cookie 无效: {health.message}")

        # 尝试获取用户信息（不阻塞）
        xianyu_id = None
        nickname = request.nickname or "unknown"
        try:
            from .mtop_client import GoofishMtopClient
            async with GoofishMtopClient(request.raw_cookie) as client:
                profile = await client.fetch_profile()
                xianyu_id = getattr(profile, 'main_user_id', None) or getattr(profile, 'user_id', None)
                nickname = getattr(profile, 'display_nick', None) or getattr(profile, 'display_name', None) or nickname
        except Exception as e:
            logger.warning(f"Could not fetch profile (non-critical): {e}")

        # 创建账号
        account = Account(
            xianyu_id=xianyu_id or "unknown",
            nickname=nickname,
            status="active",
            auto_mode="auto",
            negotiation_strategy="gentle",
        )
        account.set_raw_cookie(request.raw_cookie)  # 加密存储
        db.add(account)
        db.commit()

        logger.info(f"Created account: {account.id}")

        return {
            "id": account.id,
            "xianyu_id": account.xianyu_id,
            "nickname": account.nickname,
            "message": "账号创建成功",
        }

    @app.put("/api/accounts/{account_id}")
    async def update_account(
        account_id: str,
        request: UpdateAccountRequest,
        db: Session = Depends(get_db),
        _: bool = Depends(verify_token),
    ):
        """更新账号"""
        account = db.query(Account).filter_by(id=account_id).first()
        if not account:
            raise HTTPException(status_code=404, detail="账号不存在")

        if request.raw_cookie:
            account.set_raw_cookie(request.raw_cookie)  # 加密存储
        if request.auto_mode:
            account.auto_mode = request.auto_mode
        if request.negotiation_strategy:
            account.negotiation_strategy = request.negotiation_strategy
        if request.nickname is not None:
            account.nickname = request.nickname

        account.updated_at = datetime.now(timezone.utc)
        db.commit()

        return {"message": "账号更新成功"}

    @app.delete("/api/accounts/{account_id}")
    async def delete_account(
        account_id: str,
        db: Session = Depends(get_db),
        _: bool = Depends(verify_token),
    ):
        """删除账号"""
        account = db.query(Account).filter_by(id=account_id).first()
        if not account:
            raise HTTPException(status_code=404, detail="账号不存在")

        # 先停止账号
        try:
            await account_manager.stop_account(account_id)
        except Exception:
            pass

        db.delete(account)
        db.commit()

        logger.info(f"Deleted account: {account_id}")

        return {"message": "账号删除成功"}

    @app.post("/api/cookie/extract")
    async def extract_cookie(_: bool = Depends(verify_token)):
        """从浏览器提取闲鱼 Cookie"""
        from .cookie_extractor import extract_full_cookie_from_browser
        cookie = await extract_full_cookie_from_browser()
        if not cookie:
            raise HTTPException(status_code=400, detail="无法从浏览器提取 Cookie，请确认已登录闲鱼网页版")
        return {"cookie": cookie}

    @app.get("/api/browser/status")
    async def browser_login_status(_: bool = Depends(verify_token)):
        """检查浏览器闲鱼登录状态（不提取 Cookie，只检测）"""
        from .cookie_extractor import extract_full_cookie_from_browser
        try:
            cookie = await extract_full_cookie_from_browser()
        except Exception as e:
            return {"browser_available": False, "logged_in": False, "error": str(e)}

        if not cookie:
            return {"browser_available": True, "logged_in": False}

        # 检查关键登录态字段
        has_login = all(k in cookie for k in ['unb', 'cookie2', '_m_h5_tk'])
        return {
            "browser_available": True,
            "logged_in": has_login,
            "cookie_preview": cookie[:80] + "..." if len(cookie) > 80 else cookie,
        }

    # ========== 扫码登录流程 ==========

    import uuid
    _scan_sessions: dict[str, dict] = {}  # session_id -> {status, cookie, browser, context, page, error}

    @app.post("/api/scan-login/start")
    async def scan_login_start(_: bool = Depends(verify_token)):
        """启动扫码登录：打开无痕浏览器 → 闲鱼登录页"""
        try:
            from playwright.async_api import async_playwright
        except ImportError:
            raise HTTPException(500, "playwright 未安装")

        session_id = str(uuid.uuid4())[:8]
        pw = None
        try:
            pw = await async_playwright().start()
            browser = await pw.chromium.launch(headless=False)
            context = await browser.new_context()  # 无痕模式（默认无存储）
            page = await context.new_page()
            await page.goto("https://www.goofish.com", wait_until="domcontentloaded", timeout=15000)

            _scan_sessions[session_id] = {
                "status": "waiting",  # waiting | logged_in | error | cancelled
                "cookie": None,
                "pw": pw,
                "browser": browser,
                "context": context,
                "page": page,
                "error": None,
            }

            # 后台轮询登录状态
            async def _poll_login():
                try:
                    for _ in range(180):  # 最多等 3 分钟
                        await asyncio.sleep(1)
                        sess = _scan_sessions.get(session_id)
                        if not sess or sess["status"] == "cancelled":
                            return
                        cookies = await context.cookies()
                        cookie_map = {c["name"]: c["value"] for c in cookies if "goofish" in c.get("domain", "")}
                        if all(k in cookie_map for k in ["unb", "cookie2", "_m_h5_tk"]):
                            cookie_str = "; ".join(f"{k}={v}" for k, v in cookie_map.items())
                            sess["cookie"] = cookie_str
                            sess["status"] = "logged_in"
                            logger.info(f"Scan login success for session {session_id}")
                            return
                    sess["status"] = "error"
                    sess["error"] = "等待超时（3分钟），请重试"
                except Exception as e:
                    sess = _scan_sessions.get(session_id)
                    if sess:
                        sess["status"] = "error"
                        sess["error"] = str(e)

            import asyncio
            asyncio.create_task(_poll_login())

            logger.info(f"Scan login session started: {session_id}")
            return {"session_id": session_id, "status": "waiting"}

        except Exception as e:
            if pw:
                try: await pw.stop()
                except: pass
            raise HTTPException(500, f"启动浏览器失败: {e}")

    @app.get("/api/scan-login/{session_id}/status")
    async def scan_login_status(session_id: str, _: bool = Depends(verify_token)):
        """查询扫码登录状态"""
        sess = _scan_sessions.get(session_id)
        if not sess:
            raise HTTPException(404, "会话不存在")
        return {
            "session_id": session_id,
            "status": sess["status"],
            "cookie": sess["cookie"],
            "error": sess["error"],
        }

    @app.post("/api/scan-login/{session_id}/confirm")
    async def scan_login_confirm(
        session_id: str,
        db: Session = Depends(get_db),
        _: bool = Depends(verify_token),
    ):
        """确认登录：提取 Cookie → 创建账号 → 关闭浏览器"""
        sess = _scan_sessions.get(session_id)
        if not sess:
            raise HTTPException(404, "会话不存在")

        if sess["status"] != "logged_in":
            raise HTTPException(400, f"登录未完成，当前状态: {sess['status']}")

        cookie = sess["cookie"]
        if not cookie:
            raise HTTPException(400, "Cookie 为空")

        # 创建账号
        from .cookie_guard import CookieGuard, CookieStatus
        guard = CookieGuard()
        health = guard.validate_cookie(cookie)
        if health.status == CookieStatus.INVALID:
            raise HTTPException(400, f"Cookie 无效: {health.message}")

        # 尝试获取用户信息
        nickname = None
        xianyu_id = None
        try:
            from .mtop_client import GoofishMtopClient
            async with GoofishMtopClient(cookie) as client:
                profile = await client.fetch_profile()
                xianyu_id = getattr(profile, 'main_user_id', None) or getattr(profile, 'user_id', None)
                nickname = getattr(profile, 'display_nick', None) or getattr(profile, 'display_name', None)
        except Exception as e:
            logger.warning(f"Could not fetch profile (non-critical): {e}")

        # 从 Cookie 中提取 unb 作为 xianyu_id 的 fallback
        if not xianyu_id:
            for part in cookie.split("; "):
                if part.startswith("unb="):
                    xianyu_id = part.split("=", 1)[1]
                    break

        if not xianyu_id:
            xianyu_id = "unknown"

        # 检查是否已存在该账号（更新 Cookie 而不是重复创建）
        existing = db.query(Account).filter(Account.xianyu_id == xianyu_id).first()
        if existing:
            existing.set_raw_cookie(cookie)
            if nickname:
                existing.nickname = nickname
            existing.status = "active"
            db.commit()
            db.refresh(existing)
            logger.info(f"Account updated via scan login: {existing.id}")
            await _close_scan_session(session_id)
            return {
                "id": existing.id,
                "xianyu_id": existing.xianyu_id,
                "nickname": existing.nickname,
                "message": "账号已更新（Cookie 刷新）",
            }

        account = Account(
            xianyu_id=xianyu_id or "unknown",
            nickname=nickname or "unknown",
            status="active",
            auto_mode="auto",
            negotiation_strategy="gentle",
        )
        account.set_raw_cookie(cookie)
        db.add(account)
        db.commit()
        db.refresh(account)

        logger.info(f"Account created via scan login: {account.id}")

        # 关闭浏览器
        await _close_scan_session(session_id)

        return {
            "id": account.id,
            "xianyu_id": account.xianyu_id,
            "nickname": account.nickname,
            "message": "账号创建成功",
        }

    @app.post("/api/scan-login/{session_id}/cancel")
    async def scan_login_cancel(session_id: str, _: bool = Depends(verify_token)):
        """取消扫码登录"""
        sess = _scan_sessions.get(session_id)
        if sess:
            sess["status"] = "cancelled"
        await _close_scan_session(session_id)
        return {"message": "已取消"}

    async def _close_scan_session(session_id: str):
        """关闭扫码会话的浏览器"""
        sess = _scan_sessions.pop(session_id, None)
        if not sess:
            return
        for key in ["page", "context", "browser", "pw"]:
            obj = sess.get(key)
            if obj:
                try:
                    if key == "pw":
                        await obj.stop()
                    elif key == "page":
                        await obj.close()
                    elif key == "context":
                        await obj.close()
                    elif key == "browser":
                        await obj.close()
                except Exception:
                    pass

    @app.post("/api/accounts/{account_id}/start")
    async def start_account(
        account_id: str,
        db: Session = Depends(get_db),
        _: bool = Depends(verify_token),
    ) -> None:
        """启动账号（异步，立即返回）"""
        account = db.query(Account).filter_by(id=account_id).first()
        if not account:
            raise HTTPException(status_code=404, detail="账号不存在")

        # 异步启动，不阻塞请求
        import asyncio
        account_id_str = str(account.id)
        raw_cookie = account.get_raw_cookie()
        xianyu_id = account.xianyu_id
        nickname = account.nickname

        async def _do_start():
            try:
                await account_manager.start_account(
                    account_id=account_id_str,
                    raw_cookie=raw_cookie,
                    xianyu_id=xianyu_id,
                    nickname=nickname,
                )
                logger.info(f"Account {account_id_str} started successfully")
            except Exception as e:
                logger.error(f"Account {account_id_str} start failed: {e}")
                account_manager._last_errors[account_id_str] = str(e)

        asyncio.create_task(_do_start())
        return {"message": "正在连接中..."}

    @app.post("/api/accounts/{account_id}/refresh-cookie-and-retry")
    async def refresh_cookie_and_retry(
        account_id: str,
        db: Session = Depends(get_db),
        _: bool = Depends(verify_token),
    ):
        """
        风控恢复流程：
        1. 打开浏览器闲鱼消息页（触发验证码）
        2. 等待用户过验证码
        3. 提取新 Cookie
        4. 重试启动账号
        """
        account = db.query(Account).filter_by(id=account_id).first()
        if not account:
            raise HTTPException(status_code=404, detail="账号不存在")

        # Step 1: 打开浏览器闲鱼消息页
        import subprocess
        import platform
        url = "https://www.goofish.com/"
        try:
            if platform.system() == "Windows":
                subprocess.Popen(["cmd", "/c", "start", url])
            else:
                subprocess.Popen(["open" if platform.system() == "Darwin" else "xdg-open", url])
        except Exception:
            pass  # 浏览器打开失败不影响后续流程

        # Step 2: 轮询等待新 Cookie（用户过验证码后 Cookie 会变化）
        from .cookie_extractor import extract_full_cookie_from_browser
        import asyncio

        old_cookie = account.get_raw_cookie()
        old_unb = ""
        for part in (old_cookie or "").split(";"):
            part = part.strip()
            if "=" in part:
                k, v = part.split("=", 1)
                if k.strip() == "unb":
                    old_unb = v.strip()
                    break

        # 最多等 120 秒
        new_cookie = None
        for i in range(24):  # 24 * 5s = 120s
            await asyncio.sleep(5)
            try:
                cookie = await extract_full_cookie_from_browser()
                if not cookie:
                    continue
                # 检查 Cookie 是否更新了（对比 _m_h5_tk 或 cookie2 的时间戳）
                new_unb = ""
                new_tk = ""
                for part in cookie.split(";"):
                    part = part.strip()
                    if "=" in part:
                        k, v = part.split("=", 1)
                        if k.strip() == "unb":
                            new_unb = v.strip()
                        if k.strip() == "_m_h5_tk":
                            new_tk = v.strip().split("_")[0]

                # 有 unb 且 _m_h5_tk 存在说明已登录且 session 有效
                if new_unb and new_tk:
                    new_cookie = cookie
                    break
            except Exception:
                continue

        if not new_cookie:
            raise HTTPException(
                status_code=408,
                detail="等待超时：请在浏览器中完成验证码后重试（点击管理面板的「启动」按钮）"
            )

        # Step 3: 更新账号 Cookie
        account.set_raw_cookie(new_cookie)
        db.commit()
        logger.info(f"Cookie refreshed for account {account_id}")

        # Step 4: 重试启动
        try:
            await account_manager.start_account(
                account_id=account.id,
                raw_cookie=new_cookie,
                xianyu_id=account.xianyu_id,
                nickname=account.nickname,
            )
            return {"message": "Cookie 刷新成功，账号已启动"}
        except Exception as e:
            error_detail = str(e)
            if "RGV587" in error_detail or "风控" in error_detail:
                raise HTTPException(
                    status_code=429,
                    detail="仍然被风控拦截，请稍等几分钟后再试，或在浏览器中多浏览几个页面后重试"
                )
            raise HTTPException(status_code=500, detail=f"启动失败：{e}")

    @app.post("/api/accounts/{account_id}/stop")
    async def stop_account(
        account_id: str,
        _: bool = Depends(verify_token),
    ):
        """停止账号"""
        try:
            await account_manager.stop_account(account_id)
            return {"message": "账号停止成功"}
        except Exception as e:
            raise HTTPException(status_code=500, detail=f"停止失败：{e}")

    # ========== 消息 ==========

    @app.get("/api/messages")
    async def list_messages(
        account_id: str | None = None,
        conversation_id: str | None = None,
        limit: int = Query(50, ge=1, le=200),
        offset: int = Query(0, ge=0),
        db: Session = Depends(get_db),
        _: bool = Depends(verify_token),
    ):
        """获取消息列表"""
        query = db.query(Message)

        if account_id:
            query = query.filter_by(account_id=account_id)
        if conversation_id:
            query = query.filter_by(conversation_id=conversation_id)

        messages = (
            query.order_by(Message.created_at.desc())
            .limit(limit)
            .offset(offset)
            .all()
        )

        return {
            "total": len(messages),
            "messages": [
                {
                    "id": m.id,
                    "conversation_id": m.conversation_id,
                    "direction": m.direction,
                    "content": m.content,
                    "sender_type": m.sender_type,
                    "intent": m.intent,
                    "processing_track": m.processing_track,
                    "created_at": m.created_at.isoformat() if m.created_at else None,
                }
                for m in messages
            ],
        }

    @app.post("/api/messages")
    async def create_message(
        request: SendMessageRequest,
        db: Session = Depends(get_db),
        _: bool = Depends(verify_token),
    ):
        """手动发送消息（记录到数据库）"""
        # 通过 AccountSlot 发送
        try:
            slot = account_manager.get_slot(request.account_id)
            await slot.send_message(
                request.conversation_id,
                request.peer_user_id,
                request.content,
            )

            # 记录到数据库
            from .pipeline.memory import MemoryHandler
            memory = MemoryHandler(db_engine)
            await memory.record_message(
                account_id=request.account_id,
                conversation_id=request.conversation_id,
                peer_user_id=request.peer_user_id,
                content=request.content,
                direction="outbound",
                sender_type="manual",
            )

            return {"message": "消息发送成功"}

        except Exception as e:
            raise HTTPException(status_code=500, detail=f"发送失败：{e}")

    @app.get("/api/conversations")
    async def list_conversations(
        account_id: str,
        db: Session = Depends(get_db),
        _: bool = Depends(verify_token),
    ):
        """获取会话列表"""
        # 获取最近的会话
        messages = (
            db.query(Message)
            .filter_by(account_id=account_id)
            .order_by(Message.created_at.desc())
            .limit(100)
            .all()
        )

        # 按会话分组
        conversations = {}
        for msg in messages:
            if msg.conversation_id not in conversations:
                conversations[msg.conversation_id] = {
                    "conversation_id": msg.conversation_id,
                    "peer_user_id": msg.peer_user_id,
                    "last_message": msg.content,
                    "last_message_at": msg.created_at,
                    "message_count": 0,
                }
            conversations[msg.conversation_id]["message_count"] += 1

        return {
            "total": len(conversations),
            "conversations": list(conversations.values()),
        }

    # ========== 商品 ==========

    @app.get("/api/products")
    async def list_products(
        account_id: str | None = None,
        status: str | None = None,
        db: Session = Depends(get_db),
        _: bool = Depends(verify_token),
    ):
        """获取商品列表"""
        query = db.query(Product)

        if account_id:
            query = query.filter_by(account_id=account_id)
        if status:
            query = query.filter_by(status=status)

        products = query.all()

        return {
            "total": len(products),
            "products": [
                {
                    "id": p.id,
                    "account_id": p.account_id,
                    "item_id": p.item_id,
                    "title": p.title,
                    "price": p.price,
                    "original_price": p.original_price,
                    "cost_price": p.cost_price,
                    "description": p.description,
                    "category": p.category,
                    "status": p.status,
                }
                for p in products
            ],
        }

    @app.post("/api/products")
    async def create_product(
        request: CreateProductRequest,
        db: Session = Depends(get_db),
        _: bool = Depends(verify_token),
    ):
        """创建商品"""
        product = Product(**request.model_dump())
        db.add(product)
        db.commit()

        logger.info(f"Created product: {product.id}")

        return {"message": "商品创建成功", "id": product.id}

    @app.put("/api/products/{product_id}")
    async def update_product(
        product_id: str,
        request: CreateProductRequest,
        db: Session = Depends(get_db),
        _: bool = Depends(verify_token),
    ):
        """更新商品"""
        product = db.query(Product).filter_by(id=product_id).first()
        if not product:
            raise HTTPException(status_code=404, detail="商品不存在")

        for field, value in request.model_dump(exclude_unset=True).items():
            setattr(product, field, value)

        db.commit()

        return {"message": "商品更新成功"}

    @app.delete("/api/products/{product_id}")
    async def delete_product(
        product_id: str,
        db: Session = Depends(get_db),
        _: bool = Depends(verify_token),
    ):
        """删除商品"""
        product = db.query(Product).filter_by(id=product_id).first()
        if not product:
            raise HTTPException(status_code=404, detail="商品不存在")

        db.delete(product)
        db.commit()

        return {"message": "商品删除成功"}

    # ========== 客户 ==========

    @app.get("/api/customers")
    async def list_customers(
        account_id: str,
        db: Session = Depends(get_db),
        _: bool = Depends(verify_token),
    ):
        """获取客户列表"""
        customers = db.query(Customer).filter_by(account_id=account_id).all()

        return {
            "total": len(customers),
            "customers": [
                {
                    "id": c.id,
                    "xianyu_user_id": c.xianyu_user_id,
                    "nickname": c.nickname,
                    "avatar_url": c.avatar_url,
                    "tags": json.loads(c.tags) if c.tags else [],
                    "message_count": c.message_count,
                    "purchase_count": c.purchase_count,
                    "total_spent": c.total_spent,
                    "risk_level": c.risk_level,
                    "notes": c.notes,
                    "last_message_at": c.last_message_at.isoformat() if c.last_message_at else None,
                }
                for c in customers
            ],
        }

    @app.get("/api/customers/{customer_id}")
    async def get_customer(
        customer_id: str,
        db: Session = Depends(get_db),
        _: bool = Depends(verify_token),
    ):
        """获取客户详情"""
        customer = db.query(Customer).filter_by(id=customer_id).first()
        if not customer:
            raise HTTPException(status_code=404, detail="客户不存在")

        # 获取客户消息
        messages = (
            db.query(Message)
            .filter_by(peer_user_id=customer.xianyu_user_id)
            .order_by(Message.created_at.desc())
            .limit(20)
            .all()
        )

        return {
            "id": customer.id,
            "xianyu_user_id": customer.xianyu_user_id,
            "nickname": customer.nickname,
            "avatar_url": customer.avatar_url,
            "tags": json.loads(customer.tags) if customer.tags else [],
            "message_count": customer.message_count,
            "purchase_count": customer.purchase_count,
            "total_spent": customer.total_spent,
            "risk_level": customer.risk_level,
            "notes": customer.notes,
            "last_message_at": customer.last_message_at.isoformat() if customer.last_message_at else None,
            "recent_messages": [
                {
                    "id": m.id,
                    "direction": m.direction,
                    "content": m.content,
                    "created_at": m.created_at.isoformat() if m.created_at else None,
                }
                for m in messages
            ],
        }

    @app.put("/api/customers/{customer_id}")
    async def update_customer(
        customer_id: str,
        request: UpdateCustomerRequest,
        db: Session = Depends(get_db),
        _: bool = Depends(verify_token),
    ):
        """更新客户"""
        customer = db.query(Customer).filter_by(id=customer_id).first()
        if not customer:
            raise HTTPException(status_code=404, detail="客户不存在")

        if request.tags is not None:
            customer.tags = request.tags
        if request.notes is not None:
            customer.notes = request.notes

        db.commit()

        return {"message": "客户更新成功"}

    # ========== 统计 ==========

    @app.get("/api/stats/daily")
    async def get_daily_stats(
        account_id: str | None = None,
        date: str | None = None,
        db: Session = Depends(get_db),
        _: bool = Depends(verify_token),
    ):
        """获取每日统计"""
        if date:
            target_date = datetime.fromisoformat(date).replace(tzinfo=timezone.utc)
        else:
            target_date = datetime.now(timezone.utc)

        start_of_day = target_date.replace(hour=0, minute=0, second=0, microsecond=0)
        end_of_day = start_of_day + timedelta(days=1)

        query = db.query(Message).filter(
            Message.created_at >= start_of_day,
            Message.created_at < end_of_day,
        )

        if account_id:
            query = query.filter_by(account_id=account_id)

        messages = query.all()

        # 统计
        inbound_count = sum(1 for m in messages if m.direction == "inbound")
        outbound_ai_count = sum(1 for m in messages if m.direction == "outbound" and m.sender_type == "ai")
        outbound_manual_count = sum(1 for m in messages if m.direction == "outbound" and m.sender_type == "manual")

        # 意图统计
        intent_stats = {}
        for m in messages:
            if m.intent:
                intent_stats[m.intent] = intent_stats.get(m.intent, 0) + 1

        return {
            "date": start_of_day.isoformat(),
            "account_id": account_id,
            "total_messages": len(messages),
            "inbound_count": inbound_count,
            "outbound_ai_count": outbound_ai_count,
            "outbound_manual_count": outbound_manual_count,
            "reply_rate": round(outbound_ai_count / inbound_count, 2) if inbound_count > 0 else 0,
            "intent_stats": intent_stats,
        }

    @app.get("/api/stats/summary")
    async def get_summary_stats(
        account_id: str | None = None,
        db: Session = Depends(get_db),
        _: bool = Depends(verify_token),
    ):
        """获取汇总统计"""
        # 账号统计
        account_query = db.query(Account)
        if account_id:
            account_query = account_query.filter_by(id=account_id)

        accounts = account_query.all()
        active_accounts = sum(1 for a in accounts if a.status == "active")

        # 客户统计
        customer_query = db.query(Customer)
        if account_id:
            customer_query = customer_query.filter_by(account_id=account_id)

        customers = customer_query.all()
        total_customers = len(customers)

        # 消息统计（最近 7 天）
        seven_days_ago = datetime.now(timezone.utc) - timedelta(days=7)
        message_query = db.query(Message).filter(
            Message.created_at >= seven_days_ago
        )
        if account_id:
            message_query = message_query.filter_by(account_id=account_id)

        messages = message_query.all()

        # 议价统计
        negotiation_query = db.query(Negotiation)
        if account_id:
            negotiation_query = negotiation_query.filter_by(account_id=account_id)

        negotiations = negotiation_query.all()
        active_negotiations = sum(1 for n in negotiations if n.result == "ongoing")
        successful_negotiations = sum(1 for n in negotiations if n.result == "accepted")

        return {
            "accounts": {
                "total": len(accounts),
                "active": active_accounts,
            },
            "customers": {
                "total": total_customers,
            },
            "messages": {
                "last_7_days": len(messages),
            },
            "negotiations": {
                "active": active_negotiations,
                "successful": successful_negotiations,
                "total": len(negotiations),
            },
        }

    # ========== 策略 ==========

    @app.get("/api/settings/strategy")
    async def get_strategy(
        account_id: str,
        db: Session = Depends(get_db),
        _: bool = Depends(verify_token),
    ):
        """获取议价策略"""
        account = db.query(Account).filter_by(id=account_id).first()
        if not account:
            raise HTTPException(status_code=404, detail="账号不存在")

        return {
            "account_id": account_id,
            "strategy": account.negotiation_strategy,
        }

    @app.post("/api/settings/strategy")
    async def set_strategy(
        request: SetStrategyRequest,
        db: Session = Depends(get_db),
        _: bool = Depends(verify_token),
    ):
        """设置议价策略"""
        account = db.query(Account).filter_by(id=request.account_id).first()
        if not account:
            raise HTTPException(status_code=404, detail="账号不存在")

        if request.negotiation_strategy:
            valid_strategies = ("gentle", "moderate", "strict", "none", "aggressive", "expert")
            if request.negotiation_strategy not in valid_strategies:
                raise HTTPException(status_code=400, detail="无效的议价策略")
            account.negotiation_strategy = request.negotiation_strategy

        if request.auto_mode:
            if request.auto_mode not in ("auto", "semi", "manual"):
                raise HTTPException(status_code=400, detail="无效的回复模式")
            account.auto_mode = request.auto_mode

        # 兼容旧字段
        if request.strategy and not request.negotiation_strategy:
            if request.strategy not in ("gentle", "aggressive", "expert"):
                raise HTTPException(status_code=400, detail="无效的策略")
            account.negotiation_strategy = request.strategy

        db.commit()

        logger.info(f"Updated strategy: {request.account_id} -> auto_mode={account.auto_mode}, neg_strategy={account.negotiation_strategy}")

        return {"message": "策略设置成功"}

    # ========== 模式切换 ==========

    @app.post("/api/mode/toggle")
    async def toggle_mode(
        request: ToggleModeRequest,
        db: Session = Depends(get_db),
        _: bool = Depends(verify_token),
    ):
        """切换自动/手动模式"""
        if request.account_id:
            # 切换单个账号
            account = db.query(Account).filter_by(id=request.account_id).first()
            if not account:
                raise HTTPException(status_code=404, detail="账号不存在")

            new_mode = "manual" if account.auto_mode == "auto" else "auto"
            account.auto_mode = new_mode
            db.commit()

            return {
                "message": f"已切换到{'手动' if new_mode == 'manual' else '自动'}模式",
                "account_id": account_id,
                "new_mode": new_mode,
            }
        else:
            # 切换所有账号
            accounts = db.query(Account).all()
            for account in accounts:
                account.auto_mode = "manual" if account.auto_mode == "auto" else "auto"

            db.commit()

            return {
                "message": "已切换所有账号模式",
                "affected_accounts": len(accounts),
            }

    # ========== 事件处理 ==========

    @app.get("/api/events/pending")
    async def list_pending_events(
        type: str | None = None,
        limit: int = Query(20, ge=1, le=100),
        db: Session = Depends(get_db),
        _: bool = Depends(verify_token),
    ):
        """获取待处理事件"""
        query = db.query(PendingEvent).filter_by(status="pending")

        if type:
            query = query.filter_by(event_type=type)

        events = query.order_by(PendingEvent.created_at.desc()).limit(limit).all()

        return {
            "total": len(events),
            "events": [
                {
                    "id": e.id,
                    "account_id": e.account_id,
                    "event_type": e.event_type,
                    "payload": json.loads(e.payload),
                    "created_at": e.created_at.isoformat() if e.created_at else None,
                }
                for e in events
            ],
        }

    @app.post("/api/events/{event_id}/done")
    async def mark_event_done(
        event_id: str,
        db: Session = Depends(get_db),
        _: bool = Depends(verify_token),
    ):
        """标记事件已处理"""
        event = db.query(PendingEvent).filter_by(id=event_id).first()
        if not event:
            raise HTTPException(status_code=404, detail="事件不存在")

        event.status = "done"
        event.processed_at = datetime.now(timezone.utc)
        db.commit()

        return {"message": "事件已标记为完成"}

    @app.post("/api/events/{event_id}/reply")
    async def reply_event(
        event_id: str,
        content: str = Query(..., description="回复内容"),
        db: Session = Depends(get_db),
        _: bool = Depends(verify_token),
    ):
        """回复 Deep Track 消息"""
        event = db.query(PendingEvent).filter_by(id=event_id).first()
        if not event:
            raise HTTPException(status_code=404, detail="事件不存在")

        payload = json.loads(event.payload)
        conversation_id = payload.get("conversation_id")
        peer_user_id = payload.get("peer_user_id")

        if not conversation_id or not peer_user_id:
            raise HTTPException(status_code=400, detail="无效的事件负载")

        # 发送消息
        try:
            slot = account_manager.get_slot(event.account_id)
            await slot.send_message(conversation_id, peer_user_id, content)

            # 记录到数据库
            from .pipeline.memory import MemoryHandler
            memory = MemoryHandler(db_engine)
            await memory.record_message(
                account_id=event.account_id,
                conversation_id=conversation_id,
                peer_user_id=peer_user_id,
                content=content,
                direction="outbound",
                sender_type="manual",
            )

            # 标记事件已完成
            event.status = "done"
            event.processed_at = datetime.now(timezone.utc)
            db.commit()

            return {"message": "回复发送成功"}

        except Exception as e:
            raise HTTPException(status_code=500, detail=f"发送失败：{e}")

    # ========== LLM 配置 ==========

    @app.get("/api/settings/llm")
    async def get_llm_settings(
        db: Session = Depends(get_db),
        _: bool = Depends(verify_token),
    ):
        """获取 LLM 模型配置"""
        from .db import Setting
        keys = ["llm_api_key", "llm_base_url", "llm_model_fast", "llm_model_deep", "llm_temperature"]
        result = {}
        for k in keys:
            s = db.query(Setting).filter_by(key=k).first()
            result[k] = s.value if s else ""
        # 如果 DB 没配置，从 .env 读取默认值
        if not result["llm_base_url"]:
            result["llm_base_url"] = settings.llm_base_url
        if not result["llm_model_fast"]:
            result["llm_model_fast"] = settings.llm_model_fast
        if not result["llm_model_deep"]:
            result["llm_model_deep"] = settings.llm_model_deep
        return result

    @app.post("/api/settings/llm")
    async def update_llm_settings(
        body: dict,
        db: Session = Depends(get_db),
        _: bool = Depends(verify_token),
    ):
        """更新 LLM 模型配置"""
        from .db import Setting
        allowed_keys = ["llm_api_key", "llm_base_url", "llm_model_fast", "llm_model_deep", "llm_temperature"]
        updated = []
        for k, v in body.items():
            if k not in allowed_keys:
                continue
            s = db.query(Setting).filter_by(key=k).first()
            if s:
                s.value = str(v)
            else:
                db.add(Setting(key=k, value=str(v)))
            updated.append(k)
        db.commit()
        return {"message": f"已更新 {len(updated)} 项配置", "updated": updated}

    # ========== Prompt 管理 ==========

    @app.get("/api/prompts")
    async def list_prompts(
        _: bool = Depends(verify_token),
    ):
        """获取所有 Prompt 模板"""
        prompts_dir = Path(__file__).parent / "llm" / "prompts"
        prompts = {}
        for f in prompts_dir.glob("*.txt"):
            prompts[f.stem] = f.read_text(encoding="utf-8")
        return {"prompts": prompts}

    @app.put("/api/prompts/{name}")
    async def update_prompt(
        name: str,
        body: dict,
        _: bool = Depends(verify_token),
    ):
        """更新指定 Prompt 模板"""
        if ".." in name or "/" in name or "\\" in name:
            raise HTTPException(status_code=400, detail="无效的模板名称")
        prompts_dir = Path(__file__).parent / "llm" / "prompts"
        prompts_dir.mkdir(parents=True, exist_ok=True)
        path = prompts_dir / f"{name}.txt"
        path.write_text(body.get("content", ""), encoding="utf-8")
        return {"message": f"Prompt '{name}' 已保存"}

    @app.delete("/api/prompts/{name}")
    async def delete_prompt(
        name: str,
        _: bool = Depends(verify_token),
    ):
        """删除指定 Prompt 模板"""
        if ".." in name or "/" in name or "\\" in name:
            raise HTTPException(status_code=400, detail="无效的模板名称")
        prompts_dir = Path(__file__).parent / "llm" / "prompts"
        path = prompts_dir / f"{name}.txt"
        if not path.exists():
            raise HTTPException(status_code=404, detail=f"模板 '{name}' 不存在")
        path.unlink()
        return {"message": f"Prompt '{name}' 已删除"}

    # ========== 阶梯降价策略 ==========

    @app.get("/api/settings/negotiation")
    async def get_negotiation_strategy(
        _: bool = Depends(verify_token),
    ):
        """获取阶梯降价策略配置"""
        from .pipeline.negotiation import NegotiationHandler
        strategies = NegotiationHandler.STRATEGIES
        return {
            "strategies": {
                k: {"rounds": v, "description": d}
                for k, v in strategies.items()
                for d in [
                    {"gentle": "温和（最多降15%）", "aggressive": "激进（最多降25%）", "expert": "专家（最多降10%）"}.get(k, k)
                ]
            }
        }

    @app.post("/api/settings/negotiation")
    async def update_negotiation_strategy(
        body: dict,
        db: Session = Depends(get_db),
        _: bool = Depends(verify_token),
    ):
        """更新阶梯降价策略"""
        from .db import Setting
        import json as _json
        strategy_name = body.get("strategy", "gentle")
        rounds = body.get("rounds", [])
        key = f"negotiation_strategy_{strategy_name}"
        s = db.query(Setting).filter_by(key=key).first()
        if s:
            s.value = _json.dumps(rounds)
        else:
            db.add(Setting(key=key, value=_json.dumps(rounds)))
        # 同步到内存
        from .pipeline.negotiation import NegotiationHandler
        NegotiationHandler.STRATEGIES[strategy_name] = rounds
        db.commit()
        return {"message": f"策略 '{strategy_name}' 已更新"}

    return app


# 全局数据库引擎（用于 create_message）
db_engine = None

def set_db_engine(engine):
    """设置全局数据库引擎"""
    global db_engine
    db_engine = engine
