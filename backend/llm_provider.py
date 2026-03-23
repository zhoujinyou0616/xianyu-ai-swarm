"""OpenAI-compatible LLM provider integration for domestic models."""
from __future__ import annotations

from typing import Any, Dict, Optional

from openai import AsyncOpenAI


MODEL_PRESETS: Dict[str, Dict[str, str]] = {
    "qwen-flash": {
        "provider": "aliyun",
        "label": "通义千问 Flash",
        "base_url": "https://dashscope.aliyuncs.com/compatible-mode/v1",
        "model_id": "qwen-flash",
    },
    "Doubao-1.5-lite-32k": {
        "provider": "volcengine",
        "label": "豆包 1.5 Lite",
        "base_url": "https://ark.cn-beijing.volces.com/api/v3",
        "model_id": "Doubao-1.5-lite-32k",
    },
}


def get_model_preset(model_name: str) -> Optional[Dict[str, str]]:
    return MODEL_PRESETS.get(model_name)


def resolve_provider_settings(ai_config: Dict[str, Any]) -> Optional[Dict[str, str]]:
    api_key = str(ai_config.get("api_key", "")).strip()
    model_name = str(ai_config.get("model", "")).strip()
    if not api_key or not model_name:
        return None

    preset = get_model_preset(model_name)
    if not preset:
        return None

    base_url = str(ai_config.get("model_base_url", "")).strip() or preset["base_url"]
    model_id = str(ai_config.get("model_identifier", "")).strip() or preset["model_id"]

    return {
        "provider": preset["provider"],
        "label": preset["label"],
        "base_url": base_url,
        "model_id": model_id,
        "api_key": api_key,
    }


async def generate_customer_reply(
    *,
    source_message: str,
    customer_payload: Dict[str, Any],
    ai_config: Dict[str, Any],
    negotiation_space: str,
    manual_review_reason: Optional[str],
) -> Optional[Dict[str, Any]]:
    settings = resolve_provider_settings(ai_config)
    if not settings or manual_review_reason:
        return None

    style_map = {
        "formal": "专业、克制、成交导向",
        "friendly": "亲切、自然、有服务感",
        "casual": "简洁、直接、回复快",
    }

    system_prompt = f"""
你是闲鱼二手交易商家的客服助手。你的任务是生成一条可以直接发给客户的中文回复。

要求：
1. 语气要{style_map.get(str(ai_config.get("response_style", "friendly")), "专业、自然")}
2. 优先促成成交，但不要夸大承诺
3. 回复控制在 40 到 120 个中文字符内
4. 如果客户在问价格，可以结合议价空间：{negotiation_space}
5. 如涉及发货，可以参考：{ai_config.get("shipping_commitment", "")}
6. 如涉及售后、验货、正品，可以参考：{ai_config.get("service_commitment", "")}
7. 回复末尾自然带上商家落款：{ai_config.get("seller_signature", "")}
8. 不要输出 JSON，不要解释，只输出最终回复文案
""".strip()

    user_prompt = f"""
客户信息：
- 昵称：{customer_payload.get("name", "匿名用户")}
- 客户等级：{customer_payload.get("level", "new")}
- 地区：{customer_payload.get("region", "未知")}
- 消费能力：{customer_payload.get("spending_power", "未知")}

客户消息：
{source_message}
""".strip()

    client = AsyncOpenAI(api_key=settings["api_key"], base_url=settings["base_url"])
    response = await client.chat.completions.create(
        model=settings["model_id"],
        messages=[
            {"role": "system", "content": system_prompt},
            {"role": "user", "content": user_prompt},
        ],
        temperature=float(ai_config.get("temperature", 0.7)),
        max_tokens=int(ai_config.get("max_tokens", 500)),
    )
    content = response.choices[0].message.content if response.choices else ""
    text = (content or "").strip()
    if not text:
        return None

    return {
        "reply": text,
        "provider": settings["provider"],
        "model_id": settings["model_id"],
        "label": settings["label"],
    }

