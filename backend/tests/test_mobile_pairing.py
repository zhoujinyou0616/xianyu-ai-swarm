from __future__ import annotations

import json
import os
import shutil
from pathlib import Path

from fastapi.testclient import TestClient

os.environ.setdefault("XIANYU_BRIDGE_SECRET", "this-is-a-test-secret-key-for-dev-only-32chars-plus")
os.environ.setdefault("XIANYU_ENCRYPTION_KEY", "9U8xXh_a0m7N9W4g0WPU2v5El3m6IqYw5vXHsl7kHfA=")

from xianyu_bridge import mobile_pairing_api
from xianyu_bridge.config import get_settings
from xianyu_bridge.db import init_db
from xianyu_bridge.http_api import create_app
from xianyu_bridge.openziti_support import reset_openziti_runtime_state, set_openziti_runtime_state


class DummyAccountManager:
    def __init__(self) -> None:
        self.slots = {}
        self._last_errors = {}


class DummyPipeline:
    pass


def build_client(*, base_url: str = "http://testserver") -> TestClient:
    engine = init_db(":memory:")
    app = create_app(
        db_engine=engine,
        account_manager=DummyAccountManager(),
        pipeline=DummyPipeline(),
    )
    return TestClient(app, base_url=base_url)


def auth_headers() -> dict[str, str]:
    settings = get_settings()
    return {"Authorization": f"Bearer {settings.bridge_secret}"}


def make_case_dir(name: str) -> Path:
    root = Path(__file__).resolve().parent / "_artifacts"
    case_dir = root / name
    if case_dir.exists():
        shutil.rmtree(case_dir)
    case_dir.mkdir(parents=True, exist_ok=True)
    return case_dir


def test_mobile_pairing_session_claim_and_device_token_access() -> None:
    reset_openziti_runtime_state()
    client = build_client()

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


def test_mobile_pairing_meta_prefers_public_base_url_for_cross_network() -> None:
    reset_openziti_runtime_state()
    settings = get_settings()
    original_public_base_url = settings.bridge_public_base_url
    settings.bridge_public_base_url = "https://bridge.example.com"
    try:
        client = build_client(base_url="http://127.0.0.1:13000")

        meta = client.get("/api/mobile/pairing/meta", headers=auth_headers())
        assert meta.status_code == 200
        meta_payload = meta.json()
        assert meta_payload["public_base_url"] == "https://bridge.example.com"
        assert meta_payload["cross_network_ready"] is True
        assert meta_payload["recommended_network_mode"] == "public"
        assert meta_payload["suggested_base_url"] == "https://bridge.example.com"
        assert meta_payload["base_url_candidates"][0] == "https://bridge.example.com"

        created = client.post(
            "/api/mobile/pairing-sessions",
            headers=auth_headers(),
            json={"label": "Remote phone"},
        )
        assert created.status_code == 200
        assert created.json()["bridge_url"] == "https://bridge.example.com"
    finally:
        settings.bridge_public_base_url = original_public_base_url


def test_mobile_pairing_meta_prefers_tailnet_address_when_detected() -> None:
    reset_openziti_runtime_state()
    settings = get_settings()
    original_public_base_url = settings.bridge_public_base_url
    original_collect = mobile_pairing_api._collect_local_ipv4_addresses
    settings.bridge_public_base_url = ""
    mobile_pairing_api._collect_local_ipv4_addresses = lambda: ["100.88.77.66", "192.168.3.106"]
    try:
        client = build_client(base_url="http://127.0.0.1:13000")

        meta = client.get("/api/mobile/pairing/meta", headers=auth_headers())
        assert meta.status_code == 200
        meta_payload = meta.json()
        assert meta_payload["tailnet_base_url"].startswith("http://100.88.77.66:")
        assert meta_payload["tailnet_candidates"] == [meta_payload["tailnet_base_url"]]
        assert meta_payload["cross_network_ready"] is True
        assert meta_payload["recommended_network_mode"] == "tailnet"
        assert meta_payload["suggested_base_url"] == meta_payload["tailnet_base_url"]
        assert meta_payload["base_url_candidates"][0] == meta_payload["tailnet_base_url"]
        assert any(url.startswith("http://192.168.3.106:") for url in meta_payload["base_url_candidates"])
    finally:
        mobile_pairing_api._collect_local_ipv4_addresses = original_collect
        settings.bridge_public_base_url = original_public_base_url


def test_mobile_pairing_meta_does_not_advertise_openziti_without_listener() -> None:
    reset_openziti_runtime_state()
    settings = get_settings()
    case_dir = make_case_dir("openziti-without-listener")
    original = {
        "openziti_enabled": settings.openziti_enabled,
        "openziti_service_name": settings.openziti_service_name,
        "openziti_identity_path": settings.openziti_identity_path,
        "openziti_intercept_scheme": settings.openziti_intercept_scheme,
        "openziti_intercept_host": settings.openziti_intercept_host,
        "openziti_intercept_port": settings.openziti_intercept_port,
        "openziti_mobile_enrollment_jwt_path": settings.openziti_mobile_enrollment_jwt_path,
    }
    identity_path = case_dir / "server.identity.json"
    jwt_path = case_dir / "mobile.jwt"
    identity_path.write_text('{"ztAPI":"https://controller.example.com/edge/client/v1"}', encoding="utf-8")
    jwt_path.write_text("header.payload.signature", encoding="utf-8")
    settings.openziti_enabled = True
    settings.openziti_service_name = "xianyu-bridge-service"
    settings.openziti_identity_path = str(identity_path)
    settings.openziti_intercept_scheme = "http"
    settings.openziti_intercept_host = "xianyu-bridge.ziti"
    settings.openziti_intercept_port = 13000
    settings.openziti_mobile_enrollment_jwt_path = str(jwt_path)
    try:
        client = build_client(base_url="http://127.0.0.1:13000")

        meta = client.get("/api/mobile/pairing/meta", headers=auth_headers())
        assert meta.status_code == 200
        meta_payload = meta.json()
        assert meta_payload["openziti_ready"] is False
        assert meta_payload["openziti_bootstrap_ready"] is False
        assert meta_payload["recommended_network_mode"] != "openziti"
        assert meta_payload["suggested_base_url"] != "http://xianyu-bridge.ziti:13000"

        created = client.post(
            "/api/mobile/pairing-sessions",
            headers=auth_headers(),
            json={"bridge_url": "http://xianyu-bridge.ziti:13000", "label": "Unavailable OpenZiti phone"},
        )
        assert created.status_code == 409
        assert "listener is not active" in created.json()["detail"]
    finally:
        settings.openziti_enabled = original["openziti_enabled"]
        settings.openziti_service_name = original["openziti_service_name"]
        settings.openziti_identity_path = original["openziti_identity_path"]
        settings.openziti_intercept_scheme = original["openziti_intercept_scheme"]
        settings.openziti_intercept_host = original["openziti_intercept_host"]
        settings.openziti_intercept_port = original["openziti_intercept_port"]
        settings.openziti_mobile_enrollment_jwt_path = original["openziti_mobile_enrollment_jwt_path"]
        reset_openziti_runtime_state()


def test_mobile_pairing_meta_prefers_openziti_when_listener_and_bootstrap_ready() -> None:
    reset_openziti_runtime_state()
    settings = get_settings()
    case_dir = make_case_dir("openziti-ready")
    original = {
        "openziti_enabled": settings.openziti_enabled,
        "openziti_service_name": settings.openziti_service_name,
        "openziti_identity_path": settings.openziti_identity_path,
        "openziti_intercept_scheme": settings.openziti_intercept_scheme,
        "openziti_intercept_host": settings.openziti_intercept_host,
        "openziti_intercept_port": settings.openziti_intercept_port,
        "openziti_mobile_enrollment_jwt_path": settings.openziti_mobile_enrollment_jwt_path,
    }
    identity_path = case_dir / "server.identity.json"
    jwt_path = case_dir / "mobile.jwt"
    identity_path.write_text('{"ztAPI":"https://controller.example.com/edge/client/v1"}', encoding="utf-8")
    jwt_path.write_text("header.payload.signature", encoding="utf-8")
    settings.openziti_enabled = True
    settings.openziti_service_name = "xianyu-bridge-service"
    settings.openziti_identity_path = str(identity_path)
    settings.openziti_intercept_scheme = "http"
    settings.openziti_intercept_host = "xianyu-bridge.ziti"
    settings.openziti_intercept_port = 13000
    settings.openziti_mobile_enrollment_jwt_path = str(jwt_path)
    set_openziti_runtime_state(True, reason="test-listener-ready")
    try:
        client = build_client(base_url="http://127.0.0.1:13000")

        meta = client.get("/api/mobile/pairing/meta", headers=auth_headers())
        assert meta.status_code == 200
        meta_payload = meta.json()
        assert meta_payload["openziti_ready"] is True
        assert meta_payload["openziti_bootstrap_ready"] is True
        assert meta_payload["openziti_bootstrap_method"] == "enrollment_jwt"
        assert meta_payload["openziti_intercept_url"] == "http://xianyu-bridge.ziti:13000"
        assert meta_payload["recommended_network_mode"] == "openziti"
        assert meta_payload["suggested_base_url"] == "http://xianyu-bridge.ziti:13000"
        assert meta_payload["base_url_candidates"][0] == "http://xianyu-bridge.ziti:13000"
        assert meta_payload["cross_network_ready"] is True

        created = client.post(
            "/api/mobile/pairing-sessions",
            headers=auth_headers(),
            json={"label": "OpenZiti phone"},
        )
        assert created.status_code == 200
        created_payload = created.json()
        assert created_payload["transport_mode"] == "openziti"
        pairing_payload = json.loads(created_payload["pairing_payload"])
        assert pairing_payload["transport_mode"] == "openziti"
        assert pairing_payload["openziti"]["service_name"] == "xianyu-bridge-service"
        assert pairing_payload["openziti"]["bootstrap_method"] == "enrollment_jwt"
        assert pairing_payload["openziti"]["enrollment_jwt"] == "header.payload.signature"
    finally:
        settings.openziti_enabled = original["openziti_enabled"]
        settings.openziti_service_name = original["openziti_service_name"]
        settings.openziti_identity_path = original["openziti_identity_path"]
        settings.openziti_intercept_scheme = original["openziti_intercept_scheme"]
        settings.openziti_intercept_host = original["openziti_intercept_host"]
        settings.openziti_intercept_port = original["openziti_intercept_port"]
        settings.openziti_mobile_enrollment_jwt_path = original["openziti_mobile_enrollment_jwt_path"]
        reset_openziti_runtime_state()


def test_openziti_enrollment_jwt_is_consumed_after_first_pairing_session() -> None:
    reset_openziti_runtime_state()
    settings = get_settings()
    case_dir = make_case_dir("openziti-consume-jwt")
    original = {
        "openziti_enabled": settings.openziti_enabled,
        "openziti_service_name": settings.openziti_service_name,
        "openziti_identity_path": settings.openziti_identity_path,
        "openziti_intercept_scheme": settings.openziti_intercept_scheme,
        "openziti_intercept_host": settings.openziti_intercept_host,
        "openziti_intercept_port": settings.openziti_intercept_port,
        "openziti_mobile_enrollment_jwt_path": settings.openziti_mobile_enrollment_jwt_path,
    }
    identity_path = case_dir / "server.identity.json"
    jwt_path = case_dir / "mobile.jwt"
    identity_path.write_text('{"ztAPI":"https://controller.example.com/edge/client/v1"}', encoding="utf-8")
    jwt_path.write_text("header.payload.signature", encoding="utf-8")
    settings.openziti_enabled = True
    settings.openziti_service_name = "xianyu-bridge-service"
    settings.openziti_identity_path = str(identity_path)
    settings.openziti_intercept_scheme = "http"
    settings.openziti_intercept_host = "xianyu-bridge.ziti"
    settings.openziti_intercept_port = 13000
    settings.openziti_mobile_enrollment_jwt_path = str(jwt_path)
    set_openziti_runtime_state(True, reason="test-listener-ready")
    try:
        client = build_client(base_url="http://127.0.0.1:13000")

        first_created = client.post(
            "/api/mobile/pairing-sessions",
            headers=auth_headers(),
            json={"label": "First OpenZiti phone"},
        )
        assert first_created.status_code == 200
        assert first_created.json()["transport_mode"] == "openziti"
        assert Path(f"{jwt_path}.used").is_file()

        meta = client.get("/api/mobile/pairing/meta", headers=auth_headers())
        assert meta.status_code == 200
        meta_payload = meta.json()
        assert meta_payload["openziti_ready"] is True
        assert meta_payload["openziti_bootstrap_ready"] is False
        assert meta_payload["recommended_network_mode"] != "openziti"

        second_created = client.post(
            "/api/mobile/pairing-sessions",
            headers=auth_headers(),
            json={"bridge_url": "http://xianyu-bridge.ziti:13000", "label": "Second OpenZiti phone"},
        )
        assert second_created.status_code == 409
        assert "bootstrap is unavailable" in second_created.json()["detail"]
    finally:
        settings.openziti_enabled = original["openziti_enabled"]
        settings.openziti_service_name = original["openziti_service_name"]
        settings.openziti_identity_path = original["openziti_identity_path"]
        settings.openziti_intercept_scheme = original["openziti_intercept_scheme"]
        settings.openziti_intercept_host = original["openziti_intercept_host"]
        settings.openziti_intercept_port = original["openziti_intercept_port"]
        settings.openziti_mobile_enrollment_jwt_path = original["openziti_mobile_enrollment_jwt_path"]
        reset_openziti_runtime_state()
