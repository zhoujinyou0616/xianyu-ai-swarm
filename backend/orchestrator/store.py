"""Persistent workflow store backed by DecisionLog."""
from __future__ import annotations

from typing import Optional

from sqlalchemy.orm import Session

from database import DecisionLog
from backend.orchestrator.models import WorkflowState


class WorkflowStore:
    agent_name = "workflow_orchestrator"

    def save_run(self, db: Session, state: WorkflowState) -> None:
        record = db.query(DecisionLog).filter(DecisionLog.id == state.run_id).first()
        if record is None:
            record = DecisionLog(id=state.run_id, agent_name=self.agent_name)
            db.add(record)

        record.context = {
            "message_id": state.message_id,
            "chat_id": state.chat_id,
            "customer_id": state.customer_id,
            "current_node": state.current_node,
            "status": state.status,
        }
        record.decision = state.model_dump(mode="json")
        record.reasoning = " -> ".join(item.step for item in state.trace[-6:]) or "start"
        record.outcome = state.status
        record.confidence = float(state.action.get("confidence", 0.0))
        db.commit()

    def get_run(self, db: Session, run_id: str) -> Optional[WorkflowState]:
        record = db.query(DecisionLog).filter(DecisionLog.id == run_id).first()
        if not record or not record.decision:
            return None
        return WorkflowState.model_validate(record.decision)
