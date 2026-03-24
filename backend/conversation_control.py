"""Conversation-scoped AI/manual intervention control."""
from __future__ import annotations

from datetime import datetime, timedelta
from typing import Any, Dict, Optional, Tuple

from sqlalchemy.orm import Session

from database import ConversationAutomationState, Message as DBMessage

WAIT_FOR_HUMAN_MINUTES = 5


def _utcnow() -> datetime:
    return datetime.utcnow()


def _get_or_create_state(db: Session, conversation_id: str) -> ConversationAutomationState:
    state = (
        db.query(ConversationAutomationState)
        .filter(ConversationAutomationState.conversation_id == conversation_id)
        .first()
    )
    if state:
        return state

    state = ConversationAutomationState(
        conversation_id=conversation_id,
        status="idle",
        state_meta={},
    )
    db.add(state)
    db.flush()
    return state


def _latest_customer_message(db: Session, conversation_id: str) -> Optional[DBMessage]:
    return (
        db.query(DBMessage)
        .filter(
            DBMessage.chat_id == conversation_id,
            DBMessage.direction == "inbound",
        )
        .order_by(DBMessage.created_at.desc(), DBMessage.id.desc())
        .first()
    )


def _first_follow_up_reply(db: Session, conversation_id: str, latest_customer: DBMessage) -> Optional[DBMessage]:
    return (
        db.query(DBMessage)
        .filter(
            DBMessage.chat_id == conversation_id,
            DBMessage.direction == "outbound",
            DBMessage.created_at > latest_customer.created_at,
        )
        .order_by(DBMessage.created_at.asc(), DBMessage.id.asc())
        .first()
    )


def refresh_conversation_control(
    db: Session,
    conversation_id: str,
    *,
    now: Optional[datetime] = None,
) -> Tuple[ConversationAutomationState, Dict[str, Any]]:
    current_time = now or _utcnow()
    state = _get_or_create_state(db, conversation_id)
    latest_customer = _latest_customer_message(db, conversation_id)
    changed = False
    new_cycle = False

    if not latest_customer:
        if state.status != "idle":
            state.status = "idle"
            changed = True
        return state, {
            "changed": changed,
            "new_cycle": False,
            "latest_customer_message": None,
        }

    if state.latest_customer_message_id != latest_customer.id:
        state.latest_customer_message_id = latest_customer.id
        state.latest_customer_message_at = latest_customer.created_at
        state.ai_paused_until = latest_customer.created_at + timedelta(minutes=WAIT_FOR_HUMAN_MINUTES)
        state.human_takeover_message_id = None
        state.human_takeover_at = None
        state.ai_reply_message_id = None
        state.ai_reply_at = None
        state.status = "waiting_human"
        state.state_meta = {
            **(state.state_meta or {}),
            "window_minutes": WAIT_FOR_HUMAN_MINUTES,
        }
        changed = True
        new_cycle = True

    follow_up = _first_follow_up_reply(db, conversation_id, latest_customer)
    if follow_up:
        if follow_up.intent == "ai_auto_reply":
            if state.ai_reply_message_id != follow_up.id or state.status != "ai_replied":
                state.ai_reply_message_id = follow_up.id
                state.ai_reply_at = follow_up.created_at
                state.status = "ai_replied"
                changed = True
        else:
            if state.human_takeover_message_id != follow_up.id or state.status != "manual_control":
                state.human_takeover_message_id = follow_up.id
                state.human_takeover_at = follow_up.created_at
                state.ai_paused_until = None
                state.status = "manual_control"
                changed = True
    elif state.status == "waiting_human" and state.ai_paused_until and current_time >= state.ai_paused_until:
        state.status = "ai_reenabled"
        changed = True

    if changed:
        state.updated_at = current_time
        db.flush()

    return state, {
        "changed": changed,
        "new_cycle": new_cycle,
        "latest_customer_message": latest_customer,
    }


def get_conversation_control_payload(
    db: Session,
    conversation_id: str,
    *,
    now: Optional[datetime] = None,
) -> Dict[str, Any]:
    current_time = now or _utcnow()
    state, _ = refresh_conversation_control(db, conversation_id, now=current_time)
    wait_remaining_seconds: Optional[int] = None
    if state.status == "waiting_human" and state.ai_paused_until:
        wait_remaining_seconds = max(int((state.ai_paused_until - current_time).total_seconds()), 0)

    return {
        "status": state.status,
        "window_minutes": WAIT_FOR_HUMAN_MINUTES,
        "latest_customer_message_id": state.latest_customer_message_id,
        "latest_customer_message_at": state.latest_customer_message_at.isoformat()
        if state.latest_customer_message_at
        else None,
        "ai_paused_until": state.ai_paused_until.isoformat() if state.ai_paused_until else None,
        "wait_remaining_seconds": wait_remaining_seconds,
        "human_takeover_message_id": state.human_takeover_message_id,
        "human_takeover_at": state.human_takeover_at.isoformat() if state.human_takeover_at else None,
        "ai_reply_message_id": state.ai_reply_message_id,
        "ai_reply_at": state.ai_reply_at.isoformat() if state.ai_reply_at else None,
    }
