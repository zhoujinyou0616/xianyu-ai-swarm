#!/usr/bin/env python3
from __future__ import annotations

import argparse
import asyncio
import json
import statistics
import time
from dataclasses import asdict, dataclass, field
from typing import Any, Dict, List, Optional
from uuid import uuid4

import httpx


@dataclass
class StepResult:
    name: str
    ok: bool
    latency_ms: float
    detail: str = ""
    payload: Dict[str, Any] = field(default_factory=dict)


@dataclass
class UserRun:
    user_index: int
    ok: bool
    total_ms: float
    steps: List[StepResult]


async def timed_request(
    client: httpx.AsyncClient,
    method: str,
    url: str,
    *,
    headers: Optional[Dict[str, str]] = None,
    json_body: Optional[Dict[str, Any]] = None,
    name: str,
) -> StepResult:
    started = time.perf_counter()
    try:
        response = await client.request(method, url, headers=headers, json=json_body)
        latency_ms = round((time.perf_counter() - started) * 1000, 2)
        body: Dict[str, Any] = {}
        try:
            body = response.json()
        except Exception:
            body = {"raw": response.text[:200]}
        ok = response.status_code < 400
        detail = f"HTTP {response.status_code}"
        return StepResult(
            name=name,
            ok=ok,
            latency_ms=latency_ms,
            detail=detail,
            payload=summarize_payload(name, body),
        )
    except Exception as exc:
        latency_ms = round((time.perf_counter() - started) * 1000, 2)
        return StepResult(name=name, ok=False, latency_ms=latency_ms, detail=str(exc))


async def run_user(
    user_index: int,
    *,
    base_url: str,
    username: str,
    password: str,
) -> UserRun:
    started = time.perf_counter()
    steps: List[StepResult] = []
    async with httpx.AsyncClient(timeout=20.0, verify=False, follow_redirects=True) as client:
        login = await timed_request(
            client,
            "POST",
            f"{base_url}/api/v1/auth/login",
            json_body={"username": username, "password": password},
            name="login",
        )
        steps.append(login)
        if not login.ok:
            return UserRun(
                user_index=user_index,
                ok=False,
                total_ms=round((time.perf_counter() - started) * 1000, 2),
                steps=steps,
            )

        token = login.payload.get("access_token")
        login.payload.pop("access_token", None)
        headers = {"Authorization": f"Bearer {token}"} if token else {}

        conversations = await timed_request(
            client,
            "GET",
            f"{base_url}/api/v1/messages/conversations",
            headers=headers,
            name="list_conversations",
        )
        steps.append(conversations)

        products = await timed_request(
            client,
            "GET",
            f"{base_url}/api/v1/products",
            headers=headers,
            name="list_products",
        )
        steps.append(products)

        templates = await timed_request(
            client,
            "GET",
            f"{base_url}/api/v1/templates",
            headers=headers,
            name="list_templates",
        )
        steps.append(templates)

        devices = await timed_request(
            client,
            "GET",
            f"{base_url}/api/v1/browser-agents/devices",
            headers=headers,
            name="list_browser_agents",
        )
        steps.append(devices)

        conversation_id = conversations.payload.get("first_conversation_id")
        if conversations.ok and conversation_id:
            messages = await timed_request(
                client,
                "GET",
                f"{base_url}/api/v1/messages/conversations/{conversation_id}/messages",
                headers=headers,
                name="conversation_messages",
            )
            steps.append(messages)

            latest_customer_id = messages.payload.get("latest_customer_message_id")
            if latest_customer_id:
                assistant = await timed_request(
                    client,
                    "GET",
                    f"{base_url}/api/v1/messages/{latest_customer_id}/ai-assistant",
                    headers=headers,
                    name="ai_assistant",
                )
                steps.append(assistant)

        create_template = await timed_request(
            client,
            "POST",
            f"{base_url}/api/v1/templates",
            headers=headers,
            json_body={
                "name": f"压测模板-{user_index}-{uuid4().hex[:6]}",
                "category": "压测",
                "scene": f"并发验收-{user_index}",
                "content": "这是 10 用户并发回归测试创建的模板。",
            },
            name="create_template",
        )
        steps.append(create_template)

    ok = all(step.ok for step in steps)
    return UserRun(
        user_index=user_index,
        ok=ok,
        total_ms=round((time.perf_counter() - started) * 1000, 2),
        steps=steps,
    )


def summarize_payload(step_name: str, payload: Dict[str, Any]) -> Dict[str, Any]:
    if step_name == "login":
        return {
            "token_type": payload.get("token_type"),
            "has_access_token": bool(payload.get("access_token")),
            "access_token": payload.get("access_token"),
        }
    if step_name == "list_conversations":
        conversations = payload.get("conversations") or []
        return {
            "total": payload.get("total", len(conversations)),
            "first_conversation_id": conversations[0].get("id") if conversations else None,
            "sample": [
                {
                    "id": item.get("id"),
                    "customer_name": item.get("customer_name"),
                    "unread_count": item.get("unread_count"),
                }
                for item in conversations[:3]
            ],
        }
    if step_name == "list_products":
        products = payload.get("products") or []
        return {
            "total": payload.get("total", len(products)),
            "sample": [item.get("name") for item in products[:3]],
        }
    if step_name == "list_templates":
        templates = payload.get("templates") or []
        return {
            "total": payload.get("total", len(templates)),
            "sample": [
                {
                    "name": item.get("name"),
                    "scene": item.get("scene"),
                }
                for item in templates[:3]
            ],
        }
    if step_name == "list_browser_agents":
        devices = payload.get("devices") or []
        return {
            "total": len(devices),
            "sample": [
                {
                    "id": item.get("id"),
                    "status": item.get("status"),
                    "login_state": item.get("login_state"),
                }
                for item in devices[:2]
            ],
        }
    if step_name == "conversation_messages":
        messages = payload.get("messages") or []
        return {
            "total": payload.get("total", len(messages)),
            "latest_customer_message_id": next(
                (
                    item.get("id")
                    for item in messages
                    if item.get("sender_type") == "customer"
                ),
                None,
            ),
            "sample": [
                {
                    "id": item.get("id"),
                    "sender_type": item.get("sender_type"),
                    "content": str(item.get("content") or "")[:60],
                }
                for item in messages[:3]
            ],
        }
    if step_name == "ai_assistant":
        return {
            "source": payload.get("source"),
            "confidence": payload.get("confidence"),
            "suggested_reply": str(payload.get("suggested_reply") or "")[:80],
        }
    if step_name == "create_template":
        template = payload.get("template") or {}
        return {
            "message": payload.get("message"),
            "template": {
                "id": template.get("id"),
                "name": template.get("name"),
                "scene": template.get("scene"),
            },
        }
    return payload


def build_report(runs: List[UserRun]) -> Dict[str, Any]:
    all_steps = [step for run in runs for step in run.steps]
    failures = [
        {
            "user_index": run.user_index,
            "step": step.name,
            "detail": step.detail,
        }
        for run in runs
        for step in run.steps
        if not step.ok
    ]
    step_latencies: Dict[str, List[float]] = {}
    for step in all_steps:
        step_latencies.setdefault(step.name, []).append(step.latency_ms)

    return {
        "users_total": len(runs),
        "users_passed": sum(1 for run in runs if run.ok),
        "users_failed": sum(1 for run in runs if not run.ok),
        "p95_total_ms": round(
            statistics.quantiles([run.total_ms for run in runs], n=20)[-1], 2
        )
        if len(runs) >= 2
        else runs[0].total_ms,
        "step_latency_ms": {
            name: {
                "avg": round(statistics.mean(values), 2),
                "max": round(max(values), 2),
            }
            for name, values in sorted(step_latencies.items())
        },
        "failures": failures,
        "runs": [asdict(run) for run in runs],
    }


async def main() -> None:
    parser = argparse.ArgumentParser(description="10 用户 API 并发回归")
    parser.add_argument("--base-url", default="http://127.0.0.1:22400")
    parser.add_argument("--username", default="admin")
    parser.add_argument("--password", default="XianyuAI@2026")
    parser.add_argument("--users", type=int, default=10)
    args = parser.parse_args()

    runs = await asyncio.gather(
        *[
            run_user(
                index + 1,
                base_url=args.base_url.rstrip("/"),
                username=args.username,
                password=args.password,
            )
            for index in range(args.users)
        ]
    )
    report = build_report(runs)
    print(json.dumps(report, ensure_ascii=False, indent=2))


if __name__ == "__main__":
    asyncio.run(main())
