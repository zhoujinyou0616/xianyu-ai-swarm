from datetime import datetime, timedelta, timezone

from xianyu_bridge.negotiation import (
    BargainIntentClassifier,
    NegotiationEngine,
    NegotiationRulesConfig,
)


def test_classifier_distinguishes_price_inquiry_from_bargain():
    classifier = BargainIntentClassifier()

    inquiry = classifier.classify("这个多少钱")
    bargain = classifier.classify("2500卖不卖")

    assert inquiry.is_bargain is False
    assert bargain.is_bargain is True
    assert bargain.bargain_type == "explicit_offer"
    assert bargain.buyer_offer_price == 2500


def test_classifier_uses_active_round_for_continuation():
    classifier = BargainIntentClassifier()

    result = classifier.classify("还是贵了点", current_round=1)

    assert result.is_bargain is True
    assert result.bargain_type == "continuation"


def test_engine_applies_regular_round_one_hold_rule():
    classifier = BargainIntentClassifier()
    engine = NegotiationEngine()
    rules = NegotiationRulesConfig.from_dict(None)

    bargain = classifier.classify("2500卖不卖")
    decision = engine.evaluate(
        bargain_result=bargain,
        customer_level="regular",
        listing_price=3000,
        current_round=0,
        rules_config=rules,
        recent_rounds=[],
    )

    assert decision.action == "hold"
    assert decision.current_round == 1
    assert decision.advance_round is True
    assert decision.suggested_price == 3000


def test_engine_applies_vip_override_rules():
    classifier = BargainIntentClassifier()
    engine = NegotiationEngine()
    rules = NegotiationRulesConfig.from_dict(None)

    bargain = classifier.classify("能便宜点吗")
    decision = engine.evaluate(
        bargain_result=bargain,
        customer_level="vip",
        listing_price=1000,
        current_round=1,
        rules_config=rules,
        recent_rounds=[],
    )

    assert decision.current_round == 2
    assert decision.action == "small_concession"
    assert decision.allowed_discount_pct == 5
    assert decision.suggested_price == 950


def test_engine_rejects_after_max_rounds():
    classifier = BargainIntentClassifier()
    engine = NegotiationEngine()
    rules = NegotiationRulesConfig.from_dict(None)

    bargain = classifier.classify("还能少吗")
    decision = engine.evaluate(
        bargain_result=bargain,
        customer_level="new",
        listing_price=500,
        current_round=2,
        rules_config=rules,
        recent_rounds=[],
    )

    assert decision.action == "reject"
    assert decision.advance_round is False
    assert decision.max_rounds == 2


def test_engine_dedupes_same_bargain_within_window():
    classifier = BargainIntentClassifier()
    engine = NegotiationEngine()
    rules = NegotiationRulesConfig.from_dict(None)

    bargain = classifier.classify("2500卖不卖")
    recent_rounds = [
        {
            "round_number": 1,
            "bargain_type": "explicit_offer",
            "buyer_offer_price": 2500.0,
            "created_at": datetime.now(timezone.utc) - timedelta(seconds=10),
        }
    ]
    decision = engine.evaluate(
        bargain_result=bargain,
        customer_level="regular",
        listing_price=3000,
        current_round=1,
        rules_config=rules,
        recent_rounds=recent_rounds,
    )

    assert decision.duplicate_bargain is True
    assert decision.advance_round is False
    assert decision.current_round == 1


def test_engine_waits_until_min_accept_round_before_accepting_offer():
    classifier = BargainIntentClassifier()
    engine = NegotiationEngine()
    rules = NegotiationRulesConfig.from_dict(
        {
            "min_accept_round": 3,
            "rules": [
                {"round": 1, "action": "hold", "allowed_discount_pct": 0},
                {"round": 2, "action": "small_concession", "allowed_discount_pct": 5},
                {"round": 3, "action": "floor_price", "allowed_discount_pct": 5},
            ],
        }
    )

    bargain = classifier.classify("950卖不卖")
    decision = engine.evaluate(
        bargain_result=bargain,
        customer_level="regular",
        listing_price=1000,
        current_round=1,
        rules_config=rules,
        recent_rounds=[],
    )

    assert decision.action == "small_concession"
    assert decision.reason == "accept_round_not_reached"
    assert decision.current_round == 2
    assert decision.suggested_price == 950
