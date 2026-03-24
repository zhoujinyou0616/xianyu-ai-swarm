from pathlib import Path

import httpx
import pytest

from backend.api.main import app
from backend.api.routes import template as template_route
from backend.api.routes.auth import create_token


def auth_headers():
    token = create_token("test-admin", "admin", "admin")
    return {"Authorization": f"Bearer {token}"}


@pytest.mark.asyncio
async def test_template_scene_create_and_update(tmp_path, monkeypatch):
    store_path = tmp_path / "message_templates.json"
    monkeypatch.setattr(template_route, "STORE_PATH", store_path)
    monkeypatch.setattr(template_route, "STORE_DIR", store_path.parent)

    transport = httpx.ASGITransport(app=app)
    async with httpx.AsyncClient(transport=transport, base_url="http://test") as client:
        create_response = await client.post(
            "/api/v1/templates",
            headers=auth_headers(),
            json={
                "name": "本地面交回复",
                "category": "议价",
                "scene": "本地面交",
                "content": "支持地铁口面交，当面验货没问题。",
            },
        )
        assert create_response.status_code == 201
        template = create_response.json()["template"]
        assert template["scene"] == "本地面交"

        list_response = await client.get(
            "/api/v1/templates?scene=本地面交",
            headers=auth_headers(),
        )
        assert list_response.status_code == 200
        templates = list_response.json()["templates"]
        assert any(item["name"] == "本地面交回复" for item in templates)

        update_response = await client.put(
            f"/api/v1/templates/{template['id']}",
            headers=auth_headers(),
            json={"scene": "摄影器材", "category": "验机"},
        )
        assert update_response.status_code == 200
        updated = update_response.json()["template"]
        assert updated["scene"] == "摄影器材"
        assert updated["category"] == "验机"

    payload = store_path.read_text(encoding="utf-8")
    assert "摄影器材" in payload
    assert "本地面交回复" in payload


@pytest.mark.asyncio
async def test_template_create_is_idempotent_for_same_name_scene_and_content(tmp_path, monkeypatch):
    store_path = tmp_path / "message_templates.json"
    monkeypatch.setattr(template_route, "STORE_PATH", store_path)
    monkeypatch.setattr(template_route, "STORE_DIR", store_path.parent)

    request_payload = {
        "name": "到店自提说明",
        "category": "成交",
        "scene": "到店自提",
        "content": "支持到店自提，出发前提前和我确认时间。",
    }

    transport = httpx.ASGITransport(app=app)
    async with httpx.AsyncClient(transport=transport, base_url="http://test") as client:
        first_response = await client.post(
            "/api/v1/templates",
            headers=auth_headers(),
            json=request_payload,
        )
        assert first_response.status_code == 201

        second_response = await client.post(
            "/api/v1/templates",
            headers=auth_headers(),
            json=request_payload,
        )
        assert second_response.status_code == 200
        assert second_response.json()["message"] == "模板已存在，已返回现有模板"
        assert second_response.json()["template"]["id"] == first_response.json()["template"]["id"]

        list_response = await client.get("/api/v1/templates?scene=到店自提", headers=auth_headers())
        templates = list_response.json()["templates"]
        assert len(templates) == 1
