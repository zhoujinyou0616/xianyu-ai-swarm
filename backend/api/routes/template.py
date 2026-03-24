"""消息模板路由"""
from __future__ import annotations

import json
from datetime import datetime
from pathlib import Path
from threading import Lock
from typing import Any, Dict, List, Optional
from uuid import uuid4

from fastapi import APIRouter, HTTPException, Query, Response
from pydantic import BaseModel, Field

from backend.settings import TEMPLATE_PATH, ensure_data_dirs

router = APIRouter(tags=["templates"])

STORE_DIR = TEMPLATE_PATH.parent
STORE_PATH = TEMPLATE_PATH
STORE_LOCK = Lock()

DEFAULT_TEMPLATES: List[Dict[str, Any]] = [
    {
        "id": "welcome",
        "name": "欢迎语",
        "category": "greeting",
        "scene": "通用",
        "content": "您好！欢迎光临小店，有什么可以帮您的吗？所有商品均为正品，支持验货，全国包邮！",
        "enabled": True,
        "tags": ["greeting", "welcome"],
    },
    {
        "id": "negotiation",
        "name": "议价回复",
        "category": "negotiation",
        "scene": "通用",
        "content": "感谢您的关注！如果您预算有限，我可以再给您优惠 {discount} 元，最终价格 {final_price} 元，您看可以吗？",
        "enabled": True,
        "tags": ["negotiation", "discount"],
    },
    {
        "id": "inventory_confirm",
        "name": "库存确认",
        "category": "availability",
        "scene": "通用",
        "content": "您好！您咨询的商品还有库存，现在下单可以立即发货。需要我为您详细介绍吗？",
        "enabled": True,
        "tags": ["availability", "stock"],
    },
]


class TemplateCreate(BaseModel):
    name: str
    content: str
    category: Optional[str] = "custom"
    scene: Optional[str] = "通用"
    enabled: bool = True
    tags: List[str] = Field(default_factory=list)


class TemplateUpdate(BaseModel):
    name: Optional[str] = None
    content: Optional[str] = None
    category: Optional[str] = None
    scene: Optional[str] = None
    enabled: Optional[bool] = None
    tags: Optional[List[str]] = None


def _ensure_store_dir() -> None:
    ensure_data_dirs()
    STORE_DIR.mkdir(parents=True, exist_ok=True)


def _load_templates() -> List[Dict[str, Any]]:
    _ensure_store_dir()
    if not STORE_PATH.exists():
        _save_templates(DEFAULT_TEMPLATES)
        return list(DEFAULT_TEMPLATES)

    try:
        payload = json.loads(STORE_PATH.read_text(encoding="utf-8"))
        if isinstance(payload, list):
            for item in payload:
                if "scene" not in item:
                    item["scene"] = "通用"
            return payload
    except json.JSONDecodeError:
        pass

    _save_templates(DEFAULT_TEMPLATES)
    return list(DEFAULT_TEMPLATES)


def _save_templates(templates: List[Dict[str, Any]]) -> None:
    _ensure_store_dir()
    tmp_path = STORE_PATH.with_suffix(".json.tmp")
    tmp_path.write_text(
        json.dumps(templates, ensure_ascii=False, indent=2),
        encoding="utf-8",
    )
    tmp_path.replace(STORE_PATH)


def _find_template(templates: List[Dict[str, Any]], template_id: str) -> Optional[Dict[str, Any]]:
    return next((item for item in templates if item.get("id") == template_id), None)


def _match_template_for_content(content: str, templates: List[Dict[str, Any]]) -> Dict[str, Any]:
    text = content or ""
    lowered = text.lower()

    candidates = [
        ("negotiation", ["便宜", "优惠", "折扣", "少点", "降点", "议价", "还能降"]),
        ("inventory_confirm", ["有货", "库存", "现货", "还有吗", "在吗"]),
        ("welcome", ["你好", "您好", "hi", "hello", "在吗"]),
    ]

    for template_id, keywords in candidates:
        if any(keyword in lowered or keyword in text for keyword in keywords):
            template = _find_template(templates, template_id)
            if template:
                return template

    return templates[0] if templates else DEFAULT_TEMPLATES[0]


@router.get("")
async def list_templates(
    category: Optional[str] = Query(default=None),
    scene: Optional[str] = Query(default=None),
    enabled: Optional[bool] = Query(default=None),
):
    templates = _load_templates()

    if category is not None:
        templates = [item for item in templates if item.get("category") == category]
    if scene is not None:
        templates = [item for item in templates if item.get("scene", "通用") == scene]
    if enabled is not None:
        templates = [item for item in templates if bool(item.get("enabled", True)) == enabled]

    return {
        "templates": templates,
        "total": len(templates),
    }


@router.post("", status_code=201)
async def create_template(payload: TemplateCreate, response: Response):
    with STORE_LOCK:
        templates = _load_templates()
        existing = next(
            (
                item
                for item in templates
                if item.get("name") == payload.name
                and item.get("scene", "通用") == (payload.scene or "通用")
                and item.get("content") == payload.content
            ),
            None,
        )
        if existing:
            response.status_code = 200
            return {
                "template": existing,
                "message": "模板已存在，已返回现有模板",
            }
        template_id = uuid4().hex[:12]
        now = datetime.utcnow().isoformat()
        record = {
            "id": template_id,
            "name": payload.name,
            "content": payload.content,
            "category": payload.category or "custom",
            "scene": payload.scene or "通用",
            "enabled": payload.enabled,
            "tags": payload.tags,
            "created_at": now,
            "updated_at": now,
        }
        templates.append(record)
        _save_templates(templates)

    return {
        "template": record,
        "message": "模板创建成功",
    }


@router.put("/{template_id}")
async def update_template(template_id: str, payload: TemplateUpdate):
    with STORE_LOCK:
        templates = _load_templates()
        template = _find_template(templates, template_id)
        if not template:
            raise HTTPException(status_code=404, detail="模板不存在")

        updates = payload.model_dump(exclude_unset=True)
        for key, value in updates.items():
            template[key] = value
        template["updated_at"] = datetime.utcnow().isoformat()
        _save_templates(templates)

    return {
        "template": template,
        "message": "模板更新成功",
    }


def load_all_templates() -> List[Dict[str, Any]]:
    return _load_templates()


def select_template_for_content(content: str) -> Dict[str, Any]:
    templates = _load_templates()
    return _match_template_for_content(content, templates)


def render_template_content(template: Dict[str, Any], variables: Dict[str, Any]) -> str:
    content = template.get("content", "")
    try:
        return content.format(**variables)
    except Exception:
        return content
