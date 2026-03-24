"""Skillpack loaders for merchant-facing playbooks."""
from __future__ import annotations

from functools import lru_cache
from pathlib import Path


SKILLPACK_ROOT = Path(__file__).resolve().parent / "profit_shrimp"


@lru_cache(maxsize=16)
def load_profit_shrimp_playbook(name: str) -> str:
    mapping = {
        "reply": "reply-playbook.md",
        "copilot": "copilot-playbook.md",
        "browser": "browser-sop.md",
    }
    filename = mapping.get(name)
    if not filename:
        return ""
    path = SKILLPACK_ROOT / filename
    if not path.exists():
        return ""
    return path.read_text(encoding="utf-8").strip()
