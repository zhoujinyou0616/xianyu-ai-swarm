"""
HTTP API - FastAPI REST API

提供 25+ REST 端点，供 Skill 和 App 调用。
"""

import json
import asyncio
import re
from datetime import datetime, timezone, timedelta
from io import BytesIO
from pathlib import Path
from types import SimpleNamespace
from typing import Any

from fastapi import Depends, FastAPI, HTTPException, Query, Request
from fastapi.responses import FileResponse, HTMLResponse, StreamingResponse
from fastapi.security import HTTPAuthorizationCredentials, HTTPBearer
from fastapi.staticfiles import StaticFiles
from loguru import logger
from pydantic import BaseModel
from sqlalchemy import create_engine
from sqlalchemy.orm import Session
import os

from .config import get_settings
from .db import (
    Account, Customer, CustomerTransaction, Message, Negotiation, PendingEvent, Product,
    ProductScheduleTask,
)
from .mobile_models import MobileDevice
from .negotiation import NegotiationEngine, NegotiationRulesConfig
from .llm.runtime_config import (
    get_llm_provider_catalog,
    normalize_llm_runtime_config,
    read_llm_runtime_config,
    save_llm_runtime_config,
)
from .product_batch import (
    build_product_batch_template,
    decode_base64_file,
    execute_product_batch,
    preview_product_batch,
)
from .product_scheduler import (
    ProductOperationScheduler,
    cancel_product_schedule_task,
    create_product_schedule_task,
    execute_remote_batch_operations,
    normalize_execute_at,
    schedule_remote_batch_operations,
    serialize_product_schedule_task,
)
from .remote_product_ops import REMOTE_PRODUCT_ACTIONS, execute_remote_product_action
from .ws_connection import XianyuMessage


# ========== 认证 ==========

security = HTTPBearer()
settings = get_settings()
segment_engine = NegotiationEngine()


def _short_user_id(user_id: str | None) -> str:
    raw = str(user_id or "").strip()
    if not raw:
        return "--"
    return raw[-4:] if len(raw) > 4 else raw


def _peer_display_name(nickname: str | None, user_id: str | None) -> str:
    clean = (nickname or "").strip()
    if clean:
        return clean
    return f"买家{_short_user_id(user_id)}"


def _account_display_name(account: Account | None) -> str:
    if not account:
        return "运营客服"
    return (account.nickname or account.xianyu_id or account.id[:6]).strip()


def _sender_display_name(
    *,
    direction: str,
    sender_type: str | None,
    account: Account | None,
    peer_name: str,
) -> str:
    if direction == "inbound":
        return peer_name
    account_name = _account_display_name(account)
    if sender_type == "ai":
        return f"{account_name} · AI"
    if sender_type == "manual":
        return account_name
    return "系统消息"


def _load_customer_tags(raw_tags: str | list[str] | None) -> list[str]:
    if raw_tags is None:
        return []
    if isinstance(raw_tags, list):
        values = raw_tags
    elif isinstance(raw_tags, str):
        text = raw_tags.strip()
        if not text:
            return []
        if text.startswith("["):
            try:
                values = json.loads(text)
            except json.JSONDecodeError:
                values = re.split(r"[,，;；\n\r]+", text)
        else:
            values = re.split(r"[,，;；\n\r]+", text)
    else:
        values = []

    normalized: list[str] = []
    seen: set[str] = set()
    for item in values:
        clean = str(item or "").strip()
        if not clean:
            continue
        key = clean.lower()
        if key in seen:
            continue
        seen.add(key)
        normalized.append(clean)
    return normalized


def _dump_customer_tags(raw_tags: str | list[str] | None) -> str:
    return json.dumps(_load_customer_tags(raw_tags), ensure_ascii=False)


def _request_account_start(account_manager, account: Account) -> None:
    account_id = str(account.id)
    raw_cookie = account.get_raw_cookie()
    xianyu_id = account.xianyu_id
    nickname = account.nickname

    async def _do_start() -> None:
        try:
            await account_manager.start_account(
                account_id=account_id,
                raw_cookie=raw_cookie,
                xianyu_id=xianyu_id,
                nickname=nickname,
            )
            logger.info(f"Account {account_id} started successfully")
        except Exception as exc:
            logger.error(f"Account {account_id} start failed: {exc}")
            account_manager._last_errors[account_id] = str(exc)

    asyncio.create_task(_do_start())


def _segment_badges_for_customer(customer: Customer | Any) -> dict[str, Any]:
    manual_tags = _load_customer_tags(getattr(customer, "tags", []))
    purchase_count = int(getattr(customer, "purchase_count", 0) or 0)
    total_spent = round(float(getattr(customer, "total_spent", 0.0) or 0.0), 2)
    profile = SimpleNamespace(
        tags=manual_tags,
        message_count=int(getattr(customer, "message_count", 0) or 0),
        purchase_count=purchase_count,
        total_spent=total_spent,
    )
    level = segment_engine.infer_customer_level(profile)
    price_sensitivity = segment_engine.infer_price_sensitivity(profile)
    is_returning = segment_engine.is_returning_customer(profile)

    system_tags: list[str] = []
    if level == "vip":
        system_tags.append("VIP")
    elif level == "new":
        system_tags.append("新客")
    else:
        system_tags.append("普通客户")

    if purchase_count >= 1:
        system_tags.append("已成交")
    if purchase_count >= 2:
        system_tags.append("复购客户")
    if price_sensitivity == "high":
        system_tags.append("价格敏感")
    if total_spent >= 1000:
        system_tags.append("高价值")

    all_tags: list[str] = []
    for tag in [*system_tags, *manual_tags]:
        if tag not in all_tags:
            all_tags.append(tag)

    return {
        "level": level,
        "price_sensitivity": price_sensitivity,
        "is_returning": is_returning,
        "system_tags": system_tags,
        "manual_tags": manual_tags,
        "all_tags": all_tags,
        "purchase_count": purchase_count,
        "total_spent": total_spent,
    }


def _serialize_transaction(record: CustomerTransaction | dict[str, Any]) -> dict[str, Any]:
    if isinstance(record, dict):
        return record
    return {
        "id": record.id,
        "account_id": record.account_id,
        "customer_id": record.customer_id,
        "conversation_id": record.conversation_id,
        "item_id": record.item_id,
        "amount": record.amount,
        "currency": record.currency,
        "source": record.source,
        "note": record.note,
        "occurred_at": record.occurred_at.isoformat() if record.occurred_at else None,
        "created_at": record.created_at.isoformat() if record.created_at else None,
    }


def _serialize_customer(
    customer: Customer,
    *,
    recent_transactions: list[dict[str, Any]] | None = None,
) -> dict[str, Any]:
    segment = _segment_badges_for_customer(customer)
    return {
        "id": customer.id,
        "xianyu_user_id": customer.xianyu_user_id,
        "nickname": customer.nickname,
        "avatar_url": customer.avatar_url,
        "tags": segment["manual_tags"],
        "message_count": customer.message_count,
        "purchase_count": customer.purchase_count,
        "total_spent": round(float(customer.total_spent or 0.0), 2),
        "risk_level": customer.risk_level,
        "notes": customer.notes,
        "last_message_at": customer.last_message_at.isoformat() if customer.last_message_at else None,
        "segment": segment,
        "recent_transactions": recent_transactions or [],
    }


def _validate_negotiation_payload(payload: dict[str, Any]) -> tuple[list[str], list[str]]:
    errors: list[str] = []
    warnings: list[str] = []

    min_accept_round = max(1, int(payload.get("min_accept_round", 1)))
    sections = [
        {
            "label": "默认客户",
            "max_rounds": max(1, int(payload.get("default_max_rounds", 1))),
            "rules": list(payload.get("rules") or []),
        },
        {
            "label": "新客",
            "max_rounds": max(
                1,
                int(((payload.get("customer_type_overrides") or {}).get("new") or {}).get("max_rounds", 1)),
            ),
            "rules": list(((payload.get("customer_type_overrides") or {}).get("new") or {}).get("rules") or []),
        },
        {
            "label": "VIP",
            "max_rounds": max(
                1,
                int(((payload.get("customer_type_overrides") or {}).get("vip") or {}).get("max_rounds", 1)),
            ),
            "rules": list(((payload.get("customer_type_overrides") or {}).get("vip") or {}).get("rules") or []),
        },
    ]

    for section in sections:
        rules = section["rules"]
        if not rules:
            errors.append(f"{section['label']}没有可执行的轮次规则")
            continue

        previous_discount = -1.0
        for index, rule in enumerate(rules, start=1):
            discount = float(rule.get("allowed_discount_pct", 0) or 0)
            if discount < 0 or discount > 99:
                errors.append(f"{section['label']}第 {index} 轮折扣必须在 0-99 之间")
            if index > 1 and discount < previous_discount:
                warnings.append(f"{section['label']}第 {index} 轮折扣低于上一轮，买家会感觉规则反复")
            previous_discount = discount

        if str(rules[-1].get("action") or "") != "floor_price":
            errors.append(f"{section['label']}最后一轮必须是“到底线”")

        if section["max_rounds"] < min_accept_round:
            warnings.append(
                f"{section['label']}最多 {section['max_rounds']} 轮，小于最少接受轮次 {min_accept_round}，该层级不会自动同意底价"
            )

    first_rule_discount = float(((payload.get("rules") or [{}])[0]).get("allowed_discount_pct", 0) or 0)
    if first_rule_discount > 0:
        warnings.append("默认客户首轮就开始让价，容易让买家继续压价")

    return errors, warnings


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
    token = credentials.credentials
    if token == settings.bridge_secret:
        return True

    if db_engine is not None:
        try:
            with Session(db_engine) as db:
                device = db.query(MobileDevice).filter_by(access_token=token).first()
                if device and device.status == "active":
                    device.last_seen_at = datetime.now(timezone.utc)
                    db.commit()
                    return True
        except Exception as exc:
            logger.debug(f"Mobile device token verification skipped: {exc}")

    raise HTTPException(status_code=401, detail="Invalid token")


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


class ProductRemoteActionRequest(BaseModel):
    """商品远程操作请求"""
    action: str


class ProductScheduleRequest(BaseModel):
    """商品定时任务请求"""
    action: str = "up"
    execute_at: datetime


class ProductBatchPreviewRequest(BaseModel):
    """商品批量预览请求"""
    file_name: str | None = None
    content_base64: str


class ProductBatchExecuteRequest(BaseModel):
    """商品批量执行请求"""
    rows: list[dict[str, Any]]
    execution_mode: str = "local"  # local / remote_now / schedule
    scheduled_at: datetime | None = None


class UpdateCustomerRequest(BaseModel):
    """更新客户请求"""
    tags: list[str] | str | None = None
    notes: str | None = None


class RecordCustomerTransactionRequest(BaseModel):
    """记录客户成交回流。"""
    amount: float
    conversation_id: str | None = None
    item_id: str | None = None
    note: str | None = None
    occurred_at: datetime | None = None
    source: str | None = "manual_panel"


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


class ToggleModeRequest(BaseModel):
    """切换模式请求"""
    account_id: str | None = None  # None = 全部账号


class AnalyzeMessageRequest(BaseModel):
    """分析消息请求"""

    account_id: str
    conversation_id: str
    peer_user_id: str
    content: str
    item_id: str | None = None
    message_id: str | None = None
    created_at: float | None = None


class NegotiationClassifyRequest(BaseModel):
    """议价意图判定请求"""

    message_text: str
    conversation_history: list[dict[str, Any]] = []
    current_round: int = 0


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


def _llm_settings_response(config: dict[str, Any]) -> dict[str, Any]:
    return {
        **config,
        "llm_provider_key": config.get("provider_key", ""),
        "llm_base_url": config.get("base_url", ""),
        "llm_model_fast": config.get("model_fast", ""),
        "llm_model_deep": config.get("model_deep", ""),
        "llm_api_key": config.get("api_key", ""),
    }


# ========== FastAPI 应用 ==========

def create_app(
    db_engine: create_engine,
    account_manager,
    pipeline,
    *,
    remote_product_executor=None,
    product_scheduler: ProductOperationScheduler | None = None,
) -> FastAPI:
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
    set_db_engine(db_engine)
    app.state.remote_product_executor = remote_product_executor or execute_remote_product_action
    app.state.product_scheduler = product_scheduler or ProductOperationScheduler(
        db_engine,
        remote_executor=app.state.remote_product_executor,
    )

    # 挂载管理面板静态文件
    def _serve_admin_panel(request: Request):
        """返回管理面板 HTML，注入后端连接配置供自动连接使用。"""
        index_path = os.path.join(_static_dir, "index.html")
        with open(index_path, "r", encoding="utf-8") as f:
            html = f.read()
        origin = str(request.base_url).rstrip("/")
        inject = (
            f'<script>window.__BRIDGE_BOOTSTRAP__ = '
            f'{{"url":"{origin}","token":"{settings.bridge_secret}"}};</script>'
        )
        html = html.replace("<script>", inject + "\n<script>", 1)
        return HTMLResponse(html)

    _static_dir = os.path.join(os.path.dirname(__file__), "..", "static")
    if os.path.isdir(_static_dir):
        app.mount("/static", StaticFiles(directory=_static_dir), name="static")

        @app.get("/panel")
        async def panel(request: Request):
            """管理面板入口，注入后端连接信息"""
            return _serve_admin_panel(request)

        @app.get("/")
        async def root(request: Request):
            """根路径重定向到管理面板"""
            return _serve_admin_panel(request)

    # 全局依赖
    app.dependency_overrides[verify_token] = verify_token

    # 数据库会话依赖
    def get_db():
        with Session(db_engine) as db:
            yield db

    def apply_runtime_llm_provider(config: dict[str, Any]) -> None:
        from .llm.provider import LLMProvider

        runtime_provider = LLMProvider(runtime_config=config)
        pipeline.llm = runtime_provider
        pipeline.router.llm = runtime_provider
        pipeline.fast_reply.llm = runtime_provider
        pipeline.negotiation.llm = runtime_provider
        settings.llm_active_provider = str(config.get("provider_key") or "custom")
        settings.llm_api_key = str(config.get("api_key") or "")
        settings.llm_base_url = str(config.get("base_url") or "")
        settings.llm_model_fast = str(config.get("model_fast") or "")
        settings.llm_model_deep = str(config.get("model_deep") or "")

    def format_llm_validation_error(
        *,
        provider_key: str,
        track: str,
        model_name: str,
        exc: Exception,
    ) -> str:
        raw = str(exc)
        lowered = raw.lower()
        provider_label = {
            "dashscope": "通义千问",
            "deepseek": "DeepSeek",
            "zhipu": "智谱",
            "minimax": "MiniMax",
            "doubao": "豆包",
            "moonshot": "Kimi",
            "custom": "自定义模型",
        }.get(provider_key, provider_key or "当前模型厂商")

        if "1113" in lowered or "余额不足" in raw or "无可用资源包" in raw:
            return (
                f"{track} 模型校验失败：{provider_label} 接口已响应，但当前账户余额不足或没有可用资源包。"
                f"请到 {provider_label} 控制台充值或开通资源包后，再校验模型「{model_name}」。"
            )
        if "insufficient_quota" in lowered:
            return (
                f"{track} 模型校验失败：{provider_label} 当前额度不足，请补充配额后再校验模型「{model_name}」。"
            )
        if "401" in lowered or "invalid api key" in lowered or "authentication" in lowered:
            return (
                f"{track} 模型校验失败：API Key 无效或未开通 {provider_label} 权限，请重新检查密钥。"
            )
        if "404" in lowered or "notfound" in lowered or "not found" in lowered:
            return (
                f"{track} 模型校验失败：模型「{model_name}」不存在，或当前账户没有该模型权限。"
            )
        if "empty content" in lowered or "reasoning_only=true" in lowered:
            return (
                f"{track} 模型校验失败：模型「{model_name}」没有返回可发送给买家的正文内容。"
                "当前响应只有思考过程或空内容，请更换为兼容的非 reasoning 模型后再保存。"
            )
        if "429" in lowered:
            return (
                f"{track} 模型校验失败：{provider_label} 当前触发限流或额度限制，请稍后重试。原始错误：{raw}"
            )
        return f"{track} 模型校验失败：{raw}"

    async def validate_runtime_llm_provider(config: dict[str, Any]) -> dict[str, Any]:
        from .llm.provider import LLMProvider

        provider = LLMProvider(runtime_config=config)
        probe_prompt = [{"role": "user", "content": "请回复：ok"}]
        checks: list[dict[str, Any]] = []
        tested: set[str] = set()

        async def _check(track: str) -> None:
            model_name = str(config.get(f"model_{track}") or "").strip()
            if not model_name or model_name in tested:
                return
            tested.add(model_name)
            try:
                reply = await asyncio.wait_for(
                    provider.chat(probe_prompt, track=track, max_tokens=64, temperature=0),
                    timeout=30,
                )
                preview = str(reply).strip()
                if not preview:
                    raise RuntimeError(f"LLM returned empty content (model={model_name})")
                checks.append(
                    {
                        "track": track,
                        "model": model_name,
                        "status": "ok",
                        "preview": preview[:40],
                    }
                )
            except Exception as exc:
                raise HTTPException(
                    status_code=400,
                    detail=format_llm_validation_error(
                        provider_key=str(config.get("provider_key") or ""),
                        track=track,
                        model_name=model_name,
                        exc=exc,
                    ),
                ) from exc

        await _check("fast")
        await _check("deep")
        return {
            "message": "模型校验通过",
            "provider_key": config.get("provider_key"),
            "checks": checks,
        }

    from .mobile_pairing_api import register_mobile_routes

    register_mobile_routes(app, get_db, verify_token)

    # ========== 健康检查 ==========

    @app.get("/health", response_model=dict)
    async def health_check():
        """健康检查"""
        from .cloudflare_tunnel import get_tunnel_status
        cf = get_tunnel_status()
        return {
            "status": "ok",
            "version": "2.0.0",
            "timestamp": datetime.now(timezone.utc).isoformat(),
            "cloudflare_tunnel": cf if cf.get("running") or cf.get("url") else None,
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
                    "negotiation_strategy": a.negotiation_strategy,  # 保留字段兼容前端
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
        if request.nickname is not None:
            account.nickname = request.nickname

        # negotiation_strategy 仅用于 DB 存储， 不影响运行时行为
        if request.negotiation_strategy:
            account.negotiation_strategy = request.negotiation_strategy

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
        keys = []
        for part in cookie.split("; "):
            if "=" in part:
                keys.append(part.split("=", 1)[0])
        required = ["unb", "cookie2", "_m_h5_tk"]
        missing = [key for key in required if key not in keys]
        has_login = not missing
        return {
            "browser_available": True,
            "logged_in": has_login,
            "present_keys": [key for key in required if key in keys],
            "missing_keys": missing,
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
            # 只在账号未连接时重启，避免打断正常运行的 WS 连接触发风控
            try:
                slot = account_manager.get_slot(str(existing.id))
            except RuntimeError:
                slot = None
            if not slot or not slot.connected:
                _request_account_start(account_manager, existing)
            else:
                logger.info(f"Account {existing.id} already connected, cookie updated without restart")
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
        _request_account_start(account_manager, account)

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
        account_ids = {m.account_id for m in messages if m.account_id}
        account_map = {
            account.id: account
            for account in (
                db.query(Account).filter(Account.id.in_(account_ids)).all() if account_ids else []
            )
        }
        customer_map = {
            (customer.account_id, customer.xianyu_user_id): customer
            for customer in (
                db.query(Customer).filter(Customer.account_id.in_(account_ids)).all()
                if account_ids
                else []
            )
        }
        serialized_messages = []
        for message in messages:
            account = account_map.get(message.account_id)
            customer = customer_map.get((message.account_id, message.peer_user_id))
            peer_name = _peer_display_name(customer.nickname if customer else None, message.peer_user_id)
            segment = _segment_badges_for_customer(customer) if customer else None
            serialized_messages.append(
                {
                    "id": message.id,
                    "account_id": message.account_id,
                    "account_nickname": account.nickname if account else None,
                    "conversation_id": message.conversation_id,
                    "peer_user_id": message.peer_user_id,
                    "peer_nickname": customer.nickname if customer else None,
                    "peer_display_name": peer_name,
                    "direction": message.direction,
                    "content": message.content,
                    "sender_type": message.sender_type,
                    "sender_display_name": _sender_display_name(
                        direction=message.direction,
                        sender_type=message.sender_type,
                        account=account,
                        peer_name=peer_name,
                    ),
                    "intent": message.intent,
                    "processing_track": message.processing_track,
                    "item_id": message.item_id,
                    "customer_segment": segment,
                    "customer_level": segment["level"] if segment else None,
                    "customer_tags": segment["all_tags"] if segment else [],
                    "purchase_count": segment["purchase_count"] if segment else 0,
                    "total_spent": segment["total_spent"] if segment else 0.0,
                    "created_at": message.created_at.isoformat() if message.created_at else None,
                }
            )

        return {
            "total": len(messages),
            "messages": serialized_messages,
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
            pause_state = await pipeline.handle_manual_message(
                request.account_id,
                XianyuMessage(
                    conversation_id=request.conversation_id,
                    peer_user_id=request.peer_user_id,
                    content=request.content,
                ),
            )

            return {
                "message": "消息发送成功",
                "ai_paused_until": pause_state["pause_until"],
            }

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
        account = db.query(Account).filter_by(id=account_id).first()
        customer_map = {
            customer.xianyu_user_id: customer
            for customer in db.query(Customer).filter_by(account_id=account_id).all()
        }

        # 按会话分组
        conversations = {}
        for msg in messages:
            customer = customer_map.get(msg.peer_user_id)
            peer_name = _peer_display_name(customer.nickname if customer else None, msg.peer_user_id)
            segment = _segment_badges_for_customer(customer) if customer else None
            if msg.conversation_id not in conversations:
                conversations[msg.conversation_id] = {
                    "conversation_id": msg.conversation_id,
                    "peer_user_id": msg.peer_user_id,
                    "peer_nickname": customer.nickname if customer else None,
                    "peer_display_name": peer_name,
                    "account_nickname": account.nickname if account else None,
                    "last_message": msg.content,
                    "last_message_at": msg.created_at.isoformat() if msg.created_at else None,
                    "message_count": 0,
                    "customer_segment": segment,
                    "customer_level": segment["level"] if segment else None,
                    "customer_tags": segment["all_tags"] if segment else [],
                    "purchase_count": segment["purchase_count"] if segment else 0,
                    "total_spent": segment["total_spent"] if segment else 0.0,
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
                    "account_label": _account_display_name(
                        db.query(Account).filter_by(id=p.account_id).first()
                    ),
                    "item_id": p.item_id,
                    "title": p.title,
                    "price": p.price,
                    "original_price": p.original_price,
                    "cost_price": p.cost_price,
                    "description": p.description,
                    "category": p.category,
                    "knowledge": p.knowledge,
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

    @app.post("/api/products/{product_id}/remote-action")
    async def execute_remote_product_action_api(
        product_id: str,
        request: ProductRemoteActionRequest,
        db: Session = Depends(get_db),
        _: bool = Depends(verify_token),
    ):
        """立即对闲鱼卖家后台执行真实上/下架/擦亮。"""
        normalized_action = str(request.action or "").strip().lower()
        if normalized_action not in REMOTE_PRODUCT_ACTIONS:
            raise HTTPException(status_code=400, detail="仅支持 up/down/polish 远程操作")

        product = db.query(Product).filter_by(id=product_id).first()
        if not product:
            raise HTTPException(status_code=404, detail="商品不存在")
        if not product.item_id:
            raise HTTPException(status_code=400, detail="当前商品缺少 item_id，无法远程操作")

        account = db.query(Account).filter_by(id=product.account_id).first()
        if not account:
            raise HTTPException(status_code=400, detail="商品关联账号不存在，无法远程操作")

        try:
            remote_result = await app.state.remote_product_executor(
                raw_cookie=account.get_raw_cookie(),
                item_id=product.item_id,
                action=normalized_action,
                title=product.title,
            )
            product.status = "active" if normalized_action == "up" else "removed"
            db.commit()
            return {
                "message": "已执行闲鱼远程商品操作",
                "product_id": product.id,
                "item_id": product.item_id,
                "action": normalized_action,
                "status": product.status,
                "result": remote_result,
            }
        except ValueError as exc:
            raise HTTPException(status_code=400, detail=str(exc)) from exc
        except Exception as exc:
            logger.exception("Remote product action failed: product={} action={}", product_id, normalized_action)
            raise HTTPException(status_code=500, detail=str(exc)) from exc

    @app.post("/api/products/{product_id}/schedule")
    async def create_product_schedule_api(
        product_id: str,
        request: ProductScheduleRequest,
        db: Session = Depends(get_db),
        _: bool = Depends(verify_token),
    ):
        """创建商品远程操作定时任务。"""
        normalized_action = str(request.action or "").strip().lower()
        if normalized_action not in REMOTE_PRODUCT_ACTIONS:
            raise HTTPException(status_code=400, detail="定时任务当前仅支持 up/down")

        product = db.query(Product).filter_by(id=product_id).first()
        if not product:
            raise HTTPException(status_code=404, detail="商品不存在")
        if not product.item_id:
            raise HTTPException(status_code=400, detail="当前商品缺少 item_id，无法创建定时远程任务")

        execute_at = normalize_execute_at(request.execute_at)
        if execute_at <= datetime.now(timezone.utc):
            raise HTTPException(status_code=400, detail="定时执行时间必须晚于当前时间")

        try:
            task = create_product_schedule_task(
                db,
                product=product,
                action=normalized_action,
                execute_at=execute_at,
            )
            return {
                "message": "已创建商品远程定时任务",
                "task": serialize_product_schedule_task(task),
            }
        except ValueError as exc:
            raise HTTPException(status_code=400, detail=str(exc)) from exc

    @app.get("/api/products/schedules")
    async def list_product_schedule_tasks_api(
        product_id: str | None = None,
        account_id: str | None = None,
        status: str | None = None,
        db: Session = Depends(get_db),
        _: bool = Depends(verify_token),
    ):
        """查询商品远程操作定时任务。"""
        query = db.query(ProductScheduleTask)
        if product_id:
            query = query.filter_by(product_id=product_id)
        if account_id:
            query = query.filter_by(account_id=account_id)
        if status:
            query = query.filter_by(status=status)

        tasks = (
            query.order_by(
                ProductScheduleTask.execute_at.asc(),
                ProductScheduleTask.created_at.desc(),
            )
            .limit(200)
            .all()
        )

        product_map = {
            product.id: product
            for product in db.query(Product).filter(Product.id.in_([task.product_id for task in tasks])).all()
        } if tasks else {}
        account_map = {
            account.id: account
            for account in db.query(Account).filter(Account.id.in_([task.account_id for task in tasks])).all()
        } if tasks else {}

        return {
            "total": len(tasks),
            "tasks": [
                {
                    **serialize_product_schedule_task(task),
                    "product_title": (product_map.get(task.product_id).title if product_map.get(task.product_id) else ""),
                    "account_label": _account_display_name(account_map.get(task.account_id)),
                }
                for task in tasks
            ],
        }

    @app.delete("/api/products/schedules/{task_id}")
    async def cancel_product_schedule_task_api(
        task_id: str,
        db: Session = Depends(get_db),
        _: bool = Depends(verify_token),
    ):
        """取消待执行的商品远程操作定时任务。"""
        try:
            task = cancel_product_schedule_task(db, task_id)
            return {
                "message": "已取消商品远程定时任务",
                "task": serialize_product_schedule_task(task),
            }
        except ValueError as exc:
            detail = str(exc)
            status_code = 404 if "not found" in detail else 409
            raise HTTPException(status_code=status_code, detail=detail) from exc

    @app.get("/api/products/batch/template")
    async def download_product_batch_template_api(
        db: Session = Depends(get_db),
        _: bool = Depends(verify_token),
    ):
        """下载批量商品操作模板"""
        accounts = (
            db.query(Account)
            .order_by(Account.updated_at.desc(), Account.created_at.desc())
            .all()
        )
        workbook_bytes = build_product_batch_template(accounts)
        return StreamingResponse(
            BytesIO(workbook_bytes),
            media_type="application/vnd.openxmlformats-officedocument.spreadsheetml.sheet",
            headers={
                "Content-Disposition": 'attachment; filename="xianyu-product-batch-template.xlsx"'
            },
        )

    @app.post("/api/products/batch/preview")
    async def preview_product_batch_api(
        request: ProductBatchPreviewRequest,
        db: Session = Depends(get_db),
        _: bool = Depends(verify_token),
    ):
        """预览批量商品操作"""
        try:
            file_bytes = decode_base64_file(request.content_base64)
            result = preview_product_batch(file_bytes, db)
            return {"message": "批量商品预览完成", **result}
        except ValueError as exc:
            raise HTTPException(status_code=400, detail=str(exc)) from exc
        except Exception as exc:
            logger.exception("Product batch preview failed")
            raise HTTPException(status_code=500, detail=str(exc)) from exc

    @app.post("/api/products/batch/execute")
    async def execute_product_batch_api(
        request: ProductBatchExecuteRequest,
        db: Session = Depends(get_db),
        _: bool = Depends(verify_token),
    ):
        """执行批量商品操作"""
        if not request.rows:
            raise HTTPException(status_code=400, detail="没有可执行的批量商品操作")

        try:
            execution_mode = str(request.execution_mode or "local").strip().lower()
            if execution_mode == "local":
                result = execute_product_batch(request.rows, db)
            elif execution_mode == "remote_now":
                result = await execute_remote_batch_operations(
                    rows=request.rows,
                    db=db,
                    remote_executor=app.state.remote_product_executor,
                )
            elif execution_mode == "schedule":
                if not request.scheduled_at:
                    raise HTTPException(status_code=400, detail="定时批量执行需要 scheduled_at")
                execute_at = normalize_execute_at(request.scheduled_at)
                if execute_at <= datetime.now(timezone.utc):
                    raise HTTPException(status_code=400, detail="定时执行时间必须晚于当前时间")
                result = schedule_remote_batch_operations(
                    rows=request.rows,
                    db=db,
                    execute_at=execute_at,
                )
            else:
                raise HTTPException(status_code=400, detail="execution_mode 仅支持 local/remote_now/schedule")
            logger.info(
                "Product batch execute: mode={} total={} success={} failed={} skipped={}",
                execution_mode,
                result["total_rows"],
                result["success_rows"],
                result["failed_rows"],
                result["skipped_rows"],
            )
            return {"message": "批量商品操作执行完成", **result}
        except HTTPException:
            raise
        except ValueError as exc:
            raise HTTPException(status_code=400, detail=str(exc)) from exc
        except Exception as exc:
            logger.exception("Product batch execute failed")
            raise HTTPException(status_code=500, detail=str(exc)) from exc

    @app.get("/api/customers")
    async def list_customers(
        account_id: str,
        db: Session = Depends(get_db),
        _: bool = Depends(verify_token),
    ):
        """获取客户列表"""
        customers = (
            db.query(Customer)
            .filter_by(account_id=account_id)
            .order_by(Customer.last_message_at.desc(), Customer.created_at.desc())
            .all()
        )

        return {
            "total": len(customers),
            "customers": [_serialize_customer(c) for c in customers],
        }

    @app.post("/api/customers/backfill-nicknames")
    async def backfill_customer_nicknames(
        account_id: str,
        fetch_num: int = Query(200, ge=20, le=500),
        db: Session = Depends(get_db),
        _: bool = Depends(verify_token),
    ):
        """回填历史客户昵称，尽量把旧会话里的兜底名替换成真实昵称。"""
        try:
            result = await account_manager.backfill_customer_nicknames(
                account_id,
                db,
                fetch_num=fetch_num,
            )
        except RuntimeError as exc:
            raise HTTPException(status_code=400, detail=str(exc)) from exc
        except Exception as exc:
            raise HTTPException(status_code=500, detail=f"昵称回填失败: {exc}") from exc

        return {
            **result,
            "message": (
                f"已回填 {result['updated_customers']} 个客户昵称，"
                f"仍有 {result['unresolved_customers']} 个客户待补全"
            ),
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
            .filter_by(account_id=customer.account_id, peer_user_id=customer.xianyu_user_id)
            .order_by(Message.created_at.desc())
            .limit(20)
            .all()
        )
        recent_transactions = (
            db.query(CustomerTransaction)
            .filter_by(customer_id=customer.id)
            .order_by(CustomerTransaction.occurred_at.desc(), CustomerTransaction.created_at.desc())
            .limit(10)
            .all()
        )

        return {
            **_serialize_customer(
                customer,
                recent_transactions=[_serialize_transaction(record) for record in recent_transactions],
            ),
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
            customer.tags = _dump_customer_tags(request.tags)
        if request.notes is not None:
            customer.notes = request.notes

        db.commit()
        logger.info(
            "Customer profile updated: customer_id={} account_id={} tags={} notes_len={}",
            customer.id,
            customer.account_id,
            _load_customer_tags(customer.tags),
            len(customer.notes or ""),
        )

        return {"message": "客户更新成功"}

    @app.get("/api/customers/{customer_id}/transactions")
    async def list_customer_transactions(
        customer_id: str,
        limit: int = Query(20, ge=1, le=100),
        db: Session = Depends(get_db),
        _: bool = Depends(verify_token),
    ):
        """获取客户成交回流记录。"""
        customer = db.query(Customer).filter_by(id=customer_id).first()
        if not customer:
            raise HTTPException(status_code=404, detail="客户不存在")

        records = (
            db.query(CustomerTransaction)
            .filter_by(customer_id=customer_id)
            .order_by(CustomerTransaction.occurred_at.desc(), CustomerTransaction.created_at.desc())
            .limit(limit)
            .all()
        )
        return {
            "total": len(records),
            "transactions": [_serialize_transaction(record) for record in records],
            "segment": _segment_badges_for_customer(customer),
        }

    @app.post("/api/customers/{customer_id}/transactions")
    async def create_customer_transaction(
        customer_id: str,
        request: RecordCustomerTransactionRequest,
        db: Session = Depends(get_db),
        _: bool = Depends(verify_token),
    ):
        """录入客户成交回流，更新成交次数和累计金额。"""
        if request.amount <= 0:
            raise HTTPException(status_code=400, detail="成交金额必须大于 0")

        customer = db.query(Customer).filter_by(id=customer_id).first()
        if not customer:
            raise HTTPException(status_code=404, detail="客户不存在")

        from .pipeline.memory import MemoryHandler

        memory = getattr(pipeline, "memory", None) or MemoryHandler(db_engine)
        result = await memory.record_customer_transaction(
            customer_id=customer_id,
            amount=request.amount,
            conversation_id=request.conversation_id,
            item_id=request.item_id,
            note=request.note,
            occurred_at=request.occurred_at,
            source=request.source or "manual_panel",
        )
        db.refresh(customer)

        return {
            "message": "成交回流已记录",
            "transaction": result,
            "segment": _segment_badges_for_customer(customer),
            "customer": _serialize_customer(customer),
        }

    # ========== 议价控制 ========== 

    @app.post("/api/negotiation/classify")
    async def classify_bargain_intent(
        request: NegotiationClassifyRequest,
        _: bool = Depends(verify_token),
    ):
        """判断消息是否属于砍价意图。"""
        result = pipeline.bargain_classifier.classify(
            request.message_text,
            conversation_history=request.conversation_history,
            current_round=request.current_round,
        )
        return {
            "is_bargain": result.is_bargain,
            "bargain_type": result.bargain_type,
            "confidence": result.confidence,
            "buyer_offer_price": result.buyer_offer_price,
            "reason": result.reason,
        }

    @app.get("/api/negotiation/rules")
    async def get_negotiation_rules(
        _: bool = Depends(verify_token),
    ):
        """读取议价规则配置。"""
        payload = await pipeline.memory.get_negotiation_rules()
        _, warnings = _validate_negotiation_payload(payload)
        return {
            **payload,
            "ui_warnings": warnings,
        }

    @app.put("/api/negotiation/rules")
    async def update_negotiation_rules(
        body: dict[str, Any],
        _: bool = Depends(verify_token),
    ):
        """更新议价规则配置。"""
        config = NegotiationRulesConfig.from_dict(body)
        payload = config.to_dict()
        errors, warnings = _validate_negotiation_payload(payload)
        if errors:
            raise HTTPException(status_code=400, detail="；".join(errors))
        saved = await pipeline.memory.save_negotiation_rules(payload)
        return {
            **saved,
            "ui_warnings": warnings,
        }

    @app.get("/api/negotiation/rounds/{conversation_id}")
    async def get_negotiation_rounds(
        conversation_id: str,
        account_id: str,
        product_id: str | None = None,
        limit: int = Query(20, ge=1, le=100),
        _: bool = Depends(verify_token),
    ):
        """查询会话的议价轮次记录。"""
        rounds = await pipeline.memory.list_negotiation_rounds(
            account_id=account_id,
            conversation_id=conversation_id,
            product_id=product_id,
            limit=limit,
        )
        return {
            "total": len(rounds),
            "rounds": [
                {
                    **item,
                    "created_at": item["created_at"].isoformat() if item.get("created_at") else None,
                }
                for item in rounds
            ],
        }

    @app.post("/api/orchestrator/analyze")
    async def analyze_message(
        request: AnalyzeMessageRequest,
        _: bool = Depends(verify_token),
    ):
        """提供当前 bridge 内部统一分析结果，作为未来 Skill 接入点。"""
        message = XianyuMessage(
            conversation_id=request.conversation_id,
            peer_user_id=request.peer_user_id,
            content=request.content,
            message_id=request.message_id,
            created_at=request.created_at,
            item_id=request.item_id,
        )
        return await pipeline.analyze_message(request.account_id, message)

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

    # ========== 回复模式 ==========

    @app.get("/api/settings/strategy")
    async def get_strategy(
        account_id: str,
        db: Session = Depends(get_db),
        _: bool = Depends(verify_token),
    ):
        """获取回复模式"""
        account = db.query(Account).filter_by(id=account_id).first()
        if not account:
            raise HTTPException(status_code=404, detail="账号不存在")

        return {
            "account_id": account_id,
            "auto_mode": account.auto_mode,
        }

    @app.post("/api/settings/strategy")
    async def set_strategy(
        request: SetStrategyRequest,
        db: Session = Depends(get_db),
        _: bool = Depends(verify_token),
    ):
        """设置回复模式"""
        account = db.query(Account).filter_by(id=request.account_id).first()
        if not account:
            raise HTTPException(status_code=404, detail="账号不存在")

        if request.auto_mode:
            if request.auto_mode not in ("auto", "semi", "manual"):
                raise HTTPException(status_code=400, detail="无效的回复模式")
            account.auto_mode = request.auto_mode

        db.commit()
        logger.info(f"Updated mode: {request.account_id} -> auto_mode={account.auto_mode}")
        return {"message": "模式设置成功"}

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
            pause_state = await pipeline.handle_manual_message(
                event.account_id,
                XianyuMessage(
                    conversation_id=conversation_id,
                    peer_user_id=peer_user_id,
                    content=content,
                ),
            )

            # 标记事件已完成
            event.status = "done"
            event.processed_at = datetime.now(timezone.utc)
            db.commit()

            return {
                "message": "回复发送成功",
                "ai_paused_until": pause_state["pause_until"],
            }

        except Exception as e:
            raise HTTPException(status_code=500, detail=f"发送失败：{e}")

    # ========== LLM 配置 ==========

    @app.get("/api/settings/llm/catalog")
    async def get_llm_catalog(
        _: bool = Depends(verify_token),
    ):
        return {
            "providers": get_llm_provider_catalog(),
        }

    @app.get("/api/settings/llm")
    async def get_llm_settings(
        db: Session = Depends(get_db),
        _: bool = Depends(verify_token),
    ):
        """获取当前 LLM 配置，交付版默认返回空配置，不回落环境变量。"""
        config = read_llm_runtime_config(db, include_secret=False)
        response = _llm_settings_response(config)
        response["catalog"] = {"providers": get_llm_provider_catalog()}
        return response

    @app.get("/api/settings/llm/secret")
    async def get_llm_secret(
        db: Session = Depends(get_db),
        _: bool = Depends(verify_token),
    ):
        config = read_llm_runtime_config(db, include_secret=True)
        return {
            "has_api_key": bool(config.get("api_key")),
            "api_key": config.get("api_key", ""),
            "api_key_masked": config.get("api_key_masked", ""),
        }

    @app.post("/api/settings/llm/validate")
    async def validate_llm_settings(
        body: dict[str, Any],
        db: Session = Depends(get_db),
        _: bool = Depends(verify_token),
    ):
        existing = read_llm_runtime_config(db, include_secret=True)
        try:
            payload = normalize_llm_runtime_config(body, existing_config=existing)
        except ValueError as exc:
            raise HTTPException(status_code=400, detail=str(exc)) from exc
        return await validate_runtime_llm_provider(payload)

    @app.post("/api/settings/llm")
    async def update_llm_settings(
        body: dict[str, Any],
        db: Session = Depends(get_db),
        _: bool = Depends(verify_token),
    ):
        """保存 LLM 配置。默认校验，skip_validation=true 时跳过校验直接保存。"""
        existing = read_llm_runtime_config(db, include_secret=True)
        try:
            payload = normalize_llm_runtime_config(body, existing_config=existing)
        except ValueError as exc:
            raise HTTPException(status_code=400, detail=str(exc)) from exc

        validation = None
        if body.get("skip_validation"):
            validation = {"skipped": True}
        else:
            validation = await validate_runtime_llm_provider(payload)
        save_llm_runtime_config(db, payload)
        apply_runtime_llm_provider(payload)

        return {
            "message": "模型配置已保存并生效",
            "provider_key": payload.get("provider_key"),
            "model_fast": payload.get("model_fast"),
            "model_deep": payload.get("model_deep"),
            "validation": validation,
        }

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

    # ========== 商品同步 ==========

    def _sync_products_sync(account_id: str | None = None, raw_cookie: str | None = None):
        from .product_sync import sync_from_browser_sync
        return sync_from_browser_sync(account_id=account_id, raw_cookie=raw_cookie)

    @app.post("/api/products/sync")
    async def sync_products(
        account_id: str | None = None,
        db: Session = Depends(get_db),
        _: bool = Depends(verify_token),
    ):
        """从闲鱼店铺页面同步商品到数据库"""
        import asyncio
        from concurrent.futures import ThreadPoolExecutor
        from functools import partial

        account = None
        if account_id:
            account = db.query(Account).filter_by(id=account_id).first()
            if not account:
                raise HTTPException(status_code=404, detail="账号不存在")
        else:
            account = (
                db.query(Account)
                .filter(Account.status == "active")
                .order_by(Account.updated_at.desc(), Account.created_at.desc())
                .first()
            ) or (
                db.query(Account)
                .order_by(Account.updated_at.desc(), Account.created_at.desc())
                .first()
            )
            if not account:
                raise HTTPException(status_code=400, detail="当前没有可同步的闲鱼账号")

        try:
            loop = asyncio.get_event_loop()
            result = await loop.run_in_executor(
                ThreadPoolExecutor(max_workers=1),
                partial(
                    _sync_products_sync,
                    str(account.id),
                    account.get_raw_cookie(),
                ),
            )
            if "error" in result:
                logger.error(f"Product sync failed: {result['error']}")
                raise HTTPException(status_code=500, detail=result["error"])
            logger.info(
                "Product sync: account={} source={} added={} updated={}",
                account.id,
                result.get("source", "unknown"),
                result.get("added", 0),
                result.get("updated", 0),
            )
            return result
        except HTTPException:
            raise
        except Exception as e:
            logger.error(f"Product sync error: {e}")
            raise HTTPException(status_code=500, detail=str(e))

    return app


# 全局数据库引擎（用于 create_message）
db_engine = None

def set_db_engine(engine):
    """设置全局数据库引擎"""
    global db_engine
    db_engine = engine
