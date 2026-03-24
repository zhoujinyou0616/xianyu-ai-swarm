"""配置路由"""
from __future__ import annotations

import json
from pathlib import Path
from threading import Lock
from typing import Any, Dict, Optional

from fastapi import APIRouter, HTTPException
from pydantic import BaseModel, ConfigDict, Field

from backend.settings import CONFIG_PATH, ensure_data_dirs

router = APIRouter()

STORE_DIR = CONFIG_PATH.parent
STORE_PATH = CONFIG_PATH
STORE_LOCK = Lock()

DEFAULT_STATE: Dict[str, Dict[str, Any]] = {
    "ai": {
        "auto_reply": True,
        "business_preset": "digital_3c",
        "business_scene_name": "数码 3C",
        "business_scene_description": "适合手机、电脑、耳机等高客单价商品，重视验货与成交效率。",
        "model": "qwen-flash",
        "model_identifier": "",
        "model_base_url": "",
        "response_style": "friendly",
        "temperature": 0.7,
        "max_discount": 15.0,
        "response_delay": 2,
        "api_key": "",
        "max_tokens": 500,
        "context_rounds": 5,
        "seller_signature": "闲鱼卖家",
        "seller_style_summary": "回复直接、可信、有成交感，不装专家，不说空话。",
        "seller_style_examples": [
            "亲，这台成色不错，功能都正常，诚心要的话我帮你再看看空间。",
            "可以验货，没问题再收，放心拍就行。",
        ],
        "shipping_commitment": "24 小时内发货",
        "service_commitment": "支持验货，默认包邮",
        "manual_review_refund": True,
        "manual_review_quality": True,
        "manual_review_abuse": True,
    },
    "negotiation": {
        "enabled": True,
        "vip_discount": 15.0,
        "regular_discount": 10.0,
        "new_discount": 5.0,
        "max_rounds": 3,
        "min_amount": 50.0,
        "low_price_action": "manual_review",
    },
    "notification": {
        "new_order": True,
        "vip_message": True,
        "negotiation_alert": True,
        "low_stock": True,
        "daily_summary": True,
        "system_alert": True,
        "sound_enabled": True,
        "vibration_enabled": True,
        "quiet_hours_enabled": True,
        "quiet_hours_start": "23:00",
        "quiet_hours_end": "08:00",
    },
}


class AIConfigUpdate(BaseModel):
    model_config = ConfigDict(protected_namespaces=())

    auto_reply: Optional[bool] = None
    business_preset: Optional[str] = None
    business_scene_name: Optional[str] = None
    business_scene_description: Optional[str] = None
    model: Optional[str] = None
    model_identifier: Optional[str] = None
    model_base_url: Optional[str] = None
    response_style: Optional[str] = None
    temperature: Optional[float] = None
    max_discount: Optional[float] = None
    response_delay: Optional[int] = None
    api_key: Optional[str] = None
    max_tokens: Optional[int] = None
    context_rounds: Optional[int] = None
    seller_signature: Optional[str] = None
    seller_style_summary: Optional[str] = None
    seller_style_examples: Optional[list[str]] = None
    shipping_commitment: Optional[str] = None
    service_commitment: Optional[str] = None
    manual_review_refund: Optional[bool] = None
    manual_review_quality: Optional[bool] = None
    manual_review_abuse: Optional[bool] = None
    enable_auto_reply: Optional[bool] = Field(default=None, alias="enableAutoReply")


class NegotiationConfigUpdate(BaseModel):
    enabled: Optional[bool] = None
    vip_discount: Optional[float] = None
    regular_discount: Optional[float] = None
    new_discount: Optional[float] = None
    max_rounds: Optional[int] = None
    min_amount: Optional[float] = None
    low_price_action: Optional[str] = None


class NotificationConfigUpdate(BaseModel):
    new_order: Optional[bool] = None
    vip_message: Optional[bool] = None
    negotiation_alert: Optional[bool] = None
    low_stock: Optional[bool] = None
    daily_summary: Optional[bool] = None
    sound_enabled: Optional[bool] = None
    vibration_enabled: Optional[bool] = None
    quiet_hours_enabled: Optional[bool] = None
    quiet_hours_start: Optional[str] = None
    quiet_hours_end: Optional[str] = None
    system_alert: Optional[bool] = None
    enable_push: Optional[bool] = None
    enable_sound: Optional[bool] = None
    notify_new_message: Optional[bool] = None
    notify_ai_reply: Optional[bool] = None
    notify_order: Optional[bool] = None


def _ensure_store_dir() -> None:
    ensure_data_dirs()
    STORE_DIR.mkdir(parents=True, exist_ok=True)


def _load_state() -> Dict[str, Dict[str, Any]]:
    _ensure_store_dir()
    if not STORE_PATH.exists():
        _save_state(DEFAULT_STATE)
        return json.loads(json.dumps(DEFAULT_STATE))

    try:
        payload = json.loads(STORE_PATH.read_text(encoding="utf-8"))
        if isinstance(payload, dict):
            state = json.loads(json.dumps(DEFAULT_STATE))
            state["ai"].update(payload.get("ai", {}))
            state["negotiation"].update(payload.get("negotiation", {}))
            state["notification"].update(payload.get("notification", {}))
            return state
    except json.JSONDecodeError:
        pass

    _save_state(DEFAULT_STATE)
    return json.loads(json.dumps(DEFAULT_STATE))


def _save_state(state: Dict[str, Dict[str, Any]]) -> None:
    _ensure_store_dir()
    tmp_path = STORE_PATH.with_suffix(".json.tmp")
    tmp_path.write_text(json.dumps(state, ensure_ascii=False, indent=2), encoding="utf-8")
    tmp_path.replace(STORE_PATH)


def _normalize_discount(value: Optional[float], current: float) -> float:
    if value is None:
        return current
    if value <= 1:
        return round(value * 100, 2)
    return round(value, 2)


def _normalize_ai_state(raw: Dict[str, Any]) -> Dict[str, Any]:
    ai = json.loads(json.dumps(DEFAULT_STATE["ai"]))
    ai.update(raw or {})
    ai["auto_reply"] = bool(ai.get("auto_reply", True))
    ai["business_preset"] = str(ai.get("business_preset", "digital_3c"))
    ai["business_scene_name"] = str(ai.get("business_scene_name", "数码 3C"))
    ai["business_scene_description"] = str(
        ai.get("business_scene_description", "适合手机、电脑、耳机等高客单价商品，重视验货与成交效率。")
    )
    ai["model"] = str(ai.get("model", "qwen-flash"))
    ai["model_identifier"] = str(ai.get("model_identifier", ""))
    ai["model_base_url"] = str(ai.get("model_base_url", ""))
    ai["response_style"] = str(ai.get("response_style", "friendly"))
    ai["temperature"] = float(ai.get("temperature", 0.7))
    ai["response_delay"] = int(ai.get("response_delay", 2))
    ai["max_discount"] = _normalize_discount(ai.get("max_discount"), 15.0)
    ai["api_key"] = str(ai.get("api_key", ""))
    ai["max_tokens"] = int(ai.get("max_tokens", 500))
    ai["context_rounds"] = int(ai.get("context_rounds", 5))
    ai["seller_signature"] = str(ai.get("seller_signature", "闲鱼卖家"))
    ai["seller_style_summary"] = str(
        ai.get("seller_style_summary", "回复直接、可信、有成交感，不装专家，不说空话。")
    )
    raw_examples = ai.get("seller_style_examples", [])
    if isinstance(raw_examples, list):
        ai["seller_style_examples"] = [str(item).strip() for item in raw_examples if str(item).strip()]
    else:
        ai["seller_style_examples"] = []
    ai["shipping_commitment"] = str(ai.get("shipping_commitment", "24 小时内发货"))
    ai["service_commitment"] = str(ai.get("service_commitment", "支持验货，默认包邮"))
    ai["manual_review_refund"] = bool(ai.get("manual_review_refund", True))
    ai["manual_review_quality"] = bool(ai.get("manual_review_quality", True))
    ai["manual_review_abuse"] = bool(ai.get("manual_review_abuse", True))
    return ai


def _normalize_negotiation_state(raw: Dict[str, Any]) -> Dict[str, Any]:
    negotiation = json.loads(json.dumps(DEFAULT_STATE["negotiation"]))
    negotiation.update(raw or {})
    negotiation["enabled"] = bool(negotiation.get("enabled", True))
    negotiation["vip_discount"] = _normalize_discount(negotiation.get("vip_discount"), 15.0)
    negotiation["regular_discount"] = _normalize_discount(
        negotiation.get("regular_discount"), 10.0
    )
    negotiation["new_discount"] = _normalize_discount(negotiation.get("new_discount"), 5.0)
    negotiation["max_rounds"] = int(negotiation.get("max_rounds", 3))
    negotiation["min_amount"] = round(float(negotiation.get("min_amount", 50.0)), 2)
    negotiation["low_price_action"] = str(
        negotiation.get("low_price_action", "manual_review")
    )
    return negotiation


def _normalize_notification_state(raw: Dict[str, Any]) -> Dict[str, Any]:
    notification = json.loads(json.dumps(DEFAULT_STATE["notification"]))
    notification.update(raw or {})
    notification["new_order"] = bool(notification.get("new_order", True))
    notification["vip_message"] = bool(notification.get("vip_message", True))
    notification["negotiation_alert"] = bool(notification.get("negotiation_alert", True))
    notification["low_stock"] = bool(notification.get("low_stock", True))
    notification["daily_summary"] = bool(notification.get("daily_summary", True))
    notification["system_alert"] = bool(notification.get("system_alert", True))
    notification["sound_enabled"] = bool(notification.get("sound_enabled", True))
    notification["vibration_enabled"] = bool(notification.get("vibration_enabled", True))
    notification["quiet_hours_enabled"] = bool(notification.get("quiet_hours_enabled", True))
    notification["quiet_hours_start"] = str(notification.get("quiet_hours_start", "23:00"))
    notification["quiet_hours_end"] = str(notification.get("quiet_hours_end", "08:00"))
    return notification


def _expand_legacy_ai_response(ai: Dict[str, Any]) -> Dict[str, Any]:
    max_discount_ratio = round(float(ai["max_discount"]) / 100, 4)
    return {
        "auto_reply": ai["auto_reply"],
        "business_preset": ai["business_preset"],
        "business_scene_name": ai["business_scene_name"],
        "business_scene_description": ai["business_scene_description"],
        "model": ai["model"],
        "model_identifier": ai["model_identifier"],
        "model_base_url": ai["model_base_url"],
        "response_style": ai["response_style"],
        "temperature": ai["temperature"],
        "max_discount": ai["max_discount"],
        "max_discount_ratio": max_discount_ratio,
        "response_delay": ai["response_delay"],
        "api_key": ai["api_key"],
        "max_tokens": ai["max_tokens"],
        "context_rounds": ai["context_rounds"],
        "seller_signature": ai["seller_signature"],
        "seller_style_summary": ai["seller_style_summary"],
        "seller_style_examples": ai["seller_style_examples"],
        "shipping_commitment": ai["shipping_commitment"],
        "service_commitment": ai["service_commitment"],
        "manual_review_refund": ai["manual_review_refund"],
        "manual_review_quality": ai["manual_review_quality"],
        "manual_review_abuse": ai["manual_review_abuse"],
        "enable_auto_reply": ai["auto_reply"],
    }


def _expand_negotiation_response(negotiation: Dict[str, Any]) -> Dict[str, Any]:
    return {
        "enabled": negotiation["enabled"],
        "vip_discount": negotiation["vip_discount"],
        "regular_discount": negotiation["regular_discount"],
        "new_discount": negotiation["new_discount"],
        "max_rounds": negotiation["max_rounds"],
        "min_amount": negotiation["min_amount"],
        "low_price_action": negotiation["low_price_action"],
    }


def _expand_legacy_notification_response(notification: Dict[str, Any]) -> Dict[str, Any]:
    return {
        "new_order": notification["new_order"],
        "vip_message": notification["vip_message"],
        "negotiation_alert": notification["negotiation_alert"],
        "low_stock": notification["low_stock"],
        "daily_summary": notification["daily_summary"],
        "system_alert": notification["system_alert"],
        "sound_enabled": notification["sound_enabled"],
        "vibration_enabled": notification["vibration_enabled"],
        "quiet_hours_enabled": notification["quiet_hours_enabled"],
        "quiet_hours_start": notification["quiet_hours_start"],
        "quiet_hours_end": notification["quiet_hours_end"],
        "enable_push": notification["sound_enabled"],
        "enable_sound": notification["sound_enabled"],
        "notify_new_message": notification["vip_message"],
        "notify_ai_reply": notification["negotiation_alert"],
        "notify_order": notification["new_order"],
    }


def get_current_ai_config() -> Dict[str, Any]:
    state = _load_state()
    return _normalize_ai_state(state.get("ai", {}))


def get_current_negotiation_config() -> Dict[str, Any]:
    state = _load_state()
    return _normalize_negotiation_state(state.get("negotiation", {}))


@router.get("/ai")
async def get_ai_config():
    """获取 AI 配置"""
    state = _load_state()
    ai = _normalize_ai_state(state.get("ai", {}))
    response = _expand_legacy_ai_response(ai)
    response["message"] = "AI 配置获取成功"
    return response


@router.put("/ai")
async def update_ai_config(config: AIConfigUpdate):
    """更新 AI 配置"""
    with STORE_LOCK:
        state = _load_state()
        ai = _normalize_ai_state(state.get("ai", {}))

        payload = config.model_dump(exclude_none=True, by_alias=True)
        if "enableAutoReply" in payload:
            payload["auto_reply"] = payload.pop("enableAutoReply")

        if "max_discount" in payload:
            ai["max_discount"] = _normalize_discount(payload["max_discount"], ai["max_discount"])

        for key in (
            "auto_reply",
            "business_preset",
            "business_scene_name",
            "business_scene_description",
            "model",
            "model_identifier",
            "model_base_url",
            "response_style",
            "temperature",
            "response_delay",
            "api_key",
            "max_tokens",
            "context_rounds",
            "seller_signature",
            "shipping_commitment",
            "service_commitment",
            "manual_review_refund",
            "manual_review_quality",
            "manual_review_abuse",
        ):
            if key in payload:
                ai[key] = payload[key]

        ai = _normalize_ai_state(ai)
        state["ai"] = ai
        _save_state(state)

    response = _expand_legacy_ai_response(ai)
    response["message"] = "AI 配置更新成功"
    return response


@router.get("/negotiation")
async def get_negotiation_config():
    """获取议价策略配置"""
    state = _load_state()
    negotiation = _normalize_negotiation_state(state.get("negotiation", {}))
    response = _expand_negotiation_response(negotiation)
    response["message"] = "议价策略获取成功"
    return response


@router.put("/negotiation")
async def update_negotiation_config(config: NegotiationConfigUpdate):
    """更新议价策略配置"""
    with STORE_LOCK:
        state = _load_state()
        negotiation = _normalize_negotiation_state(state.get("negotiation", {}))
        payload = config.model_dump(exclude_none=True)

        for key in ("vip_discount", "regular_discount", "new_discount"):
            if key in payload:
                negotiation[key] = _normalize_discount(payload[key], negotiation[key])

        for key in ("enabled", "max_rounds", "min_amount", "low_price_action"):
            if key in payload:
                negotiation[key] = payload[key]

        negotiation = _normalize_negotiation_state(negotiation)
        state["negotiation"] = negotiation
        _save_state(state)

    response = _expand_negotiation_response(negotiation)
    response["message"] = "议价策略更新成功"
    return response


@router.get("/notification")
async def get_notification_config():
    """获取通知配置"""
    state = _load_state()
    notification = _normalize_notification_state(state.get("notification", {}))
    response = _expand_legacy_notification_response(notification)
    response["message"] = "通知配置获取成功"
    return response


@router.put("/notification")
async def update_notification_config(config: NotificationConfigUpdate):
    """更新通知配置"""
    with STORE_LOCK:
        state = _load_state()
        notification = _normalize_notification_state(state.get("notification", {}))
        payload = config.model_dump(exclude_none=True, by_alias=True)

        legacy_map = {
            "enable_push": "sound_enabled",
            "enable_sound": "sound_enabled",
            "notify_new_message": "vip_message",
            "notify_ai_reply": "negotiation_alert",
            "notify_order": "new_order",
        }
        for legacy_key, normalized_key in legacy_map.items():
            if legacy_key in payload:
                payload[normalized_key] = payload.pop(legacy_key)

        for key in (
            "new_order",
            "vip_message",
            "negotiation_alert",
            "low_stock",
            "daily_summary",
            "system_alert",
            "sound_enabled",
            "vibration_enabled",
            "quiet_hours_enabled",
            "quiet_hours_start",
            "quiet_hours_end",
        ):
            if key in payload:
                notification[key] = payload[key]

        notification = _normalize_notification_state(notification)
        state["notification"] = notification
        _save_state(state)

    response = _expand_legacy_notification_response(notification)
    response["message"] = "通知配置更新成功"
    return response


@router.get("/state")
async def get_config_state():
    """获取完整配置状态"""
    state = _load_state()
    return {
        "ai": _expand_legacy_ai_response(_normalize_ai_state(state.get("ai", {}))),
        "negotiation": _expand_negotiation_response(
            _normalize_negotiation_state(state.get("negotiation", {}))
        ),
        "notification": _expand_legacy_notification_response(
            _normalize_notification_state(state.get("notification", {}))
        ),
    }
