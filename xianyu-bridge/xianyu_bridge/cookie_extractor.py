"""
Cookie 提取器 - 通过 Playwright CDP 从浏览器获取完整 Cookie（包括 httpOnly）

解决问题：
- document.cookie 无法获取 httpOnly 的 cookie2、sgcookie 等关键 Cookie
- 这些 Cookie 是 MTOP API 认证的必需字段
- 通过 CDP 协议可以获取浏览器存储的所有 Cookie
"""

import asyncio
import sys
import os
from typing import Optional

from loguru import logger


async def extract_full_cookie_from_browser(cdp_url: str = "http://127.0.0.1:18800") -> Optional[str]:
    """
    通过 Playwright CDP 从 OpenClaw 浏览器提取闲鱼完整 Cookie

    Args:
        cdp_url: OpenClaw 浏览器的 CDP 端点

    Returns:
        str: 完整 Cookie 字符串（包括 httpOnly），失败返回 None
    """
    try:
        from playwright.async_api import async_playwright
    except ImportError:
        logger.error("playwright 未安装，请运行: pip install playwright")
        return None

    try:
        async with async_playwright() as p:
            browser = await p.chromium.connect_over_cdp(cdp_url)

            contexts = browser.contexts
            if not contexts:
                logger.warning("没有找到浏览器上下文")
                return None

            all_cookies = []
            for ctx in contexts:
                cookies = await ctx.cookies()
                goofish_cookies = [
                    c for c in cookies
                    if 'goofish' in c.get('domain', '')
                ]
                all_cookies.extend(goofish_cookies)

            if not all_cookies:
                logger.warning("未找到闲鱼相关 Cookie")
                return None

            # 去重（同名 cookie 取最后一个，通常是最新值）
            seen = {}
            for c in all_cookies:
                name = c.get('name', '')
                if name:
                    seen[name] = c.get('value', '')

            cookie_str = "; ".join(f"{k}={v}" for k, v in seen.items())

            # 检查关键字段
            required = ['unb', 'cookie2', '_m_h5_tk']
            missing = [k for k in required if k not in seen]
            if missing:
                logger.warning(f"Cookie 缺少关键字段: {missing}")
                # 仍然返回，可能部分可用

            logger.info(f"从浏览器提取了 {len(seen)} 个闲鱼 Cookie (含 httpOnly)")
            return cookie_str

    except Exception as e:
        logger.error(f"从浏览器提取 Cookie 失败: {e}")
        return None


def extract_full_cookie_sync(cdp_url: str = "http://127.0.0.1:18800") -> Optional[str]:
    """
    同步版本：提取完整 Cookie

    Args:
        cdp_url: OpenClaw 浏览器的 CDP 端点

    Returns:
        str: 完整 Cookie 字符串，失败返回 None
    """
    return asyncio.run(extract_full_cookie_from_browser(cdp_url))
