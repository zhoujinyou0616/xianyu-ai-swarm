"""Local browser executor for merchant-operated Goofish sessions."""
from __future__ import annotations

import argparse
import asyncio
import contextlib
import json
import sys
import os
from dataclasses import dataclass
from datetime import datetime
from pathlib import Path
from typing import Any, Dict, Optional

# Fix Windows encoding issue for Unicode characters
if sys.platform == 'win32':
    import io
    sys.stdout = io.TextIOWrapper(sys.stdout.buffer, encoding='utf-8', errors='replace')
    sys.stderr = io.TextIOWrapper(sys.stderr.buffer, encoding='utf-8', errors='replace')
    os.environ['PYTHONIOENCODING'] = 'utf-8'

import aiohttp
from playwright.async_api import BrowserContext, Page, async_playwright

PROJECT_ROOT = Path(__file__).resolve().parents[2]
if str(PROJECT_ROOT) not in sys.path:
    sys.path.insert(0, str(PROJECT_ROOT))

from backend.xianyu.service import XianyuMTopClient, get_request_context


DEFAULT_TARGET_URL = "https://www.goofish.com/im"
GOOFISH_ORIGIN = "https://www.goofish.com"
GOOFISH_MTOP_BASE = "https://h5api.m.goofish.com"
STATE_ROOT = Path("data/browser-agent/state")
SCREENSHOT_ROOT = Path("data/browser-agent/screenshots")
PROFILE_ROOT = Path("data/browser-agent/profiles")


def utcnow_iso() -> str:
    return datetime.utcnow().isoformat()


@dataclass
class AgentState:
    api_base_url: str
    device_id: str
    agent_token: str


class BrowserAgentApi:
    def __init__(self, api_base_url: str, agent_token: Optional[str] = None) -> None:
        self.api_base_url = api_base_url.rstrip("/")
        self.agent_token = agent_token
        self.session: Optional[aiohttp.ClientSession] = None

    async def __aenter__(self) -> "BrowserAgentApi":
        self.session = aiohttp.ClientSession(timeout=aiohttp.ClientTimeout(total=20))
        return self

    async def __aexit__(self, exc_type, exc, tb) -> None:
        if self.session:
            await self.session.close()
            self.session = None

    def _headers(self) -> Dict[str, str]:
        headers = {"Content-Type": "application/json"}
        if self.agent_token:
            headers["X-Agent-Token"] = self.agent_token
        return headers

    async def _request(self, method: str, path: str, payload: Optional[Dict[str, Any]] = None) -> Dict[str, Any]:
        if not self.session:
            raise RuntimeError("session not initialized")
        url = f"{self.api_base_url.rstrip('/')}/api/v1/browser-agents{path}"
        async with self.session.request(method, url, json=payload, headers=self._headers()) as response:
            text = await response.text()
            try:
                data = json.loads(text) if text else {}
            except json.JSONDecodeError:
                data = {"detail": text}
            if response.status >= 400:
                raise RuntimeError(data.get("detail") or f"HTTP {response.status}")
            return data

    async def claim(self, *, pair_code: str, label: str, platform: str, app_version: str) -> Dict[str, Any]:
        return await self._request(
            "POST",
            "/agent/claim",
            {
                "pair_code": pair_code,
                "label": label,
                "platform": platform,
                "app_version": app_version,
                "capabilities": {
                    "open_goofish_im": True,
                    "check_login_state": True,
                    "capture_snapshot": True,
                    "navigate": True,
                    "sync_recent_messages": True,
                    "persistent_browser": True,
                },
            },
        )

    async def heartbeat(self, payload: Dict[str, Any]) -> Dict[str, Any]:
        return await self._request("POST", "/agent/heartbeat", payload)

    async def next_task(self) -> Optional[Dict[str, Any]]:
        result = await self._request("GET", "/agent/tasks/next")
        return result.get("task")

    async def complete_task(self, task_id: str, payload: Dict[str, Any]) -> Dict[str, Any]:
        return await self._request("POST", f"/agent/tasks/{task_id}/result", payload)

    async def sync_messages(self, payload: Dict[str, Any]) -> Dict[str, Any]:
        return await self._request("POST", "/agent/sync/messages", payload)


def _extract_session_id(session: Dict[str, Any]) -> Optional[str]:
    for path in (("session", "sessionId"), ("sessionId",), ("id",)):
        current: Any = session
        for key in path:
            if isinstance(current, dict) and key in current:
                current = current[key]
            else:
                current = None
                break
        if current not in (None, ""):
            return str(current)
    return None


def _extract_session_version(session: Dict[str, Any]) -> Optional[int]:
    for path in (("session", "version"), ("version",), ("lastMessage", "version")):
        current: Any = session
        for key in path:
            if isinstance(current, dict) and key in current:
                current = current[key]
            else:
                current = None
                break
        if current not in (None, ""):
            try:
                return int(str(current))
            except Exception:
                return None
    return None


def _collect_item_ids(payload: Any, bucket: set[str]) -> None:
    if payload is None:
        return
    if isinstance(payload, dict):
        for key, value in payload.items():
            if key in {"itemId", "item_id", "itemid"}:
                text = str(value).strip()
                if text and len(text) >= 8:
                    bucket.add(text)
            _collect_item_ids(value, bucket)
        return
    if isinstance(payload, list):
        for item in payload:
            _collect_item_ids(item, bucket)


class BrowserOperator:
    def __init__(self, device_id: str) -> None:
        self.device_id = device_id
        self.playwright = None
        self.context: Optional[BrowserContext] = None
        self.page: Optional[Page] = None
        self.browser_engine = "unknown"

    async def start(self) -> None:
        PROFILE_ROOT.mkdir(parents=True, exist_ok=True)
        self.playwright = await async_playwright().start()
        launch_error: Optional[Exception] = None
        launch_options = {
            "headless": False,
            "viewport": {"width": 1440, "height": 960},
            "args": ["--start-maximized"],
        }
        try:
            self.context = await self.playwright.chromium.launch_persistent_context(
                str(PROFILE_ROOT / self.device_id),
                channel="chrome",
                **launch_options,
            )
            self.browser_engine = "google-chrome"
        except Exception as exc:
            launch_error = exc
            self.context = await self.playwright.chromium.launch_persistent_context(
                str(PROFILE_ROOT / self.device_id),
                **launch_options,
            )
            self.browser_engine = "playwright-chromium"
        self.page = self.context.pages[0] if self.context.pages else await self.context.new_page()
        await self.page.goto(DEFAULT_TARGET_URL, wait_until="domcontentloaded")

    async def stop(self) -> None:
        if self.context:
            await self.context.close()
            self.context = None
        if self.playwright:
            await self.playwright.stop()
            self.playwright = None

    async def ensure_page(self) -> Page:
        if not self.page:
            if not self.context:
                raise RuntimeError("browser context not ready")
            self.page = self.context.pages[0] if self.context.pages else await self.context.new_page()
        return self.page

    async def current_state(self) -> Dict[str, Any]:
        page = await self.ensure_page()
        login_state = await self.detect_login_state()
        title = await page.title()
        return {
            "current_url": page.url,
            "page_title": title,
            "login_state": login_state,
        }

    async def detect_login_state(self) -> str:
        page = await self.ensure_page()
        body_text = ""
        try:
            body_text = await page.locator("body").inner_text(timeout=1500)
        except Exception:
            body_text = ""
        url = page.url.lower()
        if "login" in url or "扫码登录" in body_text or "立即登录" in body_text:
            return "login_required"
        if "goofish.com/im" in url or "闲鱼" in body_text:
            return "logged_in"
        return "unknown"

    async def open_goofish_im(self) -> Dict[str, Any]:
        page = await self.ensure_page()
        await page.goto(DEFAULT_TARGET_URL, wait_until="domcontentloaded")
        return await self.current_state()

    async def navigate(self, url: str) -> Dict[str, Any]:
        page = await self.ensure_page()
        await page.goto(url, wait_until="domcontentloaded")
        return await self.current_state()

    async def capture_snapshot(self) -> Dict[str, Any]:
        page = await self.ensure_page()
        SCREENSHOT_ROOT.mkdir(parents=True, exist_ok=True)
        path = SCREENSHOT_ROOT / self.device_id / f"{datetime.utcnow().strftime('%Y%m%d-%H%M%S')}.png"
        path.parent.mkdir(parents=True, exist_ok=True)
        await page.screenshot(path=str(path), full_page=True)
        state = await self.current_state()
        state["screenshot_path"] = str(path.resolve())
        return state

    async def get_user_agent(self) -> str:
        page = await self.ensure_page()
        try:
            return await page.evaluate("() => navigator.userAgent")
        except Exception:
            return ""

    async def export_cookie_string(self) -> str:
        if not self.context:
            raise RuntimeError("browser context not ready")
        cookies = await self.context.cookies([DEFAULT_TARGET_URL, GOOFISH_ORIGIN, GOOFISH_MTOP_BASE])
        cookie_map: Dict[str, str] = {}
        for cookie in cookies:
            name = str(cookie.get("name") or "").strip()
            value = str(cookie.get("value") or "").strip()
            if name and value:
                cookie_map[name] = value
        return "; ".join(f"{name}={value}" for name, value in cookie_map.items())

    async def build_sync_payload(self, fetch_sessions: int, messages_per_session: int) -> Dict[str, Any]:
        import logging
        logger = logging.getLogger(__name__)

        logger.info("🔄 Starting build_sync_payload...")
        state = await self.current_state()
        logger.info(f"✅ Current state: login_state={state.get('login_state')}, url={state.get('current_url')}")

        if state.get("login_state") != "logged_in":
            raise RuntimeError("闲鱼尚未登录，无法同步消息")

        raw_cookie = await self.export_cookie_string()
        logger.info(f"✅ Exported cookie: {len(raw_cookie)} chars")
        if not raw_cookie:
            raise RuntimeError("未从浏览器中读取到可用 Cookie")

        user_agent = await self.get_user_agent()
        logger.info(f"✅ User agent: {user_agent[:50]}...")

        async with XianyuMTopClient(raw_cookie, user_agent=user_agent or None) as client:
            logger.info("🌐 Calling get_login_user_info...")
            login_profile = await client.get_login_user_info()
            logger.info(f"✅ Login profile: {login_profile.as_dict()}")

            logger.info("🌐 Calling get_web_profile...")
            web_profile = await client.get_web_profile()
            logger.info(f"✅ Web profile: {web_profile.as_dict()}")

            logger.info("🌐 Calling get_sessions...")
            sessions = await client.get_sessions(fetch_num=fetch_sessions)
            logger.info(f"✅ Got {len(sessions)} sessions")

            messages_by_session: Dict[str, Any] = {}
            item_ids: set[str] = set()
            for i, session in enumerate(sessions):
                session_id = _extract_session_id(session)
                if not session_id:
                    logger.warning(f"⚠️ Session {i}: no session_id")
                    continue
                logger.info(f"📝 Session {i}: {session_id}")
                _collect_item_ids(session, item_ids)
                try:
                    messages_by_session[str(session_id)] = await client.get_messages(
                        session_id=session_id,
                        version=_extract_session_version(session),
                        fetchs=messages_per_session,
                    )
                    logger.info(f"✅ Got {len(messages_by_session[str(session_id)])} messages for session {session_id}")
                    for raw_message in messages_by_session[str(session_id)]:
                        _collect_item_ids(raw_message, item_ids)
                except Exception as exc:
                    logger.warning(f"⚠️ Failed to get messages for session {session_id}: {exc}")
                    messages_by_session[str(session_id)] = []

            logger.info(f"🏷️ Collected {len(item_ids)} unique item IDs")
            item_details_by_id: Dict[str, Any] = {}
            for i, item_id in enumerate(list(item_ids)[:12]):
                try:
                    item_details_by_id[item_id] = await client.get_item_detail(item_id)
                    logger.info(f"✅ Got item details {i+1}/{min(len(item_ids), 12)}: {item_id}")
                except Exception as exc:
                    logger.warning(f"⚠️ Failed to get item details for {item_id}: {exc}")
                    continue

        result = {
            "login_profile": login_profile.as_dict(),
            "web_profile": web_profile.as_dict(),
            "sessions": sessions,
            "messages_by_session": messages_by_session,
            "item_details_by_id": item_details_by_id,
            "current_url": state.get("current_url"),
            "page_title": state.get("page_title"),
            "login_state": state.get("login_state"),
            "request_context": get_request_context(user_agent or None),
        }
        logger.info(f"✅ build_sync_payload complete: {len(sessions)} sessions, {sum(len(v) for v in messages_by_session.values())} messages")
        return result

    async def execute_task(self, task: Dict[str, Any]) -> Dict[str, Any]:
        task_type = task["task_type"]
        payload = task.get("payload") or {}
        if task_type == "open_goofish_im":
            return await self.open_goofish_im()
        if task_type == "check_login_state":
            return await self.current_state()
        if task_type == "capture_snapshot":
            return await self.capture_snapshot()
        if task_type == "navigate":
            url = payload.get("url") or DEFAULT_TARGET_URL
            return await self.navigate(url)
        raise RuntimeError(f"unsupported task type: {task_type}")


def load_state(state_file: Path) -> Optional[AgentState]:
    if not state_file.exists():
        return None
    payload = json.loads(state_file.read_text(encoding="utf-8"))
    return AgentState(
        api_base_url=payload["api_base_url"],
        device_id=payload["device_id"],
        agent_token=payload["agent_token"],
    )


def save_state(state_file: Path, state: AgentState) -> None:
    state_file.parent.mkdir(parents=True, exist_ok=True)
    state_file.write_text(
        json.dumps(
            {
                "api_base_url": state.api_base_url,
                "device_id": state.device_id,
                "agent_token": state.agent_token,
                "saved_at": utcnow_iso(),
            },
            ensure_ascii=False,
            indent=2,
        ),
        encoding="utf-8",
    )


async def run(args: argparse.Namespace) -> None:
    state_file = STATE_ROOT / f"{args.state_name}.json"
    existing = None if args.pair_code else load_state(state_file)

    async with BrowserAgentApi(args.api_base_url, existing.agent_token if existing else None) as api:
        if not existing:
            if not args.pair_code:
                raise RuntimeError("首次启动必须提供 --pair-code")
            claim = await api.claim(
                pair_code=args.pair_code,
                label=args.label,
                platform=args.platform,
                app_version=args.version,
            )
            existing = AgentState(
                api_base_url=args.api_base_url,
                device_id=claim["device"]["id"],
                agent_token=claim["agent_token"],
            )
            save_state(state_file, existing)
            api.agent_token = existing.agent_token
            print(f"配对成功，设备 ID: {existing.device_id}")

        operator = BrowserOperator(existing.device_id)
        await operator.start()
        operator_lock = asyncio.Lock()

        async def perform_sync() -> Dict[str, Any]:
            async with operator_lock:
                try:
                    sync_payload = await operator.build_sync_payload(
                        fetch_sessions=args.sync_sessions,
                        messages_per_session=args.sync_messages,
                    )
                except Exception as exc:
                    import traceback
                    error_details = f"build_sync_payload failed: {type(exc).__name__}: {exc}\n{traceback.format_exc()}"
                    print(f"❌ {error_details}")
                    raise RuntimeError(error_details) from exc
            try:
                sync_response = await api.sync_messages(sync_payload)
            except Exception as exc:
                import traceback
                error_details = f"sync_messages API call failed: {type(exc).__name__}: {exc}\n{traceback.format_exc()}"
                print(f"❌ {error_details}")
                raise RuntimeError(error_details) from exc
            summary = sync_response.get("summary") or {}
            return {
                "current_url": sync_payload.get("current_url"),
                "page_title": sync_payload.get("page_title"),
                "login_state": sync_payload.get("login_state"),
                "sessions_total": summary.get("sessions_total", 0),
                "messages_total": summary.get("messages_total", 0),
            }

        async def heartbeat_loop() -> None:
            while True:
                try:
                    async with operator_lock:
                        state = await operator.current_state()
                    await api.heartbeat(state)
                except Exception as exc:
                    await api.heartbeat({"last_error": str(exc)})
                await asyncio.sleep(args.heartbeat_interval)

        async def sync_loop() -> None:
            while True:
                try:
                    await perform_sync()
                except Exception as exc:
                    await api.heartbeat({"last_error": f"消息同步失败: {exc}"})
                await asyncio.sleep(args.sync_interval)

        heartbeat_task = asyncio.create_task(heartbeat_loop())
        sync_task = asyncio.create_task(sync_loop())
        try:
            while True:
                task = await api.next_task()
                if not task:
                    await asyncio.sleep(args.poll_interval)
                    continue
                try:
                    if task["task_type"] == "sync_recent_messages":
                        result = await perform_sync()
                    else:
                        async with operator_lock:
                            result = await operator.execute_task(task)
                    await api.complete_task(
                        task["id"],
                        {
                            "status": "completed",
                            "result": result,
                            **result,
                        },
                    )
                except Exception as exc:
                    async with operator_lock:
                        state = await operator.current_state()
                    await api.complete_task(
                        task["id"],
                        {
                            "status": "failed",
                            "error": str(exc),
                            **state,
                        },
                    )
        finally:
            heartbeat_task.cancel()
            sync_task.cancel()
            with contextlib.suppress(asyncio.CancelledError):
                await heartbeat_task
            with contextlib.suppress(asyncio.CancelledError):
                await sync_task
            await operator.stop()


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(description="商家浏览器执行器")
    parser.add_argument("--api-base-url", required=True, help="商家服务器地址，例如 http://127.0.0.1:13000")
    parser.add_argument("--pair-code", help="首次启动时填写手机端生成的 6 位配对码")
    parser.add_argument("--label", default="商家电脑浏览器", help="执行器名称")
    parser.add_argument("--platform", default="desktop-browser", help="平台标识")
    parser.add_argument("--version", default="0.1.0", help="执行器版本")
    parser.add_argument("--state-name", default="default", help="本地状态文件名")
    parser.add_argument("--heartbeat-interval", type=int, default=8, help="心跳间隔秒数")
    parser.add_argument("--poll-interval", type=int, default=3, help="任务轮询秒数")
    parser.add_argument("--sync-interval", type=int, default=18, help="自动同步消息间隔秒数")
    parser.add_argument("--sync-sessions", type=int, default=8, help="每轮同步的会话数量")
    parser.add_argument("--sync-messages", type=int, default=20, help="每个会话同步的消息数量")
    return parser


if __name__ == "__main__":
    parser = build_parser()
    namespace = parser.parse_args()
    asyncio.run(run(namespace))
