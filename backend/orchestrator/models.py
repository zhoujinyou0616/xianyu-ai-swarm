"""Workflow state models."""
from __future__ import annotations

from datetime import datetime
from typing import Any, Dict, List, Optional

from pydantic import BaseModel, Field


class WorkflowTraceEvent(BaseModel):
    step: str
    status: str
    summary: str
    timestamp: datetime = Field(default_factory=datetime.utcnow)
    payload: Optional[Dict[str, Any]] = None


class WorkflowState(BaseModel):
    run_id: str
    chat_id: str
    customer_id: str
    message_id: str
    raw_message: str
    status: str = "running"
    current_node: str = "start"
    manual_review_reason: Optional[str] = None
    manual_review_label: Optional[str] = None
    perception: Dict[str, Any] = Field(default_factory=dict)
    memory: Dict[str, Any] = Field(default_factory=dict)
    decision: Dict[str, Any] = Field(default_factory=dict)
    action: Dict[str, Any] = Field(default_factory=dict)
    metadata: Dict[str, Any] = Field(default_factory=dict)
    errors: List[str] = Field(default_factory=list)
    trace: List[WorkflowTraceEvent] = Field(default_factory=list)

    def add_trace(
        self,
        *,
        step: str,
        status: str,
        summary: str,
        payload: Optional[Dict[str, Any]] = None,
    ) -> None:
        self.current_node = step
        self.trace.append(
            WorkflowTraceEvent(step=step, status=status, summary=summary, payload=payload)
        )
