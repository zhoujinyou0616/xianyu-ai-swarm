"""
闲鱼商品同步脚本
通过浏览器抓取店铺页面，和数据库对比后增量同步。
"""
import asyncio
import json
import os
import re
import sqlite3
from datetime import datetime
from uuid import uuid4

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

        // 提取标题：不含¥、不含纯数字、不含"想要"等
        let title = '';
        const divs = link.querySelectorAll('div');
        for (const d of divs) {
            const t = d.textContent.trim();
            if (t && t.length > 3 && t.length < 80
                && !/^[\\d.]+$/.test(t)
                && !t.includes('想要') && !t.includes('金富')
                && !t.includes('¥') && !t.includes('价格')
                && !t.includes('发布') && !t.includes('浏览')
                && !t.includes('小刀')) {
                title = t;
                break;
            }
        }
        if (!title) continue;

        // 提取价格：从 div/span 中找以 ¥ 开头且不含"想要"的元素
        let price = null;
        const allEls = link.querySelectorAll('div, span');
        for (const el of allEls) {
            const t = el.textContent.trim();
            if (t.startsWith('¥') && !t.includes('想要') && t.length < 20) {
                const m = t.match(/¥(\\d+(?:\\.\\d+)?)/);
                if (m) { price = parseFloat(m[1]); break; }
            }
        }

        products.push({ item_id: idMatch[1], title: title.substring(0, 100), price });
    }
    return products;
}
"""


def sync_products_from_list(product_list: list[dict]) -> dict:
    """从商品列表同步到数据库"""
    c = sqlite3.connect(DB_PATH)
    acct = c.execute("SELECT id FROM accounts LIMIT 1").fetchone()
    if not acct:
        c.close()
        return {"error": "No account found"}

    account_id = acct[0]
    existing = {
        r[0]: r[1]
        for r in c.execute("SELECT item_id, id FROM products WHERE item_id IS NOT NULL").fetchall()
    }

    added, updated = [], []
    for item in product_list:
        item_id = str(item.get("item_id", "")).strip()
        title = item.get("title", "").strip()
        price = item.get("price")

        if not item_id or not title:
            continue

        if item_id in existing:
            c.execute("UPDATE products SET title=?, price=?, status='active' WHERE item_id=?", (title, price, item_id))
            updated.append({"item_id": item_id, "title": title, "price": price})
        else:
            pid = str(uuid4())
            now = datetime.now().isoformat()
            c.execute(
                "INSERT INTO products (id, account_id, item_id, title, price, status, created_at) VALUES (?, ?, ?, ?, ?, 'active', ?)",
                (pid, account_id, item_id, title, price, now),
            )
            added.append({"item_id": item_id, "title": title, "price": price})

    active_ids = {str(item.get("item_id", "")) for item in product_list}
    for item_id in existing:
        if item_id not in active_ids:
            c.execute("UPDATE products SET status='inactive' WHERE item_id=?", (item_id,))

    c.commit()
    c.close()

    return {
        "added": len(added),
        "updated": len(updated),
        "total_active": len(product_list),
        "details": {"added": added, "updated": updated},
    }


async def _scrape_browser():
    """异步抓取浏览器商品列表"""
    from playwright.async_api import async_playwright

    async with async_playwright() as p:
        browser = await p.chromium.connect_over_cdp("http://localhost:18800")
        contexts = browser.contexts
        if not contexts:
            return {"error": "No browser context found. OpenClaw browser not running?"}

        page = await contexts[0].new_page()
        try:
            await page.goto("https://www.goofish.com/personal?tab=sell", wait_until="domcontentloaded", timeout=15000)
            await page.wait_for_timeout(2000)
            items = await page.evaluate(JS_SCRAPE)
            return items
        finally:
            await page.close()


def sync_from_browser() -> dict:
    """从浏览器抓取闲鱼店铺页面同步商品（线程安全）"""
    try:
        loop = asyncio.new_event_loop()
        asyncio.set_event_loop(loop)
        try:
            result = loop.run_until_complete(_scrape_browser())
        finally:
            loop.close()

        if isinstance(result, dict) and "error" in result:
            return result
        if not result:
            return {"error": "No products found on page", "added": 0, "updated": 0}

        return sync_products_from_list(result)
    except Exception as e:
        return {"error": str(e), "added": 0, "updated": 0}


def sync_from_browser_sync() -> dict:
    """供 ThreadPoolExecutor 调用的同步版本"""
    return sync_from_browser()


if __name__ == "__main__":
    result = sync_from_browser()
    print(json.dumps(result, ensure_ascii=False, indent=2))
