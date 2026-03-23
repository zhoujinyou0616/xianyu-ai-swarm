"""消息路由 - 连接真实数据库"""
from __future__ import annotations

import sys
from datetime import datetime
from pathlib import Path
from typing import Any, Dict, List, Optional
from uuid import uuid4

from fastapi import APIRouter, Depends, HTTPException, Query
from pydantic import BaseModel
from sqlalchemy.orm import Session

PROJECT_ROOT = Path(__file__).resolve().parents[3]
if str(PROJECT_ROOT) not in sys.path:
    sys.path.insert(0, str(PROJECT_ROOT))

from database import Customer, Message as DBMessage, SessionLocal
from backend.llm_provider import generate_customer_reply
from backend.api.routes.config import get_current_ai_config, get_current_negotiation_config
from backend.api.routes.template import (
    load_all_templates,
    render_template_content,
    select_template_for_content,
)

router = APIRouter()


class Message(BaseModel):
    id: str
    conversation_id: str
    sender_type: str
    content: str
    create_time: datetime
    is_read: bool = False


class Conversation(BaseModel):
    id: str
    customer_id: str
    customer_name: str
    customer_level: str
    last_message: str
    unread_count: int
    last_time: datetime


class SendMessage(BaseModel):
    conversation_id: str
    content: str


class AssistantResponse(BaseModel):
    customer_type: str
    negotiation_space: str
    suggested_reply: str
    confidence: float = 0.8
    source: str = "template"
    template_id: Optional[str] = None
    customer: Optional[Dict[str, Any]] = None
    manual_review_reason: Optional[str] = None
    manual_review_label: Optional[str] = None


class AutoReplyRequest(BaseModel):
    force: bool = False


MANUAL_REVIEW_KEYWORDS = {
    "manual_review_refund": ["退款", "退货", "退钱", "售后"],
    "manual_review_quality": ["质量", "真假", "瑕疵", "坏了", "问题件", "验货"],
    "manual_review_abuse": ["投诉", "差评", "骗子", "举报", "骂"],
}

MANUAL_REVIEW_LABELS = {
    "manual_review_refund": "售后/退款问题",
    "manual_review_quality": "质量/真伪问题",
    "manual_review_abuse": "投诉/风险消息",
}


def get_db():
    db = SessionLocal()
    try:
        yield db
    finally:
        db.close()


def _pick_customer_level(customer: Optional[Customer]) -> str:
    if not customer:
        return "新客户"
    score = customer.clv_score or 0
    if score > 100:
        return "VIP"
    if score > 50:
        return "老客户"
    return "新客户"


def _build_customer_payload(customer: Optional[Customer]) -> Dict[str, Any]:
    if not customer:
        return {
            "name": "匿名用户",
            "level": "new",
            "tags": [],
            "clv_score": 0,
        }

    behavior = customer.behavior or {}
    tags = list(behavior.keys()) if isinstance(behavior, dict) else []
    level = "vip" if (customer.clv_score or 0) > 100 else "regular" if (customer.clv_score or 0) > 50 else "new"
    return {
        "name": customer.name or "匿名用户",
        "level": level,
        "tags": tags,
        "clv_score": customer.clv_score or 0,
        "region": customer.region,
        "spending_power": customer.spending_power,
    }


def _build_negotiation_space(customer: Optional[Customer]) -> str:
    negotiation = get_current_negotiation_config()
    if not negotiation.get("enabled", True):
        return "议价已关闭"

    if not customer:
        return f"最高 {int(negotiation.get('regular_discount', 10))}%"

    score = customer.clv_score or 0
    if score > 100:
        return f"最高 {int(negotiation.get('vip_discount', 15))}%"
    if score > 50:
        return f"最高 {int(negotiation.get('regular_discount', 10))}%"
    return f"最高 {int(negotiation.get('new_discount', 5))}%"


def _legacy_message_match(content: str) -> Dict[str, Any]:
    templates = load_all_templates()
    template = select_template_for_content(content)
    customer_type = "VIP" if any(keyword in content for keyword in ["VIP", "会员"]) else "新客户"

    if not template:
        template = templates[0] if templates else {}

    variables = {
        "discount": 10,
        "final_price": 5699,
        "price": 5999,
        "payment_method": "微信/支付宝",
    }
    reply = render_template_content(template, variables) if template else "您好！有什么可以帮您的吗？"
    return {
        "customer_type": customer_type,
        "negotiation_space": "最高 15%" if customer_type == "VIP" else "最高 10%",
        "suggested_reply": reply,
        "confidence": 0.72,
        "source": "template",
        "template_id": template.get("id") if template else None,
    }


def _needs_manual_review(content: str, ai_config: Dict[str, Any]) -> Optional[str]:
    text = content or ""
    for field, keywords in MANUAL_REVIEW_KEYWORDS.items():
        if ai_config.get(field) and any(keyword in text for keyword in keywords):
            return field
    return None


def _apply_ai_preferences(
    suggested_reply: str,
    source_message: str,
    ai_config: Dict[str, Any],
    manual_review_reason: Optional[str] = None,
) -> str:
    if manual_review_reason:
        return "这类问题我先帮您记录，稍后由商家人工尽快给您处理。"

    reply = suggested_reply.strip()
    source_text = source_message or ""

    style_prefix_map = {
        "formal": "您好，",
        "friendly": "亲，",
        "casual": "哈喽，",
    }
    prefix = style_prefix_map.get(ai_config.get("response_style", "friendly"), "")
    if prefix and not reply.startswith(prefix):
        reply = f"{prefix}{reply}"

    extras: List[str] = []
    if any(keyword in source_text for keyword in ["发货", "物流", "包邮", "多久发"]):
        shipping_commitment = str(ai_config.get("shipping_commitment", "")).strip()
        if shipping_commitment:
            extras.append(shipping_commitment)

    if any(keyword in source_text for keyword in ["质量", "正品", "验货", "售后"]):
        service_commitment = str(ai_config.get("service_commitment", "")).strip()
        if service_commitment:
            extras.append(service_commitment)

    if extras:
        reply = f"{reply} {'；'.join(extras)}。"

    seller_signature = str(ai_config.get("seller_signature", "")).strip()
    if seller_signature:
        reply = f"{reply} [{seller_signature}]"

    return reply


def _find_follow_up_reply(db: Session, msg: DBMessage) -> Optional[DBMessage]:
    query = db.query(DBMessage).filter(
        DBMessage.direction == "outbound",
        DBMessage.created_at > msg.created_at,
    )

    if msg.chat_id:
        query = query.filter(DBMessage.chat_id == msg.chat_id)
    if msg.customer_id:
        query = query.filter(DBMessage.customer_id == msg.customer_id)

    return query.order_by(DBMessage.created_at.asc()).first()


async def _build_assistant_payload(msg: DBMessage, db: Session) -> Dict[str, Any]:
    customer = db.query(Customer).filter(Customer.id == msg.customer_id).first()
    customer_payload = _build_customer_payload(customer)
    customer_type = _pick_customer_level(customer)
    ai_config = get_current_ai_config()
    manual_review_reason = _needs_manual_review(msg.content or "", ai_config)
    negotiation_space = _build_negotiation_space(customer)

    try:
        llm_result = await generate_customer_reply(
            source_message=msg.content or "",
            customer_payload=customer_payload,
            ai_config=ai_config,
            negotiation_space=negotiation_space,
            manual_review_reason=manual_review_reason,
        )
        if llm_result and llm_result.get("reply"):
            suggested_reply = _apply_ai_preferences(
                str(llm_result["reply"]),
                msg.content or "",
                ai_config,
                manual_review_reason,
            )
            return AssistantResponse(
                customer_type=customer_type,
                negotiation_space=negotiation_space,
                suggested_reply=suggested_reply,
                confidence=0.9,
                source=f"llm:{llm_result['provider']}",
                template_id=llm_result.get("model_id"),
                customer=customer_payload,
                manual_review_reason=manual_review_reason,
                manual_review_label=MANUAL_REVIEW_LABELS.get(manual_review_reason),
            ).model_dump()
    except Exception:
        pass

    try:
        from backend.ai_coordinator import get_coordinator

        coordinator = get_coordinator()
        result = await coordinator.process_message(
            chat_id=msg.chat_id,
            user_id=msg.customer_id or msg.chat_id,
            content=msg.content,
        )
        suggested_reply = result.get("message")
        if result.get("error"):
            raise RuntimeError(result["error"])
        if suggested_reply and not str(suggested_reply).startswith("抱歉"):
            suggested_reply = _apply_ai_preferences(
                str(suggested_reply), msg.content or "", ai_config, manual_review_reason
            )
            return AssistantResponse(
                customer_type=customer_type,
                negotiation_space=negotiation_space,
                suggested_reply=suggested_reply,
                confidence=float(result.get("confidence", 0.8)),
                source="manual_review" if manual_review_reason else "coordinator",
                template_id=None,
                customer=customer_payload,
                manual_review_reason=manual_review_reason,
                manual_review_label=MANUAL_REVIEW_LABELS.get(manual_review_reason),
            ).model_dump()
    except Exception:
        pass

    legacy = _legacy_message_match(msg.content or "")
    legacy["suggested_reply"] = _apply_ai_preferences(
        str(legacy.get("suggested_reply", "")),
        msg.content or "",
        ai_config,
        manual_review_reason,
    )
    legacy["customer_type"] = customer_type
    legacy["negotiation_space"] = negotiation_space
    legacy["customer"] = customer_payload
    if manual_review_reason:
        legacy["source"] = "manual_review"
        legacy["manual_review_reason"] = manual_review_reason
        legacy["manual_review_label"] = MANUAL_REVIEW_LABELS.get(manual_review_reason)
    return legacy


@router.get("/conversations")
async def get_conversations(
    page: int = Query(1, ge=1),
    page_size: int = Query(20, ge=1, le=100),
    db: Session = Depends(get_db)
):
    """获取会话列表"""
    # 查询所有客户（模拟会话）
    customers = db.query(Customer).offset((page - 1) * page_size).limit(page_size).all()
    total = db.query(Customer).count()
    
    conversations = []
    for c in customers:
        # 查询该客户的最新消息
        latest_msg = db.query(DBMessage).filter(
            DBMessage.customer_id == c.id
        ).order_by(DBMessage.created_at.desc()).first()
        
        # 统计未读消息
        unread = db.query(DBMessage).filter(
            DBMessage.customer_id == c.id,
            DBMessage.direction == 'inbound',
            DBMessage.sentiment == None  # 假设未处理
        ).count()
        
        conversations.append({
            "id": c.id,
            "customer_id": c.xianyu_id,
            "customer_name": c.name or "匿名用户",
            "customer_level": "VIP" if (c.clv_score or 0) > 100 else ("老客户" if (c.clv_score or 0) > 50 else "新客户"),
            "last_message": latest_msg.content[:50] if latest_msg else "暂无消息",
            "unread_count": unread,
            "last_time": latest_msg.created_at if latest_msg else c.created_at
        })
    
    return {
        "conversations": conversations,
        "total": total,
        "page": page,
        "page_size": page_size
    }


@router.get("/conversations/{conversation_id}/messages")
async def get_messages(
    conversation_id: str,
    page: int = Query(1, ge=1),
    page_size: int = Query(50, ge=1, le=100),
    db: Session = Depends(get_db)
):
    """获取会话消息列表"""
    db.query(DBMessage).filter(
        DBMessage.customer_id == conversation_id,
        DBMessage.direction == "inbound",
        DBMessage.sentiment == None,
    ).update({"sentiment": "read"}, synchronize_session=False)
    db.commit()

    messages = db.query(DBMessage).filter(
        DBMessage.customer_id == conversation_id
    ).order_by(DBMessage.created_at.desc()).offset((page - 1) * page_size).limit(page_size).all()
    
    total = db.query(DBMessage).filter(DBMessage.customer_id == conversation_id).count()
    
    return {
        "messages": [
            {
                "id": m.id,
                "conversation_id": m.chat_id,
                "sender_type": "customer" if m.direction == "inbound" else "ai",
                "content": m.content,
                "create_time": m.created_at,
                "is_read": True
            }
            for m in messages
        ],
        "total": total,
        "has_more": total > page * page_size
    }


@router.post("/send")
async def send_message(message: SendMessage, db: Session = Depends(get_db)):
    """发送消息"""
    customer = db.query(Customer).filter(Customer.id == message.conversation_id).first()
    latest_msg = (
        db.query(DBMessage)
        .filter(DBMessage.customer_id == message.conversation_id)
        .order_by(DBMessage.created_at.desc())
        .first()
    )

    chat_id = latest_msg.chat_id if latest_msg and latest_msg.chat_id else message.conversation_id

    # 创建消息记录
    new_msg = DBMessage(
        id=str(uuid4()),
        chat_id=chat_id,
        customer_id=customer.id if customer else message.conversation_id,
        direction="outbound",
        content=message.content,
        created_at=datetime.utcnow()
    )
    db.add(new_msg)
    db.commit()
    db.refresh(new_msg)
    
    return {
        "message_id": new_msg.id,
        "status": "sent",
        "content": message.content,
        "create_time": new_msg.created_at
    }


@router.get("/{message_id}")
async def get_message(message_id: str, db: Session = Depends(get_db)):
    """获取消息详情"""
    msg = db.query(DBMessage).filter(DBMessage.id == message_id).first()
    if not msg:
        raise HTTPException(status_code=404, detail="消息不存在")
    
    return {
        "id": msg.id,
        "conversation_id": msg.chat_id,
        "sender_type": "customer" if msg.direction == "inbound" else "ai",
        "content": msg.content,
        "create_time": msg.created_at,
        "is_read": True
    }


@router.get("/{message_id}/ai-assistant")
async def get_ai_assistant(message_id: str, db: Session = Depends(get_db)):
    """获取 AI 建议回复"""
    msg = db.query(DBMessage).filter(DBMessage.id == message_id).first()
    if not msg:
        raise HTTPException(status_code=404, detail="消息不存在")

    return await _build_assistant_payload(msg, db)


@router.post("/{message_id}/auto-reply")
async def auto_reply_message(
    message_id: str,
    payload: Optional[AutoReplyRequest] = None,
    db: Session = Depends(get_db),
):
    """执行 AI 自动回复并写入消息记录"""
    request_payload = payload or AutoReplyRequest()

    msg = db.query(DBMessage).filter(DBMessage.id == message_id).first()
    if not msg:
        raise HTTPException(status_code=404, detail="消息不存在")
    if msg.direction != "inbound":
        raise HTTPException(status_code=400, detail="仅支持对客户来信执行自动回复")

    ai_config = get_current_ai_config()
    if not ai_config.get("auto_reply") and not request_payload.force:
        return {
            "status": "disabled",
            "message": "AI 自动回复未开启",
            "auto_reply_enabled": False,
        }

    manual_review_reason = _needs_manual_review(msg.content or "", ai_config)
    if manual_review_reason and not request_payload.force:
        return {
            "status": "manual_review",
            "message": "该消息命中转人工规则，建议商家手动确认后再回复",
            "auto_reply_enabled": bool(ai_config.get("auto_reply")),
            "manual_review_reason": manual_review_reason,
            "manual_review_label": MANUAL_REVIEW_LABELS.get(manual_review_reason),
        }

    existing_reply = _find_follow_up_reply(db, msg)
    if existing_reply and not request_payload.force:
        if msg.sentiment is None:
            msg.sentiment = "processed"
            db.commit()
        return {
            "status": "already_sent",
            "message": "该消息已生成自动回复",
            "auto_reply_enabled": bool(ai_config.get("auto_reply")),
            "reply": {
                "id": existing_reply.id,
                "conversation_id": existing_reply.chat_id,
                "sender_type": "ai",
                "content": existing_reply.content,
                "create_time": existing_reply.created_at,
                "is_read": True,
            },
        }

    assistant = await _build_assistant_payload(msg, db)
    reply_content = assistant.get("suggested_reply")
    if not reply_content:
        raise HTTPException(status_code=500, detail="AI 未返回可用回复")

    reply_message = DBMessage(
        id=str(uuid4()),
        chat_id=msg.chat_id or msg.customer_id or message_id,
        customer_id=msg.customer_id,
        direction="outbound",
        content=reply_content,
        created_at=datetime.utcnow(),
    )
    msg.sentiment = "processed"
    db.add(reply_message)
    db.commit()
    db.refresh(reply_message)

    return {
        "status": "sent",
        "message": "AI 自动回复已发送",
        "auto_reply_enabled": bool(ai_config.get("auto_reply")),
        "assistant": assistant,
        "reply": {
            "id": reply_message.id,
            "conversation_id": reply_message.chat_id,
            "sender_type": "ai",
            "content": reply_message.content,
            "create_time": reply_message.created_at,
            "is_read": True,
        },
    }
