# -*- mode: python ; coding: utf-8 -*-

from pathlib import Path

from PyInstaller.utils.hooks import collect_data_files, collect_submodules


backend_root = Path.cwd()
packaging_root = backend_root / "packaging" / "windows"

datas = collect_data_files("xianyu_bridge")
datas += collect_data_files("openziti")
datas += [
    (str(backend_root / "static"), "static"),
]

hiddenimports = (
    collect_submodules("xianyu_bridge")
    + collect_submodules("uvicorn")
    + collect_submodules("openziti")
    + [
        "uvicorn.logging",
        "uvicorn.loops.auto",
        "uvicorn.protocols.http.auto",
        "uvicorn.protocols.websockets.auto",
        "uvicorn.lifespan.on",
        "websockets.legacy.client",
        "websockets.legacy.server",
        "sqlalchemy.dialects.sqlite",
    ]
)

a = Analysis(
    [str(packaging_root / "service_entry.py")],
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
    [],
    exclude_binaries=True,
    name="XianyuBridgeBackend",
    debug=False,
    bootloader_ignore_signals=False,
    strip=False,
    upx=False,
    console=True,
)

coll = COLLECT(
    exe,
    a.binaries,
    a.datas,
    strip=False,
    upx=False,
    upx_exclude=[],
    name="XianyuBridgeBackend",
)
