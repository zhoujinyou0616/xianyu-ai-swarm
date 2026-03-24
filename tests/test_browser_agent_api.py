import pytest
import httpx

from backend.api.main import app
from backend.api.routes.auth import create_token
from database import BrowserAgentDevice, BrowserAgentTask, SessionLocal


def auth_headers():
    token = create_token("test-admin", "admin", "admin")
    return {"Authorization": f"Bearer {token}"}


def clear_browser_agent_tables():
    db = SessionLocal()
    try:
        db.query(BrowserAgentTask).delete()
        db.query(BrowserAgentDevice).delete()
        db.commit()
    finally:
        db.close()


@pytest.mark.asyncio
async def test_pair_claim_and_complete_task_flow():
    clear_browser_agent_tables()
    transport = httpx.ASGITransport(app=app)

    async with httpx.AsyncClient(transport=transport, base_url="http://test") as client:
        create_response = await client.post(
            "/api/v1/browser-agents/pairings",
            headers=auth_headers(),
            json={"label": "测试电脑"},
        )
        assert create_response.status_code == 200
        pair_device = create_response.json()["device"]
        assert pair_device["pair_code"]

        claim_response = await client.post(
            "/api/v1/browser-agents/agent/claim",
            json={
                "pair_code": pair_device["pair_code"],
                "label": "测试电脑",
                "platform": "macos",
                "app_version": "0.1.0",
            },
        )
        assert claim_response.status_code == 200
        claim_payload = claim_response.json()
        agent_token = claim_payload["agent_token"]
        device_id = claim_payload["device"]["id"]

        task_response = await client.post(
            f"/api/v1/browser-agents/devices/{device_id}/tasks",
            headers=auth_headers(),
            json={"task_type": "check_login_state", "payload": {}},
        )
        assert task_response.status_code == 200

        next_task_response = await client.get(
            "/api/v1/browser-agents/agent/tasks/next",
            headers={"X-Agent-Token": agent_token},
        )
        assert next_task_response.status_code == 200
        task = next_task_response.json()["task"]
        assert task["status"] == "in_progress"
        assert task["task_type"] == "check_login_state"

        complete_response = await client.post(
            f"/api/v1/browser-agents/agent/tasks/{task['id']}/result",
            headers={"X-Agent-Token": agent_token},
            json={
                "status": "completed",
                "result": {"login_state": "logged_in"},
                "current_url": "https://www.goofish.com/im",
                "page_title": "闲鱼",
                "login_state": "logged_in",
            },
        )
        assert complete_response.status_code == 200
        assert complete_response.json()["task"]["status"] == "completed"

        devices_response = await client.get("/api/v1/browser-agents/devices", headers=auth_headers())
        assert devices_response.status_code == 200
        devices = devices_response.json()["devices"]
        assert len(devices) == 1
        assert devices[0]["login_state"] == "logged_in"


@pytest.mark.asyncio
async def test_agent_heartbeat_updates_device_status():
    clear_browser_agent_tables()
    transport = httpx.ASGITransport(app=app)

    async with httpx.AsyncClient(transport=transport, base_url="http://test") as client:
        create_response = await client.post(
            "/api/v1/browser-agents/pairings",
            headers=auth_headers(),
            json={"label": "心跳设备"},
        )
        pair_code = create_response.json()["device"]["pair_code"]

        claim_response = await client.post(
            "/api/v1/browser-agents/agent/claim",
            json={"pair_code": pair_code, "platform": "windows", "app_version": "0.1.1"},
        )
        agent_token = claim_response.json()["agent_token"]

        heartbeat_response = await client.post(
            "/api/v1/browser-agents/agent/heartbeat",
            headers={"X-Agent-Token": agent_token},
            json={
                "current_url": "https://www.goofish.com/im",
                "page_title": "闲鱼消息",
                "login_state": "logged_in",
            },
        )
        assert heartbeat_response.status_code == 200
        assert heartbeat_response.json()["device"]["status"] == "online"
        assert heartbeat_response.json()["device"]["login_state"] == "logged_in"
