"""
xianyu-bridge 主进程入口

启动顺序：
1. Settings.from_env()
2. init_db() → SQLite
3. AccountManager → 从 DB 加载账号
4. 每个 AccountSlot: Cookie 校验 → mtop_client 初始化 → ws_connection 连接
5. MessagePipeline 初始化
6. Cookie 定时检查（后台 asyncio task）
7. 启动所有账号 → uvicorn 服务器
"""
import asyncio
import signal
import sys
from pathlib import Path

from loguru import logger
from sqlalchemy import create_engine

from .config import get_settings
from .db import init_db
from sqlalchemy.orm import Session

from .llm.provider import LLMProvider
from .llm.runtime_config import read_llm_runtime_config
from .account_manager import AccountManager
from .pipeline import MessagePipeline
from .http_api import create_app
from .openziti_support import install_openziti_monkeypatch
from .cloudflare_tunnel import start_tunnel, stop_tunnel, wait_for_tunnel_url, get_tunnel_url


# 配置日志
logger.remove()
logger.add(
    sys.stdout,
    format="<green>{time:YYYY-MM-DD HH:mm:ss}</green> | <level>{level: <8}</level> | <cyan>{name}</cyan>:<cyan>{function}</cyan>:<cyan>{line}</cyan> - <level>{message}</level>",
    level="INFO",
)
logger.add(
    "./logs/bridge_{time:YYYY-MM-DD}.log",
    rotation="00:00",
    retention="30d",
    format="{time:YYYY-MM-DD HH:mm:ss} | {level: <8} | {name}:{function}:{line} - {message}",
    level="DEBUG",
)


async def cookie_check_loop(account_manager: AccountManager, interval_hours: int):
    """
    Cookie 健康检查循环

    Args:
        account_manager: 账号管理器
        interval_hours: 检查间隔（小时）
    """
    while True:
        try:
            logger.info("Running cookie health check...")
            # Use the private method - it's called internally by start_cookie_check
            # But we need to call it here directly since we're using a simple loop
            for slot in account_manager.get_all_slots():
                from .cookie_guard import CookieGuard
                guard = CookieGuard()
                health = await guard.validate_with_api(slot.raw_cookie)
                if health.status.value in ("expired", "invalid"):
                    logger.warning(f"Account {slot.account_id} cookie is {health.status.value}")
            logger.info("Cookie health check completed")
        except Exception as e:
            logger.error(f"Cookie check error: {e}")

        await asyncio.sleep(interval_hours * 3600)


async def main():
    """主函数"""
    # 1. 加载配置
    settings = get_settings()
    # 确保 DB 目录和 data目录存在
    db_dir = Path(settings.db_path).parent
    db_dir.mkdir(parents=True, exist_ok=True)
    logger.info(f"Database dir ensured: {db_dir}")


    logger.info("Starting xianyu-bridge v2.0...")
    logger.info(f"Database: {settings.db_path}")
    logger.info(f"LLM: {settings.llm_model_fast} (fast) / {settings.llm_model_deep} (deep)")

    # 2. 初始化数据库
    logger.info("Initializing database...")
    db_engine = init_db(settings.db_path)
    logger.info("Database initialized")

    # 3. 初始化 LLM
    logger.info("Initializing LLM provider...")
    with Session(db_engine) as db:
        runtime_llm_config = read_llm_runtime_config(db, include_secret=True)
    if runtime_llm_config.get("api_key"):
        llm = LLMProvider(runtime_config=runtime_llm_config)
        logger.info(
            "LLM runtime config loaded from database: {} / {}",
            runtime_llm_config.get("provider_key") or "custom",
            runtime_llm_config.get("model_fast") or "--",
        )
    else:
        llm = LLMProvider()
    logger.info("LLM provider initialized")

    # 4. 初始化账号管理器
    logger.info("Initializing account manager...")
    account_manager = AccountManager()
    logger.info("Account manager initialized")

    # 5. 初始化消息流水线
    logger.info("Initializing message pipeline...")
    pipeline = MessagePipeline(
        db_engine=db_engine,
        llm=llm,
        get_account_slot=account_manager.get_slot,
    )
    logger.info("Message pipeline initialized")

    # 设置消息回调
    account_manager.set_message_callback(pipeline.process)
    account_manager.set_self_message_callback(pipeline.handle_manual_message)

    # 6. 启动 Cookie 定时检查
    logger.info(f"Starting cookie check loop (interval: {settings.cookie_check_interval_hours}h)...")
    asyncio.create_task(
        cookie_check_loop(account_manager, settings.cookie_check_interval_hours)
    )

    # 7. 启动 HTTP API（先启动，不阻塞）
    logger.info(f"Starting HTTP API on {settings.bridge_host}:{settings.bridge_port}...")
    app = create_app(
        db_engine=db_engine,
        account_manager=account_manager,
        pipeline=pipeline,
    )
    product_scheduler = getattr(app.state, "product_scheduler", None)
    if product_scheduler:
        product_scheduler.start()

    # 8. 异步启动所有账号（不阻塞 HTTP API）
    async def _start_accounts_later():
        await asyncio.sleep(2)  # 等 HTTP API 就绪
        logger.info("Starting all accounts...")
        try:
            with Session(db_engine) as db:
                await account_manager.start_all(db)
            logger.info("All accounts started")
        except Exception as e:
            logger.error(f"Failed to start accounts: {e}")

    asyncio.create_task(_start_accounts_later())

    import uvicorn

    openziti_runtime = install_openziti_monkeypatch(settings)

    # Start Cloudflare Tunnel if enabled (replaces OpenZiti for cross-network access)
    if settings.cloudflare_tunnel_enabled:
        logger.info("Starting Cloudflare Tunnel...")
        start_tunnel(settings.bridge_port)
        tunnel_url = await wait_for_tunnel_url(timeout=30)
        if tunnel_url:
            logger.info("Cloudflare Tunnel ready: {}", tunnel_url)
            # Auto-set the public base URL so pairing uses the tunnel
            if not settings.bridge_public_base_url:
                settings.bridge_public_base_url = tunnel_url
                logger.info("Auto-configured bridge_public_base_url = {}", tunnel_url)
        else:
            logger.warning("Cloudflare Tunnel did not produce a URL within 30s")

    servers: list[uvicorn.Server] = []
    primary_config = uvicorn.Config(
        app,
        host=settings.bridge_host,
        port=settings.bridge_port,
        log_level="info",
        access_log=True,
    )
    servers.append(uvicorn.Server(primary_config))

    if not openziti_runtime["installed"] and openziti_runtime["enabled"]:
        logger.warning("OpenZiti listener was not started: {}", openziti_runtime["reason"])

    # 9. 优雅关闭
    def signal_handler(sig, frame):
        logger.info("Received shutdown signal, stopping...")
        asyncio.create_task(shutdown(account_manager, servers, product_scheduler))

    signal.signal(signal.SIGINT, signal_handler)
    signal.signal(signal.SIGTERM, signal_handler)

    # 启动服务器
    await asyncio.gather(*(server.serve() for server in servers))


async def shutdown(account_manager: AccountManager, servers, product_scheduler=None):
    """优雅关闭"""
    logger.info("Shutting down xianyu-bridge...")

    stop_tunnel()

    if product_scheduler:
        logger.info("Stopping product operation scheduler...")
        await product_scheduler.stop()

    # 停止所有账号
    logger.info("Stopping all accounts...")
    await account_manager.stop_all()
    logger.info("All accounts stopped")

    # 停止服务器
    logger.info("Stopping HTTP server...")
    for server in servers:
        server.should_exit = True

    logger.info("Shutdown complete")


if __name__ == "__main__":
    try:
        asyncio.run(main())
    except KeyboardInterrupt:
        logger.info("Received keyboard interrupt, exiting...")
    except Exception as e:
        logger.error(f"Fatal error: {e}")
        import traceback
        traceback.print_exc()
        sys.exit(1)
