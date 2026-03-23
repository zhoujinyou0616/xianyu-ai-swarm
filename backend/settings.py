"""Runtime settings for self-hosted deployments."""
from __future__ import annotations

import os
from pathlib import Path
from typing import List

PROJECT_ROOT = Path(__file__).resolve().parents[1]
DATA_DIR = Path(os.getenv("XIANYU_DATA_DIR", str(PROJECT_ROOT / "data"))).expanduser()
DB_PATH = Path(os.getenv("XIANYU_DB_PATH", str(DATA_DIR / "xianyu.db"))).expanduser()
CONFIG_PATH = Path(
    os.getenv("XIANYU_CONFIG_PATH", str(DATA_DIR / "app_config.json"))
).expanduser()
TEMPLATE_PATH = Path(
    os.getenv("XIANYU_TEMPLATE_PATH", str(DATA_DIR / "message_templates.json"))
).expanduser()

JWT_SECRET_KEY = os.getenv("XIANYU_SECRET_KEY", "xianyu-ai-secret-key-2026")
JWT_EXPIRE_SECONDS = int(os.getenv("XIANYU_JWT_EXPIRE_SECONDS", str(7 * 24 * 3600)))
REQUIRE_AUTH = os.getenv("XIANYU_REQUIRE_AUTH", "false").lower() in {"1", "true", "yes", "on"}

BOOTSTRAP_ADMIN_USERNAME = os.getenv("XIANYU_BOOTSTRAP_ADMIN_USERNAME", "").strip()
BOOTSTRAP_ADMIN_PASSWORD = os.getenv("XIANYU_BOOTSTRAP_ADMIN_PASSWORD", "").strip()


def ensure_data_dirs() -> None:
    DATA_DIR.mkdir(parents=True, exist_ok=True)
    DB_PATH.parent.mkdir(parents=True, exist_ok=True)
    CONFIG_PATH.parent.mkdir(parents=True, exist_ok=True)
    TEMPLATE_PATH.parent.mkdir(parents=True, exist_ok=True)


def parse_cors_origins() -> List[str]:
    raw = os.getenv("XIANYU_CORS_ORIGINS", "*").strip()
    if not raw or raw == "*":
        return ["*"]
    return [item.strip() for item in raw.split(",") if item.strip()]

