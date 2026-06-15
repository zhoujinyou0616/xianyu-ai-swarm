from __future__ import annotations

import asyncio
import os
from datetime import datetime, timedelta, timezone
from pathlib import Path

from cryptography.fernet import Fernet
from fastapi.testclient import TestClient
from sqlalchemy.orm import Session

os.environ.setdefault("XIANYU_BRIDGE_SECRET", "x" * 48)
os.environ.setdefault("XIANYU_ENCRYPTION_KEY", Fernet.generate_key().decode())

from xianyu_bridge.config import get_settings
from xianyu_bridge.db import Account, Product, ProductScheduleTask, init_db
from xianyu_bridge.http_api import create_app
from xianyu_bridge.product_scheduler import ProductOperationScheduler


class DummyAccountManager:
    def __init__(self) -> None:
        self.slots = {}
        self._last_errors = {}


class DummyPipeline:
    pass


def auth_headers() -> dict[str, str]:
    settings = get_settings()
    return {"Authorization": f"Bearer {settings.bridge_secret}"}


def make_account(db: Session, *, xianyu_id: str, nickname: str) -> Account:
    account = Account(xianyu_id=xianyu_id, nickname=nickname)
    account.set_raw_cookie("a=b; c=d")
    db.add(account)
    db.commit()
    db.refresh(account)
    return account


def make_product(
    db: Session,
    *,
    account_id: str,
    item_id: str,
    title: str,
    price: float,
    status: str = "active",
) -> Product:
    product = Product(
        account_id=account_id,
        item_id=item_id,
        title=title,
        price=price,
        status=status,
    )
    db.add(product)
    db.commit()
    db.refresh(product)
    return product


def build_client(tmp_path: Path) -> tuple[TestClient, object, ProductOperationScheduler]:
    engine = init_db(str(tmp_path / "product_remote_ops.db"))
    calls: list[dict[str, str]] = []

    async def fake_remote_executor(*, raw_cookie: str, item_id: str, action: str, title: str | None = None):
        calls.append({"item_id": item_id, "action": action, "title": title or ""})
        return {
            "item_id": item_id,
            "action": action,
            "title": title,
            "verification": "mock",
            "source": "test-double",
        }

    scheduler = ProductOperationScheduler(
        engine,
        remote_executor=fake_remote_executor,
        poll_interval_seconds=999,
    )
    app = create_app(
        db_engine=engine,
        account_manager=DummyAccountManager(),
        pipeline=DummyPipeline(),
        remote_product_executor=fake_remote_executor,
        product_scheduler=scheduler,
    )
    app.state.remote_test_calls = calls
    return TestClient(app), engine, scheduler


def test_remote_product_action_updates_local_status(tmp_path: Path) -> None:
    client, engine, _scheduler = build_client(tmp_path)

    with Session(engine) as db:
        account = make_account(db, xianyu_id="seller-remote", nickname="远程账号")
        product = make_product(
            db,
            account_id=account.id,
            item_id="item-remote",
            title="远程商品",
            price=100,
            status="active",
        )
        product_id = product.id

    response = client.post(
        f"/api/products/{product_id}/remote-action",
        headers=auth_headers(),
        json={"action": "down"},
    )

    assert response.status_code == 200
    payload = response.json()
    assert payload["status"] == "removed"
    assert payload["result"]["verification"] == "mock"

    with Session(engine) as db:
        product = db.query(Product).filter_by(id=product_id).first()

    assert product.status == "removed"


def test_schedule_task_lifecycle_and_runner(tmp_path: Path) -> None:
    client, engine, scheduler = build_client(tmp_path)

    with Session(engine) as db:
        account = make_account(db, xianyu_id="seller-schedule", nickname="定时账号")
        product = make_product(
            db,
            account_id=account.id,
            item_id="item-schedule",
            title="定时商品",
            price=88,
            status="removed",
        )
        product_id = product.id

    execute_at = datetime.now(timezone.utc) + timedelta(seconds=1)
    response = client.post(
        f"/api/products/{product_id}/schedule",
        headers=auth_headers(),
        json={"action": "up", "execute_at": execute_at.isoformat()},
    )

    assert response.status_code == 200
    task_id = response.json()["task"]["id"]

    listed = client.get("/api/products/schedules", headers=auth_headers())
    assert listed.status_code == 200
    assert listed.json()["total"] == 1
    assert listed.json()["tasks"][0]["status"] == "pending"

    pending = asyncio.run(scheduler.run_task(task_id))
    assert pending is not None
    assert pending["status"] == "failed" or pending["status"] == "success"

    with Session(engine) as db:
        product = db.query(Product).filter_by(id=product_id).first()
        task = db.query(ProductScheduleTask).filter_by(id=task_id).first()

    assert task.status == "success"
    assert product.status == "active"


def test_batch_execute_supports_remote_now_and_schedule(tmp_path: Path) -> None:
    client, engine, _scheduler = build_client(tmp_path)

    with Session(engine) as db:
        account = make_account(db, xianyu_id="seller-batch", nickname="批量账号")
        product = make_product(
            db,
            account_id=account.id,
            item_id="item-batch",
            title="批量商品",
            price=66,
            status="removed",
        )
        account_id = account.id
        account_xianyu_id = account.xianyu_id
        item_id = product.item_id

    rows = [
        {
            "row_number": 2,
            "account_id": account_id,
            "xianyu_id": account_xianyu_id,
            "account_label": "批量账号",
            "item_id": item_id,
            "title": "批量商品",
            "current_title": "批量商品",
            "current_status": "removed",
            "current_price": 66,
            "action": "up",
            "target_price": None,
            "remark": "",
            "valid": True,
            "errors": [],
            "warnings": [],
        }
    ]

    remote_now = client.post(
        "/api/products/batch/execute",
        headers=auth_headers(),
        json={"rows": rows, "execution_mode": "remote_now"},
    )
    assert remote_now.status_code == 200
    assert remote_now.json()["success_rows"] == 1

    with Session(engine) as db:
        product = db.query(Product).filter_by(account_id=account_id, item_id=item_id).first()
    assert product.status == "active"

    execute_at = datetime.now(timezone.utc) + timedelta(minutes=5)
    scheduled = client.post(
        "/api/products/batch/execute",
        headers=auth_headers(),
        json={
            "rows": rows,
            "execution_mode": "schedule",
            "scheduled_at": execute_at.isoformat(),
        },
    )
    assert scheduled.status_code == 200
    assert scheduled.json()["success_rows"] == 1

    with Session(engine) as db:
        tasks = db.query(ProductScheduleTask).all()

    assert len(tasks) == 1
    assert tasks[0].status == "pending"
