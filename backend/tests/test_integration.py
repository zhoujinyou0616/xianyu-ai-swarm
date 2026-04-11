"""
Configurable end-to-end smoke test for the running bridge service.

Defaults are read-only. Live message sending is opt-in via environment
variables so routine validation does not touch real buyers by accident.
"""

from __future__ import annotations

import json
import os
import sys
import time
import urllib.error
import urllib.parse
import urllib.request

sys.stdout.reconfigure(encoding="utf-8", errors="replace")

BASE = os.getenv("XIANYU_TEST_BASE", "http://localhost:13000").rstrip("/")
TOKEN = os.getenv(
    "XIANYU_TEST_TOKEN",
    "this-is-a-test-secret-key-for-dev-only-32chars-plus",
)
TEST_ACCOUNT_ID = os.getenv("XIANYU_TEST_ACCOUNT_ID", "").strip()
ALLOW_MESSAGE_SEND = os.getenv("XIANYU_ALLOW_MESSAGE_SEND", "").strip().lower() in {
    "1",
    "true",
    "yes",
}
HEADERS = {
    "Authorization": f"Bearer {TOKEN}",
    "Content-Type": "application/json",
}


def api(method: str, path: str, data: dict | None = None):
    body = json.dumps(data, ensure_ascii=False).encode("utf-8") if data is not None else None
    req = urllib.request.Request(f"{BASE}{path}", data=body, headers=HEADERS, method=method)
    try:
        with urllib.request.urlopen(req, timeout=10) as resp:
            raw = resp.read().decode("utf-8")
            return resp.status, json.loads(raw) if raw else {}
    except urllib.error.HTTPError as exc:
        raw = exc.read().decode("utf-8")
        try:
            payload = json.loads(raw)
        except json.JSONDecodeError:
            payload = {"detail": raw}
        return exc.code, payload


def assert_status(status: int, expected: int, label: str) -> None:
    assert status == expected, f"{label} failed: expected {expected}, got {status}"


def print_step(step: int, label: str) -> None:
    print(f"\n[{step}] {label}...")


def main() -> None:
    print("=" * 60)
    print("Bridge Integration Smoke Test")
    print(f"BASE={BASE}")
    print(f"ALLOW_MESSAGE_SEND={ALLOW_MESSAGE_SEND}")
    print("=" * 60)

    print_step(1, "Health check")
    status, data = api("GET", "/health")
    assert_status(status, 200, "health")
    assert data.get("status") == "ok"
    print(f"  OK: version={data.get('version')}, timestamp={data.get('timestamp')}")

    print_step(2, "Docs and panel")
    with urllib.request.urlopen(f"{BASE}/docs", timeout=5) as resp:
        assert resp.status == 200
        print(f"  OK: /docs -> {resp.status}")
    with urllib.request.urlopen(f"{BASE}/", timeout=5) as resp:
        html = resp.read()
        assert resp.status == 200
        assert len(html) > 1000
        print(f"  OK: / -> {resp.status}, bytes={len(html)}")

    print_step(3, "Account list")
    status, data = api("GET", "/api/accounts")
    assert_status(status, 200, "accounts")
    accounts = data.get("accounts", [])
    assert accounts, "No accounts found"
    if TEST_ACCOUNT_ID:
        account = next((item for item in accounts if item.get("id") == TEST_ACCOUNT_ID), None)
        assert account, f"Configured account_id not found: {TEST_ACCOUNT_ID}"
    else:
        account = accounts[0]
    account_id = account["id"]
    print(f"  OK: using account_id={account_id}, connected={account.get('connected')}")

    print_step(4, "Conversations")
    status, data = api("GET", f"/api/conversations?account_id={urllib.parse.quote(account_id)}")
    assert_status(status, 200, "conversations")
    conversations = data.get("conversations", [])
    print(f"  OK: count={len(conversations)}")

    print_step(5, "Messages")
    status, data = api(
        "GET",
        f"/api/messages?account_id={urllib.parse.quote(account_id)}&limit=5",
    )
    assert_status(status, 200, "messages")
    messages = data.get("messages", [])
    print(f"  OK: count={len(messages)}")

    print_step(6, "Products")
    status, data = api("GET", f"/api/products?account_id={urllib.parse.quote(account_id)}")
    assert_status(status, 200, "products")
    products = data.get("products", [])
    print(f"  OK: count={len(products)}")

    print_step(7, "Negotiation rules")
    status, data = api("GET", "/api/negotiation/rules")
    assert_status(status, 200, "negotiation rules")
    assert "rules" in data
    print(f"  OK: enabled={data.get('enabled')}, rule_count={len(data.get('rules', []))}")

    print_step(8, "Negotiation classify")
    status, data = api(
        "POST",
        "/api/negotiation/classify",
        {
            "message_text": "2500卖不卖",
            "conversation_history": [],
            "current_round": 0,
        },
    )
    assert_status(status, 200, "negotiation classify")
    assert data.get("is_bargain") is True
    assert data.get("bargain_type") == "explicit_offer"
    print(f"  OK: {data}")

    print_step(9, "Orchestrator analyze")
    status, data = api(
        "POST",
        "/api/orchestrator/analyze",
        {
            "account_id": account_id,
            "conversation_id": f"smoke-{int(time.time())}",
            "peer_user_id": "smoke-buyer",
            "content": "2500卖不卖",
        },
    )
    assert_status(status, 200, "orchestrator analyze")
    product_resolution = data.get("product_resolution", {})
    decision = data.get("negotiation_decision")
    if not product_resolution.get("locked"):
        assert "product_unresolved" in data.get("risk_flags", [])
        if decision:
            assert decision.get("action") != "accept_offer"
    print(
        f"  OK: product_resolution={product_resolution}, "
        f"risk_flags={data.get('risk_flags')}"
    )

    print_step(10, "Strategy and stats")
    status, data = api(
        "GET",
        f"/api/settings/strategy?account_id={urllib.parse.quote(account_id)}",
    )
    assert_status(status, 200, "strategy")
    print(f"  OK: auto_mode={data.get('auto_mode')}")

    status, data = api("GET", f"/api/stats/daily?account_id={urllib.parse.quote(account_id)}")
    assert_status(status, 200, "daily stats")
    print(f"  OK: daily_keys={sorted(data.keys())}")

    status, data = api("GET", f"/api/stats/summary?account_id={urllib.parse.quote(account_id)}")
    assert_status(status, 200, "summary stats")
    print(f"  OK: summary_keys={sorted(data.keys())}")

    print_step(11, "Negotiation rounds lookup")
    if conversations:
        conversation_id = conversations[0]["conversation_id"]
        status, data = api(
            "GET",
            "/api/negotiation/rounds/"
            f"{urllib.parse.quote(conversation_id)}?account_id={urllib.parse.quote(account_id)}&limit=5",
        )
        assert_status(status, 200, "negotiation rounds")
        print(f"  OK: rounds={data.get('total')}")
    else:
        print("  SKIP: no conversations available")

    print_step(12, "Optional live send")
    if ALLOW_MESSAGE_SEND and conversations:
        conv = conversations[0]
        status, data = api(
            "POST",
            "/api/messages",
            {
                "account_id": account_id,
                "conversation_id": conv["conversation_id"],
                "peer_user_id": conv["peer_user_id"],
                "content": f"integration smoke {int(time.time())}",
            },
        )
        assert_status(status, 200, "live send")
        print(f"  OK: {data}")
    else:
        print("  SKIP: live send disabled by default")

    print("\n" + "=" * 60)
    print("ALL SMOKE CHECKS PASSED")
    print("=" * 60)


if __name__ == "__main__":
    main()
