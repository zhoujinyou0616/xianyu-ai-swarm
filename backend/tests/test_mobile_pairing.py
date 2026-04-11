from __future__ import annotations

import json
from pathlib import Path

from fastapi.testclient import TestClient

from xianyu_bridge.config import get_settings
from xianyu_bridge.db import init_db
from xianyu_bridge.http_api import create_app


class DummyAccountManager:
    def __init__(self) -> None:
        self.slots = {}
        self._last_errors = {}


class DummyPipeline:
    pass


def build_client(tmp_path: Path) -> TestClient:
    db_path = tmp_path / "pairing.db"
    engine = init_db(str(db_path))
    app = create_app(
        db_engine=engine,
        account_manager=DummyAccountManager(),
        pipeline=DummyPipeline(),
    )
    return TestClient(app)


def auth_headers() -> dict[str, str]:
    settings = get_settings()
    return {"Authorization": f"Bearer {settings.bridge_secret}"}


def test_mobile_pairing_session_claim_and_device_token_access(tmp_path: Path) -> None:
    client = build_client(tmp_path)

    meta = client.get("/api/mobile/pairing/meta", headers=auth_headers())
    assert meta.status_code == 200
    meta_payload = meta.json()
    assert meta_payload["suggested_base_url"]
    assert meta_payload["base_url_candidates"]

    created = client.post(
        "/api/mobile/pairing-sessions",
        headers=auth_headers(),
        json={"bridge_url": "http://192.168.3.106:13010", "label": "QA phone"},
    )
    assert created.status_code == 200
    session_payload = created.json()
    assert session_payload["session_id"]
    assert session_payload["bridge_url"] == "http://192.168.3.106:13010"
    assert session_payload["pairing_payload"]
    assert "<svg" in session_payload["qr_svg"]

    claimed = client.post(
        "/api/mobile/pairing/claim",
        json={
            "session_id": session_payload["session_id"],
            "pairing_token": json.loads(session_payload["pairing_payload"])["pairing_token"],
            "device_name": "Pixel QA",
            "device_model": "Pixel 8",
            "app_version": "1.0.0",
            "platform": "android",
        },
    )
    assert claimed.status_code == 200
    claimed_payload = claimed.json()
    device_token = claimed_payload["config"]["access_token"]
    device_id = claimed_payload["device"]["id"]
    assert device_token
    assert claimed_payload["config"]["bridge_url"] == "http://192.168.3.106:13010"

    session_status = client.get(
        f"/api/mobile/pairing-sessions/{session_payload['session_id']}",
        headers=auth_headers(),
    )
    assert session_status.status_code == 200
    assert session_status.json()["status"] == "claimed"

    devices = client.get("/api/mobile/devices", headers=auth_headers())
    assert devices.status_code == 200
    assert devices.json()["total"] == 1

    mobile_headers = {"Authorization": f"Bearer {device_token}"}
    account_list = client.get("/api/accounts", headers=mobile_headers)
    assert account_list.status_code == 200
    assert account_list.json()["accounts"] == []

    revoked = client.delete(f"/api/mobile/devices/{device_id}", headers=auth_headers())
    assert revoked.status_code == 200

    rejected = client.get("/api/accounts", headers=mobile_headers)
    assert rejected.status_code == 401
