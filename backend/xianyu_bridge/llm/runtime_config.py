from __future__ import annotations

import json
from copy import deepcopy
from datetime import datetime, timezone
from typing import Any

from sqlalchemy.orm import Session

from ..db import Setting

LLM_RUNTIME_CONFIG_KEY = "llm_runtime_config_v2"

LLM_PROVIDER_CATALOG: list[dict[str, Any]] = [
    {
        "key": "dashscope",
        "name": "通义千问",
        "base_url": "https://dashscope.aliyuncs.com/compatible-mode/v1",
        "models": {
            "fast": [
                {"value": "qwen-flash", "label": "Qwen Flash"},
                {"value": "qwen-plus", "label": "Qwen Plus"},
            ],
            "deep": [
                {"value": "qwen-plus", "label": "Qwen Plus"},
                {"value": "qwen-max", "label": "Qwen Max"},
            ],
        },
    },
    {
        "key": "deepseek",
        "name": "DeepSeek",
        "base_url": "https://api.deepseek.com/v1",
        "models": {
            "fast": [
                {"value": "deepseek-chat", "label": "DeepSeek Chat"},
            ],
            "deep": [
                {"value": "deepseek-reasoner", "label": "DeepSeek Reasoner"},
                {"value": "deepseek-chat", "label": "DeepSeek Chat"},
            ],
        },
    },
    {
        "key": "zhipu",
        "name": "智谱 GLM",
        "base_url": "https://open.bigmodel.cn/api/coding/paas/v4",
        "models": {
            "fast": [
                {"value": "glm-4-flash", "label": "GLM-4 Flash (免费)"},
                {"value": "glm-4.7", "label": "GLM-4.7"},
                {"value": "glm-5", "label": "GLM-5"},
                {"value": "glm-5-turbo", "label": "GLM-5 Turbo"},
            ],
            "deep": [
                {"value": "glm-5", "label": "GLM-5"},
                {"value": "glm-5-turbo", "label": "GLM-5 Turbo"},
                {"value": "glm-4.7", "label": "GLM-4.7"},
                {"value": "glm-4-flash", "label": "GLM-4 Flash (免费)"},
            ],
        },
    },
    {
        "key": "minimax",
        "name": "MiniMax",
        "base_url": "https://api.minimaxi.chat/v1",
        "models": {
            "fast": [
                {"value": "MiniMax-M2.5-Text", "label": "MiniMax M2.5 Text"},
                {"value": "MiniMax-M2.5-Text-01", "label": "MiniMax M2.5 Text 01"},
            ],
            "deep": [
                {"value": "MiniMax-M2.5-Text", "label": "MiniMax M2.5 Text"},
                {"value": "MiniMax-M2.5-Text-01", "label": "MiniMax M2.5 Text 01"},
            ],
        },
    },
    {
        "key": "doubao",
        "name": "豆包",
        "base_url": "https://ark.cn-beijing.volces.com/api/v3",
        "models": {
            "fast": [
                {"value": "doubao-1-5-lite-32k-250115", "label": "Doubao 1.5 Lite 32K"},
                {"value": "doubao-lite-32k-240828", "label": "Doubao Lite 32K"},
            ],
            "deep": [
                {"value": "doubao-1-5-pro-32k-250115", "label": "Doubao 1.5 Pro 32K"},
                {"value": "doubao-pro-32k-240828", "label": "Doubao Pro 32K"},
            ],
        },
    },
    {
        "key": "moonshot",
        "name": "月之暗面 Kimi",
        "base_url": "https://api.moonshot.cn/v1",
        "models": {
            "fast": [
                {"value": "kimi-k2.5", "label": "Kimi K2.5"},
                {"value": "moonshot-v1-8k", "label": "Moonshot V1 8K"},
            ],
            "deep": [
                {"value": "kimi-k2.5", "label": "Kimi K2.5"},
                {"value": "moonshot-v1-128k", "label": "Moonshot V1 128K"},
            ],
        },
    },
    {
        "key": "custom",
        "name": "自定义 OpenAI 兼容模型",
        "base_url": "",
        "models": {
            "fast": [],
            "deep": [],
        },
    },
]


def default_llm_runtime_config() -> dict[str, Any]:
    return {
        "provider_key": "",
        "provider_name": "",
        "base_url": "",
        "model_fast": "",
        "model_deep": "",
        "fast_model_mode": "preset",
        "deep_model_mode": "preset",
        "custom_model_options": [],
        "temperature": 0.3,
        "api_key": "",
    }


def mask_secret(secret: str | None) -> str:
    value = str(secret or "").strip()
    if not value:
        return ""
    if len(value) <= 8:
        return "*" * len(value)
    return f"{value[:3]}{'*' * (len(value) - 7)}{value[-4:]}"


def get_llm_provider_catalog() -> list[dict[str, Any]]:
    return deepcopy(LLM_PROVIDER_CATALOG)


def get_llm_provider_map() -> dict[str, dict[str, Any]]:
    return {item["key"]: deepcopy(item) for item in LLM_PROVIDER_CATALOG}


def _get_setting_value(db: Session, key: str) -> str:
    record = db.query(Setting).filter_by(key=key).first()
    return (record.value or "") if record else ""


def _set_setting_value(db: Session, key: str, value: str) -> None:
    record = db.query(Setting).filter_by(key=key).first()
    if record:
        record.value = value
        record.updated_at = datetime.now(timezone.utc)
    else:
        db.add(Setting(key=key, value=value))


def _dedupe_model_options(*groups: list[str]) -> list[str]:
    seen: set[str] = set()
    result: list[str] = []
    for group in groups:
        for raw in group:
            value = str(raw or "").strip()
            if not value:
                continue
            if value in seen:
                continue
            seen.add(value)
            result.append(value)
    return result


def _detect_provider_key(base_url: str) -> str:
    raw = str(base_url or "").strip().lower()
    if not raw:
        return ""
    for provider in LLM_PROVIDER_CATALOG:
        preset = str(provider.get("base_url") or "").strip().lower()
        if preset and preset == raw:
            return str(provider["key"])
    return "custom"


def read_llm_runtime_config(
    db: Session,
    *,
    include_secret: bool = False,
) -> dict[str, Any]:
    raw_runtime = _get_setting_value(db, LLM_RUNTIME_CONFIG_KEY)
    payload = default_llm_runtime_config()

    if raw_runtime:
        try:
            payload.update(json.loads(raw_runtime))
        except json.JSONDecodeError:
            payload = default_llm_runtime_config()
    else:
        legacy_api_key = _get_setting_value(db, "llm_api_key")
        legacy_base_url = _get_setting_value(db, "llm_base_url")
        legacy_fast = _get_setting_value(db, "llm_model_fast")
        legacy_deep = _get_setting_value(db, "llm_model_deep")
        legacy_provider_key = _get_setting_value(db, "llm_provider_key") or _detect_provider_key(legacy_base_url)
        if any([legacy_api_key, legacy_base_url, legacy_fast, legacy_deep]):
            provider = get_llm_provider_map().get(legacy_provider_key or "", {})
            payload.update(
                {
                    "provider_key": legacy_provider_key,
                    "provider_name": provider.get("name", "自定义 OpenAI 兼容模型"),
                    "base_url": legacy_base_url,
                    "model_fast": legacy_fast,
                    "model_deep": legacy_deep,
                    "api_key": legacy_api_key,
                    "custom_model_options": _dedupe_model_options([legacy_fast, legacy_deep]),
                }
            )

    provider_key = str(payload.get("provider_key") or "").strip()
    provider = get_llm_provider_map().get(provider_key)
    payload["provider_name"] = str(payload.get("provider_name") or (provider.get("name") if provider else "") or "")
    payload["custom_model_options"] = _dedupe_model_options(
        payload.get("custom_model_options") or [],
        [payload.get("model_fast", ""), payload.get("model_deep", "")],
    )

    secret = str(payload.get("api_key") or "").strip()
    response = {
        "provider_key": provider_key,
        "provider_name": payload["provider_name"],
        "base_url": str(payload.get("base_url") or "").strip(),
        "model_fast": str(payload.get("model_fast") or "").strip(),
        "model_deep": str(payload.get("model_deep") or "").strip(),
        "fast_model_mode": str(payload.get("fast_model_mode") or "preset"),
        "deep_model_mode": str(payload.get("deep_model_mode") or "preset"),
        "custom_model_options": payload["custom_model_options"],
        "temperature": float(payload.get("temperature") or 0.3),
        "has_api_key": bool(secret),
        "api_key_masked": mask_secret(secret),
    }
    if include_secret:
        response["api_key"] = secret
    return response


def normalize_llm_runtime_config(
    body: dict[str, Any],
    *,
    existing_config: dict[str, Any] | None = None,
) -> dict[str, Any]:
    payload = default_llm_runtime_config()
    existing = existing_config or {}

    provider_key = str(body.get("provider_key") or existing.get("provider_key") or "").strip()
    # Mobile app sends llm_base_url without provider_key; infer from base URL
    if not provider_key:
        mobile_base_url = str(body.get("llm_base_url") or "").strip()
        if mobile_base_url:
            for pk, pv in get_llm_provider_map().items():
                if pv.get("base_url", "").rstrip("/") == mobile_base_url.rstrip("/"):
                    provider_key = pk
                    break
        if not provider_key:
            provider_key = str(existing.get("provider_key") or "").strip()
    if not provider_key:
        raise ValueError("请先选择模型厂商")

    provider_map = get_llm_provider_map()
    provider = provider_map.get(provider_key)
    if not provider:
        raise ValueError("模型厂商不存在")

    base_url = str(body.get("base_url") or body.get("llm_base_url") or "").strip()
    if not base_url:
        base_url = str(existing.get("base_url") or provider.get("base_url") or "").strip()
    if not base_url:
        raise ValueError("请填写模型服务地址")

    api_key = str(body.get("api_key") or body.get("llm_api_key") or "").strip()
    preserve_existing_key = bool(body.get("preserve_existing_key", True))
    if not api_key and preserve_existing_key:
        api_key = str(existing.get("api_key") or "").strip()
    if not api_key:
        raise ValueError("请填写 API 密钥")

    fast_model_mode = str(body.get("fast_model_mode") or existing.get("fast_model_mode") or "preset").strip()
    deep_model_mode = str(body.get("deep_model_mode") or existing.get("deep_model_mode") or "preset").strip()

    model_fast = str(body.get("model_fast") or body.get("llm_model_fast") or "").strip()
    model_deep = str(body.get("model_deep") or body.get("llm_model_deep") or "").strip()
    if not model_fast:
        model_fast = str(existing.get("model_fast") or "").strip()
    if not model_deep:
        model_deep = str(existing.get("model_deep") or "").strip()
    if not model_fast:
        raise ValueError("请填写快速回复模型")
    if not model_deep:
        raise ValueError("请填写深度回复模型")

    custom_model_options = _dedupe_model_options(
        existing.get("custom_model_options") or [],
        body.get("custom_model_options") or [],
        [model_fast, model_deep],
    )

    payload.update(
        {
            "provider_key": provider_key,
            "provider_name": provider["name"],
            "base_url": base_url,
            "model_fast": model_fast,
            "model_deep": model_deep,
            "fast_model_mode": fast_model_mode if fast_model_mode in {"preset", "manual"} else "preset",
            "deep_model_mode": deep_model_mode if deep_model_mode in {"preset", "manual"} else "preset",
            "custom_model_options": custom_model_options,
            "temperature": float(body.get("temperature") or existing.get("temperature") or 0.3),
            "api_key": api_key,
        }
    )
    return payload


def save_llm_runtime_config(db: Session, payload: dict[str, Any]) -> dict[str, Any]:
    raw_value = json.dumps(payload, ensure_ascii=False)
    _set_setting_value(db, LLM_RUNTIME_CONFIG_KEY, raw_value)
    _set_setting_value(db, "llm_provider_key", str(payload.get("provider_key") or ""))
    _set_setting_value(db, "llm_api_key", str(payload.get("api_key") or ""))
    _set_setting_value(db, "llm_base_url", str(payload.get("base_url") or ""))
    _set_setting_value(db, "llm_model_fast", str(payload.get("model_fast") or ""))
    _set_setting_value(db, "llm_model_deep", str(payload.get("model_deep") or ""))
    _set_setting_value(db, "llm_temperature", str(payload.get("temperature") or 0.3))
    db.commit()
    return payload
