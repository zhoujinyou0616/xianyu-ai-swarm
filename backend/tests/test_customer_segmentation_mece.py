import os
import asyncio
from dataclasses import dataclass

import pytest
from cryptography.fernet import Fernet
from sqlalchemy.orm import Session

os.environ.setdefault("XIANYU_BRIDGE_SECRET", "x" * 48)
os.environ.setdefault("XIANYU_ENCRYPTION_KEY", Fernet.generate_key().decode())

from xianyu_bridge.db import Customer, init_db
from xianyu_bridge.negotiation import NegotiationEngine, NegotiationRulesConfig
from xianyu_bridge.pipeline.memory import MemoryHandler


@dataclass
class StubCustomer:
    tags: list[str]
    message_count: int = 0
    purchase_count: int = 0
    total_spent: float = 0.0


def run_async(async_fn, **kwargs):
    return asyncio.run(async_fn(**kwargs))


@pytest.mark.parametrize(
    ("customer", "expected"),
    [
        (StubCustomer(tags=["vip"]), "vip"),
        (StubCustomer(tags=["复购客户"]), "vip"),
        (StubCustomer(tags=["复购"]), "vip"),
        (StubCustomer(tags=[], purchase_count=2), "vip"),
        (StubCustomer(tags=[], total_spent=1000), "vip"),
        (StubCustomer(tags=[], purchase_count=0, message_count=0), "new"),
        (StubCustomer(tags=[], purchase_count=0, message_count=2), "new"),
        (StubCustomer(tags=[], purchase_count=0, message_count=3), "regular"),
        (StubCustomer(tags=[], purchase_count=1, total_spent=500, message_count=1), "regular"),
        (StubCustomer(tags=["vip"], purchase_count=0, total_spent=0, message_count=1), "vip"),
    ],
)
def test_infer_customer_level_mece(customer, expected):
    engine = NegotiationEngine()
    assert engine.infer_customer_level(customer) == expected


@pytest.mark.parametrize(
    ("customer", "expected"),
    [
        (StubCustomer(tags=["价格敏感"]), "high"),
        (StubCustomer(tags=["比价"]), "high"),
        (StubCustomer(tags=[], purchase_count=2), "medium"),
        (StubCustomer(tags=[], purchase_count=0, total_spent=0), "low"),
    ],
)
def test_infer_price_sensitivity_mece(customer, expected):
    engine = NegotiationEngine()
    assert engine.infer_price_sensitivity(customer) == expected


@pytest.mark.parametrize(
    ("customer", "expected"),
    [
        (StubCustomer(tags=[], purchase_count=1), True),
        (StubCustomer(tags=[], total_spent=1), True),
        (StubCustomer(tags=[], purchase_count=0, total_spent=0), False),
    ],
)
def test_is_returning_customer_mece(customer, expected):
    engine = NegotiationEngine()
    assert engine.is_returning_customer(customer) is expected


def test_rule_resolution_uses_customer_overrides_mece():
    engine = NegotiationEngine()
    rules = NegotiationRulesConfig.from_dict(None)

    vip_rules, vip_max_rounds = engine._resolve_rules("vip", rules)
    new_rules, new_max_rounds = engine._resolve_rules("new", rules)
    regular_rules, regular_max_rounds = engine._resolve_rules("regular", rules)

    assert vip_max_rounds == 4
    assert [rule.allowed_discount_pct for rule in vip_rules] == [3, 5, 10, 12]

    assert new_max_rounds == 2
    assert [rule.allowed_discount_pct for rule in new_rules] == [0, 2]

    assert regular_max_rounds == 3
    assert [rule.allowed_discount_pct for rule in regular_rules] == [0, 3, 8]


def test_memory_customer_defaults_are_empty_new_customer_profile(tmp_path):
    engine = init_db(str(tmp_path / "customer_defaults.db"))
    memory = MemoryHandler(engine)

    profile = run_async(memory.get_or_create_customer, account_id="acct-1", xianyu_user_id="buyer-1")

    assert profile.tags == []
    assert profile.message_count == 0
    assert profile.purchase_count == 0
    assert profile.total_spent == 0.0
    assert profile.risk_level == "LOW"


def test_update_after_message_only_increments_message_counter_not_purchase_metrics(tmp_path):
    engine = init_db(str(tmp_path / "customer_update_message.db"))
    memory = MemoryHandler(engine)

    profile = run_async(memory.get_or_create_customer, account_id="acct-1", xianyu_user_id="buyer-1")
    run_async(memory.update_after_message, customer_id=profile.id)

    with Session(engine) as db:
        customer = db.query(Customer).filter_by(id=profile.id).first()

    assert customer.message_count == 1
    assert customer.purchase_count == 0
    assert customer.total_spent == 0.0


def test_customer_becomes_regular_after_messages_without_transaction_data(tmp_path):
    engine = init_db(str(tmp_path / "customer_regular_without_orders.db"))
    memory = MemoryHandler(engine)
    negotiation = NegotiationEngine()

    profile = run_async(memory.get_or_create_customer, account_id="acct-1", xianyu_user_id="buyer-1")
    for _ in range(3):
        run_async(memory.update_after_message, customer_id=profile.id)

    with Session(engine) as db:
        customer = db.query(Customer).filter_by(id=profile.id).first()
        stub = StubCustomer(
            tags=[],
            message_count=customer.message_count,
            purchase_count=customer.purchase_count,
            total_spent=customer.total_spent,
        )

    assert negotiation.infer_customer_level(stub) == "regular"
