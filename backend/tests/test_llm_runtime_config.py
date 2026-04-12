import asyncio
from types import SimpleNamespace

import pytest

from xianyu_bridge.llm.provider import LLMProvider
from xianyu_bridge.llm.runtime_config import normalize_llm_runtime_config


def test_runtime_provider_uses_saved_runtime_config():
    payload = {
        "provider_key": "doubao",
        "base_url": "https://ark.cn-beijing.volces.com/api/v3",
        "api_key": "test-key",
        "model_fast": "doubao-1-5-lite-32k-250115",
        "model_deep": "doubao-1-5-pro-32k-250115",
    }

    provider = LLMProvider(runtime_config=payload)

    assert provider.get_provider_names() == ["doubao"]
    assert provider.model_fast == "doubao-1-5-lite-32k-250115"
    assert provider.model_deep == "doubao-1-5-pro-32k-250115"
    assert provider.get_active_provider().base_url == "https://ark.cn-beijing.volces.com/api/v3"


def test_normalize_llm_config_preserves_existing_api_key():
    normalized = normalize_llm_runtime_config(
        {
            "provider_key": "zhipu",
            "base_url": "https://open.bigmodel.cn/api/paas/v4",
            "model_fast": "glm-4-flash",
            "model_deep": "glm-4-plus",
            "api_key": "",
            "preserve_existing_key": True,
        },
        existing_config={"api_key": "persisted-key"},
    )

    assert normalized["api_key"] == "persisted-key"


def test_runtime_provider_rejects_reasoning_only_empty_content(monkeypatch):
    class FakeAsyncOpenAI:
        def __init__(self, *args, **kwargs):
            async def create(**_kwargs):
                return SimpleNamespace(
                    choices=[
                        SimpleNamespace(
                            finish_reason="length",
                            message=SimpleNamespace(content="", reasoning_content="thinking"),
                        )
                    ]
                )

            self.chat = SimpleNamespace(completions=SimpleNamespace(create=create))

    monkeypatch.setattr("xianyu_bridge.llm.provider.AsyncOpenAI", FakeAsyncOpenAI)

    provider = LLMProvider(
        runtime_config={
            "provider_key": "zhipu",
            "base_url": "https://open.bigmodel.cn/api/paas/v4",
            "api_key": "test-key",
            "model_fast": "GLM-4.5-Flash",
            "model_deep": "GLM-4.5-Flash",
        }
    )

    with pytest.raises(RuntimeError, match="reasoning_only=true"):
        asyncio.run(provider.generate_fast([{"role": "user", "content": "hello"}]))
