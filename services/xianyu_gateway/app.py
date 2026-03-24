"""Internal sidecar service for Goofish real-time connectivity."""
from __future__ import annotations

from typing import Optional

from fastapi import Depends, FastAPI, Header, HTTPException
from pydantic import BaseModel

from backend.settings import GATEWAY_TOKEN
from services.xianyu_gateway.manager import get_gateway_manager


app = FastAPI(
    title="Xianyu Gateway",
    description="Internal sidecar for live Goofish connectivity",
    version="0.1.0",
    docs_url="/docs",
    redoc_url="/redoc",
)


def verify_gateway_token(x_gateway_token: Optional[str] = Header(default=None)) -> None:
    if not GATEWAY_TOKEN:
        raise HTTPException(status_code=500, detail="闲鱼网关未配置访问令牌")
    if x_gateway_token != GATEWAY_TOKEN:
        raise HTTPException(status_code=401, detail="闲鱼网关访问未授权")


class ConnectPayload(BaseModel):
    account_id: str
    raw_cookie: str
    xianyu_id: Optional[str] = None
    nickname: Optional[str] = None
    auto_start_live: bool = False


class SyncPayload(BaseModel):
    fetch_sessions: int = 8
    messages_per_session: int = 20


class SendPayload(BaseModel):
    conversation_id: str
    peer_user_id: str
    content: str


@app.get("/health")
async def health() -> dict:
    return {"status": "healthy", "service": "xianyu-gateway"}


@app.post("/internal/connect", dependencies=[Depends(verify_gateway_token)])
async def connect(payload: ConnectPayload) -> dict:
    return await get_gateway_manager().connect_account(
        account_id=payload.account_id,
        raw_cookie=payload.raw_cookie,
        xianyu_id=payload.xianyu_id,
        nickname=payload.nickname,
        auto_start_live=payload.auto_start_live,
    )


@app.get("/internal/status/{account_id}", dependencies=[Depends(verify_gateway_token)])
async def status(account_id: str) -> dict:
    return await get_gateway_manager().get_status(account_id)


@app.post("/internal/sync/{account_id}", dependencies=[Depends(verify_gateway_token)])
async def sync(account_id: str, payload: SyncPayload) -> dict:
    return await get_gateway_manager().sync_recent(
        account_id,
        fetch_sessions=max(1, min(payload.fetch_sessions, 30)),
        messages_per_session=max(1, min(payload.messages_per_session, 50)),
    )


@app.post("/internal/send/{account_id}", dependencies=[Depends(verify_gateway_token)])
async def send(account_id: str, payload: SendPayload) -> dict:
    return await get_gateway_manager().send_message(
        account_id=account_id,
        conversation_id=payload.conversation_id,
        peer_user_id=payload.peer_user_id,
        content=payload.content,
    )


@app.post("/internal/live/{account_id}/start", dependencies=[Depends(verify_gateway_token)])
async def start_live(account_id: str) -> dict:
    return await get_gateway_manager().start_live(account_id)


@app.post("/internal/live/{account_id}/stop", dependencies=[Depends(verify_gateway_token)])
async def stop_live(account_id: str) -> dict:
    return await get_gateway_manager().stop_live(account_id)


if __name__ == "__main__":
    import uvicorn

    uvicorn.run(app, host="0.0.0.0", port=13003, log_level="info")
