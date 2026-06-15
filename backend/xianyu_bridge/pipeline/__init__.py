"""
Pipeline - 消息处理流水线

将规则驱动议价控制收敛到当前 bridge 内部，而不是拆成两套并发自动回复链路。
"""

from __future__ import annotations

import asyncio
import time
from datetime import datetime, timezone
from typing import Any, Callable

from loguru import logger
from sqlalchemy import create_engine

from ..db import PendingEvent
from ..llm.provider import LLMProvider
from ..negotiation import (
    BargainIntentClassifier,
    NegotiationEngine,
    NegotiationRulesConfig,
)
from ..ws_connection import XianyuMessage
from .fast_reply import FastReplyHandler, MessageContext as FastContext
from .memory import MemoryHandler, CustomerProfile, ProductKnowledge
from .negotiation import NegotiationHandler, MessageContext as NegContext
from .router import IntentResult, Router
from .sanitizer import sanitize_reply, safe_fallback_reply
from .sender import ReplyResult as SenderReplyResult
from .sender import SenderHandler


class MessagePipeline:
    """
    消息处理流水线

    核心原则：
    1. 先拿上下文，再做砍价判定，避免把普通询价误判成砍价
    2. 议价控制前置为规则引擎，LLM 只负责生成话术
    3. 每个会话串行处理，避免并发消息导致轮次错乱
    4. 处理链幂等，避免 WS 重投递把轮次刷飞
    """

    def __init__(
        self,
        db_engine: create_engine,
        llm: LLMProvider,
        get_account_slot: Callable[[str], Any],
    ):
        self.db_engine = db_engine
        self.llm = llm
        self.get_account_slot = get_account_slot

        self.router = Router(llm)
        self.memory = MemoryHandler(db_engine)
        self.fast_reply = FastReplyHandler(llm)
        self.negotiation = NegotiationHandler(llm)
        self.sender = SenderHandler(db_engine=db_engine, send_message_fn=None)

        self.bargain_classifier = BargainIntentClassifier()
        self.negotiation_engine = NegotiationEngine()

        self._conversation_locks: dict[tuple[str, str], asyncio.Lock] = {}
        self._handled_message_keys: dict[str, float] = {}
        self._product_context_required_fast_intents = {
            "availability",
            "price_inquiry",
            "quality",
            "shipping",
            "tech_inquiry",
        }

    async def process(self, account_id: str, message: XianyuMessage) -> None:
        """处理单条消息。"""
        message_key = self._build_message_key(account_id, message)
        lock = self._get_conversation_lock(account_id, message.conversation_id)

        async with lock:
            if self._is_duplicate_message(message_key):
                logger.info(f"Skip duplicate pipeline message: {message_key[:80]}")
                return

            start = time.time()

            try:
                slot = None
                try:
                    slot = self.get_account_slot(account_id)
                except Exception:
                    slot = None

                await self._hydrate_message_item_context(message=message, slot=slot)

                await self.memory.record_message(
                    account_id=account_id,
                    conversation_id=message.conversation_id,
                    peer_user_id=message.peer_user_id,
                    content=message.content,
                    direction="inbound",
                    sender_type="customer",
                    item_id=message.item_id,
                )

                if slot and message.conversation_id in slot.manual_conversations:
                    self._create_manual_event(account_id, message)
                    logger.info(f"Manual takeover conversation: {message.conversation_id}")
                    return

                pause_state = await self.memory.get_conversation_ai_pause(
                    account_id=account_id,
                    conversation_id=message.conversation_id,
                )
                if pause_state:
                    logger.info(
                        "Conversation AI paused after manual reply: "
                        f"{message.conversation_id} until {pause_state['pause_until']}"
                    )
                    return

                analysis = await self._build_analysis(account_id, message, slot=slot)
                route_result: IntentResult = analysis["route_result"]
                customer: CustomerProfile = analysis["customer"]
                products: list[ProductKnowledge] = analysis["products"]
                conversation_history: list[dict] = analysis["conversation_history"]
                negotiation_decision = analysis["negotiation_decision"]
                bargain_result = analysis["bargain_result"]
                product_locked = analysis["product_locked"]
                ownership_status = analysis["ownership_status"]
                product_resolution_required = analysis["product_resolution_required"]

                if slot and slot.auto_mode == "manual":
                    logger.info(f"Manual mode: skipping auto-reply for {message.conversation_id}")
                    return

                if product_resolution_required:
                    self._create_product_resolution_event(
                        account_id=account_id,
                        message=message,
                        analysis=analysis,
                    )
                    logger.warning(
                        "Skipping auto-reply until product context is resolved: "
                        f"{message.conversation_id}"
                    )
                    return

                if ownership_status != "own_listing":
                    logger.info(
                        "Skipping auto-reply for non-owned or unresolved listing: "
                        f"{message.conversation_id} ({ownership_status})"
                    )
                    return

                reply = None

                if route_result.track == "fast":
                    context = FastContext(
                        message_text=message.content,
                        intent=route_result.intent,
                        customer=customer,
                        products=products,
                        conversation_history=conversation_history,
                    )
                    reply = await self.fast_reply.handle(context)

                elif route_result.track == "negotiation":
                    context = NegContext(
                        message_text=message.content,
                        conversation_id=message.conversation_id,
                        customer=customer,
                        products=products,
                        conversation_history=conversation_history,
                        bargain_result=bargain_result,
                        decision=negotiation_decision,
                        product_locked=product_locked,
                    )
                    reply = await self.negotiation.handle(context)

                    if (
                        negotiation_decision
                        and negotiation_decision.is_bargain
                        and negotiation_decision.advance_round
                        and product_locked
                        and products
                    ):
                        await self.memory.record_negotiation_round(
                            account_id=account_id,
                            conversation_id=message.conversation_id,
                            product_id=products[0].id,
                            round_number=negotiation_decision.current_round,
                            buyer_message=message.content,
                            bargain_type=negotiation_decision.bargain_type,
                            buyer_offer_price=negotiation_decision.buyer_offer_price,
                            is_bargain=negotiation_decision.is_bargain,
                            listing_price=products[0].price,
                            rule_action=negotiation_decision.action,
                            allowed_discount_pct=negotiation_decision.allowed_discount_pct,
                            allowed_discount_amount=negotiation_decision.allowed_discount_amount,
                            reply_content=reply.text if reply else None,
                            reply_source=getattr(reply, "reply_source", "unknown"),
                        )

                elif route_result.track == "deep":
                    soothing_text = await self._generate_deep_reply(
                        message=message,
                        customer=customer,
                        products=products,
                        conversation_history=conversation_history,
                        route_result=route_result,
                    )
                    self._create_deep_event(
                        account_id=account_id,
                        message=message,
                        route_result=route_result,
                    )
                    reply = SenderReplyResult(
                        text=soothing_text,
                        track="deep",
                        confidence=route_result.confidence,
                    )

                if reply and reply.text:
                    sanitized = sanitize_reply(reply.text)
                    if not sanitized.clean:
                        logger.warning(
                            "Blocked leaked prompt content (reason={}), "
                            "using safe fallback: {}",
                            sanitized.reason,
                            message.conversation_id,
                        )
                        reply.text = safe_fallback_reply(reply.track, reply.text)

                    if slot and slot.ws:
                        self.sender.send_message_fn = slot.send_message
                    await self.sender.send_and_record(
                        account_id=account_id,
                        reply=reply,
                        original_message=message,
                        memory=self.memory,
                    )
                else:
                    logger.warning(
                        f"No reply produced, creating pending event: {message.conversation_id}"
                    )
                    self._create_llm_failed_event(
                        account_id=account_id,
                        message=message,
                        route_result=route_result,
                    )

                await self.memory.update_after_message(customer.id)

                processing_time = (time.time() - start) * 1000
                logger.info(
                    f"Processed: {message.conversation_id} - "
                    f"{route_result.intent} → {reply.track if reply else 'none'} "
                    f"in {processing_time:.0f}ms"
                )
            except Exception as exc:
                logger.error(f"Pipeline processing error: {exc}")
                import traceback

                traceback.print_exc()

    async def analyze_message(self, account_id: str, message: XianyuMessage) -> dict:
        """对外暴露的分析接口，不触发发送。"""
        slot = None
        try:
            slot = self.get_account_slot(account_id)
        except Exception:
            slot = None

        await self._hydrate_message_item_context(message=message, slot=slot)

        analysis = await self._build_analysis(account_id, message, slot=slot)
        customer = analysis["customer"]
        negotiation_decision = analysis["negotiation_decision"]
        customer_level = analysis["customer_level"]
        risk_flags: list[str] = []

        if analysis["route_result"].track == "deep":
            risk_flags.append("deep_track_message")
        if not analysis["product_locked"]:
            risk_flags.append("product_unresolved")
        if analysis["product_resolution_required"]:
            risk_flags.append("product_resolution_required")
        if negotiation_decision and negotiation_decision.action == "reject":
            risk_flags.append("negotiation_limit_reached")
        if slot and slot.auto_mode == "manual":
            risk_flags.append("manual_mode")
        if analysis["ownership_status"] != "own_listing":
            risk_flags.append(analysis["ownership_status"])

        pause_state = await self.memory.get_conversation_ai_pause(
            account_id=account_id,
            conversation_id=message.conversation_id,
        )
        if pause_state:
            risk_flags.append("manual_reply_pause")

        return {
            "message_id": message.message_id or self._build_message_key(account_id, message),
            "analysis_source": "bridge_pipeline",
            "intent": {
                "type": analysis["route_result"].intent,
                "confidence": analysis["route_result"].confidence,
            },
            "customer_profile": {
                "level": customer_level,
                "clv_score": int(customer.total_spent),
                "tags": customer.tags,
                "price_sensitivity": self.negotiation_engine.infer_price_sensitivity(customer),
                "is_returning": self.negotiation_engine.is_returning_customer(customer),
            },
            "negotiation_decision": negotiation_decision.to_dict() if negotiation_decision else None,
            "conversation_control": {
                "status": (
                    "manual"
                    if slot and slot.auto_mode == "manual"
                    else "paused"
                    if pause_state
                    else "blocked"
                    if analysis["product_resolution_required"]
                    else "blocked"
                    if analysis["ownership_status"] != "own_listing"
                    else "ai_active"
                ),
                "pause_until": pause_state["pause_until"] if pause_state else None,
                "ownership_status": analysis["ownership_status"],
                "ownership_reason": analysis["ownership_reason"],
                "product_resolution_required": analysis["product_resolution_required"],
            },
            "product_resolution": analysis["product_resolution"],
            "risk_flags": risk_flags,
        }

    async def _build_analysis(
        self,
        account_id: str,
        message: XianyuMessage,
        *,
        slot=None,
    ) -> dict:
        customer = await self.memory.get_or_create_customer(
            account_id=account_id,
            xianyu_user_id=message.peer_user_id,
            nickname=message.peer_nickname,
        )

        conversation_history = await self.memory.get_conversation_history(
            account_id=account_id,
            conversation_id=message.conversation_id,
        )

        rules_payload = await self.memory.get_negotiation_rules()
        rules_config = NegotiationRulesConfig.from_dict(rules_payload)

        product_context = await self._resolve_product_context(
            account_id=account_id,
            message=message,
            round_reset_hours=rules_config.round_reset_hours,
            slot=slot,
        )
        products: list[ProductKnowledge] = product_context["products"]
        product_locked: bool = product_context["product_locked"]
        product_resolution: dict[str, Any] = product_context["product_resolution"]
        ownership_status: str = product_context["ownership_status"]
        ownership_reason: str = product_context["ownership_reason"]

        current_round = await self.memory.get_current_negotiation_round(
            account_id=account_id,
            conversation_id=message.conversation_id,
            product_id=products[0].id if product_locked and products else None,
            window_hours=rules_config.round_reset_hours,
        )

        bargain_result = self.bargain_classifier.classify(
            message.content,
            conversation_history=conversation_history,
            current_round=current_round,
        )
        route_result = self.router.route(message.content, bargain_result=bargain_result)

        customer_level = self.negotiation_engine.infer_customer_level(customer)
        recent_rounds = []
        if product_locked and products:
            recent_rounds = await self.memory.list_negotiation_rounds(
                account_id=account_id,
                conversation_id=message.conversation_id,
                product_id=products[0].id,
                limit=20,
            )

        negotiation_decision = None
        if route_result.track == "negotiation":
            negotiation_decision = self.negotiation_engine.evaluate(
                bargain_result=bargain_result,
                customer_level=customer_level,
                listing_price=products[0].price if product_locked and products else None,
                current_round=current_round,
                rules_config=rules_config,
                recent_rounds=recent_rounds,
            )
            if negotiation_decision and not product_locked:
                negotiation_decision.advance_round = False
                negotiation_decision.current_round = current_round
                negotiation_decision.action = "normal_reply"
                negotiation_decision.allowed_discount_pct = 0.0
                negotiation_decision.allowed_discount_amount = 0.0
                negotiation_decision.suggested_price = None
                negotiation_decision.floor_price = None
                negotiation_decision.reply_guidance = "ask_product_clarification"
                negotiation_decision.reason = "product_unresolved"

        has_prior_outbound = self._has_prior_outbound(conversation_history)
        product_resolution_required = (
            not product_locked
            and ownership_status != "foreign_listing"
            and (
                not has_prior_outbound
                or route_result.track == "negotiation"
                or route_result.intent in self._product_context_required_fast_intents
            )
        )

        return {
            "customer": customer,
            "products": products,
            "product_locked": product_locked,
            "product_resolution": product_resolution,
            "conversation_history": conversation_history,
            "rules_config": rules_config,
            "route_result": route_result,
            "bargain_result": bargain_result,
            "negotiation_decision": negotiation_decision,
            "customer_level": customer_level,
            "ownership_status": ownership_status,
            "ownership_reason": ownership_reason,
            "product_resolution_required": product_resolution_required,
            "has_prior_outbound": has_prior_outbound,
            "slot": slot,
        }

    async def _resolve_product_context(
        self,
        *,
        account_id: str,
        message: XianyuMessage,
        round_reset_hours: int,
        slot=None,
    ) -> dict[str, Any]:
        products: list[ProductKnowledge] = []
        product_locked = False
        product_source = "none"
        locked_round = None
        session_binding = await self._get_slot_session_binding(
            slot=slot,
            conversation_id=message.conversation_id,
            force_refresh=not bool(message.item_id),
        )
        account_seller_user_id = str(getattr(slot, "seller_user_id", "") or "").strip()
        binding_seller_user_id = (
            str(session_binding.get("seller_user_id")).strip()
            if session_binding and session_binding.get("seller_user_id") is not None
            else ""
        )
        ownership_status = "unknown_listing"
        ownership_reason = "unresolved"

        if binding_seller_user_id and account_seller_user_id:
            ownership_status = (
                "own_listing"
                if binding_seller_user_id == account_seller_user_id
                else "foreign_listing"
            )
            ownership_reason = "session_binding_seller"

        if message.item_id:
            products = await self.memory.get_product_by_item_id(
                account_id=account_id,
                item_id=message.item_id,
            )
            if products:
                product_locked = True
                product_source = "session_binding" if message.item_id_source == "session_binding" else "item_id"
                ownership_status = "own_listing"
                ownership_reason = "product_catalog"
                logger.info(f"Matched product by item_id: {message.item_id} -> {products[0].title}")

        if not product_locked:
            session_item_id = (
                str(session_binding.get("item_id")).strip()
                if session_binding and session_binding.get("item_id") is not None
                else ""
            )
            if session_item_id:
                products = await self.memory.get_product_by_item_id(
                    account_id=account_id,
                    item_id=session_item_id,
                )
                if products:
                    product_locked = True
                    product_source = "session_binding"
                    ownership_status = "own_listing"
                    ownership_reason = "product_catalog"
                    logger.info(
                        "Matched product by session binding: "
                        f"{message.conversation_id} -> {session_item_id} -> {products[0].title}"
                    )

        if not product_locked:
            historical_item_id = await self.memory.get_latest_conversation_item_id(
                account_id=account_id,
                conversation_id=message.conversation_id,
                window_hours=round_reset_hours,
            )
            if historical_item_id:
                products = await self.memory.get_product_by_item_id(
                    account_id=account_id,
                    item_id=historical_item_id,
                )
                if products:
                    product_locked = True
                    product_source = "conversation_item_history"
                    ownership_status = "own_listing"
                    ownership_reason = "conversation_item_history"
                    logger.info(
                        "Reused latest conversation item_id for "
                        f"{message.conversation_id}: {historical_item_id} -> {products[0].title}"
                    )

        if not product_locked:
            locked_round = await self.memory.get_latest_negotiation_round(
                account_id=account_id,
                conversation_id=message.conversation_id,
                window_hours=round_reset_hours,
            )
            if locked_round and locked_round.get("product_id"):
                products = await self.memory.get_product_by_id(
                    account_id=account_id,
                    product_id=locked_round["product_id"],
                )
                if products:
                    product_locked = True
                    product_source = "negotiation_round"
                    ownership_status = "own_listing"
                    ownership_reason = "negotiation_round"
                    logger.info(
                        "Reused locked negotiation product for "
                        f"{message.conversation_id}: {products[0].title}"
                    )

        if not product_locked and ownership_status != "foreign_listing":
            products = await self.memory.get_relevant_products(
                account_id=account_id,
                query_text=message.content,
                conversation_id=message.conversation_id,
                limit=5,
            )
            product_source = "heuristic_candidates" if products else "unresolved"
            if products:
                ownership_status = "own_listing"
                ownership_reason = "catalog_candidates"

        resolution = {
            "locked": product_locked,
            "source": product_source,
            "candidate_count": len(products),
            "product_id": products[0].id if product_locked and products else None,
            "product_title": products[0].title if product_locked and products else None,
            "requested_item_id": message.item_id,
            "locked_round": locked_round["round_number"] if product_locked and locked_round else None,
            "ownership_status": ownership_status,
            "ownership_reason": ownership_reason,
            "binding_seller_user_id": binding_seller_user_id or None,
        }

        return {
            "products": products,
            "product_locked": product_locked,
            "product_resolution": resolution,
            "ownership_status": ownership_status,
            "ownership_reason": ownership_reason,
        }

    async def _hydrate_message_item_context(self, *, message: XianyuMessage, slot=None) -> None:
        """Attach live session product context to messages that arrived without item_id."""
        if message.item_id:
            return

        session_binding = await self._get_slot_session_binding(
            slot=slot,
            conversation_id=message.conversation_id,
            force_refresh=True,
        )
        if not session_binding:
            return

        session_item_id = (
            str(session_binding.get("item_id")).strip()
            if session_binding.get("item_id") is not None
            else ""
        )
        if not session_item_id:
            return

        message.item_id = session_item_id
        message.item_id_source = "session_binding"
        logger.info(
            f"Hydrated item_id from session binding for {message.conversation_id}: {session_item_id}"
        )

    async def _get_slot_session_binding(
        self,
        *,
        slot,
        conversation_id: str,
        force_refresh: bool = False,
    ) -> dict[str, Any] | None:
        """Read live conversation -> product binding from account runtime state."""
        if not slot:
            return None

        resolver = getattr(slot, "get_session_product_binding", None)
        if not callable(resolver):
            return None

        result = resolver(conversation_id, force_refresh=force_refresh)
        if asyncio.iscoroutine(result):
            return await result
        return result

    @staticmethod
    def _has_prior_outbound(history: list[dict]) -> bool:
        return any(item.get("direction") == "outbound" for item in history)

    def _get_conversation_lock(self, account_id: str, conversation_id: str) -> asyncio.Lock:
        key = (account_id, conversation_id)
        if key not in self._conversation_locks:
            self._conversation_locks[key] = asyncio.Lock()
        return self._conversation_locks[key]

    def _is_duplicate_message(self, message_key: str) -> bool:
        now = time.time()
        self._handled_message_keys = {
            key: ts for key, ts in self._handled_message_keys.items() if now - ts < 600
        }
        if message_key in self._handled_message_keys:
            return True
        self._handled_message_keys[message_key] = now
        return False

    @staticmethod
    def _build_message_key(account_id: str, message: XianyuMessage) -> str:
        created = int(message.created_at or 0)
        stable_id = message.message_id or f"{message.content}:{created}"
        return f"{account_id}:{message.conversation_id}:{stable_id}"

    async def handle_manual_message(self, account_id: str, message: XianyuMessage) -> dict[str, str]:
        """Pause AI for a conversation after a human message is sent."""
        pause_state = await self.memory.pause_conversation_ai(
            account_id=account_id,
            conversation_id=message.conversation_id,
            duration_minutes=5,
            source="manual_reply",
        )
        logger.info(
            "Paused AI after manual reply: "
            f"{message.conversation_id} until {pause_state['pause_until']}"
        )
        return pause_state

    @staticmethod
    def _build_product_clarification_reply(intent: str) -> SenderReplyResult:
        intent_specific_copy = {
            "availability": "您问的是哪件商品呀？我先确认一下，再帮您看在不在。",
            "price_inquiry": "您说的是哪件商品呀？我确认到具体商品后马上给您报价。",
            "quality": "您说的是哪件商品呀？我先确认具体商品，再给您说成色和细节。",
            "shipping": "您说的是哪件商品呀？我先确认商品，再跟您说发货和运费。",
            "tech_inquiry": "您说的是哪件商品呀？我先确认具体商品，再给您说参数和用途。",
        }
        return SenderReplyResult(
            text=intent_specific_copy.get(
                intent,
                "您说的是哪件商品呀？我确认到具体商品后马上给您答复。",
            ),
            track="fast",
            confidence=0.76,
        )

    def _create_llm_failed_event(
        self,
        account_id: str,
        message: XianyuMessage,
        route_result: IntentResult,
    ) -> None:
        """LLM 回复失败时创建待处理事件，通知卖家手动回复。"""
        import json
        from uuid import uuid4
        from sqlalchemy.orm import Session

        with Session(self.db_engine) as db:
            event = PendingEvent(
                id=str(uuid4()),
                account_id=account_id,
                event_type="llm_failed",
                payload=json.dumps(
                    {
                        "conversation_id": message.conversation_id,
                        "peer_user_id": message.peer_user_id,
                        "content": message.content,
                        "intent": route_result.intent,
                        "reason": "LLM调用失败，自动回复已跳过",
                        "created_at": message.created_at,
                    },
                    ensure_ascii=False,
                ),
                status="pending",
            )
            db.add(event)
            db.commit()
        logger.info(f"LLM失败事件已创建: {message.conversation_id}")

    def _create_product_resolution_event(
        self,
        *,
        account_id: str,
        message: XianyuMessage,
        analysis: dict[str, Any],
    ) -> None:
        """Create a pending event when product context cannot be resolved safely."""
        import json
        from uuid import uuid4
        from sqlalchemy.orm import Session

        with Session(self.db_engine) as db:
            existing_events = (
                db.query(PendingEvent)
                .filter_by(
                    account_id=account_id,
                    event_type="product_resolution_required",
                    status="pending",
                )
                .all()
            )
            for existing in existing_events:
                try:
                    payload = json.loads(existing.payload or "{}")
                except json.JSONDecodeError:
                    continue
                if payload.get("conversation_id") == message.conversation_id:
                    return

            event = PendingEvent(
                id=str(uuid4()),
                account_id=account_id,
                event_type="product_resolution_required",
                payload=json.dumps(
                    {
                        "conversation_id": message.conversation_id,
                        "peer_user_id": message.peer_user_id,
                        "content": message.content,
                        "item_id": message.item_id,
                        "product_resolution": analysis.get("product_resolution") or {},
                        "ownership_status": analysis.get("ownership_status"),
                        "reason": "unresolved_product_context",
                        "created_at": message.created_at,
                    },
                    ensure_ascii=False,
                ),
                status="pending",
            )
            db.add(event)
            db.commit()

    def _create_manual_event(self, account_id: str, message: XianyuMessage) -> None:
        """创建手动接管事件。"""
        import json
        from uuid import uuid4
        from sqlalchemy.orm import Session

        with Session(self.db_engine) as db:
            event = PendingEvent(
                id=str(uuid4()),
                account_id=account_id,
                event_type="manual_message",
                payload=json.dumps(
                    {
                        "conversation_id": message.conversation_id,
                        "peer_user_id": message.peer_user_id,
                        "content": message.content,
                        "created_at": message.created_at,
                    },
                    ensure_ascii=False,
                ),
                status="pending",
            )
            db.add(event)
            db.commit()

    async def _generate_deep_reply(
        self,
        message: XianyuMessage,
        customer: CustomerProfile,
        products: list[ProductKnowledge],
        conversation_history: list[dict],
        route_result: IntentResult,
    ) -> str:
        """Deep Track 生成安抚回复。"""
        prompt = (
            "你是闲鱼卖家，收到买家的高风险消息，需要先做情绪安抚。\n"
            f"意图：{route_result.intent}\n"
            f"客户昵称：{customer.nickname or '朋友'}\n"
            f"商品：{products[0].title if products else '商品'}\n"
            f"历史：{self._format_history_text(conversation_history)}\n"
            f"买家消息：{message.content}\n"
            "要求：语气诚恳、先安抚、不要承诺超出事实范围、2-3 句。"
        )
        try:
            reply = await self.llm.generate_fast(
                [{"role": "user", "content": prompt}],
                max_tokens=200,
                timeout=8,
            )
            reply = reply.strip()
            sanitized = sanitize_reply(reply)
            if not sanitized.clean:
                logger.warning(
                    "Deep reply blocked by sanitizer (reason={}): {:.80}",
                    sanitized.reason,
                    reply,
                )
                return ""
            return reply
        except Exception as exc:
            logger.error(f"Deep reply generation failed: {exc}")
            return ""

    def _create_deep_event(
        self,
        account_id: str,
        message: XianyuMessage,
        route_result: IntentResult,
    ) -> None:
        """创建 Deep Track 事件。"""
        import json
        from uuid import uuid4
        from sqlalchemy.orm import Session

        with Session(self.db_engine) as db:
            event = PendingEvent(
                id=str(uuid4()),
                account_id=account_id,
                event_type="deep_message",
                payload=json.dumps(
                    {
                        "conversation_id": message.conversation_id,
                        "peer_user_id": message.peer_user_id,
                        "content": message.content,
                        "intent": route_result.intent,
                        "created_at": message.created_at,
                    },
                    ensure_ascii=False,
                ),
                status="pending",
            )
            db.add(event)
            db.commit()

    @staticmethod
    def _format_history_text(history: list[dict]) -> str:
        if not history:
            return "（无历史消息）"
        lines = []
        for item in history[-5:]:
            role = "买家" if item.get("direction") == "inbound" else "卖家"
            lines.append(f"{role}: {item.get('content', '')}")
        return "\n".join(lines)
