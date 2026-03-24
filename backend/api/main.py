"""闲鱼 AI 客服系统 - FastAPI 主入口."""

from fastapi import FastAPI, WebSocket
from fastapi.responses import JSONResponse
from fastapi.middleware.cors import CORSMiddleware
from loguru import logger
from pathlib import Path
import sys
import uuid

from backend.api.auth_utils import decode_token, extract_bearer_token
from backend.settings import REQUIRE_AUTH, parse_cors_origins

PROJECT_ROOT = Path(__file__).resolve().parents[2]
if str(PROJECT_ROOT) not in sys.path:
    sys.path.insert(0, str(PROJECT_ROOT))

# 导入路由
from backend.api.routes import (
    account,
    auth,
    browser_agent,
    config,
    copilot,
    customer,
    marketing,
    message,
    procurement,
    product,
    shipping,
    stats,
    template,
    workflow,
)

# 导入 WebSocket
from backend.websocket.handler import websocket_handler

# 创建 FastAPI 应用
app = FastAPI(
    title="闲鱼 AI 客服系统 API",
    description="为移动端 App 提供数据接口和实时推送",
    version="1.0.0",
    docs_url="/docs",
    redoc_url="/redoc"
)

# 配置 CORS
app.add_middleware(
    CORSMiddleware,
    allow_origins=parse_cors_origins(),
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)


@app.middleware("http")
async def auth_middleware(request, call_next):
    if request.method == "OPTIONS":
        return await call_next(request)

    if not REQUIRE_AUTH:
        return await call_next(request)

    path = request.url.path
    public_prefixes = (
        "/health",
        "/docs",
        "/redoc",
        "/openapi.json",
        "/api/v1/auth/login",
        "/api/v1/auth/register",
        "/",
    )
    if (
        path in public_prefixes
        or path.startswith("/docs/")
        or path.startswith("/redoc/")
        or path.startswith("/api/v1/browser-agents/agent/")
    ):
        return await call_next(request)

    if path.startswith("/api/") or path.startswith("/ws"):
        try:
            token = extract_bearer_token(request.headers.get("Authorization"))
            decode_token(token)
        except Exception as exc:
            detail = getattr(exc, "detail", "未认证")
            status_code = getattr(exc, "status_code", 401)
            return JSONResponse({"detail": detail}, status_code=status_code)

    return await call_next(request)

# 注册路由
app.include_router(auth.router, prefix="/api/v1/auth", tags=["认证"])
app.include_router(account.router, prefix="/api/v1/accounts", tags=["账号"])
app.include_router(browser_agent.router, prefix="/api/v1/browser-agents", tags=["浏览器执行器"])
app.include_router(message.router, prefix="/api/v1/messages", tags=["消息"])
app.include_router(product.router, prefix="/api/v1/products", tags=["商品"])
app.include_router(customer.router, prefix="/api/v1/customers", tags=["客户"])
app.include_router(stats.router, prefix="/api/v1/stats", tags=["统计"])
app.include_router(config.router, prefix="/api/v1/config", tags=["配置"])
app.include_router(template.router, prefix="/api/v1/templates", tags=["模板"])
app.include_router(copilot.router, prefix="/api/v1/copilot", tags=["商家 Copilot"])
app.include_router(workflow.router, prefix="/api/v1/workflows", tags=["工作流"])

# 新增路由
app.include_router(shipping.router, prefix="/api/v1/shipping", tags=["发货"])
app.include_router(marketing.router, prefix="/api/v1/marketing", tags=["营销"])
app.include_router(procurement.router, prefix="/api/v1/procurement", tags=["采购"])

# WebSocket 路由
@app.websocket("/ws")
async def websocket_endpoint(websocket: WebSocket):
    client_id = f"client_{uuid.uuid4().hex[:8]}"
    await websocket_handler(websocket, client_id)

@app.websocket("/ws/{user_id}")
async def websocket_endpoint_with_user(websocket: WebSocket, user_id: str):
    client_id = f"client_{uuid.uuid4().hex[:8]}"
    await websocket_handler(websocket, client_id, user_id)

@app.on_event("startup")
async def startup_event():
    auth.ensure_bootstrap_admin()
    logger.info("🚀 闲鱼 AI 客服系统 API 启动中...")

@app.on_event("shutdown")
async def shutdown_event():
    logger.info("👋 闲鱼 AI 客服系统 API 关闭中...")

@app.get("/")
async def root():
    return {
        "message": "闲鱼 AI 客服系统 API",
        "version": "1.0.0",
        "docs": "/docs",
        "websocket": "/ws"
    }

@app.get("/health")
async def health_check():
    return {"status": "healthy"}

if __name__ == "__main__":
    import uvicorn
    uvicorn.run(app, host="0.0.0.0", port=13000, log_level="info")
