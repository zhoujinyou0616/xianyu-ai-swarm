"""
Deprecated browser SDK compatibility wrapper.

The maintained browser-side MTOP/token implementation lives in
`xianyu_bridge.browser_mtop`. This module remains importable so older
callers do not fail, but it delegates to the supported implementation.
"""

from __future__ import annotations

from loguru import logger

from .browser_mtop import BrowserToken, browser_fetch_live_token


async def _sdk_fetch_live_token(device_id: str) -> BrowserToken:
    """Backward-compatible alias for the maintained browser token fetcher."""
    logger.warning(
        "browser_sdk._sdk_fetch_live_token is deprecated; "
        "delegating to browser_mtop.browser_fetch_live_token"
    )
    return await browser_fetch_live_token(device_id)


__all__ = ["BrowserToken", "_sdk_fetch_live_token"]
