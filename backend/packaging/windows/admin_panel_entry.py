"""Desktop launcher for the local Xianyu admin panel."""

from __future__ import annotations

import argparse
import ctypes
import os
import subprocess
import sys
import time
import urllib.parse
import urllib.request
from pathlib import Path

import webview


WINDOW_TITLE = "咸鱼 AI 客服管理后台"
DEFAULT_HOST = "127.0.0.1"
DEFAULT_PORT = 13000
DEFAULT_SECRET = ""


def message_box(text: str, title: str, icon: int) -> None:
    ctypes.windll.user32.MessageBoxW(None, text, title, icon)


def is_frozen() -> bool:
    return bool(getattr(sys, "frozen", False))


def runtime_root() -> Path:
    if is_frozen():
        return Path(sys.executable).resolve().parent
    return Path(__file__).resolve().parents[2]


def app_dir() -> Path:
    root = runtime_root()
    if (root / "app").exists():
        return root / "app"
    return root


def env_path() -> Path:
    return app_dir() / ".env"


def backend_executable() -> Path:
    return app_dir() / "XianyuBridgeBackend.exe"


def parse_env_file(path: Path) -> dict[str, str]:
    values: dict[str, str] = {}
    if not path.exists():
        return values
    for raw_line in path.read_text(encoding="utf-8").splitlines():
        line = raw_line.strip()
        if not line or line.startswith("#") or "=" not in line:
            continue
        key, value = line.split("=", 1)
        values[key.strip()] = value.strip()
    return values


def bridge_config() -> tuple[str, str]:
    values = parse_env_file(env_path())
    host = os.environ.get("XIANYU_BRIDGE_HOST") or values.get("XIANYU_BRIDGE_HOST") or DEFAULT_HOST
    port = os.environ.get("XIANYU_BRIDGE_PORT") or values.get("XIANYU_BRIDGE_PORT") or str(DEFAULT_PORT)
    secret = os.environ.get("XIANYU_BRIDGE_SECRET") or values.get("XIANYU_BRIDGE_SECRET") or DEFAULT_SECRET
    base_url = f"http://{host}:{port}"
    return base_url, secret


def health_url(base_url: str) -> str:
    return f"{base_url.rstrip('/')}/health"


def desktop_url(base_url: str, secret: str) -> str:
    query = urllib.parse.urlencode(
        {
            "bridge_url": base_url.rstrip("/"),
            "bridge_token": secret,
            "desktop": "1",
        }
    )
    return f"{base_url.rstrip('/')}/?{query}"


def wait_for_service(base_url: str, timeout_seconds: int = 20) -> bool:
    deadline = time.time() + timeout_seconds
    while time.time() < deadline:
        try:
            with urllib.request.urlopen(health_url(base_url), timeout=3) as response:
                if response.status == 200:
                    return True
        except Exception:
            time.sleep(1)
    return False


def start_local_backend() -> bool:
    backend = backend_executable()
    if not backend.exists():
        return False

    creationflags = 0
    creationflags |= getattr(subprocess, "CREATE_NEW_PROCESS_GROUP", 0)
    creationflags |= getattr(subprocess, "DETACHED_PROCESS", 0)
    creationflags |= getattr(subprocess, "CREATE_NO_WINDOW", 0)

    subprocess.Popen(
        [str(backend)],
        cwd=str(app_dir()),
        creationflags=creationflags,
        stdout=subprocess.DEVNULL,
        stderr=subprocess.DEVNULL,
    )
    return True


def ensure_service_ready(base_url: str) -> bool:
    if wait_for_service(base_url, timeout_seconds=3):
        return True
    if start_local_backend():
        return wait_for_service(base_url, timeout_seconds=25)
    return False


def parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser(description=WINDOW_TITLE)
    parser.add_argument("--check", action="store_true", help="仅检查配置和服务可用性")
    parser.add_argument("--print-url", action="store_true", help="输出桌面窗口加载地址")
    return parser.parse_args()


def main() -> int:
    args = parse_args()
    base_url, secret = bridge_config()
    url = desktop_url(base_url, secret)

    if args.print_url:
        print(url)
        return 0

    healthy = ensure_service_ready(base_url)

    if args.check:
        if not healthy:
            print(f"service_unavailable {base_url}")
            return 1
        if not secret:
            print("missing_bridge_secret")
            return 2
        print(url)
        return 0

    if not healthy:
        message_box(
            f"本地服务未启动或健康检查失败。\n\n服务地址：{base_url}\n请先确认服务已安装并正在运行。",
            WINDOW_TITLE,
            0x10,
        )
        return 1
    if not secret:
        message_box(
            f"缺少 Bridge Secret。\n\n请检查配置文件：\n{env_path()}",
            WINDOW_TITLE,
            0x10,
        )
        return 2

    webview.create_window(
        WINDOW_TITLE,
        url=url,
        width=1480,
        height=960,
        min_size=(1180, 760),
        text_select=True,
        confirm_close=False,
        background_color="#f3f6fa",
    )
    webview.start(private_mode=False)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
