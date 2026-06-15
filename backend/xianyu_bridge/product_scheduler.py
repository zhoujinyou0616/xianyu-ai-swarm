"""
Scheduling helpers for remote product operations.
"""

from __future__ import annotations

import asyncio
import json
from datetime import datetime, timezone
from typing import Any, Awaitable, Callable

from loguru import logger
from sqlalchemy.orm import Session

from .db import Account, Product, ProductScheduleTask
from .remote_product_ops import REMOTE_PRODUCT_ACTIONS, execute_remote_product_action


RemoteExecutor = Callable[..., Awaitable[dict[str, Any]]]


def utc_now() -> datetime:
    return datetime.now(timezone.utc)


def normalize_execute_at(value: datetime) -> datetime:
    if value.tzinfo is None:
        return value.replace(tzinfo=timezone.utc)
    return value.astimezone(timezone.utc)


def serialize_product_schedule_task(task: ProductScheduleTask) -> dict[str, Any]:
    return {
        "id": task.id,
        "account_id": task.account_id,
        "product_id": task.product_id,
        "item_id": task.item_id,
        "action": task.action,
        "status": task.status,
        "execute_at": task.execute_at.isoformat() if task.execute_at else None,
        "last_error": task.last_error,
        "result_payload": json.loads(task.result_payload) if task.result_payload else None,
        "executed_at": task.executed_at.isoformat() if task.executed_at else None,
        "created_at": task.created_at.isoformat() if task.created_at else None,
        "updated_at": task.updated_at.isoformat() if task.updated_at else None,
    }


def create_product_schedule_task(
    db: Session,
    *,
    product: Product,
    action: str,
    execute_at: datetime,
) -> ProductScheduleTask:
    normalized_action = str(action or "").strip().lower()
    if normalized_action not in REMOTE_PRODUCT_ACTIONS:
        raise ValueError(f"unsupported scheduled action: {action}")
    if not product.item_id:
        raise ValueError("product.item_id is required for scheduled remote actions")

    task = ProductScheduleTask(
        account_id=product.account_id,
        product_id=product.id,
        item_id=product.item_id,
        action=normalized_action,
        status="pending",
        execute_at=normalize_execute_at(execute_at),
    )
    db.add(task)
    db.commit()
    db.refresh(task)
    return task


def cancel_product_schedule_task(db: Session, task_id: str) -> ProductScheduleTask:
    task = db.query(ProductScheduleTask).filter_by(id=task_id).first()
    if not task:
        raise ValueError("scheduled task not found")
    if task.status == "running":
        raise ValueError("scheduled task is already running")
    if task.status in {"success", "failed", "cancelled"}:
        raise ValueError(f"scheduled task cannot be cancelled from status={task.status}")

    task.status = "cancelled"
    task.updated_at = utc_now()
    db.commit()
    db.refresh(task)
    return task


async def execute_remote_batch_operations(
    *,
    rows: list[dict[str, Any]],
    db: Session,
    remote_executor: RemoteExecutor,
) -> dict[str, Any]:
    results: list[dict[str, Any]] = []
    success_count = 0

    for row in rows:
        row_number = int(row.get("row_number") or 0)
        if not row.get("valid"):
            results.append(
                {
                    "row_number": row_number,
                    "status": "skipped",
                    "message": "该行预览未通过，已跳过远程执行",
                }
            )
            continue

        action = str(row.get("action") or "").strip().lower()
        if action not in REMOTE_PRODUCT_ACTIONS:
            results.append(
                {
                    "row_number": row_number,
                    "status": "failed",
                    "message": "远程执行当前仅支持 up/down，不支持改价",
                }
            )
            continue

        account_id = str(row.get("account_id") or "").strip()
        item_id = str(row.get("item_id") or "").strip()
        product = db.query(Product).filter_by(account_id=account_id, item_id=item_id).first()
        account = db.query(Account).filter_by(id=account_id).first()
        if not product or not account:
            results.append(
                {
                    "row_number": row_number,
                    "status": "failed",
                    "message": "执行前找不到商品或账号",
                }
            )
            continue

        try:
            remote_result = await remote_executor(
                raw_cookie=account.get_raw_cookie(),
                item_id=item_id,
                action=action,
                title=product.title,
            )
            product.status = "active" if action == "up" else "removed"
            success_count += 1
            db.commit()
            results.append(
                {
                    "row_number": row_number,
                    "status": "success",
                    "message": "已执行到闲鱼卖家后台",
                    "item_id": item_id,
                    "account_id": account_id,
                    "remote_result": remote_result,
                }
            )
        except Exception as exc:  # noqa: BLE001
            db.rollback()
            results.append(
                {
                    "row_number": row_number,
                    "status": "failed",
                    "message": str(exc),
                    "item_id": item_id,
                    "account_id": account_id,
                }
            )

    return {
        "total_rows": len(rows),
        "success_rows": success_count,
        "failed_rows": len([row for row in results if row["status"] == "failed"]),
        "skipped_rows": len([row for row in results if row["status"] == "skipped"]),
        "results": results,
        "warnings": [
            "远程批量执行会真实操作闲鱼卖家后台，请确保账号登录态可用。",
            "当前远程批量执行仅支持上下架，不支持远程改价。",
        ],
    }


def schedule_remote_batch_operations(
    *,
    rows: list[dict[str, Any]],
    db: Session,
    execute_at: datetime,
) -> dict[str, Any]:
    results: list[dict[str, Any]] = []
    success_count = 0

    for row in rows:
        row_number = int(row.get("row_number") or 0)
        if not row.get("valid"):
            results.append(
                {
                    "row_number": row_number,
                    "status": "skipped",
                    "message": "该行预览未通过，已跳过定时任务创建",
                }
            )
            continue

        action = str(row.get("action") or "").strip().lower()
        if action not in REMOTE_PRODUCT_ACTIONS:
            results.append(
                {
                    "row_number": row_number,
                    "status": "failed",
                    "message": "定时执行当前仅支持 up/down，不支持改价",
                }
            )
            continue

        account_id = str(row.get("account_id") or "").strip()
        item_id = str(row.get("item_id") or "").strip()
        product = db.query(Product).filter_by(account_id=account_id, item_id=item_id).first()
        if not product:
            results.append(
                {
                    "row_number": row_number,
                    "status": "failed",
                    "message": "创建定时任务前找不到商品",
                }
            )
            continue

        try:
            task = create_product_schedule_task(
                db,
                product=product,
                action=action,
                execute_at=execute_at,
            )
            success_count += 1
            results.append(
                {
                    "row_number": row_number,
                    "status": "success",
                    "message": "已创建定时远程任务",
                    "item_id": item_id,
                    "account_id": account_id,
                    "task_id": task.id,
                }
            )
        except Exception as exc:  # noqa: BLE001
            db.rollback()
            results.append(
                {
                    "row_number": row_number,
                    "status": "failed",
                    "message": str(exc),
                    "item_id": item_id,
                    "account_id": account_id,
                }
            )

    return {
        "total_rows": len(rows),
        "success_rows": success_count,
        "failed_rows": len([row for row in results if row["status"] == "failed"]),
        "skipped_rows": len([row for row in results if row["status"] == "skipped"]),
        "results": results,
        "warnings": [
            "定时任务到点后会真实操作闲鱼卖家后台。",
            "当前定时批量执行仅支持上下架，不支持远程改价。",
        ],
    }


class ProductOperationScheduler:
    """Background runner for due remote product operation tasks."""

    def __init__(
        self,
        db_engine,
        *,
        remote_executor: RemoteExecutor | None = None,
        poll_interval_seconds: int = 30,
    ) -> None:
        self.db_engine = db_engine
        self.remote_executor = remote_executor or execute_remote_product_action
        self.poll_interval_seconds = poll_interval_seconds
        self._task: asyncio.Task | None = None
        self._account_locks: dict[str, asyncio.Lock] = {}

    def start(self) -> None:
        if self._task and not self._task.done():
            return
        self._task = asyncio.create_task(self._run_loop())
        logger.info("product operation scheduler started (poll={}s)", self.poll_interval_seconds)

    async def stop(self) -> None:
        if not self._task:
            return
        self._task.cancel()
        try:
            await self._task
        except asyncio.CancelledError:
            pass
        finally:
            self._task = None
        logger.info("product operation scheduler stopped")

    async def _run_loop(self) -> None:
        while True:
            try:
                await self.run_due_tasks()
            except asyncio.CancelledError:
                raise
            except Exception as exc:  # noqa: BLE001
                logger.error("product operation scheduler loop error: {}", exc)
            await asyncio.sleep(self.poll_interval_seconds)

    async def run_due_tasks(self) -> int:
        with Session(self.db_engine) as db:
            due_tasks = (
                db.query(ProductScheduleTask)
                .filter(ProductScheduleTask.status == "pending")
                .filter(ProductScheduleTask.execute_at <= utc_now())
                .order_by(ProductScheduleTask.execute_at.asc(), ProductScheduleTask.created_at.asc())
                .limit(20)
                .all()
            )
            due_task_ids = [task.id for task in due_tasks]

        for task_id in due_task_ids:
            await self.run_task(task_id)
        return len(due_task_ids)

    async def run_task(self, task_id: str) -> dict[str, Any] | None:
        with Session(self.db_engine) as db:
            task = db.query(ProductScheduleTask).filter_by(id=task_id).first()
            if not task or task.status != "pending":
                return None
            product = db.query(Product).filter_by(id=task.product_id).first()
            account = db.query(Account).filter_by(id=task.account_id).first()
            if not product or not account:
                task.status = "failed"
                task.last_error = "scheduled task product/account not found"
                task.updated_at = utc_now()
                db.commit()
                return serialize_product_schedule_task(task)
            task.status = "running"
            task.updated_at = utc_now()
            db.commit()
            account_id = task.account_id
            item_id = task.item_id
            action = task.action
            title = product.title
            raw_cookie = account.get_raw_cookie()

        lock = self._account_locks.setdefault(account_id, asyncio.Lock())
        async with lock:
            try:
                remote_result = await self.remote_executor(
                    raw_cookie=raw_cookie,
                    item_id=item_id,
                    action=action,
                    title=title,
                )
                with Session(self.db_engine) as db:
                    task = db.query(ProductScheduleTask).filter_by(id=task_id).first()
                    product = db.query(Product).filter_by(id=task.product_id).first() if task else None
                    if not task:
                        return None
                    task.status = "success"
                    task.result_payload = json.dumps(remote_result, ensure_ascii=False)
                    task.executed_at = utc_now()
                    task.updated_at = utc_now()
                    if product:
                        product.status = "active" if action == "up" else "removed"
                    db.commit()
                    db.refresh(task)
                    return serialize_product_schedule_task(task)
            except Exception as exc:  # noqa: BLE001
                logger.error("scheduled remote product action failed: task={} error={}", task_id, exc)
                with Session(self.db_engine) as db:
                    task = db.query(ProductScheduleTask).filter_by(id=task_id).first()
                    if not task:
                        return None
                    task.status = "failed"
                    task.last_error = str(exc)
                    task.updated_at = utc_now()
                    db.commit()
                    db.refresh(task)
                    return serialize_product_schedule_task(task)
