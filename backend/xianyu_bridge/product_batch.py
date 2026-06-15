"""
Batch product operations for the admin panel.

Phase 1 is intentionally scoped to local catalog operations:
- Download an Excel template
- Preview uploaded rows with account isolation checks
- Apply local status / price updates after confirmation

This does not claim to call a remote Xianyu publish/unpublish API yet.
"""

from __future__ import annotations

import base64
from dataclasses import dataclass
from io import BytesIO
from typing import Any

from .db import Account, Product

TEMPLATE_HEADERS = [
    "account_id",
    "xianyu_id",
    "item_id",
    "action",
    "target_price",
    "title",
    "remark",
]

SUPPORTED_ACTIONS = {"up", "down", "update_price"}
ACTION_ALIASES = {
    "up": {"up", "上架", "publish", "on"},
    "down": {"down", "下架", "unpublish", "off"},
    "update_price": {"update_price", "改价", "调价", "price", "update price"},
}

HEADER_ALIASES = {
    "account_id": {"account_id", "account id", "账号id", "账号_id"},
    "xianyu_id": {"xianyu_id", "xianyu id", "闲鱼id", "闲鱼账号"},
    "item_id": {"item_id", "item id", "商品id", "商品item_id"},
    "action": {"action", "操作", "动作"},
    "target_price": {"target_price", "target price", "目标价格", "售价", "改价"},
    "title": {"title", "商品标题", "商品名", "标题"},
    "remark": {"remark", "备注"},
}

GLOBAL_WARNINGS = [
    "当前版本执行的是本地商品运营状态与价格管理，不会直接调用闲鱼远程上架、下架或改价接口。",
    "批量操作已按账号隔离校验，避免多个账号之间误改商品。",
]


@dataclass
class PreviewRow:
    row_number: int
    account_id: str
    xianyu_id: str
    account_label: str
    item_id: str
    title: str
    current_title: str
    current_status: str
    current_price: float | None
    action: str
    target_price: float | None
    remark: str
    valid: bool
    errors: list[str]
    warnings: list[str]

    def to_dict(self) -> dict[str, Any]:
        return {
            "row_number": self.row_number,
            "account_id": self.account_id,
            "xianyu_id": self.xianyu_id,
            "account_label": self.account_label,
            "item_id": self.item_id,
            "title": self.title,
            "current_title": self.current_title,
            "current_status": self.current_status,
            "current_price": self.current_price,
            "action": self.action,
            "target_price": self.target_price,
            "remark": self.remark,
            "valid": self.valid,
            "errors": self.errors,
            "warnings": self.warnings,
        }


def _normalize_text(value: Any) -> str:
    return str(value or "").strip()


def _normalize_header(value: Any) -> str:
    text = _normalize_text(value).lower().replace("_", " ").replace("-", " ")
    return " ".join(text.split())


def _normalize_action(value: Any) -> str:
    text = _normalize_text(value).lower()
    for canonical, aliases in ACTION_ALIASES.items():
        if text in {alias.lower() for alias in aliases}:
            return canonical
    return text


def _to_float(value: Any) -> float | None:
    if value in (None, ""):
        return None
    try:
        return round(float(str(value).strip()), 2)
    except (TypeError, ValueError):
        return None


def _resolve_header_map(header_row: list[Any]) -> dict[str, int]:
    normalized = {_normalize_header(value): index for index, value in enumerate(header_row)}
    resolved: dict[str, int] = {}
    for canonical, aliases in HEADER_ALIASES.items():
        for alias in aliases:
            alias_key = _normalize_header(alias)
            if alias_key in normalized:
                resolved[canonical] = normalized[alias_key]
                break

    missing = [field for field in ("item_id", "action") if field not in resolved]
    if missing:
        raise ValueError(f"模板缺少必要列：{', '.join(missing)}")
    return resolved


def _example_rows(accounts: list[Account]) -> list[tuple[Any, ...]]:
    account = accounts[0] if accounts else None
    account_id = str(account.id) if account else "请填写账号ID"
    xianyu_id = str(account.xianyu_id or "") if account else "请填写闲鱼ID"
    return [
        (account_id, xianyu_id, "请填写商品item_id", "down", "", "批量下架示例", "用于集中下架"),
        (account_id, xianyu_id, "请填写商品item_id", "up", "", "批量上架示例", "用于重新上架"),
        (account_id, xianyu_id, "请填写商品item_id", "update_price", "199", "批量改价示例", "用于本地改价"),
    ]


def build_product_batch_template(accounts: list[Account]) -> bytes:
    from openpyxl import Workbook
    from openpyxl.styles import Font, PatternFill

    workbook = Workbook()
    sheet = workbook.active
    sheet.title = "批量商品操作模板"
    sheet.append(TEMPLATE_HEADERS)

    header_fill = PatternFill("solid", fgColor="DCE8F7")
    header_font = Font(bold=True)
    for index, header in enumerate(TEMPLATE_HEADERS, start=1):
        cell = sheet.cell(row=1, column=index)
        cell.fill = header_fill
        cell.font = header_font
        sheet.column_dimensions[cell.column_letter].width = 22

    for row in _example_rows(accounts):
        sheet.append(row)

    notes = workbook.create_sheet("填写说明")
    note_rows = [
        ("字段", "说明"),
        ("account_id / xianyu_id", "至少填写一个，推荐两个都填，用于精确定位账号。"),
        ("item_id", "必填，闲鱼商品唯一标识。"),
        ("action", "必填，仅支持 up、down、update_price。"),
        ("target_price", "仅 update_price 时必填，且必须大于 0。"),
        ("title", "选填，仅用于人工核对。"),
        ("remark", "选填，用于记录本次操作说明。"),
        ("执行范围", GLOBAL_WARNINGS[0]),
        ("安全说明", GLOBAL_WARNINGS[1]),
    ]
    for row in note_rows:
        notes.append(row)
    notes.column_dimensions["A"].width = 24
    notes.column_dimensions["B"].width = 72

    output = BytesIO()
    workbook.save(output)
    return output.getvalue()


def decode_base64_file(content_base64: str) -> bytes:
    raw = _normalize_text(content_base64)
    if not raw:
        raise ValueError("文件内容为空")
    if "," in raw and raw.split(",", 1)[0].startswith("data:"):
        raw = raw.split(",", 1)[1]
    try:
        return base64.b64decode(raw)
    except Exception as exc:  # noqa: BLE001
        raise ValueError("文件内容不是有效的 base64") from exc


def _resolve_account(raw_account_id: str, raw_xianyu_id: str, accounts_by_id, accounts_by_xianyu):
    account = None
    errors: list[str] = []

    if raw_account_id:
        account = accounts_by_id.get(raw_account_id)
        if not account:
            errors.append("account_id 不存在")

    if raw_xianyu_id:
        xianyu_account = accounts_by_xianyu.get(raw_xianyu_id)
        if not xianyu_account:
            errors.append("xianyu_id 不存在")
        elif account and str(account.id) != str(xianyu_account.id):
            errors.append("account_id 与 xianyu_id 不匹配")
        else:
            account = xianyu_account

    if not account:
        errors.append("必须填写有效的 account_id 或 xianyu_id")

    return account, errors


def preview_product_batch(file_bytes: bytes, db_session) -> dict[str, Any]:
    from openpyxl import load_workbook

    workbook = load_workbook(BytesIO(file_bytes), data_only=True)
    sheet = workbook.active
    rows = list(sheet.iter_rows(values_only=True))
    if not rows:
        raise ValueError("Excel 文件为空")

    header_map = _resolve_header_map(list(rows[0]))
    accounts = db_session.query(Account).all()
    accounts_by_id = {str(account.id): account for account in accounts}
    accounts_by_xianyu = {str(account.xianyu_id): account for account in accounts if account.xianyu_id}

    preview_rows: list[PreviewRow] = []
    for offset, row in enumerate(rows[1:], start=2):
        if not row or all(_normalize_text(value) == "" for value in row):
            continue

        raw_account_id = _normalize_text(row[header_map["account_id"]]) if "account_id" in header_map else ""
        raw_xianyu_id = _normalize_text(row[header_map["xianyu_id"]]) if "xianyu_id" in header_map else ""
        raw_item_id = _normalize_text(row[header_map["item_id"]])
        raw_action = _normalize_action(row[header_map["action"]])
        raw_title = _normalize_text(row[header_map["title"]]) if "title" in header_map else ""
        raw_remark = _normalize_text(row[header_map["remark"]]) if "remark" in header_map else ""
        target_price = _to_float(row[header_map["target_price"]]) if "target_price" in header_map else None

        account, errors = _resolve_account(raw_account_id, raw_xianyu_id, accounts_by_id, accounts_by_xianyu)
        warnings: list[str] = []

        if not raw_item_id:
            errors.append("item_id 不能为空")

        if raw_action not in SUPPORTED_ACTIONS:
            errors.append("action 仅支持 up、down、update_price")

        product = None
        if account and raw_item_id:
            product = (
                db_session.query(Product)
                .filter_by(account_id=str(account.id), item_id=raw_item_id)
                .first()
            )
            if not product:
                errors.append("当前账号下找不到该商品")

        if raw_action == "update_price":
            if target_price is None or target_price <= 0:
                errors.append("update_price 必须填写大于 0 的 target_price")
        elif target_price is not None:
            warnings.append("只有 update_price 会使用 target_price，当前行会忽略该值")

        if product:
            if raw_title and raw_title != str(product.title or ""):
                warnings.append("模板标题与当前商品标题不一致，系统已按 item_id 匹配为准")
            if raw_action == "up" and str(product.status or "") == "active":
                warnings.append("商品当前已经是上架状态")
            if raw_action == "down" and str(product.status or "") == "removed":
                warnings.append("商品当前已经是下架状态")
            if raw_action == "update_price" and target_price is not None and product.price == target_price:
                warnings.append("目标价格与当前价格一致")

        preview_rows.append(
            PreviewRow(
                row_number=offset,
                account_id=str(account.id) if account else raw_account_id,
                xianyu_id=str(account.xianyu_id or "") if account else raw_xianyu_id,
                account_label=(
                    str(account.nickname or account.xianyu_id or account.id[:6])
                    if account
                    else "未匹配账号"
                ),
                item_id=raw_item_id,
                title=raw_title,
                current_title=str(product.title or "") if product else "",
                current_status=str(product.status or "") if product else "",
                current_price=product.price if product else None,
                action=raw_action,
                target_price=target_price,
                remark=raw_remark,
                valid=not errors,
                errors=errors,
                warnings=warnings,
            )
        )

    valid_rows = [row for row in preview_rows if row.valid]
    return {
        "rows": [row.to_dict() for row in preview_rows],
        "summary": {
            "total_rows": len(preview_rows),
            "valid_rows": len(valid_rows),
            "invalid_rows": len(preview_rows) - len(valid_rows),
            "up_rows": sum(1 for row in valid_rows if row.action == "up"),
            "down_rows": sum(1 for row in valid_rows if row.action == "down"),
            "update_price_rows": sum(1 for row in valid_rows if row.action == "update_price"),
        },
        "warnings": GLOBAL_WARNINGS,
    }


def execute_product_batch(rows: list[dict[str, Any]], db_session) -> dict[str, Any]:
    results: list[dict[str, Any]] = []
    success_count = 0

    for row in rows:
        row_number = int(row.get("row_number") or 0)
        if not row.get("valid"):
            results.append(
                {
                    "row_number": row_number,
                    "status": "skipped",
                    "message": "该行预览校验未通过，已跳过执行",
                }
            )
            continue

        account_id = _normalize_text(row.get("account_id"))
        item_id = _normalize_text(row.get("item_id"))
        action = _normalize_action(row.get("action"))
        target_price = _to_float(row.get("target_price"))

        product = db_session.query(Product).filter_by(account_id=account_id, item_id=item_id).first()
        if not product:
            results.append(
                {
                    "row_number": row_number,
                    "status": "failed",
                    "message": "执行时未找到商品，可能已被删除或账号不匹配",
                }
            )
            continue

        if action == "up":
            product.status = "active"
            message = "商品已标记为上架"
        elif action == "down":
            product.status = "removed"
            message = "商品已标记为下架"
        elif action == "update_price":
            if target_price is None or target_price <= 0:
                results.append(
                    {
                        "row_number": row_number,
                        "status": "failed",
                        "message": "目标价格无效",
                    }
                )
                continue
            if product.price is not None and product.original_price is None and product.price != target_price:
                product.original_price = product.price
            product.price = target_price
            message = f"商品价格已更新为 {target_price:.2f}"
        else:
            results.append(
                {
                    "row_number": row_number,
                    "status": "failed",
                    "message": "不支持的操作类型",
                }
            )
            continue

        success_count += 1
        results.append(
            {
                "row_number": row_number,
                "status": "success",
                "message": message,
                "item_id": item_id,
                "account_id": account_id,
            }
        )

    db_session.commit()

    return {
        "total_rows": len(rows),
        "success_rows": success_count,
        "failed_rows": len([row for row in results if row["status"] == "failed"]),
        "skipped_rows": len([row for row in results if row["status"] == "skipped"]),
        "results": results,
        "warnings": GLOBAL_WARNINGS,
    }
