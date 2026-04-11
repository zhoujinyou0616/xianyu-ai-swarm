# -*- mode: python ; coding: utf-8 -*-

from pathlib import Path


backend_root = Path.cwd()
packaging_root = backend_root / "packaging" / "windows"
workspace_root = backend_root.parent
package_zip = workspace_root / "artifacts" / "windows-service" / "XianyuAICustomerService-Package.zip"

a = Analysis(
    [str(packaging_root / "installer_entry.py")],
    pathex=[str(backend_root)],
    binaries=[],
    datas=[(str(package_zip), ".")],
    hiddenimports=[],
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
    name="XianyuAICustomerService-Installer",
    debug=False,
    bootloader_ignore_signals=False,
    strip=False,
    upx=False,
    console=False,
    uac_admin=True,
    onefile=True,
)
