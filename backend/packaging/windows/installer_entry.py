"""Single-file Windows installer for the packaged Xianyu backend service."""

from __future__ import annotations

import argparse
import base64
import ctypes
import os
import secrets
import shutil
import subprocess
import sys
import tempfile
import zipfile
from pathlib import Path


PRODUCT_NAME = "Xianyu AI Customer Service"
SERVICE_EXE_NAME = "XianyuAICustomerService.exe"
PACKAGE_ZIP_CANDIDATES = (
    "XianyuAICustomerService-Package.zip",
    "service_package.zip",
)


def message_box(text: str, title: str, icon: int) -> None:
    ctypes.windll.user32.MessageBoxW(None, text, title, icon)


def resource_path(name: str) -> Path:
    base = Path(getattr(sys, "_MEIPASS", Path(__file__).resolve().parent))
    return base / name


def resolve_package_zip(explicit_path: Path | None = None) -> Path:
    if explicit_path:
        return explicit_path

    bundle_root = Path(getattr(sys, "_MEIPASS", Path(__file__).resolve().parent))
    for candidate in PACKAGE_ZIP_CANDIDATES:
        path = bundle_root / candidate
        if path.exists():
            return path

    bundled_zips = sorted(bundle_root.glob("*.zip"))
    if len(bundled_zips) == 1:
        return bundled_zips[0]

    searched = ", ".join(str(bundle_root / name) for name in PACKAGE_ZIP_CANDIDATES)
    raise FileNotFoundError(
        f"未找到安装资源包。已检查: {searched}"
    )


def generate_bridge_secret() -> str:
    return base64.urlsafe_b64encode(secrets.token_bytes(48)).decode().rstrip("=")


def generate_fernet_key() -> str:
    return base64.urlsafe_b64encode(secrets.token_bytes(32)).decode()


def ensure_env(app_dir: Path) -> None:
    env_path = app_dir / ".env"
    if env_path.exists():
        return

    template_path = app_dir / ".env.example"
    if not template_path.exists():
        return

    content = template_path.read_text(encoding="utf-8")
    lines: list[str] = []
    for raw_line in content.splitlines():
        if raw_line.startswith("XIANYU_BRIDGE_SECRET="):
            lines.append(f"XIANYU_BRIDGE_SECRET={generate_bridge_secret()}")
        elif raw_line.startswith("XIANYU_ENCRYPTION_KEY="):
            lines.append(f"XIANYU_ENCRYPTION_KEY={generate_fernet_key()}")
        else:
            lines.append(raw_line)
    env_path.write_text("\n".join(lines) + "\n", encoding="utf-8")


def copy_package(source_dir: Path, install_dir: Path) -> None:
    install_dir.mkdir(parents=True, exist_ok=True)
    for item in source_dir.iterdir():
        target = install_dir / item.name
        if item.is_dir():
            shutil.copytree(item, target, dirs_exist_ok=True)
        else:
            shutil.copy2(item, target)


def run_service_command(service_exe: Path, command: str, check: bool = False) -> None:
    result = subprocess.run(
        [str(service_exe), command],
        cwd=str(service_exe.parent),
        capture_output=True,
        text=True,
        creationflags=getattr(subprocess, "CREATE_NO_WINDOW", 0),
    )
    if check and result.returncode != 0:
        raise RuntimeError(
            f"Service command failed: {command}\nstdout:\n{result.stdout}\nstderr:\n{result.stderr}"
        )


def install(
    install_dir: Path,
    *,
    skip_service_install: bool = False,
    package_zip: Path | None = None,
) -> None:
    service_exe = install_dir / SERVICE_EXE_NAME

    if service_exe.exists() and not skip_service_install:
        run_service_command(service_exe, "stop")
        run_service_command(service_exe, "uninstall")

    with tempfile.TemporaryDirectory(prefix="xianyu_service_install_") as temp_dir:
        temp_path = Path(temp_dir)
        package_source = resolve_package_zip(package_zip)
        with zipfile.ZipFile(package_source, "r") as archive:
            archive.extractall(temp_path)

        copy_package(temp_path, install_dir)

    app_dir = install_dir / "app"
    (app_dir / "data").mkdir(parents=True, exist_ok=True)
    (app_dir / "logs").mkdir(parents=True, exist_ok=True)
    ensure_env(app_dir)

    if not skip_service_install:
        run_service_command(service_exe, "install", check=True)
        run_service_command(service_exe, "start", check=True)


def parse_args() -> argparse.Namespace:
    default_dir = Path(os.environ.get("ProgramFiles", r"C:\Program Files")) / "XianyuAICustomerService"
    parser = argparse.ArgumentParser(description=PRODUCT_NAME)
    parser.add_argument("--install-dir", default=str(default_dir))
    parser.add_argument("--skip-service-install", action="store_true")
    parser.add_argument("--silent", action="store_true")
    parser.add_argument("--package-zip", default="")
    return parser.parse_args()


def main() -> int:
    args = parse_args()
    install_dir = Path(args.install_dir)
    package_zip = Path(args.package_zip).resolve() if args.package_zip else None
    try:
        install(
            install_dir,
            skip_service_install=args.skip_service_install,
            package_zip=package_zip,
        )
        success_message = (
            f"安装完成。\n\n安装目录：{install_dir}\n"
            f"{'已跳过服务注册，可用于测试安装路径。' if args.skip_service_install else '管理后台：http://127.0.0.1:13000/'}"
        )
        if args.silent:
            print(success_message)
        else:
            message_box(
                success_message,
                PRODUCT_NAME,
                0x40,
            )
        return 0
    except Exception as exc:  # pragma: no cover - installer path
        if args.silent:
            print(f"安装失败：{exc}")
        else:
            message_box(
                f"安装失败：{exc}",
                PRODUCT_NAME,
                0x10,
            )
        return 1


if __name__ == "__main__":
    raise SystemExit(main())
