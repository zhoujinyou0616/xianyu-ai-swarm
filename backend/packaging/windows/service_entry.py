"""PyInstaller entrypoint for the Windows service backend package."""

from __future__ import annotations

import asyncio
import os
import sys
from pathlib import Path

from xianyu_bridge.main import main


def _ensure_working_directory() -> None:
    """When packaged, keep relative data/log paths anchored to the exe directory."""
    if getattr(sys, "frozen", False):
        os.chdir(Path(sys.executable).resolve().parent)


if __name__ == "__main__":
    _ensure_working_directory()
    try:
        asyncio.run(main())
    except KeyboardInterrupt:
        pass
