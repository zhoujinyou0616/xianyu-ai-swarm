"""Bargaining intent classification with strict false-positive control."""

from __future__ import annotations

import re
from dataclasses import dataclass


@dataclass
class BargainIntentResult:
    """Structured bargaining classification output."""

    is_bargain: bool
    bargain_type: str = "none"
    confidence: float = 0.0
    buyer_offer_price: float | None = None
    matched_pattern: str | None = None
    reason: str = ""


class BargainIntentClassifier:
    """Strict bargaining classifier that avoids treating normal inquiries as haggling."""

    EXPLICIT_OFFER_PATTERNS = [
        (r"(\d+(?:\.\d+)?)\s*(?:元|块)?\s*(?:卖不卖|出不出|给不给|行不行|可以吗|拿不拿|要不要)", "explicit_offer"),
        (r"(?:卖|出|要|拿|给)\s*(\d+(?:\.\d+)?)\s*(?:元|块)", "explicit_offer"),
        (r"(\d+(?:\.\d+)?)\s*(?:元|块)?\s*(?:包邮|免邮)", "shipping_discount"),
        (r"(\d+(?:\.\d+)?)\s*(?:元|块)?\s*吧\b", "explicit_offer"),
        (r"(\d+(?:\.\d+)?)\s*(?:后|的话|行的话).*(?:下单|拍|要|买|成交)", "explicit_offer"),
        (r"(\d+(?:\.\d+)?)\s*(?:元|块)?\s*(?:行|好|中|得|妥)\b", "explicit_offer"),
    ]
    REQUEST_DISCOUNT_PATTERNS = [
        (r"便宜点|便宜一些|便宜点吗|优惠点|优惠一些", "request_discount"),
        (r"少点|让点|再少点|再让点|还能少吗|还能便宜吗", "request_discount"),
        (r"最低多少|最低价|到底多少|最后多少|实价多少", "request_discount"),
        (r"能不能便宜|能优惠吗|给个优惠|给个实价", "request_discount"),
    ]
    SMALL_CUT_PATTERNS = [
        (r"小刀|刀一下|砍价|砍一点|刀点", "small_cut"),
    ]
    SHIPPING_PATTERNS = [
        (r"包邮吗|包邮吧|免邮吗|包个邮", "shipping_discount"),
    ]
    PRICE_COMPARE_PATTERNS = [
        (r"(别家|别人家|淘宝|拼多多|京东|同款).*(便宜|更低|才|只要)", "price_compare"),
        (r"(便宜|更低|才|只要).*(别家|别人家|淘宝|拼多多|京东|同款)", "price_compare"),
    ]
    CONTINUATION_PATTERNS = [
        (r"还是贵|太贵了|不行啊|不太行|再低点|再便宜点|再让点", "continuation"),
        (r"最低了?吗|还能再少|真不能再少|最后再少点", "continuation"),
    ]
    NON_BARGAIN_PATTERNS = [
        r"多少钱|什么价|怎么卖|报价",
        r"成色|几成新|电池|参数|尺寸|功能|配置|接口|真假",
        r"什么时候发货|多久到|现货|有货吗|还在吗|还在不在",
        r"怎么买|怎么拍|能拍吗|已下单|已拍下|售后|退款|退货",
    ]

    def classify(
        self,
        message_text: str,
        *,
        conversation_history: list[dict] | None = None,
        current_round: int = 0,
    ) -> BargainIntentResult:
        """Classify a buyer message as bargaining or not."""
        text = self._normalize(message_text)
        if not text:
            return BargainIntentResult(is_bargain=False, reason="empty_message")

        offer_price, offer_pattern = self._extract_explicit_offer(text)
        if offer_pattern:
            return BargainIntentResult(
                is_bargain=True,
                bargain_type=offer_pattern,
                confidence=0.96,
                buyer_offer_price=offer_price,
                matched_pattern=offer_pattern,
                reason="explicit_offer_detected",
            )

        for pattern, bargain_type in self.REQUEST_DISCOUNT_PATTERNS:
            if re.search(pattern, text, re.IGNORECASE):
                return BargainIntentResult(
                    is_bargain=True,
                    bargain_type=bargain_type,
                    confidence=0.90,
                    matched_pattern=pattern,
                    reason="discount_request_detected",
                )

        for pattern, bargain_type in self.SMALL_CUT_PATTERNS:
            if re.search(pattern, text, re.IGNORECASE):
                return BargainIntentResult(
                    is_bargain=True,
                    bargain_type=bargain_type,
                    confidence=0.92,
                    matched_pattern=pattern,
                    reason="small_cut_detected",
                )

        for pattern, bargain_type in self.SHIPPING_PATTERNS:
            if re.search(pattern, text, re.IGNORECASE):
                return BargainIntentResult(
                    is_bargain=True,
                    bargain_type=bargain_type,
                    confidence=0.83,
                    matched_pattern=pattern,
                    reason="shipping_discount_detected",
                )

        for pattern, bargain_type in self.PRICE_COMPARE_PATTERNS:
            if re.search(pattern, text, re.IGNORECASE):
                return BargainIntentResult(
                    is_bargain=True,
                    bargain_type=bargain_type,
                    confidence=0.86,
                    matched_pattern=pattern,
                    reason="price_compare_detected",
                )

        if current_round > 0:
            for pattern, bargain_type in self.CONTINUATION_PATTERNS:
                if re.search(pattern, text, re.IGNORECASE):
                    return BargainIntentResult(
                        is_bargain=True,
                        bargain_type=bargain_type,
                        confidence=0.78,
                        matched_pattern=pattern,
                        reason="negotiation_continuation_detected",
                    )
            if self._looks_like_numeric_counter(text):
                return BargainIntentResult(
                    is_bargain=True,
                    bargain_type="continuation_offer",
                    confidence=0.74,
                    buyer_offer_price=self._extract_loose_number(text),
                    matched_pattern="numeric_counter_offer",
                    reason="numeric_counter_offer_detected",
                )

        if any(re.search(pattern, text, re.IGNORECASE) for pattern in self.NON_BARGAIN_PATTERNS):
            return BargainIntentResult(
                is_bargain=False,
                bargain_type="non_bargain_inquiry",
                confidence=0.92,
                reason="matched_non_bargain_pattern",
            )

        if current_round > 0 and self._mentions_reconsideration(text):
            return BargainIntentResult(
                is_bargain=True,
                bargain_type="soft_continuation",
                confidence=0.68,
                reason="soft_reconsideration_in_active_negotiation",
            )

        if conversation_history and self._history_suggests_active_negotiation(conversation_history):
            if self._mentions_reconsideration(text):
                return BargainIntentResult(
                    is_bargain=True,
                    bargain_type="history_continuation",
                    confidence=0.64,
                    reason="history_suggests_continuation",
                )

        return BargainIntentResult(
            is_bargain=False,
            bargain_type="normal_inquiry",
            confidence=0.55,
            reason="no_bargain_signal",
        )

    def _extract_explicit_offer(self, text: str) -> tuple[float | None, str | None]:
        for pattern, bargain_type in self.EXPLICIT_OFFER_PATTERNS:
            match = re.search(pattern, text, re.IGNORECASE)
            if not match:
                continue
            try:
                return float(match.group(1)), bargain_type
            except ValueError:
                continue
        return None, None

    def _history_suggests_active_negotiation(self, history: list[dict]) -> bool:
        recent_text = "\n".join(
            str(item.get("content", "")) for item in history[-6:]
        )
        return any(
            re.search(pattern, recent_text, re.IGNORECASE)
            for pattern, _ in (
                self.REQUEST_DISCOUNT_PATTERNS
                + self.SMALL_CUT_PATTERNS
                + self.SHIPPING_PATTERNS
                + self.CONTINUATION_PATTERNS
            )
        )

    @staticmethod
    def _looks_like_numeric_counter(text: str) -> bool:
        return bool(re.fullmatch(r"\s*\d+(?:\.\d+)?\s*(?:元|块)?\s*", text))

    @staticmethod
    def _extract_loose_number(text: str) -> float | None:
        match = re.search(r"(\d+(?:\.\d+)?)", text)
        if not match:
            return None
        try:
            return float(match.group(1))
        except ValueError:
            return None

    @staticmethod
    def _mentions_reconsideration(text: str) -> bool:
        return bool(
            re.search(r"再|最低|最后|考虑下|诚心|合适就拍|不然算了|包邮|吧", text, re.IGNORECASE)
        )

    @staticmethod
    def _normalize(text: str) -> str:
        return re.sub(r"\s+", " ", (text or "")).strip()
