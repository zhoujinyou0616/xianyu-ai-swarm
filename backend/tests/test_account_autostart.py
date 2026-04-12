from __future__ import annotations

import asyncio

from xianyu_bridge.db import Account
from xianyu_bridge.http_api import _request_account_start


class DummyAccountManager:
    def __init__(self, *, fail: bool = False) -> None:
        self.fail = fail
        self.calls: list[dict[str, str]] = []
        self._last_errors: dict[str, str] = {}

    async def start_account(
        self,
        *,
        account_id: str,
        raw_cookie: str,
        xianyu_id: str,
        nickname: str,
    ) -> None:
        if self.fail:
            raise RuntimeError("boom")
        self.calls.append(
            {
                "account_id": account_id,
                "raw_cookie": raw_cookie,
                "xianyu_id": xianyu_id,
                "nickname": nickname,
            }
        )


def _build_account() -> Account:
    account = Account(
        id="account-1",
        xianyu_id="734100362",
        nickname="金富wealthy",
        status="active",
        auto_mode="auto",
        negotiation_strategy="strict",
    )
    account.set_raw_cookie("a=1; b=2")
    return account


def test_request_account_start_schedules_manager_call() -> None:
    account = _build_account()
    manager = DummyAccountManager()

    async def scenario() -> None:
        _request_account_start(manager, account)
        for _ in range(20):
            if manager.calls:
                return
            await asyncio.sleep(0.01)
        raise AssertionError("scheduled start_account call did not run")

    asyncio.run(scenario())

    assert manager.calls == [
        {
            "account_id": "account-1",
            "raw_cookie": "a=1; b=2",
            "xianyu_id": "734100362",
            "nickname": "金富wealthy",
        }
    ]


def test_request_account_start_records_failure() -> None:
    account = _build_account()
    manager = DummyAccountManager(fail=True)

    async def scenario() -> None:
        _request_account_start(manager, account)
        for _ in range(20):
            if manager._last_errors:
                return
            await asyncio.sleep(0.01)
        raise AssertionError("scheduled start_account failure was not recorded")

    asyncio.run(scenario())

    assert manager._last_errors == {"account-1": "boom"}
