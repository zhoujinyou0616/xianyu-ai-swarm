"""
xianyu-bridge 配置模块

使用 Pydantic Settings 管理配置，支持环境变量覆盖。
环境变量前缀: XIANYU_
"""

import os
from pathlib import Path
from typing import Any, Literal
from urllib.parse import urlparse

from pydantic import Field, field_validator
from pydantic_settings import BaseSettings, SettingsConfigDict


# ============================================================
# 内置 Provider 预设（国内主流 + OpenAI 兄 Custom)
# ============================================================
PROVIDERS: dict[str, dict] = {
    "dashscope": {
        "name": "通义千问（阿里云 DashScope）",
        "api_key_env": "XIANYU_LLM_API_KEY",
        "base_url": "https://dashscope.aliyuncs.com/compatible-mode/v1",
        "models": {
            "fast": "qwen-flash",    # 快速: 3s/次 100 token, 2s
            "deep": "qwen-plus",   # 深度推理: 15s/次 500 token/ 15s
        },
    },
    "deepseek": {
        "name": "DeepSeek（深度求索）",
        "api_key_env": "XIANYU_DEEPSEE_API_KEY",
        "base_url": "https://api.deepseek.com/v1",
        "models": {
            "fast": "deepseek-chat",  # 低价 3s/次 100 token/ 1s/次
            "deep": "deepseek-chat",  # 4s/次 500 token/ 10s/次 15s/次
        },
    },
    "zhipu": {
        "name": "智谱 GLM（智谱 AI） ",
        "api_key_env": "XIANYU_ZHIPU_API_KEY",
        "base_url": "https://open.bigmodel.cn/api/coding/paas/v4",
        "models": {
            "fast": "glm-4-flash",  # 1 元/千 tokens/ 2s/次
            "deep": "glm-4-plus",  #  4 元/千 tokens/ 15s/次
        },
    },
    "moonshot": {
        "name": "Moonshot（月之暗面）",
        "api_key_env": "XIANYU_MOONSHOT_API_KEY",
        "base_url": "https://api.moonshot.cn/v1",
        "models": {
            "fast": "moonshot-v1-8k",  # 1 元/千 tokens/ 3s/次
        },
    },
    "minimax": {
        "name": "MiniMax（稀宇引擎）",
        "api_key_env": "XIANYU_MINIMAX_API_KEY",
        "base_url": "https://api.minimaxi.chat/v1",
        "models": {
            "fast": "abab6.2",     # 4k/次 100 万 token/ 2s/次
            "deep": "abab6.2",     # 4k/次 100 万 token/ 15s/次
        },
    },
    "openai": {
        "name": "OpenAI（国际）",
        "api_key_env": "XIANYU_OPENAI_API_KEY",
        "base_url": "https://api.openai.com/v1",
        "models": {
            "fast": "gpt-4o-mini",   # 2s/次
            "deep": "gpt-4o",       # 15s/次
        },
    },
    "custom": {
        "name": "自定义（OpenAI 兼容）",
        "api_key_env": "XIANYU_CUSTOM_API_KEY",
        "base_url": "XIANYU_CUSTOM_BASE_URL",
        "models": {
            "fast": "XIANYU_CUSTOM_MODEL_FAST",
            "deep": "XIANYU_CUSTOM_MODEL_DEEP",
        },
    },
}


class Settings(BaseSettings):
    """xianyu-bridge 配置"""

    model_config = SettingsConfigDict(
        env_prefix="XIANYU_",
        env_file=".env",
        env_file_encoding="utf-8",
        case_sensitive=False,
        extra="ignore",
    )

    # ========== 数据库 ==========
    db_path: str = Field(default="./data/xianyu.db", description="SQLite 数据库文件路径")

    # ========== LLM（多 Provider 支持）==========
    llm_active_provider: str = Field(default="dashscope", description="当前使用的 LLM Provider 名称")
    llm_custom_providers: str = Field(
        default="{}",
        description="自定义 Provider 配置（JSON 字符串）"
    )

    # 向后兼容旧的环境变量
    llm_api_key: str = Field(default="", description="LLM API 密钥（向后兼容）")
    llm_base_url: str = Field(
        default="https://dashscope.aliyuncs.com/compatible-mode/v1",
        description="LLM API 基础 URL（向后兼容）"
    )
    llm_model_fast: str = Field(default="qwen-flash", description="Fast Track 模型（向后兼容）")
    llm_model_deep: str = Field(default="qwen-plus", description="Negotiation Track 模型（向后兼容）")
    llm_timeout_fast: int = Field(default=5, description="Fast Track 超时（秒）")
    llm_timeout_deep: int = Field(default=15, description="Negotiation Track 超时（秒）")
    llm_temperature_fast: float = Field(default=0.3, description="Fast Track 温度")
    llm_temperature_deep: float = Field(default=0.7, description="Negotiation Track 温度")
    llm_max_tokens_fast: int = Field(default=200, description="Fast Track 最大 token 数")
    llm_max_tokens_deep: int = Field(default=500, description="Negotiation Track 最大 token 数")

    # ========== Bridge HTTP API ==========
    bridge_port: int = Field(default=13000, description="Bridge HTTP API 端口")
    bridge_secret: str = Field(default="change-me", description="Bridge API 认证密钥")
    bridge_host: str = Field(default="0.0.0.0", description="Bridge HTTP API 监听地址")
    bridge_public_base_url: str = Field(
        default="",
        description="Public base URL used by remote mobile clients",
    )
    cloudflare_tunnel_enabled: bool = Field(
        default=False,
        description="Auto-start cloudflared quick tunnel for cross-network mobile access",
    )
    openziti_enabled: bool = Field(default=False, description="Enable embedded OpenZiti listener")
    openziti_service_name: str = Field(default="", description="Hosted OpenZiti service name")
    openziti_identity_path: str = Field(default="", description="Server OpenZiti identity file path")
    openziti_bind_host: str = Field(default="127.0.0.1", description="Local bind host for OpenZiti hosted listener")
    openziti_bind_port: int = Field(default=13090, description="Local bind port for OpenZiti hosted listener")
    openziti_intercept_scheme: Literal["http", "https"] = Field(
        default="http",
        description="Scheme advertised to OpenZiti mobile clients",
    )
    openziti_intercept_host: str = Field(
        default="xianyu-bridge.ziti",
        description="Intercept hostname advertised to OpenZiti mobile clients",
    )
    openziti_intercept_port: int = Field(
        default=13000,
        description="Intercept port advertised to OpenZiti mobile clients",
    )
    openziti_mobile_identity_path: str = Field(
        default="",
        description="Optional mobile OpenZiti identity JSON for QR bootstrap",
    )
    openziti_mobile_enrollment_jwt_path: str = Field(
        default="",
        description="Optional mobile OpenZiti enrollment JWT for QR bootstrap (file pool fallback)",
    )
    openziti_controller_url: str = Field(
        default="",
        description="Ziti Controller management API URL for on-demand identity creation (e.g. https://host:8441/edge/management/v1)",
    )
    openziti_controller_username: str = Field(
        default="admin",
        description="Ziti Controller admin username",
    )
    openziti_controller_password: str = Field(
        default="",
        description="Ziti Controller admin password",
    )
    # ========== Cookie 管理 ==========
    cookie_check_interval_hours: int = Field(default=6, description="Cookie 健康检查间隔（小时）")
    cookie_warning_days: int = Field(default=3, description="Cookie 过期前多少天预警")
    # ========== 加密 ==========
    encryption_key: str = Field(
        default="",
        description="Cookie 加密密钥（Fernet）"
    )
    # ========== Pipeline ==========
    auto_reply_delay_min_ms: int = Field(default=1000, description="自动回复最小延迟（毫秒）")
    auto_reply_delay_max_ms: int = Field(default=3000, description="自动回复最大延迟（毫秒）")
    max_negotiation_rounds: int = Field(default=5, description="最大议价轮次")
    # ========== 日志 ==========
    log_level: Literal["DEBUG", "INFO", "WARNING", "ERROR"] = Field(
        default="INFO", description="日志级别"
    )

    @field_validator("db_path")
    @classmethod
    def ensure_db_path_exists(cls, v: str) -> str:
        db_file = Path(v)
        db_file.parent.mkdir(parents=True, exist_ok=True)
        return v

    @field_validator("bridge_secret")
    @classmethod
    def validate_bridge_secret(cls, v: str) -> str:
        if v in ("change-me", "", "default"):
            raise ValueError(
                "bridge_secret must to be set to a secure value (min 32 characters). "
                "Use: python -c 'import secrets; print(secrets.token_urlsafe(32))'"
            )
        if len(v) < 32:
            raise ValueError("bridge_secret must at be at least 32 characters.")
        return v

    @field_validator("bridge_public_base_url")
    @classmethod
    def validate_bridge_public_base_url(cls, v: str) -> str:
        value = (v or "").strip().rstrip("/")
        if not value:
            return ""

        parsed = urlparse(value)
        if parsed.scheme not in {"http", "https"} or not parsed.netloc:
            raise ValueError("bridge_public_base_url must be a valid http(s) URL.")
        return value

    @field_validator(
        "openziti_service_name",
        "openziti_identity_path",
        "openziti_bind_host",
        "openziti_intercept_host",
        "openziti_mobile_identity_path",
        "openziti_mobile_enrollment_jwt_path",
        "openziti_controller_url",
        "openziti_controller_username",
        "openziti_controller_password",
    )
    @classmethod
    def strip_openziti_fields(cls, v: str) -> str:
        return (v or "").strip()

    @field_validator("encryption_key")
    @classmethod
    def validate_encryption_key(cls, v: str) -> str:
        if not v:
            env_key = os.getenv("XIANYU_ENCRYPTION_KEY", "")
            if env_key:
                return env_key
            from cryptography.fernet import Fernet
            generated_key = Fernet.generate_key().decode()
            print(f"\n{'='*60}")
            print(f"SECURITY WARNING: Auto-generated encryption key:")
            print(f"  {generated_key}")
            print("Please set XIANYU_ENCRYPTION_KEY in your .env")
            print(f"{'='*60}\n")
            return generated_key
        return v


# 全局 Settings 实例
_settings: Settings | None = None


def get_settings() -> Settings:
    """获取全局 Settings 实例（单例模式）"""
    global _settings
    if _settings is None:
        _settings = Settings()
    return _settings
