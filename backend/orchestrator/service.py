"""Lightweight orchestrator for message workflows."""
from __future__ import annotations

import asyncio
from datetime import datetime
from typing import Any, Dict, Optional
from uuid import uuid4

from loguru import logger
from sqlalchemy.orm import Session

from agents.action.auto_reply_agent import AutoReplyAgent
from agents.brain.decision_engine_agent import DecisionEngineAgent
from agents.memory.customer_profile_agent import CustomerProfileAgent
from agents.perception.message_monitor_agent import MessageMonitorAgent
from database import Account, Customer, Message as DBMessage
from backend.api.routes.config import get_current_ai_config
from backend.gateway import ensure_gateway_connected, get_gateway_client
from backend.llm_provider import generate_customer_reply
from backend.message_runtime import (
    MANUAL_REVIEW_LABELS,
    apply_ai_preferences,
    build_customer_payload,
    build_negotiation_space,
    legacy_message_match,
    needs_manual_review,
    pick_customer_level,
)
from backend.conversation_control import get_conversation_control_payload, refresh_conversation_control
from backend.orchestrator.models import WorkflowState
from backend.orchestrator.store import WorkflowStore
from backend.websocket.handler import manager

LLM_REPLY_TIMEOUT_SECONDS = 4.0


class MessageWorkflowService:
    def __init__(self) -> None:
        self.perception_agent = MessageMonitorAgent("workflow_perception")
        self.memory_agent = CustomerProfileAgent("workflow_memory")
        self.decision_agent = DecisionEngineAgent("workflow_decision")
        self.action_agent = AutoReplyAgent("workflow_action")
        self.store = WorkflowStore()
        self._redis_available: Optional[bool] = None

    async def build_preview(self, db: Session, msg: DBMessage) -> WorkflowState:
        return await self._run(db=db, msg=msg, execute_reply=False, force=False)

    async def execute_auto_reply(
        self,
        db: Session,
        msg: DBMessage,
        *,
        force: bool,
    ) -> WorkflowState:
        return await self._run(db=db, msg=msg, execute_reply=True, force=force)

    async def get_workflow(self, db: Session, run_id: str) -> Optional[WorkflowState]:
        return self.store.get_run(db, run_id)

    async def _run(
        self,
        *,
        db: Session,
        msg: DBMessage,
        execute_reply: bool,
        force: bool,
    ) -> WorkflowState:
        ai_config = get_current_ai_config()
        customer = db.query(Customer).filter(Customer.id == msg.customer_id).first()
        customer_payload = build_customer_payload(customer)
        negotiation_space = build_negotiation_space(customer)
        manual_review_reason = needs_manual_review(msg.content or "", ai_config)
        state = WorkflowState(
            run_id=f"wf_{uuid4().hex}",
            chat_id=msg.chat_id or msg.customer_id or msg.id,
            customer_id=msg.customer_id or msg.chat_id or "",
            message_id=msg.id,
            raw_message=msg.content or "",
            manual_review_reason=manual_review_reason,
            manual_review_label=MANUAL_REVIEW_LABELS.get(manual_review_reason),
            metadata={
                "execute_reply": execute_reply,
                "force": force,
                "customer_type": pick_customer_level(customer),
                "negotiation_space": negotiation_space,
                "customer": customer_payload,
            },
        )
        state.add_trace(step="start", status="ok", summary="收到客户消息，开始编排处理")
        self.store.save_run(db, state)

        try:
            redis_available = self._has_redis()
            try:
                perception = await self.perception_agent.test_mode(
                    {
                        "id": msg.id,
                        "data": {
                            b"chat_id": state.chat_id.encode(),
                            b"user_id": state.customer_id.encode(),
                            b"content": (msg.content or "").encode(),
                            b"timestamp": msg.created_at.isoformat().encode(),
                        },
                    }
                )
                perception_status = "ok"
                perception_summary = f"识别消息类型：{perception.get('message_type', 'general_inquiry')}"
            except Exception as exc:
                perception = self._fallback_perception(state)
                perception_status = "degraded"
                perception_summary = f"感知层降级运行：{exc}"
            state.perception = perception
            state.add_trace(
                step="perception",
                status=perception_status,
                summary=perception_summary,
                payload={"intent": perception.get("intent")},
            )
            self.store.save_run(db, state)

            try:
                if not redis_available:
                    raise RuntimeError("Redis 不可用，切换到内置画像策略")
                memory = await self.memory_agent.process(
                    {
                        "user_id": state.customer_id,
                        "chat_id": state.chat_id,
                        "content": msg.content or "",
                        "message_type": perception.get("message_type", "general_inquiry"),
                        "intent": perception.get("intent", "unknown"),
                    }
                )
                memory_status = "ok"
                level = memory.get("profile", {}).get("level", "new")
                memory_summary = f"客户画像更新完成，客户等级：{level}"
            except Exception as exc:
                memory = self._fallback_memory(customer_payload)
                memory_status = "degraded"
                memory_summary = f"记忆层降级运行：{exc}"
            state.memory = memory
            state.add_trace(
                step="memory",
                status=memory_status,
                summary=memory_summary,
            )
            self.store.save_run(db, state)

            try:
                if not redis_available:
                    raise RuntimeError("Redis 不可用，切换到内置决策策略")
                decision = await self.decision_agent.process(
                    {
                        "perception_data": perception,
                        "memory_data": memory,
                    }
                )
                decision_status = "ok"
                decision_summary = f"决策动作：{decision.get('action', 'auto_reply')}"
            except Exception as exc:
                decision = self._fallback_decision(perception, memory)
                decision_status = "degraded"
                decision_summary = f"决策层降级运行：{exc}"
            state.decision = decision
            state.add_trace(
                step="decision",
                status=decision_status,
                summary=decision_summary,
                payload={"reasoning": decision.get("reasoning", [])},
            )
            self.store.save_run(db, state)

            try:
                if not redis_available:
                    raise RuntimeError("Redis 不可用，切换到内置回复策略")
                action = await self.action_agent.process(
                    {
                        "decision_data": decision,
                        "negotiation_data": {},
                        "customer_data": memory.get("profile", {}),
                        "perception_data": perception,
                    }
                )
            except Exception as exc:
                action = self._fallback_action(perception)
                state.add_trace(
                    step="action_fallback",
                    status="degraded",
                    summary=f"行动层模板降级：{exc}",
                )
            state.action = await self._resolve_action(
                ai_config=ai_config,
                base_action=action,
                customer_payload=customer_payload,
                manual_review_reason=manual_review_reason,
                msg=msg,
                negotiation_space=negotiation_space,
            )
            state.add_trace(
                step="action",
                status="manual_review" if manual_review_reason and not force else "ok",
                summary="已生成建议回复"
                if not manual_review_reason or force
                else f"命中转人工规则：{state.manual_review_label}",
                payload={"source": state.action.get("source")},
            )

            if not execute_reply:
                state.status = "manual_review" if manual_review_reason and not force else "ready"

            if execute_reply:
                await self._execute_side_effect(db=db, msg=msg, state=state, ai_config=ai_config, force=force)

            self.store.save_run(db, state)
            return state
        except Exception as exc:
            logger.exception("workflow execution failed")
            state.status = "failed"
            state.errors.append(str(exc))
            state.add_trace(step=state.current_node, status="failed", summary=f"流程失败：{exc}")
            self.store.save_run(db, state)
            return state

    async def _resolve_action(
        self,
        *,
        ai_config: Dict[str, Any],
        base_action: Dict[str, Any],
        customer_payload: Dict[str, Any],
        manual_review_reason: Optional[str],
        msg: DBMessage,
        negotiation_space: str,
    ) -> Dict[str, Any]:
        source = "coordinator"
        template_id: Optional[str] = None
        confidence = float(base_action.get("confidence", 0.8))
        suggested_reply = str(base_action.get("message", "")).strip()
        customer_type = {
            "vip": "VIP",
            "regular": "老客户",
            "potential": "潜客",
            "new": "新客户",
        }.get(str(customer_payload.get("level", "new")), "新客户")

        try:
            llm_result = await asyncio.wait_for(
                generate_customer_reply(
                    source_message=msg.content or "",
                    customer_payload=customer_payload,
                    ai_config=ai_config,
                    negotiation_space=negotiation_space,
                    manual_review_reason=manual_review_reason,
                ),
                timeout=LLM_REPLY_TIMEOUT_SECONDS,
            )
        except Exception:
            llm_result = None

        if llm_result and llm_result.get("reply"):
            source = f"llm:{llm_result['provider']}"
            template_id = llm_result.get("model_id")
            suggested_reply = str(llm_result["reply"]).strip()
            confidence = 0.9
        elif not suggested_reply:
            legacy = legacy_message_match(msg.content or "")
            source = str(legacy.get("source", "template"))
            template_id = legacy.get("template_id")
            suggested_reply = str(legacy.get("suggested_reply", "")).strip()
            confidence = float(legacy.get("confidence", 0.72))

        suggested_reply = apply_ai_preferences(
            suggested_reply,
            msg.content or "",
            ai_config,
            manual_review_reason,
        )

        return {
            "customer_type": customer_type,
            "negotiation_space": negotiation_space,
            "suggested_reply": suggested_reply,
            "confidence": confidence,
            "source": "manual_review" if manual_review_reason else source,
            "template_id": template_id,
            "customer": customer_payload,
            "manual_review_reason": manual_review_reason,
            "manual_review_label": MANUAL_REVIEW_LABELS.get(manual_review_reason),
        }

    async def _execute_side_effect(
        self,
        *,
        db: Session,
        msg: DBMessage,
        state: WorkflowState,
        ai_config: Dict[str, Any],
        force: bool,
    ) -> None:
        if not ai_config.get("auto_reply") and not force:
            state.status = "disabled"
            state.add_trace(step="delivery", status="skipped", summary="AI 自动回复未开启")
            return

        if state.manual_review_reason and not force:
            state.status = "manual_review"
            state.add_trace(
                step="delivery",
                status="manual_review",
                summary=f"已转人工：{state.manual_review_label}",
            )
            return

        control_state, _ = refresh_conversation_control(db, state.chat_id)
        control_payload = get_conversation_control_payload(db, state.chat_id)
        state.metadata["conversation_control"] = control_payload

        if control_state.status == "manual_control":
            state.status = "manual_control"
            state.add_trace(
                step="delivery",
                status="manual_control",
                summary="当前会话已有人工介入，本轮 AI 停止接管",
                payload=control_payload,
            )
            return

        if (
            control_state.status == "waiting_human"
            and control_state.latest_customer_message_id == msg.id
            and not force
        ):
            state.status = "waiting_human"
            state.add_trace(
                step="delivery",
                status="waiting_human",
                summary="当前会话已进入 5 分钟人工处理窗口，暂不自动回复",
                payload=control_payload,
            )
            return

        existing = self._find_follow_up_reply(db, msg)
        if existing and not force:
            state.status = "already_sent"
            state.metadata["reply"] = self._serialize_message(existing)
            state.add_trace(step="delivery", status="skipped", summary="该消息已有后续回复，未重复发送")
            return

        reply = DBMessage(
            id=str(uuid4()),
            chat_id=msg.chat_id or msg.customer_id or msg.id,
            customer_id=msg.customer_id,
            direction="outbound",
            content=state.action.get("suggested_reply", ""),
            intent="ai_auto_reply",
            created_at=datetime.utcnow(),
        )
        msg.sentiment = "processed"

        delivery_summary = "已写入自动回复并完成发送动作"
        gateway_client = get_gateway_client()
        bound_account = db.query(Account).order_by(Account.updated_at.desc()).first()
        customer = db.query(Customer).filter(Customer.id == msg.customer_id).first() if msg.customer_id else None
        if gateway_client.enabled and bound_account and customer and customer.xianyu_id:
            await ensure_gateway_connected(bound_account, auto_start_live=False)
            gateway_result = await gateway_client.send_message(
                account_id=bound_account.id,
                conversation_id=reply.chat_id,
                peer_user_id=customer.xianyu_id,
                content=reply.content,
            )
            state.metadata["delivery"] = gateway_result.get("delivery")
            delivery_summary = f"已通过闲鱼实时通道发送自动回复（{gateway_result.get('delivery', 'gateway')}）"

        db.add(reply)
        db.commit()
        db.refresh(reply)
        refresh_conversation_control(db, state.chat_id)
        control_payload = get_conversation_control_payload(db, state.chat_id)
        db.commit()

        state.status = "sent"
        state.metadata["reply"] = self._serialize_message(reply)
        state.metadata["conversation_control"] = control_payload
        state.add_trace(step="delivery", status="sent", summary=delivery_summary)

        try:
            await manager.notify_ai_reply(
                chat_id=reply.chat_id,
                message_id=reply.id,
                content=reply.content,
                confidence=float(state.action.get("confidence", 0.8)),
            )
        except Exception:
            logger.debug("websocket notification skipped")

    def _find_follow_up_reply(self, db: Session, msg: DBMessage) -> Optional[DBMessage]:
        query = db.query(DBMessage).filter(
            DBMessage.direction == "outbound",
            DBMessage.created_at > msg.created_at,
        )
        if msg.chat_id:
            query = query.filter(DBMessage.chat_id == msg.chat_id)
        if msg.customer_id:
            query = query.filter(DBMessage.customer_id == msg.customer_id)
        return query.order_by(DBMessage.created_at.asc()).first()

    def _serialize_message(self, message: DBMessage) -> Dict[str, Any]:
        return {
            "id": message.id,
            "conversation_id": message.chat_id,
            "sender_type": "ai",
            "content": message.content,
            "create_time": message.created_at,
            "is_read": True,
        }

    def _has_redis(self) -> bool:
        if self._redis_available is not None:
            return self._redis_available
        try:
            self.memory_agent.redis_client.ping()
            self._redis_available = True
        except Exception:
            self._redis_available = False
        return self._redis_available

    def _fallback_perception(self, state: WorkflowState) -> Dict[str, Any]:
        content = state.raw_message
        message_type = "general_inquiry"
        if any(word in content for word in ["多少钱", "价格", "便宜", "议价"]):
            message_type = "price_inquiry"
        elif any(word in content for word in ["包邮", "快递", "发货"]):
            message_type = "shipping_inquiry"
        elif any(word in content for word in ["质量", "真假", "正品"]):
            message_type = "quality_check"
        return {
            "message_id": state.message_id,
            "chat_id": state.chat_id,
            "user_id": state.customer_id,
            "content": content,
            "message_type": message_type,
            "intent": "inquiry",
            "processed_at": datetime.utcnow().isoformat(),
        }

    def _fallback_memory(self, customer_payload: Dict[str, Any]) -> Dict[str, Any]:
        return {
            "profile": {
                "level": customer_payload.get("level", "new"),
                "tags": customer_payload.get("tags", []),
            },
            "features": {
                "engagement_level": "high" if customer_payload.get("clv_score", 0) > 100 else "medium",
                "price_sensitivity": "medium",
                "quality_focus": "medium",
                "is_returning_customer": customer_payload.get("level") in {"vip", "regular"},
            },
            "recommendation": {
                "response_style": "friendly",
                "priority": "high" if customer_payload.get("clv_score", 0) > 100 else "normal",
                "discount_eligible": customer_payload.get("level") in {"vip", "regular"},
            },
        }

    def _fallback_decision(self, perception: Dict[str, Any], memory: Dict[str, Any]) -> Dict[str, Any]:
        message_type = perception.get("message_type", "general_inquiry")
        action = "auto_reply"
        reasoning = ["基于降级规则直接回复"]
        if message_type == "price_inquiry":
            action = "negotiate"
            reasoning = ["客户主要在询价，优先进入议价回复"]
        elif message_type == "quality_check":
            action = "detailed_quality_info"
            reasoning = ["客户关注质量，回复应强调验货和保障"]
        return {
            "decision_id": f"fallback_{uuid4().hex[:8]}",
            "action": action,
            "confidence": 0.72,
            "reasoning": reasoning,
            "context": {
                "message_type": message_type,
                "customer_level": memory.get("profile", {}).get("level", "new"),
            },
        }

    def _fallback_action(self, perception: Dict[str, Any]) -> Dict[str, Any]:
        legacy = legacy_message_match(perception.get("content", ""))
        return {
            "message": legacy.get("suggested_reply", "您好，有什么可以帮您的吗？"),
            "confidence": legacy.get("confidence", 0.72),
        }


_workflow_service: Optional[MessageWorkflowService] = None


def get_workflow_service() -> MessageWorkflowService:
    global _workflow_service
    if _workflow_service is None:
        _workflow_service = MessageWorkflowService()
    return _workflow_service
