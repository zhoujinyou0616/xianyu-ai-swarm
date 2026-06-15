"""
Cloudflare Tunnel integration for cross-network mobile access.

Manages cloudflared as a subprocess to create a public tunnel URL
that routes traffic to the local backend, replacing the OpenZiti approach.
"""

from __future__ import annotations

import asyncio
import os
import re
import shutil
import subprocess
import sys
import threading
import time
from pathlib import Path
from typing import Any

from loguru import logger


_LOCK = threading.Lock()
_PROCESS: subprocess.Popen | None = None
_TUNNEL_URL: str = ""
_STATUS: dict[str, Any] = {
    "running": False,
    "url": "",
    "pid": None,
    "error": None,
}
_LOCAL_PORT: int = 13000
_SHUTDOWN = threading.Event()


def _find_cloudflared() -> str | None:
    """Locate the cloudflared binary."""
    if path := shutil.which("cloudflared"):
        return path
    candidates: list[Path] = []
    if sys.platform == "win32":
        local_app = os.environ.get("LOCALAPPDATA", "")
        if local_app:
            candidates.append(Path(local_app) / "Microsoft" / "WinGet" / "Links" / "cloudflared.exe")
        program_files = os.environ.get("ProgramFiles", "")
        if program_files:
            candidates.append(Path(program_files) / "cloudflared" / "cloudflared.exe")
        program_files_x86 = os.environ.get("ProgramFiles(x86)", "")
        if program_files_x86:
            candidates.append(Path(program_files_x86) / "cloudflared" / "cloudflared.exe")
    for c in candidates:
        if c.is_file():
            return str(c)
    return None


def _parse_tunnel_url(line: str) -> str | None:
    """Extract the tunnel URL from a cloudflared log line."""
    m = re.search(r"https://[a-zA-Z0-9-]+\.trycloudflare\.com", line)
    return m.group(0) if m else None


def get_tunnel_status() -> dict[str, Any]:
    """Return the current tunnel status."""
    with _LOCK:
        return dict(_STATUS)


def get_tunnel_url() -> str:
    """Return the active tunnel URL, or empty string if not running."""
    with _LOCK:
        return _TUNNEL_URL


def start_tunnel(local_port: int) -> dict[str, Any]:
    """Start cloudflared quick tunnel in a background thread.

    Also launches a watchdog thread that auto-restarts the tunnel
    if it dies.
    """
    global _PROCESS, _TUNNEL_URL, _STATUS, _LOCAL_PORT
    _LOCAL_PORT = local_port
    _SHUTDOWN.clear()

    _spawn_tunnel()

    # Watchdog: auto-restart tunnel if it dies
    def _watchdog():
        while not _SHUTDOWN.is_set():
            _SHUTDOWN.wait(timeout=10)
            if _SHUTDOWN.is_set():
                break
            with _LOCK:
                alive = _PROCESS is not None and _PROCESS.poll() is None
            if not alive:
                logger.warning("Cloudflare Tunnel died, restarting in 5s...")
                time.sleep(5)
                if not _SHUTDOWN.is_set():
                    _spawn_tunnel()

    t = threading.Thread(target=_watchdog, daemon=True, name="cloudflared-watchdog")
    t.start()

    return dict(_STATUS)


def _spawn_tunnel() -> None:
    """Internal: spawn a single cloudflared process."""
    global _PROCESS, _TUNNEL_URL, _STATUS
    with _LOCK:
        if _PROCESS is not None and _PROCESS.poll() is None:
            return

        binary = _find_cloudflared()
        if not binary:
            error = "cloudflared not found. Install: winget install Cloudflare.cloudflared"
            logger.error(error)
            _STATUS.update(running=False, url="", pid=None, error=error)
            return

        cmd = [binary, "tunnel", "--url", f"http://127.0.0.1:{_LOCAL_PORT}", "--no-autoupdate"]
        logger.info("Starting Cloudflare Tunnel: {}", " ".join(cmd))

        try:
            proc = subprocess.Popen(
                cmd,
                stdout=subprocess.DEVNULL,
                stderr=subprocess.PIPE,
                creationflags=subprocess.CREATE_NO_WINDOW if sys.platform == "win32" else 0,
            )
        except OSError as exc:
            error = f"Failed to start cloudflared: {exc}"
            logger.error(error)
            _STATUS.update(running=False, url="", pid=None, error=error)
            return

        _PROCESS = proc
        _TUNNEL_URL = ""
        _STATUS.update(running=True, url="", pid=proc.pid, error=None)

        def _stderr_reader():
            global _PROCESS, _TUNNEL_URL
            url_found = False
            assert proc.stderr is not None
            for raw_line in proc.stderr:
                line = raw_line.decode("utf-8", errors="replace").rstrip()
                logger.debug("cloudflared: {}", line)
                if not url_found:
                    url = _parse_tunnel_url(line)
                    if url:
                        with _LOCK:
                            _TUNNEL_URL = url
                            _STATUS["url"] = url
                        url_found = True
                        logger.info("Cloudflare Tunnel active: {}", url)
            rc = proc.wait()
            with _LOCK:
                _PROCESS = None
                _TUNNEL_URL = ""
                _STATUS.update(running=False, url="", pid=None)
                if not url_found:
                    _STATUS["error"] = f"cloudflared exited (code {rc}) before URL assigned"
            logger.info("Cloudflare Tunnel stopped (exit code {})", rc)

        t = threading.Thread(target=_stderr_reader, daemon=True, name="cloudflared-reader")
        t.start()


def stop_tunnel() -> None:
    """Terminate the cloudflared process and stop the watchdog."""
    global _PROCESS, _TUNNEL_URL, _STATUS
    _SHUTDOWN.set()
    with _LOCK:
        proc = _PROCESS
        if proc is None:
            return
        logger.info("Stopping Cloudflare Tunnel (pid={})...", proc.pid)
        try:
            proc.terminate()
        except OSError:
            pass
        _PROCESS = None
        _TUNNEL_URL = ""
        _STATUS.update(running=False, url="", pid=None, error=None)


async def wait_for_tunnel_url(timeout: float = 30.0) -> str | None:
    """Wait until the tunnel URL is available or timeout expires."""
    deadline = time.monotonic() + timeout
    while time.monotonic() < deadline:
        url = get_tunnel_url()
        if url:
            return url
        await asyncio.sleep(0.5)
    return None
