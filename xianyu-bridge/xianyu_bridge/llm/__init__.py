"""
LLM 模块 - 大语言模型集成

提供 AsyncOpenAI 封装，支持快速和深度两种生成模式。
"""

from .provider import LLMProvider

__all__ = ["LLMProvider"]
