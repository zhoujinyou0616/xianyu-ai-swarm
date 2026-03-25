"""OpenAI-compatible LLM provider integration for domestic models."""
from __future__ import annotations

import asyncio
from typing import Any, Dict, List, Optional

from openai import AsyncOpenAI
from openai import APITimeoutError, APIError, RateLimitError

from backend.skillpacks.loader import load_profit_shrimp_playbook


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

# LLM 调用超时配置（秒）
LLM_PROVIDER_TIMEOUT_SECONDS = 10.0
# 最大重试次数
LLM_MAX_RETRIES = 2
# 重试退避基数（秒）
LLM_RETRY_BASE_DELAY = 0.5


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


async def _call_llm_with_retry(
    client: AsyncOpenAI,
    model_id: str,
    messages: List[Dict[str, str]],
    temperature: float,
    max_tokens: int,
    max_retries: int = LLM_MAX_RETRIES,
) -> Optional[str]:
    """
    带重试机制的 LLM 调用

    Args:
        client: OpenAI 客户端
        model_id: 模型 ID
        messages: 消息列表
        temperature: 温度参数
        max_tokens: 最大 token 数
        max_retries: 最大重试次数

    Returns:
        响应文本，失败返回 None
    """
    last_error = None

    for attempt in range(max_retries + 1):
        try:
            response = await client.chat.completions.create(
                model=model_id,
                messages=messages,
                temperature=temperature,
                max_tokens=max_tokens,
                timeout=LLM_PROVIDER_TIMEOUT_SECONDS,
            )
            content = response.choices[0].message.content if response.choices else ""
            return (content or "").strip() or None

        except APITimeoutError as e:
            last_error = e
            if attempt < max_retries:
                # 指数退避
                delay = LLM_RETRY_BASE_DELAY * (2 ** attempt)
                await asyncio.sleep(delay)

        except (APIError, RateLimitError) as e:
            last_error = e
            if attempt < max_retries:
                delay = LLM_RETRY_BASE_DELAY * (2 ** attempt)
                await asyncio.sleep(delay)

        except Exception as e:
            # 其他异常不重试
            from loguru import logger
            logger.error(f"LLM 调用异常: {e}")
            return None

    from loguru import logger
    logger.warning(f"LLM 调用失败，已重试 {max_retries} 次: {last_error}")
    return None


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

    style_examples = ai_config.get("seller_style_examples", [])
    style_examples_text = ""
    if isinstance(style_examples, list) and style_examples:
        style_examples_text = "\n".join(f"- {item}" for item in style_examples[:3])
    shrimp_reply_playbook = load_profit_shrimp_playbook("reply")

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
8. 卖家个人风格总结：{ai_config.get("seller_style_summary", "")}
9. 尽量模仿这些示例回复的节奏和用词：
{style_examples_text or "- 暂无示例，保持自然成交口吻"}
10. 额外遵循这套"赚钱的虾"成交打法：
{shrimp_reply_playbook or "- 先接住客户，再推进成交；售后风险转人工。"}
11. 不要输出 JSON，不要解释，只输出最终回复文案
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

    client = AsyncOpenAI(
        api_key=settings["api_key"],
        base_url=settings["base_url"],
        timeout=LLM_PROVIDER_TIMEOUT_SECONDS,
        max_retries=0,  # 我们自己实现重试逻辑
    )

    messages = [
        {"role": "system", "content": system_prompt},
        {"role": "user", "content": user_prompt},
    ]

    text = await _call_llm_with_retry(
        client=client,
        model_id=settings["model_id"],
        messages=messages,
        temperature=float(ai_config.get("temperature", 0.7)),
        max_tokens=int(ai_config.get("max_tokens", 500)),
    )

    if not text:
        return None

    return {
        "reply": text,
        "provider": settings["provider"],
        "model_id": settings["model_id"],
        "label": settings["label"],
    }


async def run_copilot_command(
    *,
    command: str,
    ai_config: Dict[str, Any],
    facts: List[str],
    goal: str,
) -> Optional[Dict[str, Any]]:
    settings = resolve_provider_settings(ai_config)
    if not settings:
        return None

    facts_text = "\n".join(f"- {item}" for item in facts[:20]) or "- 暂无事实数据"
    shrimp_copilot_playbook = load_profit_shrimp_playbook("copilot")
    system_prompt = """
你是闲鱼商家的经营 Copilot。你的任务是根据给定事实，生成一个简洁、能执行的中文答复。

要求：
1. 先给一句判断，再给 3 到 5 条可执行建议
2. 所有结论必须基于提供的事实，不要虚构平台数据
3. 语言要像商家经营助手，不要写成长报告
4. 如果用户是要求生成话术，就直接给可复制的话术
5. 额外遵循"赚钱的虾"经营打法：
{playbook}
6. 不输出 JSON
""".strip().format(playbook=shrimp_copilot_playbook or "- 先清理高价值客户，再处理低库存和商品优化。")

    user_prompt = f"""
用户指令：
{command}

任务目标：
{goal}

可用事实：
{facts_text}
""".strip()

    client = AsyncOpenAI(
        api_key=settings["api_key"],
        base_url=settings["base_url"],
        timeout=LLM_PROVIDER_TIMEOUT_SECONDS,
        max_retries=0,  # 我们自己实现重试逻辑
    )

    messages = [
        {"role": "system", "content": system_prompt},
        {"role": "user", "content": user_prompt},
    ]

    text = await _call_llm_with_retry(
        client=client,
        model_id=settings["model_id"],
        messages=messages,
        temperature=min(float(ai_config.get("temperature", 0.7)), 0.9),
        max_tokens=min(int(ai_config.get("max_tokens", 500)), 900),
    )

    if not text:
        return None

    return {
        "reply": text,
        "provider": settings["provider"],
        "model_id": settings["model_id"],
        "label": settings["label"],
    }
