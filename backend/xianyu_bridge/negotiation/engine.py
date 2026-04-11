"""Rule-driven negotiation engine for the current bridge architecture."""

from __future__ import annotations

import copy
from dataclasses import asdict, dataclass, field
from datetime import datetime, timedelta, timezone

from .classifier import BargainIntentResult


NEGOTIATION_RULES_SETTING_KEY = "negotiation_rules_v1"

ACTION_GUIDANCE_DEFAULTS = {
    "hold": "稳价，表达价格已经很实在。",
    "small_concession": "小让步，强调这是诚心买的优惠。",
    "floor_price": "给到底线，明确不会再降。",
}

DEFAULT_NEGOTIATION_RULES = {
    "enabled": True,
    "default_max_rounds": 3,
    "min_accept_round": 3,
    "duplicate_window_seconds": 60,
    "round_reset_hours": 24,
    "rules": [
        {
            "round": 1,
            "action": "hold",
            "allowed_discount_pct": 0,
            "reply_guidance": ACTION_GUIDANCE_DEFAULTS["hold"],
        },
        {
            "round": 2,
            "action": "small_concession",
            "allowed_discount_pct": 3,
            "reply_guidance": ACTION_GUIDANCE_DEFAULTS["small_concession"],
        },
        {
            "round": 3,
            "action": "floor_price",
            "allowed_discount_pct": 8,
            "reply_guidance": ACTION_GUIDANCE_DEFAULTS["floor_price"],
        },
    ],
    "customer_type_overrides": {
        "vip": {
            "max_rounds": 4,
            "rules": [
                {"round": 1, "action": "small_concession", "allowed_discount_pct": 3},
                {"round": 2, "action": "small_concession", "allowed_discount_pct": 5},
                {"round": 3, "action": "floor_price", "allowed_discount_pct": 10},
                {"round": 4, "action": "floor_price", "allowed_discount_pct": 12},
            ],
        },
        "new": {
            "max_rounds": 2,
            "rules": [
                {"round": 1, "action": "hold", "allowed_discount_pct": 0},
                {"round": 2, "action": "floor_price", "allowed_discount_pct": 2},
            ],
        },
    },
}


def _is_placeholder_guidance(text: str | None) -> bool:
    clean = str(text or "").strip()
    if not clean:
        return True
    return set(clean) <= {"?", "？", "!", "！", ".", "。", " "}


def _normalize_reply_guidance(
    value: str | None,
    *,
    action: str,
    default_rule: dict | None = None,
) -> str:
    if not _is_placeholder_guidance(value):
        return str(value).strip()
    if default_rule and not _is_placeholder_guidance(default_rule.get("reply_guidance")):
        return str(default_rule.get("reply_guidance")).strip()
    return ACTION_GUIDANCE_DEFAULTS.get(action, ACTION_GUIDANCE_DEFAULTS["small_concession"])


@dataclass
class NegotiationRule:
    round: int
    action: str
    allowed_discount_pct: float
    reply_guidance: str = ""


@dataclass
class CustomerRuleOverride:
    max_rounds: int
    rules: list[NegotiationRule] = field(default_factory=list)


@dataclass
class NegotiationRulesConfig:
    enabled: bool
    default_max_rounds: int
    min_accept_round: int
    duplicate_window_seconds: int
    round_reset_hours: int
    rules: list[NegotiationRule] = field(default_factory=list)
    customer_type_overrides: dict[str, CustomerRuleOverride] = field(default_factory=dict)

    @classmethod
    def from_dict(cls, raw: dict | None) -> "NegotiationRulesConfig":
        payload = copy.deepcopy(DEFAULT_NEGOTIATION_RULES)
        if raw:
            payload.update({k: v for k, v in raw.items() if k != "customer_type_overrides"})
            if "customer_type_overrides" in raw:
                payload["customer_type_overrides"] = raw["customer_type_overrides"]

        def build_rules(items: list[dict] | None, fallback_rules: list[dict] | None = None) -> list[NegotiationRule]:
            fallback_map = {
                int(item.get("round", 0)): item
                for item in (fallback_rules or [])
            }
            rules: list[NegotiationRule] = []
            for index, item in enumerate(items or [], start=1):
                round_number = int(item.get("round", index))
                action = str(item.get("action") or "hold")
                fallback_rule = fallback_map.get(round_number)
                rules.append(
                    NegotiationRule(
                        round=round_number,
                        action=action,
                        allowed_discount_pct=float(item.get("allowed_discount_pct", 0)),
                        reply_guidance=_normalize_reply_guidance(
                            item.get("reply_guidance", ""),
                            action=action,
                            default_rule=fallback_rule,
                        ),
                    )
                )
            return rules

        return cls(
            enabled=bool(payload.get("enabled", True)),
            default_max_rounds=int(payload.get("default_max_rounds", 3)),
            min_accept_round=max(1, int(payload.get("min_accept_round", 3))),
            duplicate_window_seconds=int(payload.get("duplicate_window_seconds", 60)),
            round_reset_hours=int(payload.get("round_reset_hours", 24)),
            rules=build_rules(payload.get("rules", []), DEFAULT_NEGOTIATION_RULES.get("rules", [])),
            customer_type_overrides={
                key: CustomerRuleOverride(
                    max_rounds=int(value.get("max_rounds", payload.get("default_max_rounds", 3))),
                    rules=build_rules(
                        value.get("rules", []),
                        ((DEFAULT_NEGOTIATION_RULES.get("customer_type_overrides", {}) or {}).get(key, {}) or {}).get("rules", []),
                    ),
                )
                for key, value in payload.get("customer_type_overrides", {}).items()
            },
        )

    def to_dict(self) -> dict:
        return {
            "enabled": self.enabled,
            "default_max_rounds": self.default_max_rounds,
            "min_accept_round": self.min_accept_round,
            "duplicate_window_seconds": self.duplicate_window_seconds,
            "round_reset_hours": self.round_reset_hours,
            "rules": [asdict(rule) for rule in self.rules],
            "customer_type_overrides": {
                key: {
                    "max_rounds": override.max_rounds,
                    "rules": [asdict(rule) for rule in override.rules],
                }
                for key, override in self.customer_type_overrides.items()
            },
        }


@dataclass
class NegotiationDecision:
    is_bargain: bool
    advance_round: bool
    current_round: int
    max_rounds: int
    action: str
    bargain_type: str
    buyer_offer_price: float | None = None
    allowed_discount_pct: float = 0.0
    allowed_discount_amount: float = 0.0
    suggested_price: float | None = None
    floor_price: float | None = None
    reply_guidance: str = ""
    duplicate_bargain: bool = False
    reason: str = ""

    def to_dict(self) -> dict:
        return asdict(self)


class NegotiationEngine:
    """Pure rule-driven negotiation engine."""

    def evaluate(
        self,
        *,
        bargain_result: BargainIntentResult,
        customer_level: str,
        listing_price: float | None,
        current_round: int,
        rules_config: NegotiationRulesConfig,
        recent_rounds: list[dict] | None = None,
    ) -> NegotiationDecision:
        if not bargain_result.is_bargain:
            return NegotiationDecision(
                is_bargain=False,
                advance_round=False,
                current_round=current_round,
                max_rounds=rules_config.default_max_rounds,
                action="normal_reply",
                bargain_type=bargain_result.bargain_type,
                buyer_offer_price=bargain_result.buyer_offer_price,
                reason=bargain_result.reason or "not_bargain",
            )

        if not rules_config.enabled:
            return NegotiationDecision(
                is_bargain=True,
                advance_round=False,
                current_round=current_round,
                max_rounds=rules_config.default_max_rounds,
                action="normal_reply",
                bargain_type=bargain_result.bargain_type,
                buyer_offer_price=bargain_result.buyer_offer_price,
                reason="rules_disabled",
            )

        active_rules, max_rounds = self._resolve_rules(customer_level, rules_config)

        last_round = recent_rounds[-1] if recent_rounds else None
        duplicate_bargain = self._is_duplicate_bargain(
            bargain_result=bargain_result,
            last_round=last_round,
            duplicate_window_seconds=rules_config.duplicate_window_seconds,
        )
        target_round = current_round if duplicate_bargain and current_round > 0 else current_round + 1

        if target_round > max_rounds:
            final_rule = self._find_rule(active_rules, max_rounds)
            final_floor = self._compute_floor_price(listing_price, final_rule.allowed_discount_pct)
            return NegotiationDecision(
                is_bargain=True,
                advance_round=False,
                current_round=current_round,
                max_rounds=max_rounds,
                action="reject",
                bargain_type=bargain_result.bargain_type,
                buyer_offer_price=bargain_result.buyer_offer_price,
                allowed_discount_pct=final_rule.allowed_discount_pct,
                allowed_discount_amount=self._compute_discount_amount(
                    listing_price, final_rule.allowed_discount_pct
                ),
                suggested_price=final_floor,
                floor_price=final_floor,
                reply_guidance="已超过最大议价轮次，坚持当前底线价。",
                reason="max_rounds_exceeded",
            )

        rule = self._find_rule(active_rules, target_round)
        allowed_discount_amount = self._compute_discount_amount(listing_price, rule.allowed_discount_pct)
        floor_price = self._compute_floor_price(listing_price, rule.allowed_discount_pct)

        if (
            bargain_result.buyer_offer_price is not None
            and floor_price is not None
            and bargain_result.buyer_offer_price >= floor_price
        ):
            if target_round < rules_config.min_accept_round:
                suggested_price = self._compute_suggested_price(
                    listing_price=listing_price,
                    floor_price=floor_price,
                    action=rule.action,
                )
                return NegotiationDecision(
                    is_bargain=True,
                    advance_round=not duplicate_bargain,
                    current_round=target_round,
                    max_rounds=max_rounds,
                    action=rule.action,
                    bargain_type=bargain_result.bargain_type,
                    buyer_offer_price=bargain_result.buyer_offer_price,
                    allowed_discount_pct=rule.allowed_discount_pct,
                    allowed_discount_amount=allowed_discount_amount,
                    suggested_price=suggested_price,
                    floor_price=floor_price,
                    reply_guidance=rule.reply_guidance,
                    duplicate_bargain=duplicate_bargain,
                    reason="accept_round_not_reached",
                )
            return NegotiationDecision(
                is_bargain=True,
                advance_round=not duplicate_bargain,
                current_round=target_round,
                max_rounds=max_rounds,
                action="accept_offer",
                bargain_type=bargain_result.bargain_type,
                buyer_offer_price=bargain_result.buyer_offer_price,
                allowed_discount_pct=rule.allowed_discount_pct,
                allowed_discount_amount=allowed_discount_amount,
                suggested_price=bargain_result.buyer_offer_price,
                floor_price=floor_price,
                reply_guidance="买家出价已到本轮可接受区间，可以促成交。",
                duplicate_bargain=duplicate_bargain,
                reason="offer_within_allowed_range",
            )

        suggested_price = self._compute_suggested_price(
            listing_price=listing_price,
            floor_price=floor_price,
            action=rule.action,
        )

        return NegotiationDecision(
            is_bargain=True,
            advance_round=not duplicate_bargain,
            current_round=target_round,
            max_rounds=max_rounds,
            action=rule.action,
            bargain_type=bargain_result.bargain_type,
            buyer_offer_price=bargain_result.buyer_offer_price,
            allowed_discount_pct=rule.allowed_discount_pct,
            allowed_discount_amount=allowed_discount_amount,
            suggested_price=suggested_price,
            floor_price=floor_price,
            reply_guidance=rule.reply_guidance,
            duplicate_bargain=duplicate_bargain,
            reason="rule_matched",
        )

    def infer_customer_level(self, customer) -> str:
        tags = {str(tag).lower() for tag in getattr(customer, "tags", [])}
        if "vip" in tags or "复购客户" in tags or "复购" in tags:
            return "vip"
        if getattr(customer, "purchase_count", 0) >= 2 or getattr(customer, "total_spent", 0.0) >= 1000:
            return "vip"
        if getattr(customer, "purchase_count", 0) == 0 and getattr(customer, "message_count", 0) <= 2:
            return "new"
        return "regular"

    @staticmethod
    def infer_price_sensitivity(customer) -> str:
        tags = {str(tag).lower() for tag in getattr(customer, "tags", [])}
        if "价格敏感" in tags or "比价" in tags:
            return "high"
        if getattr(customer, "purchase_count", 0) >= 2:
            return "medium"
        return "low"

    @staticmethod
    def is_returning_customer(customer) -> bool:
        return bool(getattr(customer, "purchase_count", 0) > 0 or getattr(customer, "total_spent", 0.0) > 0)

    def _resolve_rules(
        self,
        customer_level: str,
        rules_config: NegotiationRulesConfig,
    ) -> tuple[list[NegotiationRule], int]:
        override = rules_config.customer_type_overrides.get(customer_level)
        if override and override.rules:
            return override.rules, override.max_rounds
        return rules_config.rules, rules_config.default_max_rounds

    @staticmethod
    def _find_rule(rules: list[NegotiationRule], round_number: int) -> NegotiationRule:
        for rule in rules:
            if rule.round == round_number:
                return rule
        return rules[-1]

    @staticmethod
    def _compute_discount_amount(listing_price: float | None, discount_pct: float) -> float:
        if not listing_price:
            return 0.0
        return round(listing_price * discount_pct / 100, 2)

    def _compute_floor_price(self, listing_price: float | None, discount_pct: float) -> float | None:
        if not listing_price:
            return None
        return round(listing_price - self._compute_discount_amount(listing_price, discount_pct), 2)

    @staticmethod
    def _compute_suggested_price(
        *,
        listing_price: float | None,
        floor_price: float | None,
        action: str,
    ) -> float | None:
        if listing_price is None:
            return None
        if action == "hold":
            return round(listing_price, 2)
        if action in {"small_concession", "floor_price"}:
            return floor_price
        return round(listing_price, 2)

    @staticmethod
    def _is_duplicate_bargain(
        *,
        bargain_result: BargainIntentResult,
        last_round: dict | None,
        duplicate_window_seconds: int,
    ) -> bool:
        if not last_round:
            return False
        created_at = last_round.get("created_at")
        if not isinstance(created_at, datetime):
            return False
        now = datetime.now(timezone.utc)
        if created_at.tzinfo is None:
            created_at = created_at.replace(tzinfo=timezone.utc)
        if now - created_at > timedelta(seconds=duplicate_window_seconds):
            return False
        same_type = last_round.get("bargain_type") == bargain_result.bargain_type
        same_offer = last_round.get("buyer_offer_price") == bargain_result.buyer_offer_price
        return same_type and same_offer
