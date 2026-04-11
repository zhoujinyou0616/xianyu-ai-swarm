"""
Browser-backed MTOP calls.

This module can reuse an existing CDP browser when available, and can also
launch a temporary Playwright browser with injected DB cookies as a fallback.
That removes the previous hard dependency on an externally started browser.
"""

from __future__ import annotations

import asyncio
import hashlib
import json
import time
from dataclasses import dataclass

from loguru import logger


MTOP_APP_KEY = "34839810"
GOOFISH_ORIGIN = "https://www.goofish.com"
DEFAULT_CDP_URL = "http://127.0.0.1:18800"
LIVE_APP_KEY = "444e9908a51d1cb236a27862abc769c9"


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


def _parse_cookie_map(raw_cookie: str | None) -> dict[str, str]:
    result: dict[str, str] = {}
    if not raw_cookie:
        return result

    for chunk in raw_cookie.split(";"):
        if "=" not in chunk:
            continue
        key, value = chunk.split("=", 1)
        key = key.strip()
        value = value.strip()
        if key and value:
            result[key] = value
    return result


def _cookie_payloads(raw_cookie: str | None) -> list[dict]:
    cookies = []
    for name, value in _parse_cookie_map(raw_cookie).items():
        cookies.append(
            {
                "name": name,
                "value": value,
                "domain": ".goofish.com",
                "path": "/",
                "secure": True,
                "httpOnly": False,
                "sameSite": "Lax",
            }
        )
    return cookies


async def _get_goofish_page(
    *,
    raw_cookie: str | None = None,
    cdp_url: str = DEFAULT_CDP_URL,
):
    """Get a goofish page from CDP, or launch a temporary browser with cookies."""
    from playwright.async_api import async_playwright

    pw = await async_playwright().start()

    try:
        browser = await pw.chromium.connect_over_cdp(cdp_url)
        contexts = browser.contexts
        if not contexts:
            raise RuntimeError("no browser contexts found from CDP")

        for ctx in contexts:
            for pg in ctx.pages:
                if "goofish.com" in (pg.url or ""):
                    return pw, browser, ctx, pg

        ctx = contexts[0]
        page = await ctx.new_page()
        await page.goto(GOOFISH_ORIGIN, wait_until="domcontentloaded", timeout=15000)
        return pw, browser, ctx, page
    except Exception as cdp_error:
        logger.info(f"CDP browser unavailable, falling back to temporary browser: {cdp_error}")

        if not raw_cookie:
            await pw.stop()
            raise RuntimeError("browser fallback requires raw_cookie when CDP is unavailable")

        browser = await pw.chromium.launch(headless=True)
        ctx = await browser.new_context()
        cookies = _cookie_payloads(raw_cookie)
        if not cookies:
            await pw.stop()
            raise RuntimeError("raw_cookie is empty or unparseable")
        await ctx.add_cookies(cookies)
        page = await ctx.new_page()
        await page.goto(GOOFISH_ORIGIN, wait_until="domcontentloaded", timeout=15000)
        return pw, browser, ctx, page


async def _get_h5_token(page, *, raw_cookie: str | None = None) -> str:
    tk = await page.evaluate(
        """() => {
            const c = document.cookie.split('; ').find(c => c.startsWith('_m_h5_tk='));
            return c ? c.split('=')[1].split('_')[0] : '';
        }"""
    )
    if tk:
        return tk

    cookie_map = _parse_cookie_map(raw_cookie)
    cookie_token = cookie_map.get("_m_h5_tk", "")
    if cookie_token:
        return cookie_token.split("_", 1)[0]
    return ""


async def _bootstrap_h5_token(page, api: str, v: str, data_str: str) -> None:
    """Trigger a browser-backed GET call so MTOP can refresh _m_h5_tk cookies."""
    url = (
        f"https://h5api.m.goofish.com/h5/{api}/{v}/"
        f"?jsv=2.7.2&appKey={MTOP_APP_KEY}"
        f"&api={api}&v={v}&type=originaljson&dataType=json"
        f"&timeout=20000&sessionOption=AutoLoginOnly&accountSite=xianyu"
    )
    try:
        await page.request.get(url, params={"data": data_str})
    except Exception as exc:
        logger.debug(f"browser bootstrap token request failed: {exc}")


async def _browser_mtop_call(
    api: str,
    v: str,
    data: dict,
    *,
    raw_cookie: str | None = None,
    cdp_url: str = DEFAULT_CDP_URL,
) -> dict:
    """Call MTOP through a browser-backed request context."""
    pw = browser = ctx = page = None
    try:
        pw, browser, ctx, page = await _get_goofish_page(raw_cookie=raw_cookie, cdp_url=cdp_url)
        data_str = json.dumps(data or {}, ensure_ascii=False, separators=(",", ":"))
        for attempt in range(2):
            tk = await _get_h5_token(page, raw_cookie=raw_cookie)
            if not tk:
                await _bootstrap_h5_token(page, api, v, data_str)
                tk = await _get_h5_token(page, raw_cookie=raw_cookie)
            if not tk:
                raise RuntimeError("unable to resolve _m_h5_tk")

            t = str(int(time.time() * 1000))
            sign = _make_sign(tk, t, MTOP_APP_KEY, data_str)

            url = (
                f"https://h5api.m.goofish.com/h5/{api}/{v}/"
                f"?jsv=2.7.2&appKey={MTOP_APP_KEY}&t={t}&sign={sign}"
                f"&api={api}&v={v}&type=originaljson&dataType=json"
                f"&timeout=20000&sessionOption=AutoLoginOnly&accountSite=xianyu"
            )

            resp = await page.request.post(url, form={"data": data_str})
            body = await resp.text()

            try:
                payload = json.loads(body)
            except json.JSONDecodeError as exc:
                raise RuntimeError(f"invalid JSON from browser MTOP call: {body[:200]}") from exc

            ret = payload.get("ret") or []
            if any(
                "FAIL_SYS_TOKEN_EMPTY" in str(item)
                or "FAIL_SYS_TOKEN_EXOIRED" in str(item)
                or "FAIL_SYS_TOKEN_EXPIRED" in str(item)
                or "FAIL_SYS_ILLEGAL_ACCESS" in str(item)
                for item in ret
            ):
                if attempt == 0:
                    await _bootstrap_h5_token(page, api, v, data_str)
                    continue
            return payload
        raise RuntimeError("browser MTOP token refresh failed")
    finally:
        if pw:
            try:
                await pw.stop()
            except Exception:
                pass


async def browser_fetch_profile(
    *,
    raw_cookie: str | None = None,
    cdp_url: str = DEFAULT_CDP_URL,
) -> BrowserProfile:
    """Fetch profile data via browser-backed MTOP."""
    result = await _browser_mtop_call(
        "mtop.taobao.idlemessage.pc.loginuser.get",
        "1.0",
        {},
        raw_cookie=raw_cookie,
        cdp_url=cdp_url,
    )

    ret = result.get("ret", [])
    ret_str = str(ret)
    if "RGV587_ERROR" in ret_str:
        raise RuntimeError(f"risk blocked: {ret}")
    if not any("SUCCESS" in item for item in ret):
        raise RuntimeError(f"API failed: {ret}")

    data = result.get("data", {})
    return BrowserProfile(
        user_id=str(data.get("userId", "") or ""),
        main_user_id=str(data.get("mainUserId", "") or ""),
        display_name=str(data.get("displayName", "") or ""),
        display_nick=str(data.get("displayNick", "") or ""),
    )


async def browser_fetch_live_token(
    device_id: str,
    max_retries: int = 3,
    *,
    raw_cookie: str | None = None,
    cdp_url: str = DEFAULT_CDP_URL,
) -> BrowserToken:
    """Fetch WS token via browser-backed MTOP with retries."""
    for attempt in range(max_retries):
        try:
            result = await _browser_mtop_call(
                "mtop.taobao.idlemessage.pc.login.token",
                "1.0",
                {"appKey": LIVE_APP_KEY, "deviceId": device_id},
                raw_cookie=raw_cookie,
                cdp_url=cdp_url,
            )

            ret = result.get("ret", [])
            ret_str = str(ret)
            if "RGV587_ERROR" in ret_str:
                if attempt < max_retries - 1:
                    wait = (attempt + 1) * 5
                    logger.warning(
                        f"login.token risk blocked (attempt {attempt + 1}/{max_retries}), waiting {wait}s"
                    )
                    await asyncio.sleep(wait)
                    continue
                raise RuntimeError(f"risk blocked after retries: {ret}")

            if not any("SUCCESS" in item for item in ret):
                raise RuntimeError(f"API failed: {ret}")

            token_data = result.get("data", {})
            access_token = str(token_data.get("accessToken", "")).strip()
            if access_token:
                return BrowserToken(access_token=access_token, device_id=device_id)
            raise RuntimeError(f"empty token payload: {result}")
        except RuntimeError:
            raise
        except Exception as exc:
            if attempt < max_retries - 1:
                wait = (attempt + 1) * 5
                logger.warning(
                    f"browser token fetch failed (attempt {attempt + 1}/{max_retries}): "
                    f"{exc}; waiting {wait}s"
                )
                await asyncio.sleep(wait)
                continue
            raise

    raise RuntimeError("browser token fetch failed after retries")


async def browser_fetch_sessions(
    *,
    fetch_num: int = 10,
    session_types: list[int] | None = None,
    session_id: str | int | None = None,
    raw_cookie: str | None = None,
    cdp_url: str = DEFAULT_CDP_URL,
) -> list[dict]:
    """Fetch session list via browser-backed MTOP."""
    result = await _browser_mtop_call(
        "mtop.taobao.idlemessage.pc.session.sync",
        "3.0",
        {
            "sessionTypes": json.dumps(session_types or [1, 2, 3]),
            "fetchNum": fetch_num,
            "sortIndex": None,
            "sessionId": int(session_id) if str(session_id).isdigit() else session_id,
        },
        raw_cookie=raw_cookie,
        cdp_url=cdp_url,
    )

    ret = result.get("ret", [])
    if not any("SUCCESS" in item for item in ret):
        raise RuntimeError(f"browser session.sync failed: {ret}")

    return list(((result.get("data") or {}).get("sessions") or []))


__all__ = [
    "BrowserProfile",
    "BrowserToken",
    "browser_fetch_profile",
    "browser_fetch_sessions",
    "browser_fetch_live_token",
]
