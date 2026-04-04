from __future__ import annotations

"""
LLM Provider - 多模型支持

支持国内主流 + 自定义模型。

所有 Provider 均为 OpenAI Compatible 接口（可以独立配置 API Key、 Base URL、 模型、超时等参数）。
支持运行时切换。

支持 Provider 整合 Fast Track 和 Deep Track。

内置 Provider 预设:
1. **通义千问（阿里云 DashScope)** - qwen-flash / qwen-plus
2. **DeepSeek（深度求索)** - deepseek-chat
3. **智谱 GLM（智谱 AI)** - glm-4-flash / glm-4-plus
4. **Moonshot（月之暗面)** - moonshot-v1-8k
5. **MiniMax（稀宇引擎)** - abab6.2
6. **OpenAI** - gpt-4o-mini / gpt-4o
7. **自定义** - 填写 api_key / base_url / model 即可

   注意： Fast Track 和 Deep Track 的模型名可以不同。

"""

import json
import os
from dataclasses import dataclass
from typing import Any

import aiohttp
from loguru import logger
from openai import AsyncOpenAI

from openai import APIError as OpenAIError


from ..config import get_settings, PROVIDERS


from ..utils import redact_cookie


@dataclass
class LLMProviderConfig:
    """单个 Provider 的配置（支持 Fast Track 和 Deep Track）"""
    name: str
    api_key: str
    base_url: str = ""
    model_fast: str = ""  # Fast Track 模型
    model_deep: str = ""  # Deep Track 模型
    timeout_fast: int = 5
    timeout_deep: int = 15
    temperature_fast: float = 0.3
    temperature_deep: float = 0.7
    max_tokens_fast: int = 200
    max_tokens_deep: int = 500

    def __post_init__(self):
        """初始化 AsyncOpenAI 客户端"""
        self.client = AsyncOpenAI(
            api_key=self.api_key,
            base_url=self.base_url,
        )
        logger.info(
            f"LLM provider initialized: {self.name} "
            f"(api_key={redact_cookie(self.api_key)}, base_url={self.base_url})"
        )

    async def health_check(self) -> dict:
        """健康检查"""
        try:
            await self.client.models.list()
            return {"status": "ok", "name": self.name, "model_fast": self.model_fast, "model_deep": self.model_deep}
        except Exception as e:
            return {"status": "error", "error": str(e)}

    async def chat(self, messages: list[dict[str, Any]], track: str = "fast") -> str:
        """生成回复

        Args:
            messages: 消息列表
            track: 轨道类型 ("fast" 或 "deep")
        """
        if track == "fast":
            model = self.model_fast
            max_tokens = self.max_tokens_fast
            temperature = self.temperature_fast
        else:  # deep
            model = self.model_deep
            max_tokens = self.max_tokens_deep
            temperature = self.temperature_deep

        if not messages:
            messages = []

        response = await self.client.chat.completions.create(
            model=model,
            messages=messages,
            max_tokens=max_tokens,
            temperature=temperature,
        )
        return response.choices[0].message.content


class LLMProvider:
    """LLM Provider 管理器（支持多 Provider 和运行时切换）"""

    def __init__(self, settings=None):
        """初始化 Provider 管理器"""
        self._providers: dict[str, LLMProviderConfig] = {}
        self._active_name: str = ""
        self._active: LLMProviderConfig | None = None
        self._load_providers()

    def _load_providers(self):
        """从配置加载所有 Provider"""
        settings = get_settings()

        # 加载内置 Provider 预设
        for provider_name, preset in PROVIDERS.items():
            # 优先从环境变量获取 API Key，fallback 到 settings 兼容字段
            api_key = os.getenv(preset["api_key_env"], "")
            if not api_key and provider_name == "dashscope":
                # 向后兼容：XIANYU_LLM_API_KEY 是 dashscope 的默认 key
                api_key = settings.llm_api_key

            # 跳过没有配置 API Key 的 Provider
            if not api_key:
                continue

            # 解析 base_url（custom provider 支持环境变量）
            base_url = preset["base_url"]
            if base_url.startswith("XIANYU_"):
                base_url = os.getenv(base_url, "")
            # 向后兼容：如果 XIANYU_LLM_BASE_URL 有值，覆盖 dashscope 预设
            elif provider_name == "dashscope" and settings.llm_base_url:
                base_url = settings.llm_base_url

            # 解析 model（custom provider 支持环境变量）
            model_fast = preset["models"]["fast"]
            model_deep = preset["models"]["deep"]
            if model_fast.startswith("XIANYU_"):
                model_fast = os.getenv(model_fast, "")
            elif provider_name == "dashscope" and settings.llm_model_fast:
                model_fast = settings.llm_model_fast
            if model_deep.startswith("XIANYU_"):
                model_deep = os.getenv(model_deep, "")
            elif provider_name == "dashscope" and settings.llm_model_deep:
                model_deep = settings.llm_model_deep

            provider = LLMProviderConfig(
                name=provider_name,
                api_key=api_key,
                base_url=base_url,
                model_fast=model_fast,
                model_deep=model_deep,
            )
            self._providers[provider_name] = provider

        # 加载自定义 Provider（JSON 配置）
        custom_providers_str = settings.llm_custom_providers
        if custom_providers_str and custom_providers_str != "{}":
            try:
                custom_providers = json.loads(custom_providers_str)
                for name, config in custom_providers.items():
                    provider = LLMProviderConfig(
                        name=name,
                        api_key=config.get("api_key", ""),
                        base_url=config.get("base_url", ""),
                        model_fast=config.get("model_fast", ""),
                        model_deep=config.get("model_deep", ""),
                        timeout_fast=config.get("timeout_fast", 5),
                        timeout_deep=config.get("timeout_deep", 15),
                        temperature_fast=config.get("temperature_fast", 0.3),
                        temperature_deep=config.get("temperature_deep", 0.7),
                        max_tokens_fast=config.get("max_tokens_fast", 200),
                        max_tokens_deep=config.get("max_tokens_deep", 500),
                    )
                    self._providers[name] = provider
            except json.JSONDecodeError as e:
                logger.warning(f"Failed to parse custom providers JSON: {e}")

        # 设置默认活跃 Provider
        active_name = settings.llm_active_provider
        if active_name in self._providers:
            self._active_name = active_name
            self._active = self._providers[active_name]
        elif self._providers:
            # 如果默认 Provider 不可用，使用第一个可用的
            self._active_name = next(iter(self._providers))
            self._active = self._providers[self._active_name]
            logger.warning(f"Default provider '{active_name}' not available, using '{self._active_name}'")
        else:
            logger.error("No LLM providers configured!")

        logger.info(f"Loaded {len(self._providers)} LLM provider(s), active: {self._active_name}")

    def switch_provider(self, provider_name: str):
        """运行时切换活跃 Provider"""
        if provider_name not in self._providers:
            raise ValueError(
                f"Provider '{provider_name}' not found. "
                f"Available: {list(self._providers.keys())}"
            )
        old_name = self._active_name
        self._active_name = provider_name
        self._active = self._providers[provider_name]
        logger.info(f"Switched LLM provider: {old_name} -> {provider_name}")
        logger.info(f"  Fast: {self._active.model_fast}, Deep: {self._active.model_deep}")

    def get_active_provider(self) -> LLMProviderConfig | None:
        """获取当前活跃的 Provider"""
        return self._active

    @property
    def model_fast(self) -> str:
        """当前活跃 Provider 的 Fast Track 模型"""
        if self._active:
            return self._active.model_fast
        return ""

    @property
    def model_deep(self) -> str:
        """当前活跃 Provider 的 Deep Track 模型"""
        if self._active:
            return self._active.model_deep
        return ""

    def get_provider(self, name: str) -> LLMProviderConfig | None:
        """按名称获取 Provider 配置"""
        return self._providers.get(name)

    def get_provider_names(self) -> list[str]:
        """获取所有 Provider 名称"""
        return list(self._providers.keys())

    def list_providers(self) -> list[dict]:
        """列出所有 Provider 及当前活跃的 Provider"""
        if not self._active:
            return []
        result = [
            {
                "name": p.name,
                "base_url": p.base_url,
                "model_fast": p.model_fast,
                "model_deep": p.model_deep,
                "active": p.name == self._active_name,
            }
            for p in self._providers.values()
        ]
        return result

    async def chat(self, messages: list[dict[str, Any]], track: str = "fast") -> str:
        """使用当前活跃 Provider 生成回复

        Args:
            messages: 消息列表
            track: 轨道类型 ("fast" 或 "deep")
        """
        if not self._active:
            raise RuntimeError("No active LLM provider configured")
        return await self._active.chat(messages, track)

    async def generate_fast(self, messages: list[dict[str, Any]], **kwargs) -> str:
        """Fast Track 生成（别名）"""
        return await self.chat(messages, track="fast")

    async def generate_deep(self, messages: list[dict[str, Any]], **kwargs) -> str:
        """Deep Track 生成（别名）"""
        return await self.chat(messages, track="deep")


# 全局 LLM Provider 实例
_llm_provider: LLMProvider | None = None


def get_llm_provider() -> LLMProvider:
    """获取全局 LLM Provider 实例（单例模式）"""
    global _llm_provider
    if _llm_provider is None:
        _llm_provider = LLMProvider()
    return _llm_provider
