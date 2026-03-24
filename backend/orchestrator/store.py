"""Persistent workflow store backed by DecisionLog."""
from __future__ import annotations

from typing import Any, Optional

from fastapi.encoders import jsonable_encoder
from sqlalchemy.orm import Session

from database import DecisionLog
from backend.orchestrator.models import WorkflowState


class WorkflowStore:
    agent_name = "workflow_orchestrator"

    def _sanitize_for_storage(self, value: Any) -> Any:
        if isinstance(value, dict):
            return {str(key): self._sanitize_for_storage(item) for key, item in value.items()}
        if isinstance(value, list):
            return [self._sanitize_for_storage(item) for item in value]
        if hasattr(value, "__table__"):
            return {
                "model": value.__class__.__name__,
                "id": getattr(value, "id", None),
            }
        try:
            return jsonable_encoder(value)
        except Exception:
            return str(value)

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
        try:
            record.decision = state.model_dump(mode="json")
        except Exception:
            record.decision = self._sanitize_for_storage(state.model_dump(mode="python"))
        record.reasoning = " -> ".join(item.step for item in state.trace[-6:]) or "start"
        record.outcome = state.status
        record.confidence = float(state.action.get("confidence", 0.0))
        db.commit()

    def get_run(self, db: Session, run_id: str) -> Optional[WorkflowState]:
        record = db.query(DecisionLog).filter(DecisionLog.id == run_id).first()
        if not record or not record.decision:
            return None
        return WorkflowState.model_validate(record.decision)
