"""Workflow inspection routes."""
from __future__ import annotations

from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy.orm import Session

from database import SessionLocal
from backend.orchestrator import get_workflow_service

router = APIRouter()


def get_db():
    db = SessionLocal()
    try:
        yield db
    finally:
        db.close()


@router.get("/{run_id}")
async def get_workflow(run_id: str, db: Session = Depends(get_db)):
    workflow = await get_workflow_service().get_workflow(db, run_id)
    if workflow is None:
        raise HTTPException(status_code=404, detail="工作流不存在")
    return workflow.model_dump(mode="json")
