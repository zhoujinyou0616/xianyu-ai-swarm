import asyncio

from xianyu_bridge.pipeline.fast_reply import FastReplyHandler, MessageContext
from xianyu_bridge.pipeline.memory import CustomerProfile, ProductKnowledge
from xianyu_bridge.pipeline.router import Router


class DummyLLM:
    def __init__(self, reply: str):
        self.reply = reply

    async def generate_fast(self, messages, **kwargs):
        return self.reply


def _build_context(*, message_text: str, intent: str, price: float = 199):
    customer = CustomerProfile(
        id="cust-1",
        xianyu_user_id="buyer-1",
        nickname="测试买家",
        tags=[],
        message_count=3,
        purchase_count=0,
        total_spent=0,
        risk_level="low",
        notes=None,
    )
    product = ProductKnowledge(
        id="prod-1",
        title="Java面试辅导",
        price=price,
        cost_price=None,
        description="一对一辅导",
        knowledge="服务类商品，包含面试辅导和答疑",
    )
    return MessageContext(
        message_text=message_text,
        intent=intent,
        customer=customer,
        products=[product],
        conversation_history=[],
    )


def test_router_recognizes_price_objection():
    result = Router().route("太贵了，可以便宜一点吗")

    assert result.intent in {"price_objection", "negotiation"}
    assert result.track in {"fast", "negotiation"}


def test_fast_reply_does_not_agree_that_price_is_high():
    handler = FastReplyHandler(DummyLLM("嗯，这个价格确实有点高，我看看能不能给你优惠点。"))
    context = _build_context(message_text="太贵了，可以便宜一点吗", intent="price_objection")

    reply = asyncio.run(handler.handle(context))

    assert reply is not None
    assert "确实有点高" not in reply.text
    assert "挺贵" not in reply.text
    assert "199元" in reply.text


def test_fast_reply_blocks_gift_overpromise():
    handler = FastReplyHandler(DummyLLM("可以啊，送你个小礼物哦"))
    context = _build_context(message_text="能送个小礼物吗", intent="gift_request")

    reply = asyncio.run(handler.handle(context))

    assert reply is not None
    assert "送你个小礼物" not in reply.text
    assert "活动" in reply.text or "库存" in reply.text


def test_fast_reply_blocks_immediate_delivery_promise():
    handler = FastReplyHandler(DummyLLM("好的，我马上发给你教程txt！😉"))
    context = _build_context(
        message_text="已经支付，请把教程txt发给我",
        intent="delivery_request",
    )

    reply = asyncio.run(handler.handle(context))

    assert reply is not None
    assert "马上发" not in reply.text
    assert "😉" not in reply.text
    assert "确认" in reply.text or "核" in reply.text


def test_fast_reply_replaces_low_value_answer_for_explicit_price_question():
    handler = FastReplyHandler(DummyLLM("在的"))
    context = _build_context(message_text="老板，这个多少钱？", intent="price_inquiry", price=200)

    reply = asyncio.run(handler.handle(context))

    assert reply is not None
    assert reply.text != "在的"
    assert "200元" in reply.text
