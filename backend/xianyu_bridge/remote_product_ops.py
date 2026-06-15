"""
Remote product operations backed by the real Goofish seller UI.

These helpers reuse the same Playwright browser bootstrap used by product sync,
so a live CDP browser can be reused when present and the stored account cookie
can be used as a fallback on packaged desktop deployments.
"""

from __future__ import annotations

import re
from dataclasses import dataclass
from typing import Any

from loguru import logger

from .product_sync import _close_browser_handle, _open_sell_page


REMOTE_PRODUCT_ACTIONS = {"up", "down", "polish"}
POLISH_ACTION_TEXTS = ("擦亮", "刷新", "重新发布", "编辑")
UP_TAB_TEXTS = ("仓库", "已下架", "下架中", "仓库中")
ON_SALE_TAB_TEXTS = ("在售", "出售中", "售卖中", "闲置中")
UP_ACTION_TEXTS = ("上架", "重新上架", "重新发布", "立即上架", "再次发布", "重新发布商品")
DOWN_ACTION_TEXTS = ("下架", "立即下架", "下架商品", "停售")
CONFIRM_TEXTS = ("确定", "确认", "继续", "提交")

_MARK_CARD_JS = """
({ itemId, title }) => {
    const normalize = (value) => String(value || '').trim();
    const itemIdNeedle = normalize(itemId);
    const titleNeedle = normalize(title);

    document.querySelectorAll('[data-xianyu-product-card]').forEach((element) => {
        element.removeAttribute('data-xianyu-product-card');
    });

    const anchors = Array.from(document.querySelectorAll('a[href*="item?id="], a[href*="/item?id="], a[href*="id="]'));
    let matchedAnchor = null;
    let matchedBy = "";

    if (itemIdNeedle) {
        matchedAnchor = anchors.find((anchor) => {
            const href = anchor.getAttribute('href') || '';
            return href.includes(itemIdNeedle);
        }) || null;
        matchedBy = matchedAnchor ? "item_id" : "";
    }

    if (!matchedAnchor && titleNeedle) {
        matchedAnchor = anchors.find((anchor) => {
            const text = (anchor.textContent || '').trim();
            return text && text.includes(titleNeedle);
        }) || null;
        matchedBy = matchedAnchor ? "title" : "";
    }

    if (!matchedAnchor) {
        return null;
    }

    let current = matchedAnchor;
    while (current && current !== document.body) {
        const text = (current.innerText || '').trim();
        const actionCount = current.querySelectorAll('button, [role="button"], a, span').length;
        if (text && actionCount > 0) {
            current.setAttribute('data-xianyu-product-card', '1');
            return {
                matchedBy,
                text: text.slice(0, 500),
            };
        }
        current = current.parentElement;
    }

    const fallback = matchedAnchor.parentElement;
    if (fallback) {
        fallback.setAttribute('data-xianyu-product-card', '1');
        return {
            matchedBy: matchedBy || "fallback",
            text: (fallback.innerText || '').trim().slice(0, 500),
        };
    }
    return null;
}
"""


class RemoteProductOperationError(RuntimeError):
    """Raised when a real remote product operation cannot be completed."""


@dataclass
class RemoteProductOperationResult:
    action: str
    item_id: str
    source: str
    clicked_text: str | None
    verification: str
    detail: str
    tab: str | None = None

    def to_dict(self) -> dict[str, Any]:
        return {
            "action": self.action,
            "item_id": self.item_id,
            "source": self.source,
            "clicked_text": self.clicked_text,
            "verification": self.verification,
            "detail": self.detail,
            "tab": self.tab,
        }


async def _find_visible_text(scope, text: str):
    candidates = [
        scope.get_by_role("button", name=re.compile(rf"^\s*{re.escape(text)}\s*$")),
        scope.get_by_text(re.compile(rf"^\s*{re.escape(text)}\s*$")),
        scope.get_by_text(text),
    ]
    for locator in candidates:
        try:
            count = await locator.count()
        except Exception:
            continue
        for index in range(min(count, 3)):
            candidate = locator.nth(index)
            try:
                if await candidate.is_visible():
                    return candidate
            except Exception:
                continue
    return None


async def _click_first_matching_text(scope, texts: tuple[str, ...]) -> str | None:
    for text in texts:
        target = await _find_visible_text(scope, text)
        if not target:
            continue
        try:
            await target.scroll_into_view_if_needed()
        except Exception:
            pass
        await target.click(timeout=2500)
        return text
    return None


async def _mark_product_card(page, *, item_id: str, title: str | None = None) -> dict[str, Any] | None:
    try:
        return await page.evaluate(_MARK_CARD_JS, {"itemId": item_id, "title": title or ""})
    except Exception as exc:
        logger.debug("mark product card failed for {}: {}", item_id, exc)
        return None


async def _switch_to_tab(page, texts: tuple[str, ...]) -> str | None:
    clicked = await _click_first_matching_text(page, texts)
    if clicked:
        await page.wait_for_timeout(1200)
    return clicked


async def _find_product_card(page, *, item_id: str, title: str | None = None, tab_texts: tuple[str, ...] | None = None):
    if tab_texts:
        await _switch_to_tab(page, tab_texts)
    mark = await _mark_product_card(page, item_id=item_id, title=title)
    if not mark:
        return None, None

    card = page.locator('[data-xianyu-product-card="1"]').first
    try:
        if await card.count() == 0:
            return None, None
    except Exception:
        return None, None
    return card, mark


async def _dismiss_confirm_if_needed(page) -> str | None:
    clicked = await _click_first_matching_text(page, CONFIRM_TEXTS)
    if clicked:
        await page.wait_for_timeout(800)
    return clicked


async def _verify_remote_action(page, *, item_id: str, title: str | None, action: str) -> str:
    if action == "down":
        await page.goto("https://www.goofish.com/personal?tab=sell", wait_until="domcontentloaded", timeout=20000)
        await page.wait_for_timeout(1800)
        card, _ = await _find_product_card(page, item_id=item_id, title=title)
        if not card:
            return "confirmed_absent_from_sale"
        for text in UP_ACTION_TEXTS:
            target = await _find_visible_text(card, text)
            if target:
                return "confirmed_button_swapped"
        return "clicked_only"

    await page.goto("https://www.goofish.com/personal?tab=sell", wait_until="domcontentloaded", timeout=20000)
    await page.wait_for_timeout(1800)
    card, _ = await _find_product_card(page, item_id=item_id, title=title)
    if card:
        return "confirmed_present_on_sale"

    await _switch_to_tab(page, UP_TAB_TEXTS)
    card, _ = await _find_product_card(page, item_id=item_id, title=title)
    if not card:
        return "confirmed_absent_from_storage"
    return "clicked_only"


async def execute_remote_product_action(
    *,
    raw_cookie: str,
    item_id: str,
    action: str,
    title: str | None = None,
) -> dict[str, Any]:
    """
    Execute a real product up/down action through the Goofish seller UI.

    The operation is best-effort because the seller page is not a stable public
    API. We still perform a post-click verification pass and report how strong
    that verification was.
    """

    normalized_action = str(action or "").strip().lower()
    if normalized_action not in REMOTE_PRODUCT_ACTIONS:
        raise RemoteProductOperationError(f"unsupported remote product action: {action}")
    if not str(item_id or "").strip():
        raise RemoteProductOperationError("item_id is required for remote product actions")

    handle = await _open_sell_page(raw_cookie=raw_cookie)
    clicked_text: str | None = None
    confirm_text: str | None = None
    used_tab: str | None = None
    try:
        page = handle["page"]
        title = str(title or "").strip() or None

        # Polish: try direct "擦亮" button, fallback to down+up
        if normalized_action == "polish":
            card, _mark = await _find_product_card(page, item_id=item_id, title=title, tab_texts=ON_SALE_TAB_TEXTS)
            if card:
                polish_btn = await _click_first_matching_text(card, POLISH_ACTION_TEXTS)
                if polish_btn:
                    await page.wait_for_timeout(1200)
                    confirm_text = await _dismiss_confirm_if_needed(page)
                    result = RemoteProductOperationResult(
                        action="polish",
                        item_id=item_id,
                        source=str(handle.get("source") or "browser"),
                        clicked_text=polish_btn,
                        verification="clicked_polish",
                        detail=f"已点击擦亮按钮"
                        + (f", 确认{confirm_text}" if confirm_text else ""),
                        tab="在售",
                    )
                    logger.info("remote polish success via button: item_id={}", item_id)
                    return result.to_dict()
            # Fallback: down then up
            logger.info("polish fallback to down+up for item_id={}", item_id)
            await _close_browser_handle(handle)
            down_result = await execute_remote_product_action(
                raw_cookie=raw_cookie, item_id=item_id, action="down", title=title,
            )
            up_result = await execute_remote_product_action(
                raw_cookie=raw_cookie, item_id=item_id, action="up", title=title,
            )
            return {
                "action": "polish",
                "item_id": item_id,
                "source": down_result.get("source", "browser"),
                "clicked_text": f"下架({down_result.get('clicked_text', '')}) + 上架({up_result.get('clicked_text', '')})",
                "verification": "fallback_down_up",
                "detail": f"擦亮完成（先下架再上架）：{down_result.get('detail', '')} → {up_result.get('detail', '')}",
            }

        search_order: list[tuple[str | None, tuple[str, ...] | None]] = [(None, None)]
        if normalized_action == "up":
            search_order.extend(
                [
                    ("仓库", UP_TAB_TEXTS),
                    ("在售", ON_SALE_TAB_TEXTS),
                ]
            )
        else:
            search_order.extend(
                [
                    ("在售", ON_SALE_TAB_TEXTS),
                    ("仓库", UP_TAB_TEXTS),
                ]
            )

        card = None
        for label, tab_texts in search_order:
            card, _mark = await _find_product_card(
                page,
                item_id=item_id,
                title=title,
                tab_texts=tab_texts,
            )
            if card:
                used_tab = label
                break

        if not card:
            raise RemoteProductOperationError(f"未在闲鱼卖家后台找到商品 item_id={item_id}")

        button_texts = UP_ACTION_TEXTS if normalized_action == "up" else DOWN_ACTION_TEXTS
        clicked_text = await _click_first_matching_text(card, button_texts)
        if not clicked_text:
            clicked_text = await _click_first_matching_text(page, button_texts)
        if not clicked_text:
            raise RemoteProductOperationError(
                f"已找到商品 item_id={item_id}，但没有找到可点击的“{'/'.join(button_texts)}”按钮"
            )

        await page.wait_for_timeout(1200)
        confirm_text = await _dismiss_confirm_if_needed(page)
        await page.wait_for_timeout(1200)

        verification = await _verify_remote_action(
            page,
            item_id=item_id,
            title=title,
            action=normalized_action,
        )

        result = RemoteProductOperationResult(
            action=normalized_action,
            item_id=item_id,
            source=str(handle.get("source") or "browser"),
            clicked_text=clicked_text,
            verification=verification,
            detail=(
                f"已点击“{clicked_text}”"
                + (f"，并确认“{confirm_text}”" if confirm_text else "")
                + f"，校验结果：{verification}"
            ),
            tab=used_tab,
        )
        logger.info(
            "remote product action success: item_id={} action={} verification={} source={}",
            item_id,
            normalized_action,
            verification,
            result.source,
        )
        return result.to_dict()
    except RemoteProductOperationError:
        raise
    except Exception as exc:
        logger.exception("remote product action failed: item_id={} action={}", item_id, normalized_action)
        raise RemoteProductOperationError(str(exc)) from exc
    finally:
        await _close_browser_handle(handle)
