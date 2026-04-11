"""
Cookie Guard - Cookie 生命周期管理

Cookie 有效性验证、过期时间估计、预警机制。
"""

import re
from dataclasses import dataclass
from datetime import datetime, timedelta, timezone
from enum import Enum
from typing import Any

from loguru import logger

from .mtop_client import GoofishMtopClient, parse_cookie_map
from .utils import redact_cookie


class CookieStatus(str, Enum):
    """Cookie 状态"""

    VALID = "valid"  # 有效
    EXPIRED = "expired"  # 已过期
    EXPIRING_SOON = "expiring_soon"  # 即将过期
    INVALID = "invalid"  # 无效（缺少必要字段）
    ERROR = "error"  # 检查时出错


@dataclass
class CookieHealth:
    """Cookie 健康状态"""

    status: CookieStatus
    health_score: float  # 0.0 - 1.0
    missing_required: list[str]
    missing_recommended: list[str]
    expires_at: datetime | None
    days_until_expiry: int | None
    message: str


class CookieGuard:
    """
    Cookie 生命周期管理

    负责 Cookie 验证、过期估计、预警通知。
    """

    # 必要的 Cookie 字段 (XianyuAutoAgent只需要 unb)
    REQUIRED_KEYS = ["unb"]

    # 推荐的 Cookie 字段
    RECOMMENDED_KEYS = ["_m_h5_tk", "_m_h5_tk_enc", "t", "_tb_token_"]

    def __init__(self, warning_days: int = 3):
        """
        初始化 Cookie Guard

        Args:
            warning_days: 提前几天预警，默认 3 天
        """
        self.warning_days = warning_days

    def validate_cookie(self, raw_cookie: str) -> CookieHealth:
        """
        验证 Cookie 有效性

        Args:
            raw_cookie: Cookie 字符串

        Returns:
            CookieHealth: Cookie 健康状态
        """
        cookie_map = parse_cookie_map(raw_cookie)

        # 检查必要字段
        missing_required = [key for key in self.REQUIRED_KEYS if key not in cookie_map]
        missing_recommended = [key for key in self.RECOMMENDED_KEYS if key not in cookie_map]

        # 计算健康分数
        health_score = min(0.92, 0.35 + len(cookie_map) * 0.04)
        if not missing_required:
            health_score = max(health_score, 0.82)
        if not missing_recommended:
            health_score = max(health_score, 0.90)

        # 估计过期时间
        expires_at = self.estimate_expiry(raw_cookie)

        # 判断状态
        if missing_required:
            return CookieHealth(
                status=CookieStatus.INVALID,
                health_score=max(0.0, health_score),
                missing_required=missing_required,
                missing_recommended=missing_recommended,
                expires_at=expires_at,
                days_until_expiry=None,
                message="Cookie 缺少必要字段",
            )

        if expires_at:
            days_until_expiry = (expires_at - datetime.now(timezone.utc)).days
            if days_until_expiry <= 0:
                return CookieHealth(
                    status=CookieStatus.EXPIRED,
                    health_score=0.3,
                    missing_required=[],
                    missing_recommended=missing_recommended,
                    expires_at=expires_at,
                    days_until_expiry=days_until_expiry,
                    message="Cookie 已过期",
                )
            elif days_until_expiry <= self.warning_days:
                return CookieHealth(
                    status=CookieStatus.EXPIRING_SOON,
                    health_score=0.7,
                    missing_required=[],
                    missing_recommended=missing_recommended,
                    expires_at=expires_at,
                    days_until_expiry=days_until_expiry,
                    message=f"Cookie 即将过期（{days_until_expiry} 天）",
                )

        return CookieHealth(
            status=CookieStatus.VALID,
            health_score=health_score,
            missing_required=[],
            missing_recommended=missing_recommended,
            expires_at=expires_at,
            days_until_expiry=(expires_at - datetime.now(timezone.utc)).days if expires_at else None,
            message="Cookie 有效",
        )

    def estimate_expiry(self, raw_cookie: str) -> datetime | None:
        """
        估计 Cookie 过期时间

        从 _m_h5_tk 字段解析时间戳，这是最可靠的方式。
        格式：{token}_{timestamp_ms}
        例如：abcd1234_1712345678901

        Args:
            raw_cookie: Cookie 字符串

        Returns:
            datetime | None: 估计的过期时间，如果无法解析则返回 None
        """
        cookie_map = parse_cookie_map(raw_cookie)
        h5_tk = cookie_map.get("_m_h5_tk", "")

        if not h5_tk:
            return None

        # _m_h5_tk 格式：{token}_{timestamp_ms}
        # 提取时间戳部分
        parts = h5_tk.split("_")
        if len(parts) < 2:
            return None

        try:
            timestamp_ms_str = parts[-1]
            # 时间戳可能是 13 位（毫秒）
            if len(timestamp_ms_str) >= 13:
                timestamp_ms = int(timestamp_ms_str[:13])
            else:
                # 如果不够 13 位，可能是秒，转换成毫秒
                timestamp_sec = int(timestamp_ms_str)
                timestamp_ms = timestamp_sec * 1000

            # 转换为 datetime
            created_at = datetime.fromtimestamp(timestamp_ms / 1000, tz=timezone.utc)

            # Cookie 通常是 30 天有效期
            expires_at = created_at + timedelta(days=30)
            return expires_at

        except (ValueError, IndexError):
            logger.warning(f"Failed to parse _m_h5_tk: {h5_tk[:20]}...")
            return None

    def is_expiring_soon(self, raw_cookie: str, threshold_days: int | None = None) -> bool:
        """
        检查 Cookie 是否即将过期

        Args:
            raw_cookie: Cookie 字符串
            threshold_days: 阈值天数，如果为 None 则使用默认值

        Returns:
            bool: 是否即将过期
        """
        threshold = threshold_days if threshold_days is not None else self.warning_days
        health = self.validate_cookie(raw_cookie)

        if health.status == CookieStatus.EXPIRING_SOON:
            return health.days_until_expiry is not None and health.days_until_expiry <= threshold

        if health.status == CookieStatus.EXPIRED:
            return True

        return False

    async def validate_with_api(self, raw_cookie: str) -> CookieHealth:
        """
        通过 API 验证 Cookie（更准确，但需要网络请求）

        Args:
            raw_cookie: Cookie 字符串

        Returns:
            CookieHealth: Cookie 健康状态
        """
        # 先做本地验证
        local_health = self.validate_cookie(raw_cookie)

        if local_health.status == CookieStatus.INVALID:
            return local_health

        # 通过 MTOP API 验证
        try:
            async with GoofishMtopClient(raw_cookie) as client:
                profile = await client.fetch_profile()
                if profile.user_id or profile.main_user_id:
                    # API 验证成功
                    return CookieHealth(
                        status=CookieStatus.VALID,
                        health_score=0.98,
                        missing_required=[],
                        missing_recommended=local_health.missing_recommended,
                        expires_at=local_health.expires_at,
                        days_until_expiry=local_health.days_until_expiry,
                        message="Cookie 已通过闲鱼 API 验证",
                    )
                else:
                    return CookieHealth(
                        status=CookieStatus.ERROR,
                        health_score=0.5,
                        missing_required=[],
                        missing_recommended=local_health.missing_recommended,
                        expires_at=local_health.expires_at,
                        days_until_expiry=local_health.days_until_expiry,
                        message="API 验证失败：无法获取用户信息",
                    )
        except Exception as e:
            logger.error(f"Cookie API validation failed: {e}")
            return CookieHealth(
                status=CookieStatus.ERROR,
                health_score=0.4,
                missing_required=[],
                missing_recommended=local_health.missing_recommended,
                expires_at=local_health.expires_at,
                days_until_expiry=local_health.days_until_expiry,
                message=f"API 验证出错：{e}",
            )
