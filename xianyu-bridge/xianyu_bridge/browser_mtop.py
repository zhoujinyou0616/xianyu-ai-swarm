"""
浏览器 MTOP 代理 — 通过 Playwright route.fetch() 在浏览器环境中调用 MTOP API

核心发现：
- Python aiohttp 被阿里风控完全拦截（所有 MTOP API）
- 浏览器 fetch() 被 baxia 安全盾 hook
- 通过 page.route() + route.fetch() + 被hook的fetch 可以绕过：
  - baxia 自动注入安全参数
  - route.fetch() 确保请求实际发出
- 部分敏感 API（如 login.token）可能被独立风控，需要重试+延迟

工作原理：
1. 从 goofish 页面获取 _m_h5_tk
2. Python 端计算 MD5 签名
3. 在 goofish 页面通过 baxia-hooked fetch 发请求
4. 用 page.route() + route.fetch() 确保请求发出并捕获响应
"""

import json
import hashlib
import time
import asyncio
from typing import Any, Optional
from dataclasses import dataclass

from loguru import logger


MTOP_APP_KEY = "34839810"
GOOFISH_ORIGIN = "https://www.goofish.com"


@dataclass
class BrowserProfile:
    user_id: str = ""
    main_user_id: str = ""
    display_name: str = ""
    display_nick: str = ""


@dataclass
class BrowserToken:
    access_token: str = ""
    device_id: str = ""


def _make_sign(token: str, timestamp: str, app_key: str, data_str: str) -> str:
    return hashlib.md5(f"{token}&{timestamp}&{app_key}&{data_str}".encode()).hexdigest()


async def _get_goofish_page():
    """获取浏览器的闲鱼页面"""
    from playwright.async_api import async_playwright

    pw = await async_playwright().start()
    browser = await pw.chromium.connect_over_cdp("http://127.0.0.1:18800")
    contexts = browser.contexts
    if not contexts:
        await pw.stop()
        raise RuntimeError("没有找到浏览器上下文")

    for ctx in contexts:
        for pg in ctx.pages:
            if 'goofish.com' in (pg.url or ''):
                return pw, browser, ctx, pg

    ctx = contexts[0]
    page = await ctx.new_page()
    await page.goto("https://www.goofish.com")
    await page.wait_for_load_state("domcontentloaded", timeout=10000)
    return pw, browser, ctx, page


async def _get_h5_token(page) -> str:
    tk = await page.evaluate("""() => {
        const c = document.cookie.split('; ').find(c => c.startsWith('_m_h5_tk='));
        return c ? c.split('=')[1].split('_')[0] : '';
    }""")
    return tk or ""


async def _browser_mtop_call(api: str, v: str, data: dict) -> dict:
    """通过浏览器环境调用 MTOP API（用 Playwright page.request 绕过 baxia）
    
    注意：page.request 使用浏览器的 Cookie jar（包含 httpOnly cookie），
    但不经过浏览器 JS 引擎（绕过 baxia hook）。
    需要先在浏览器中通过滑块验证解除风控。
    """
    pw, browser, ctx, page = None, None, None, None
    try:
        pw, browser, ctx, page = await _get_goofish_page()

        tk = await _get_h5_token(page)
        if not tk:
            raise RuntimeError("无法获取 _m_h5_tk")

        data_str = json.dumps(data or {}, ensure_ascii=False, separators=(',', ':'))
        t = str(int(time.time() * 1000))
        sign = _make_sign(tk, t, MTOP_APP_KEY, data_str)

        url = (
            f"https://h5api.m.goofish.com/h5/{api}/{v}/"
            f"?jsv=2.7.2&appKey={MTOP_APP_KEY}&t={t}&sign={sign}"
            f"&api={api}&v={v}&type=originaljson&dataType=json"
            f"&timeout=20000&sessionOption=AutoLoginOnly&accountSite=xianyu"
        )

        # 用 Playwright page.request 发请求（不走浏览器 fetch，绕过 baxia hook）
        # 同时自动携带浏览器的所有 Cookie（包括 httpOnly）
        resp = await page.request.post(url, form={"data": data_str})
        body = await resp.text()

        try:
            parsed = json.loads(body)
        except json.JSONDecodeError:
            raise RuntimeError(f"JSON 解析失败: {body[:200]}")

        return parsed

    finally:
        if pw:
            try:
                await pw.stop()
            except Exception:
                pass


async def browser_fetch_profile() -> BrowserProfile:
    """通过浏览器获取闲鱼用户信息"""
    result = await _browser_mtop_call(
        "mtop.taobao.idlemessage.pc.loginuser.get", "1.0", {}
    )

    ret = result.get("ret", [])
    ret_str = str(ret)
    if "RGV587_ERROR" in ret_str:
        raise RuntimeError(f"风控拦截: {ret}")
    if not any("SUCCESS" in r for r in ret):
        raise RuntimeError(f"API 失败: {ret}")

    data = result.get("data", {})
    return BrowserProfile(
        user_id=str(data.get("userId", "")),
        main_user_id="",
        display_name="",
        display_nick="",
    )


async def browser_fetch_live_token(device_id: str, max_retries: int = 3) -> BrowserToken:
    """通过浏览器获取 WS 令牌（带重试）"""
    for attempt in range(max_retries):
        try:
            result = await _browser_mtop_call(
                "mtop.taobao.idlemessage.pc.login.token", "1.0",
                {"appKey": "444e9908a51d1cb236a27862abc769c9", "deviceId": device_id}
            )

            ret = result.get("ret", [])
            ret_str = str(ret)

            if "RGV587_ERROR" in ret_str:
                if attempt < max_retries - 1:
                    wait = (attempt + 1) * 5
                    logger.warning(f"login.token 风控拦截 (attempt {attempt+1}/{max_retries})，等待 {wait}s...")
                    await asyncio.sleep(wait)
                    continue
                raise RuntimeError(f"风控拦截（已重试 {max_retries} 次）: {ret}")

            if not any("SUCCESS" in r for r in ret):
                raise RuntimeError(f"API 失败: {ret}")

            token_data = result.get("data", {})
            access_token = str(token_data.get("accessToken", "")).strip()
            if access_token:
                return BrowserToken(access_token=access_token, device_id=device_id)
            raise RuntimeError(f"token 为空: {result}")

        except RuntimeError:
            raise
        except Exception as e:
            if attempt < max_retries - 1:
                wait = (attempt + 1) * 5
                logger.warning(f"浏览器获取 token 失败 (attempt {attempt+1}/{max_retries}): {e}，等待 {wait}s...")
                await asyncio.sleep(wait)
                continue
            raise

    raise RuntimeError("浏览器获取 token 失败（已耗尽重试次数）")
