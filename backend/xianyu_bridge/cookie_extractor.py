"""
Cookie extraction helpers.

Primary path:
- connect to an existing browser CDP endpoint and read goofish cookies

Fallback path:
- when no CDP browser is available, start a temporary local Chromium profile
  from the user's Chrome/Edge data, expose a temporary CDP endpoint, then
  extract cookies from that isolated browser instance
"""

import asyncio
import shutil
import subprocess
import tempfile
import time
import urllib.error
import urllib.request
from urllib.parse import urlparse
from pathlib import Path
from typing import Optional

from loguru import logger


DEFAULT_CDP_URL = "http://127.0.0.1:18800"
GOOFISH_URL = "https://www.goofish.com"
REQUIRED_COOKIE_KEYS = ("unb", "cookie2", "_m_h5_tk")


def _cookie_keys(cookie_str: str) -> list[str]:
    keys: list[str] = []
    for part in cookie_str.split("; "):
        if "=" in part:
            keys.append(part.split("=", 1)[0])
    return keys


def _build_cookie_string(cookie_map: dict[str, str]) -> str:
    return "; ".join(f"{k}={v}" for k, v in cookie_map.items())


def _missing_required_keys(cookie_str: str) -> list[str]:
    keys = set(_cookie_keys(cookie_str))
    return [key for key in REQUIRED_COOKIE_KEYS if key not in keys]


async def _extract_from_cdp(cdp_url: str) -> Optional[str]:
    try:
        from playwright.async_api import async_playwright
    except ImportError:
        logger.error("playwright not installed, cannot extract browser cookies")
        return None

    async with async_playwright() as p:
        browser = await p.chromium.connect_over_cdp(cdp_url)
        contexts = browser.contexts
        if not contexts:
            logger.warning("No browser contexts found on CDP endpoint")
            return None

        all_cookies: list[dict] = []
        for ctx in contexts:
            cookies = await ctx.cookies()
            goofish_cookies = [
                cookie
                for cookie in cookies
                if "goofish" in cookie.get("domain", "")
            ]
            all_cookies.extend(goofish_cookies)

        if not all_cookies:
            logger.warning("No goofish cookies found in browser contexts")
            return None

        seen: dict[str, str] = {}
        for cookie in all_cookies:
            name = cookie.get("name", "")
            if name:
                seen[name] = cookie.get("value", "")

        cookie_str = _build_cookie_string(seen)
        missing = _missing_required_keys(cookie_str)
        if missing:
            logger.warning(f"Extracted browser cookies are missing keys: {missing}")
        logger.info(f"Extracted {len(seen)} goofish cookies from browser")
        return cookie_str


def _candidate_browsers() -> list[tuple[str, Path, Path]]:
    local = Path.home() / "AppData" / "Local"
    return [
        (
            "chrome",
            local / "Google" / "Chrome" / "Application" / "chrome.exe",
            local / "Google" / "Chrome" / "User Data",
        ),
        (
            "edge",
            local / "Microsoft" / "Edge" / "Application" / "msedge.exe",
            local / "Microsoft" / "Edge" / "User Data",
        ),
    ]


def _prepare_profile_copy(src_root: Path, dst_root: Path) -> None:
    dst_root.mkdir(parents=True, exist_ok=True)
    default_dst = dst_root / "Default"
    (default_dst / "Network").mkdir(parents=True, exist_ok=True)

    copy_pairs = [
        (src_root / "Local State", dst_root / "Local State"),
        (src_root / "Default" / "Network" / "Cookies", default_dst / "Network" / "Cookies"),
        (src_root / "Default" / "Preferences", default_dst / "Preferences"),
        (src_root / "Default" / "Secure Preferences", default_dst / "Secure Preferences"),
    ]
    for src, dst in copy_pairs:
        if src.exists():
            shutil.copy2(src, dst)


def _cdp_ready(cdp_url: str) -> bool:
    try:
        with urllib.request.urlopen(f"{cdp_url}/json/version", timeout=2) as resp:
            return resp.status == 200
    except (urllib.error.URLError, TimeoutError, OSError, ValueError):
        return False


async def _wait_for_cdp(cdp_url: str, timeout_seconds: int = 20) -> bool:
    deadline = time.time() + timeout_seconds
    while time.time() < deadline:
        if await asyncio.to_thread(_cdp_ready, cdp_url):
            return True
        await asyncio.sleep(1)
    return False


async def _launch_profile_copy_browser(cdp_url: str) -> tuple[Optional[subprocess.Popen], Optional[Path]]:
    if _cdp_ready(cdp_url):
        return None, None

    creationflags = getattr(subprocess, "CREATE_NO_WINDOW", 0)
    parsed = urlparse(cdp_url)
    port = parsed.port or 18800
    for browser_name, executable, profile_root in _candidate_browsers():
        if not executable.exists() or not profile_root.exists():
            continue

        tmp_root = Path(tempfile.mkdtemp(prefix=f"xianyu-{browser_name}-cdp-"))
        started = False
        try:
            _prepare_profile_copy(profile_root, tmp_root)
            cmd = [
                str(executable),
                "--headless=new",
                "--disable-gpu",
                "--disable-background-networking",
                "--no-first-run",
                "--profile-directory=Default",
                f"--remote-debugging-port={port}",
                f"--user-data-dir={tmp_root}",
                GOOFISH_URL,
            ]
            proc = subprocess.Popen(
                cmd,
                stdout=subprocess.DEVNULL,
                stderr=subprocess.DEVNULL,
                creationflags=creationflags,
            )
            if await _wait_for_cdp(cdp_url):
                logger.info(f"Started temporary {browser_name} CDP browser for cookie extraction")
                started = True
                return proc, tmp_root

            logger.warning(f"Temporary {browser_name} CDP browser did not come up in time")
            proc.terminate()
            try:
                proc.wait(timeout=5)
            except subprocess.TimeoutExpired:
                proc.kill()
        except Exception as exc:
            logger.warning(f"Failed to start temporary {browser_name} profile copy: {exc}")
        finally:
            if not started and tmp_root.exists():
                shutil.rmtree(tmp_root, ignore_errors=True)

    return None, None


def _cleanup_temp_browser(proc: Optional[subprocess.Popen], tmp_root: Optional[Path]) -> None:
    if proc:
        try:
            proc.terminate()
            proc.wait(timeout=5)
        except Exception:
            try:
                proc.kill()
            except Exception:
                pass
    if tmp_root and tmp_root.exists():
        shutil.rmtree(tmp_root, ignore_errors=True)


async def extract_full_cookie_from_browser(cdp_url: str = DEFAULT_CDP_URL) -> Optional[str]:
    """
    Extract goofish cookies from a browser.

    Preferred source is an existing CDP endpoint. If none is available, the
    extractor will try to launch an isolated temporary browser profile copied
    from the local Chrome/Edge user data.
    """
    try:
        cookie = await _extract_from_cdp(cdp_url)
        if cookie:
            return cookie
    except Exception as exc:
        logger.warning(f"Direct CDP cookie extraction failed: {exc}")

    proc: Optional[subprocess.Popen] = None
    tmp_root: Optional[Path] = None
    try:
        proc, tmp_root = await _launch_profile_copy_browser(cdp_url)
        if not proc:
            return None
        return await _extract_from_cdp(cdp_url)
    except Exception as exc:
        logger.error(f"Temporary browser cookie extraction failed: {exc}")
        return None
    finally:
        _cleanup_temp_browser(proc, tmp_root)


def extract_full_cookie_sync(cdp_url: str = DEFAULT_CDP_URL) -> Optional[str]:
    """Sync wrapper around ``extract_full_cookie_from_browser``."""
    return asyncio.run(extract_full_cookie_from_browser(cdp_url))
