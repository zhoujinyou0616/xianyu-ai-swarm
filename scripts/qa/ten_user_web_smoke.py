#!/usr/bin/env python3
from __future__ import annotations

import argparse
import json
import subprocess
import sys
import time
from dataclasses import asdict, dataclass, field
from typing import List

from playwright.sync_api import sync_playwright


@dataclass
class BrowserRun:
    user_index: int
    ok: bool
    total_ms: float
    current_url: str
    title: str
    checks: List[str] = field(default_factory=list)
    errors: List[str] = field(default_factory=list)


def run_browser_user(
    user_index: int,
    *,
    web_url: str,
    api_url: str,
    username: str,
    password: str,
) -> BrowserRun:
    started = time.perf_counter()
    errors: List[str] = []
    checks: List[str] = []
    phase = "launch"
    current_url = ""
    title = ""

    try:
        with sync_playwright() as p:
            browser = p.chromium.launch(headless=True)
            page = browser.new_page(viewport={"width": 430, "height": 932})
            page.on("pageerror", lambda exc: errors.append(f"pageerror: {exc}"))
            page.on("console", lambda msg: errors.append(f"console-{msg.type}: {msg.text}") if msg.type == "error" else None)

            try:
                phase = "goto_login"
                page.goto(web_url, wait_until="domcontentloaded", timeout=30000)

                phase = "fill_server_url"
                inputs = page.locator("input")
                inputs.nth(0).fill(api_url)

                phase = "fill_username"
                inputs.nth(1).fill(username)

                phase = "fill_password"
                inputs.nth(2).fill(password)

                phase = "submit_login"
                page.get_by_role("button", name="登录商家后台").click()

                phase = "wait_dashboard"
                page.wait_for_function(
                    "() => document.title === '消息中心' || document.body.innerText.includes('今天优先处理')",
                    timeout=45000,
                )
                checks.append("login_success")

                phase = "open_product_tab"
                page.get_by_text("商品").click()

                phase = "wait_product_tab"
                page.get_by_text("真实商品信息").wait_for(timeout=20000)
                checks.append("product_tab")

                phase = "open_my_tab"
                page.get_by_text("我的").click()

                phase = "wait_my_tab"
                page.get_by_text("商家助手").wait_for(timeout=20000)
                checks.append("my_tab")

                phase = "open_browser_agent"
                page.get_by_text("浏览器执行器", exact=True).click()

                phase = "wait_browser_agent"
                page.get_by_text("已绑定设备").wait_for(timeout=20000)
                checks.append("browser_agent_screen")

                phase = "back_navigation"
                page.go_back()
                page.get_by_text("商家助手").wait_for(timeout=20000)
                checks.append("back_navigation")
            except Exception as exc:
                errors.append(f"{phase}: {exc}")
            finally:
                current_url = page.url
                try:
                    title = page.title()
                except Exception as exc:
                    title = f"title_unavailable: {exc}"
                browser.close()
    except Exception as exc:
        errors.append(f"bootstrap: {exc}")

    return BrowserRun(
        user_index=user_index,
        ok=not errors,
        total_ms=round((time.perf_counter() - started) * 1000, 2),
        current_url=current_url,
        title=title,
        checks=checks,
        errors=errors,
    )


def main() -> None:
    parser = argparse.ArgumentParser(description="10 用户 Web 并发冒烟")
    parser.add_argument("--web-url", default="http://127.0.0.1:22401/")
    parser.add_argument("--api-url", default="http://127.0.0.1:22400")
    parser.add_argument("--username", default="admin")
    parser.add_argument("--password", default="XianyuAI@2026")
    parser.add_argument("--users", type=int, default=10)
    parser.add_argument("--worker-index", type=int, default=None)
    args = parser.parse_args()

    if args.worker_index is not None:
        run = run_browser_user(
            args.worker_index,
            web_url=args.web_url,
            api_url=args.api_url,
            username=args.username,
            password=args.password,
        )
        print(json.dumps(asdict(run), ensure_ascii=False))
        return

    processes = []
    for index in range(args.users):
        cmd = [
            sys.executable,
            __file__,
            "--web-url",
            args.web_url,
            "--api-url",
            args.api_url,
            "--username",
            args.username,
            "--password",
            args.password,
            "--worker-index",
            str(index + 1),
        ]
        processes.append(subprocess.Popen(cmd, stdout=subprocess.PIPE, stderr=subprocess.PIPE, text=True))

    runs = []
    for process in processes:
        stdout, stderr = process.communicate()
        if process.returncode == 0:
            runs.append(BrowserRun(**json.loads(stdout.strip())))
            continue
        runs.append(
            BrowserRun(
                user_index=len(runs) + 1,
                ok=False,
                total_ms=0.0,
                current_url="",
                title="",
                errors=[stderr.strip() or stdout.strip() or f"worker exited {process.returncode}"],
            )
        )

    report = {
        "users_total": len(runs),
        "users_passed": sum(1 for run in runs if run.ok),
        "users_failed": sum(1 for run in runs if not run.ok),
        "runs": [asdict(run) for run in runs],
    }
    print(json.dumps(report, ensure_ascii=False, indent=2))


if __name__ == "__main__":
    main()
