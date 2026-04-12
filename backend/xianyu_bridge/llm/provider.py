from __future__ import annotations

import json
import os
from dataclasses import dataclass
from typing import Any

from loguru import logger
from openai import AsyncOpenAI

from ..config import PROVIDERS, get_settings
from ..utils import redact_cookie


@dataclass
class LLMProviderConfig:
    name: str
    api_key: str
    base_url: str = ""
    model_fast: str = ""
    model_deep: str = ""
    timeout_fast: int = 5
    timeout_deep: int = 15
    temperature_fast: float = 0.3
    temperature_deep: float = 0.7
    max_tokens_fast: int = 200
    max_tokens_deep: int = 500

    def __post_init__(self) -> None:
        self.client = AsyncOpenAI(api_key=self.api_key, base_url=self.base_url)
        logger.info(
            "LLM provider initialized: {} (api_key={}, base_url={})",
            self.name,
            redact_cookie(self.api_key),
            self.base_url,
        )

    async def health_check(self) -> dict[str, Any]:
        try:
            await self.client.models.list()
            return {
                "status": "ok",
                "name": self.name,
                "model_fast": self.model_fast,
                "model_deep": self.model_deep,
            }
        except Exception as exc:
            return {"status": "error", "error": str(exc)}

    @staticmethod
    def _coerce_message_text(content: Any) -> str:
        if isinstance(content, str):
            return content.strip()
        if isinstance(content, list):
            chunks: list[str] = []
            for item in content:
                if isinstance(item, dict):
                    text = item.get("text")
                    if text:
                        chunks.append(str(text).strip())
                elif item:
                    chunks.append(str(item).strip())
            return "".join(part for part in chunks if part).strip()
        if content is None:
            return ""
        return str(content).strip()

    async def chat(self, messages: list[dict[str, Any]], track: str = "fast", **kwargs) -> str:
        if track == "fast":
            model = self.model_fast
            max_tokens = int(kwargs.get("max_tokens", self.max_tokens_fast))
            temperature = float(kwargs.get("temperature", self.temperature_fast))
        else:
            model = self.model_deep
            max_tokens = int(kwargs.get("max_tokens", self.max_tokens_deep))
            temperature = float(kwargs.get("temperature", self.temperature_deep))

        response = await self.client.chat.completions.create(
            model=model,
            messages=messages or [],
            max_tokens=max_tokens,
            temperature=temperature,
        )
        choice = response.choices[0]
        text = self._coerce_message_text(choice.message.content)
        if text:
            return text

        reasoning = self._coerce_message_text(getattr(choice.message, "reasoning_content", None))
        finish_reason = getattr(choice, "finish_reason", None)
        if reasoning:
            raise RuntimeError(
                f"LLM returned empty content (model={model}, finish_reason={finish_reason}, reasoning_only=true)"
            )
        raise RuntimeError(
            f"LLM returned empty content (model={model}, finish_reason={finish_reason})"
        )


class LLMProvider:
    """Runtime-switchable LLM provider manager."""

    def __init__(self, settings=None, runtime_config: dict[str, Any] | None = None):
        self._runtime_config = runtime_config
        self._providers: dict[str, LLMProviderConfig] = {}
        self._active_name = ""
        self._active: LLMProviderConfig | None = None
        self._load_providers()

    def _load_providers(self) -> None:
        if self._runtime_config:
            self._load_runtime_provider(self._runtime_config)
            return

        settings = get_settings()

        for provider_name, preset in PROVIDERS.items():
            api_key = os.getenv(preset["api_key_env"], "")
            if not api_key and provider_name == "dashscope":
                api_key = settings.llm_api_key
            if not api_key:
                continue

            base_url = preset["base_url"]
            if isinstance(base_url, str) and base_url.startswith("XIANYU_"):
                base_url = os.getenv(base_url, "")
            elif provider_name == "dashscope" and settings.llm_base_url:
                base_url = settings.llm_base_url

            model_fast = preset["models"].get("fast", "")
            model_deep = preset["models"].get("deep", model_fast)
            if isinstance(model_fast, str) and model_fast.startswith("XIANYU_"):
                model_fast = os.getenv(model_fast, "")
            elif provider_name == "dashscope" and settings.llm_model_fast:
                model_fast = settings.llm_model_fast
            if isinstance(model_deep, str) and model_deep.startswith("XIANYU_"):
                model_deep = os.getenv(model_deep, "")
            elif provider_name == "dashscope" and settings.llm_model_deep:
                model_deep = settings.llm_model_deep

            self._providers[provider_name] = LLMProviderConfig(
                name=provider_name,
                api_key=api_key,
                base_url=str(base_url or ""),
                model_fast=str(model_fast or ""),
                model_deep=str(model_deep or model_fast or ""),
            )

        custom_providers = self._parse_custom_providers(settings.llm_custom_providers)
        for name, config in custom_providers.items():
            api_key = str(config.get("api_key") or "").strip()
            if not api_key:
                continue
            self._providers[name] = LLMProviderConfig(
                name=name,
                api_key=api_key,
                base_url=str(config.get("base_url") or ""),
                model_fast=str(config.get("model_fast") or ""),
                model_deep=str(config.get("model_deep") or config.get("model_fast") or ""),
                timeout_fast=int(config.get("timeout_fast", 5)),
                timeout_deep=int(config.get("timeout_deep", 15)),
                temperature_fast=float(config.get("temperature_fast", 0.3)),
                temperature_deep=float(config.get("temperature_deep", 0.7)),
                max_tokens_fast=int(config.get("max_tokens_fast", 200)),
                max_tokens_deep=int(config.get("max_tokens_deep", 500)),
            )

        active_name = settings.llm_active_provider
        if active_name in self._providers:
            self._active_name = active_name
            self._active = self._providers[active_name]
        elif self._providers:
            self._active_name = next(iter(self._providers))
            self._active = self._providers[self._active_name]
            logger.warning(
                "Default provider '{}' not available, using '{}'",
                active_name,
                self._active_name,
            )
        else:
            logger.error("No LLM providers configured")

        logger.info("Loaded {} LLM provider(s), active: {}", len(self._providers), self._active_name)

    def _load_runtime_provider(self, runtime_config: dict[str, Any]) -> None:
        provider_key = str(runtime_config.get("provider_key") or "runtime").strip() or "runtime"
        model_fast = str(runtime_config.get("model_fast") or "").strip()
        model_deep = str(runtime_config.get("model_deep") or model_fast).strip()
        self._providers[provider_key] = LLMProviderConfig(
            name=provider_key,
            api_key=str(runtime_config.get("api_key") or "").strip(),
            base_url=str(runtime_config.get("base_url") or "").strip(),
            model_fast=model_fast,
            model_deep=model_deep,
            temperature_fast=float(runtime_config.get("temperature") or 0.3),
            temperature_deep=float(runtime_config.get("temperature") or 0.3),
        )
        self._active_name = provider_key
        self._active = self._providers[provider_key]
        logger.info("Loaded runtime LLM provider: {}", provider_key)

    @staticmethod
    def _parse_custom_providers(raw: str | None) -> dict[str, dict[str, Any]]:
        value = str(raw or "").strip()
        if not value or value == "{}":
            return {}
        try:
            payload = json.loads(value)
        except json.JSONDecodeError as exc:
            logger.warning("Failed to parse custom providers JSON: {}", exc)
            return {}
        if not isinstance(payload, dict):
            return {}
        return {
            str(name): config
            for name, config in payload.items()
            if isinstance(config, dict)
        }

    def switch_provider(self, provider_name: str) -> None:
        if provider_name not in self._providers:
            raise ValueError(f"Provider '{provider_name}' not found. Available: {list(self._providers)}")
        self._active_name = provider_name
        self._active = self._providers[provider_name]
        logger.info(
            "Switched LLM provider to {} (fast={}, deep={})",
            provider_name,
            self._active.model_fast,
            self._active.model_deep,
        )

    def get_active_provider(self) -> LLMProviderConfig | None:
        return self._active

    @property
    def model_fast(self) -> str:
        return self._active.model_fast if self._active else ""

    @property
    def model_deep(self) -> str:
        return self._active.model_deep if self._active else ""

    def get_provider(self, name: str) -> LLMProviderConfig | None:
        return self._providers.get(name)

    def get_provider_names(self) -> list[str]:
        return list(self._providers)

    def list_providers(self) -> list[dict[str, Any]]:
        return [
            {
                "name": provider.name,
                "base_url": provider.base_url,
                "model_fast": provider.model_fast,
                "model_deep": provider.model_deep,
                "active": name == self._active_name,
            }
            for name, provider in self._providers.items()
        ]

    async def chat(self, messages: list[dict[str, Any]], track: str = "fast", **kwargs) -> str:
        if not self._active:
            raise RuntimeError("No active LLM provider configured")
        return await self._active.chat(messages, track=track, **kwargs)

    async def generate_fast(self, messages: list[dict[str, Any]], **kwargs) -> str:
        return await self.chat(messages, track="fast", **kwargs)

    async def generate_deep(self, messages: list[dict[str, Any]], **kwargs) -> str:
        return await self.chat(messages, track="deep", **kwargs)


_llm_provider: LLMProvider | None = None


def get_llm_provider() -> LLMProvider:
    global _llm_provider
    if _llm_provider is None:
        _llm_provider = LLMProvider()
    return _llm_provider
