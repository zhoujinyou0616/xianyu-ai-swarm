"""
Product sync helpers.

The original implementation only worked when a Chromium instance had already
been exposed on CDP port 18800. This version keeps CDP support, but can also
launch a temporary browser with the stored account cookie so product sync still
works on a normal Windows delivery machine.
"""

from __future__ import annotations

import asyncio
import json
import os
import sqlite3
from datetime import datetime
from uuid import uuid4

from loguru import logger


GOOFISH_ORIGIN = "https://www.goofish.com"
SELL_PAGE_URL = "https://www.goofish.com/personal?tab=sell"
DEFAULT_CDP_URL = "http://127.0.0.1:18800"

_PROJECT_ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
DB_PATH = os.path.join(_PROJECT_ROOT, "data", "xianyu.db")

JS_SCRAPE = """
() => {
    const links = document.querySelectorAll('a[href*="/item?id="]');
    const products = [];
    for (const link of links) {
        const href = link.getAttribute('href') || '';
        const idMatch = href.match(/id=(\\d+)/);
        if (!idMatch) continue;

        let title = '';
        const divs = link.querySelectorAll('div');
        for (const d of divs) {
            const t = (d.textContent || '').trim();
            if (t && t.length > 3 && t.length < 80
                && !/^[\\d.]+$/.test(t)
                && !t.includes('想要') && !t.includes('价格')
                && !t.includes('发布') && !t.includes('浏览')
                && !t.includes('小刀')) {
                title = t;
                break;
            }
        }
        if (!title) continue;

        let price = null;
        const allEls = link.querySelectorAll('div, span');
        for (const el of allEls) {
            const t = (el.textContent || '').trim();
            const m = t.match(/[¥￥]?\\s*(\\d+(?:\\.\\d+)?)/);
            if (m && !t.includes('想要') && t.length < 20) {
                price = parseFloat(m[1]);
                break;
            }
        }

        products.push({ item_id: idMatch[1], title: title.substring(0, 100), price });
    }
    return products;
}
"""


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
    cookies: list[dict] = []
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


def _resolve_account_id(connection: sqlite3.Connection, account_id: str | None) -> str | None:
    if account_id:
        row = connection.execute("SELECT id FROM accounts WHERE id = ?", (account_id,)).fetchone()
        return row[0] if row else None

    row = connection.execute(
        "SELECT id FROM accounts WHERE status = 'active' ORDER BY updated_at DESC, created_at DESC LIMIT 1"
    ).fetchone()
    if row:
        return row[0]

    row = connection.execute("SELECT id FROM accounts ORDER BY updated_at DESC, created_at DESC LIMIT 1").fetchone()
    return row[0] if row else None


def sync_products_from_list(product_list: list[dict], *, account_id: str | None = None) -> dict:
    """Persist scraped products into the local product table."""
    connection = sqlite3.connect(DB_PATH)
    try:
        resolved_account_id = _resolve_account_id(connection, account_id)
        if not resolved_account_id:
            return {"error": "未找到可同步的闲鱼账号"}

        existing = {
            row[0]: row[1]
            for row in connection.execute(
                "SELECT item_id, id FROM products WHERE account_id = ? AND item_id IS NOT NULL",
                (resolved_account_id,),
            ).fetchall()
        }

        added: list[dict] = []
        updated: list[dict] = []
        active_ids: set[str] = set()

        for item in product_list:
            item_id = str(item.get("item_id") or "").strip()
            title = str(item.get("title") or "").strip()
            price = item.get("price")
            if not item_id or not title:
                continue

            active_ids.add(item_id)
            if item_id in existing:
                connection.execute(
                    "UPDATE products SET title=?, price=?, status='active' WHERE account_id=? AND item_id=?",
                    (title, price, resolved_account_id, item_id),
                )
                updated.append({"item_id": item_id, "title": title, "price": price})
            else:
                now = datetime.now().isoformat()
                connection.execute(
                    "INSERT INTO products (id, account_id, item_id, title, price, status, created_at) "
                    "VALUES (?, ?, ?, ?, ?, 'active', ?)",
                    (str(uuid4()), resolved_account_id, item_id, title, price, now),
                )
                added.append({"item_id": item_id, "title": title, "price": price})

        for item_id in existing:
            if item_id not in active_ids:
                connection.execute(
                    "UPDATE products SET status='inactive' WHERE account_id=? AND item_id=?",
                    (resolved_account_id, item_id),
                )

        connection.commit()
        return {
            "account_id": resolved_account_id,
            "added": len(added),
            "updated": len(updated),
            "total_active": len(active_ids),
            "details": {"added": added, "updated": updated},
        }
    finally:
        connection.close()


async def _open_sell_page(*, raw_cookie: str | None = None, cdp_url: str = DEFAULT_CDP_URL):
    from playwright.async_api import async_playwright

    pw = await async_playwright().start()
    browser = None
    context = None
    page = None
    source = "browser_cdp"
    uses_temp_browser = False

    try:
        browser = await pw.chromium.connect_over_cdp(cdp_url)
        contexts = browser.contexts
        if not contexts:
            raise RuntimeError("未找到可复用的浏览器上下文")
        context = contexts[0]
        page = await context.new_page()
    except Exception as cdp_error:
        logger.info("CDP browser unavailable, fallback to cookie browser: {}", cdp_error)
        source = "cookie_fallback"
        uses_temp_browser = True
        if browser:
            try:
                await browser.close()
            except Exception:
                pass
        browser = await pw.chromium.launch(headless=True)
        context = await browser.new_context()
        cookies = _cookie_payloads(raw_cookie)
        if not cookies:
            await browser.close()
            await pw.stop()
            raise RuntimeError("浏览器调试端口不可用，且当前账号 Cookie 为空，无法回退同步商品")
        await context.add_cookies(cookies)
        page = await context.new_page()

    await page.goto(GOOFISH_ORIGIN, wait_until="domcontentloaded", timeout=20000)
    await page.goto(SELL_PAGE_URL, wait_until="domcontentloaded", timeout=20000)
    await page.wait_for_timeout(2500)
    try:
        await page.mouse.wheel(0, 1400)
        await page.wait_for_timeout(1200)
    except Exception:
        pass

    return {
        "pw": pw,
        "browser": browser,
        "context": context,
        "page": page,
        "source": source,
        "uses_temp_browser": uses_temp_browser,
    }


async def _close_browser_handle(handle: dict) -> None:
    page = handle.get("page")
    browser = handle.get("browser")
    pw = handle.get("pw")
    uses_temp_browser = bool(handle.get("uses_temp_browser"))

    if page:
        try:
            await page.close()
        except Exception:
            pass

    if uses_temp_browser and browser:
        try:
            await browser.close()
        except Exception:
            pass

    if pw:
        try:
            await pw.stop()
        except Exception:
            pass


async def _scrape_browser(*, raw_cookie: str | None = None, cdp_url: str = DEFAULT_CDP_URL) -> tuple[list[dict], str]:
    handle = await _open_sell_page(raw_cookie=raw_cookie, cdp_url=cdp_url)
    try:
        page = handle["page"]
        items = await page.evaluate(JS_SCRAPE)
        if not isinstance(items, list):
            raise RuntimeError("商品页面解析结果异常")

        deduped: list[dict] = []
        seen: set[str] = set()
        for item in items:
            item_id = str((item or {}).get("item_id") or "").strip()
            if not item_id or item_id in seen:
                continue
            seen.add(item_id)
            deduped.append(item)

        return deduped, str(handle.get("source") or "browser")
    finally:
        await _close_browser_handle(handle)


def sync_from_browser(
    *,
    account_id: str | None = None,
    raw_cookie: str | None = None,
    cdp_url: str = DEFAULT_CDP_URL,
) -> dict:
    """Scrape current account products from Goofish and persist them."""
    try:
        loop = asyncio.new_event_loop()
        asyncio.set_event_loop(loop)
        try:
            product_list, source = loop.run_until_complete(
                _scrape_browser(raw_cookie=raw_cookie, cdp_url=cdp_url)
            )
        finally:
            loop.close()

        if not product_list:
            return {
                "error": "未抓取到在售商品，请确认当前账号已登录且店铺页面可访问",
                "added": 0,
                "updated": 0,
                "source": source,
            }

        result = sync_products_from_list(product_list, account_id=account_id)
        result["source"] = source
        return result
    except Exception as exc:
        logger.error("Product sync error: {}", exc)
        return {"error": str(exc), "added": 0, "updated": 0}


def sync_from_browser_sync(
    account_id: str | None = None,
    raw_cookie: str | None = None,
    cdp_url: str = DEFAULT_CDP_URL,
) -> dict:
    return sync_from_browser(account_id=account_id, raw_cookie=raw_cookie, cdp_url=cdp_url)


if __name__ == "__main__":
    result = sync_from_browser()
    print(json.dumps(result, ensure_ascii=False, indent=2))
