# -*- mode: python ; coding: utf-8 -*-

from pathlib import Path

from PyInstaller.utils.hooks import collect_data_files, collect_submodules


backend_root = Path.cwd()
packaging_root = backend_root / "packaging" / "windows"
icon_path = backend_root / "venv" / "Lib" / "site-packages" / "PyInstaller" / "bootloader" / "images" / "icon-windowed.ico"

datas = collect_data_files("webview")
hiddenimports = collect_submodules("webview")

a = Analysis(
    [str(packaging_root / "admin_panel_entry.py")],
    pathex=[str(backend_root)],
    binaries=[],
    datas=datas,
    hiddenimports=hiddenimports,
    hookspath=[],
    hooksconfig={},
    runtime_hooks=[],
    excludes=[],
    noarchive=False,
)
pyz = PYZ(a.pure)

exe = EXE(
    pyz,
    a.scripts,
    a.binaries,
    a.datas,
    [],
    name="XianyuAdminPanel",
    debug=False,
    bootloader_ignore_signals=False,
    strip=False,
    upx=False,
    console=False,
    icon=str(icon_path),
    onefile=True,
)
