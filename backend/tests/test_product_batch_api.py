from __future__ import annotations

import base64
import io
import os
from pathlib import Path

from cryptography.fernet import Fernet
from fastapi.testclient import TestClient
from openpyxl import Workbook
from sqlalchemy.orm import Session

os.environ.setdefault("XIANYU_BRIDGE_SECRET", "x" * 48)
os.environ.setdefault("XIANYU_ENCRYPTION_KEY", Fernet.generate_key().decode())

from xianyu_bridge.config import get_settings
from xianyu_bridge.db import Account, Product, init_db
from xianyu_bridge.http_api import create_app


class DummyAccountManager:
    def __init__(self) -> None:
        self.slots = {}
        self._last_errors = {}


class DummyPipeline:
    pass


def auth_headers() -> dict[str, str]:
    settings = get_settings()
    return {"Authorization": f"Bearer {settings.bridge_secret}"}


def build_client(tmp_path: Path) -> tuple[TestClient, object]:
    engine = init_db(str(tmp_path / "product_batch.db"))
    app = create_app(
        db_engine=engine,
        account_manager=DummyAccountManager(),
        pipeline=DummyPipeline(),
    )
    return TestClient(app), engine


def make_account(db: Session, *, xianyu_id: str, nickname: str) -> Account:
    account = Account(xianyu_id=xianyu_id, nickname=nickname)
    account.set_raw_cookie("a=b; c=d")
    db.add(account)
    db.commit()
    return account


def make_product(
    db: Session,
    *,
    account_id: str,
    item_id: str,
    title: str,
    price: float,
    status: str = "active",
    knowledge: str | None = None,
) -> Product:
    product = Product(
        account_id=account_id,
        item_id=item_id,
        title=title,
        price=price,
        status=status,
        knowledge=knowledge,
    )
    db.add(product)
    db.commit()
    return product


def workbook_base64(rows: list[tuple[object, ...]]) -> str:
    workbook = Workbook()
    sheet = workbook.active
    sheet.append(["account_id", "xianyu_id", "item_id", "action", "target_price", "title", "remark"])
    for row in rows:
        sheet.append(list(row))
    buffer = io.BytesIO()
    workbook.save(buffer)
    return base64.b64encode(buffer.getvalue()).decode()


def test_product_batch_template_endpoint_returns_xlsx(tmp_path: Path) -> None:
    client, engine = build_client(tmp_path)

    with Session(engine) as db:
        make_account(db, xianyu_id="seller-001", nickname="主账号")

    response = client.get("/api/products/batch/template", headers=auth_headers())

    assert response.status_code == 200
    assert response.headers["content-type"].startswith(
        "application/vnd.openxmlformats-officedocument.spreadsheetml.sheet"
    )
    assert response.content[:2] == b"PK"


def test_product_batch_preview_enforces_account_isolation(tmp_path: Path) -> None:
    client, engine = build_client(tmp_path)

    with Session(engine) as db:
        account_a = make_account(db, xianyu_id="seller-a", nickname="账号A")
        account_b = make_account(db, xianyu_id="seller-b", nickname="账号B")
        make_product(db, account_id=account_a.id, item_id="item-a", title="商品A", price=100)
        make_product(db, account_id=account_b.id, item_id="item-b", title="商品B", price=200)
        account_a_id = account_a.id
        account_a_xianyu_id = account_a.xianyu_id
        account_b_id = account_b.id
        account_b_xianyu_id = account_b.xianyu_id

    content_base64 = workbook_base64(
        [
            (account_a_id, account_a_xianyu_id, "item-a", "down", "", "商品A", "正常下架"),
            (account_b_id, account_a_xianyu_id, "item-b", "up", "", "商品B", "账号故意错配"),
            (account_b_id, account_b_xianyu_id, "item-b", "update_price", "188", "商品B", "正常改价"),
            (account_a_id, account_a_xianyu_id, "missing-item", "down", "", "不存在商品", "应报错"),
        ]
    )

    response = client.post(
        "/api/products/batch/preview",
        headers=auth_headers(),
        json={"file_name": "batch.xlsx", "content_base64": content_base64},
    )

    assert response.status_code == 200
    payload = response.json()
    assert payload["summary"]["total_rows"] == 4
    assert payload["summary"]["valid_rows"] == 2
    assert payload["summary"]["invalid_rows"] == 2
    assert any("账号隔离" in warning for warning in payload["warnings"])
    second_row = payload["rows"][1]
    assert second_row["valid"] is False
    assert any("不匹配" in error for error in second_row["errors"])


def test_product_batch_execute_updates_local_product_state(tmp_path: Path) -> None:
    client, engine = build_client(tmp_path)

    with Session(engine) as db:
        account = make_account(db, xianyu_id="seller-exec", nickname="执行账号")
        make_product(
            db,
            account_id=account.id,
            item_id="item-100",
            title="执行商品",
            price=100,
            status="active",
            knowledge="本地商品知识库",
        )
        account_id = account.id
        account_xianyu_id = account.xianyu_id

    content_base64 = workbook_base64(
        [
            (account_id, account_xianyu_id, "item-100", "update_price", "88", "执行商品", "批量改价"),
            (account_id, account_xianyu_id, "item-100", "down", "", "执行商品", "批量下架"),
        ]
    )
    preview = client.post(
        "/api/products/batch/preview",
        headers=auth_headers(),
        json={"file_name": "execute.xlsx", "content_base64": content_base64},
    )
    assert preview.status_code == 200

    execute = client.post(
        "/api/products/batch/execute",
        headers=auth_headers(),
        json={"rows": preview.json()["rows"]},
    )
    assert execute.status_code == 200
    payload = execute.json()
    assert payload["success_rows"] == 2
    assert payload["failed_rows"] == 0

    with Session(engine) as db:
        product = db.query(Product).filter_by(account_id=account_id, item_id="item-100").first()

    assert product.price == 88.0
    assert product.original_price == 100.0
    assert product.status == "removed"

    products = client.get("/api/products", headers=auth_headers())
    assert products.status_code == 200
    listed = products.json()["products"][0]
    assert listed["knowledge"] == "本地商品知识库"
    assert listed["account_label"] == "执行账号"
