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
ADMIN_PANEL_EXE_NAME = "XianyuAdminPanel.exe"
SHORTCUT_NAME = "咸鱼 AI 客服管理后台.lnk"
PACKAGE_ZIP_CANDIDATES = (
    "XianyuAICustomerService-Package.zip",
    "service_package.zip",
)


def message_box(text: str, title: str, icon: int) -> None:
    ctypes.windll.user32.MessageBoxW(None, text, title, icon)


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
    raise FileNotFoundError(f"未找到安装资源包。已检查: {searched}")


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


def create_shortcut(shortcut_path: Path, target_path: Path, working_directory: Path) -> None:
    shortcut_path.parent.mkdir(parents=True, exist_ok=True)
    powershell = shutil.which("powershell") or "powershell"
    script = """
param(
    [string]$ShortcutPath,
    [string]$TargetPath,
    [string]$WorkingDirectory
)

$shell = New-Object -ComObject WScript.Shell
$shortcut = $shell.CreateShortcut($ShortcutPath)
$shortcut.TargetPath = $TargetPath
$shortcut.WorkingDirectory = $WorkingDirectory
$shortcut.IconLocation = $TargetPath
$shortcut.Description = '咸鱼 AI 客服管理后台'
$shortcut.Save()
"""
    with tempfile.NamedTemporaryFile("w", suffix=".ps1", delete=False, encoding="utf-8") as handle:
        handle.write(script)
        script_path = Path(handle.name)
    try:
        subprocess.run(
            [
                powershell,
                "-NoProfile",
                "-ExecutionPolicy",
                "Bypass",
                "-File",
                str(script_path),
                str(shortcut_path),
                str(target_path),
                str(working_directory),
            ],
            check=True,
            creationflags=getattr(subprocess, "CREATE_NO_WINDOW", 0),
        )
    finally:
        script_path.unlink(missing_ok=True)


def create_shortcuts(install_dir: Path) -> None:
    launcher = install_dir / ADMIN_PANEL_EXE_NAME
    if not launcher.exists():
        raise FileNotFoundError(f"管理后台启动器不存在: {launcher}")

    public_desktop = Path(os.environ.get("PUBLIC", r"C:\Users\Public")) / "Desktop"
    start_menu = (
        Path(os.environ.get("ProgramData", r"C:\ProgramData"))
        / "Microsoft"
        / "Windows"
        / "Start Menu"
        / "Programs"
        / "咸鱼 AI 客服"
    )

    create_shortcut(public_desktop / SHORTCUT_NAME, launcher, install_dir)
    create_shortcut(start_menu / SHORTCUT_NAME, launcher, install_dir)


def install(
    install_dir: Path,
    *,
    skip_service_install: bool = False,
    skip_shortcuts: bool = False,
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

    if not skip_shortcuts:
        create_shortcuts(install_dir)


def parse_args() -> argparse.Namespace:
    default_dir = Path(os.environ.get("ProgramFiles", r"C:\Program Files")) / "XianyuAICustomerService"
    parser = argparse.ArgumentParser(description=PRODUCT_NAME)
    parser.add_argument("--install-dir", default=str(default_dir))
    parser.add_argument("--skip-service-install", action="store_true")
    parser.add_argument("--skip-shortcuts", action="store_true")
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
            skip_shortcuts=args.skip_shortcuts,
            package_zip=package_zip,
        )
        success_message = (
            f"安装完成。\n\n安装目录：{install_dir}\n"
            f"{'已跳过服务注册，可用于测试安装路径。' if args.skip_service_install else '服务已安装并尝试启动。'}\n"
            f"{'已跳过快捷方式创建。' if args.skip_shortcuts else '桌面和开始菜单已创建管理后台快捷方式。'}"
        )
        if args.silent:
            print(success_message)
        else:
            message_box(success_message, PRODUCT_NAME, 0x40)
        return 0
    except Exception as exc:  # pragma: no cover - installer path
        if args.silent:
            print(f"安装失败：{exc}")
        else:
            message_box(f"安装失败：{exc}", PRODUCT_NAME, 0x10)
        return 1


if __name__ == "__main__":
    raise SystemExit(main())
