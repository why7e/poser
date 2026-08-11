# -*- mode: python ; coding: utf-8 -*-
"""
PyInstaller spec for the Poser desktop app (--onedir).

Cross-platform: build on macOS to get ``dist/Poser.app``, build on Windows to
get ``dist/Poser/Poser.exe``.

Run with:  python -m PyInstaller --noconfirm Poser.spec
"""

import sys
from pathlib import Path

from PyInstaller.utils.hooks import collect_all, collect_submodules

PROJECT_ROOT = Path(SPECPATH)

datas = []
binaries = []
hiddenimports = []

# mediapipe/opencv/pywebview ship binary graph files, native libs and data
# files that static analysis misses - force-collect everything.
for pkg in ("mediapipe", "cv2", "webview"):
    pkg_datas, pkg_binaries, pkg_hidden = collect_all(pkg)
    datas += pkg_datas
    binaries += pkg_binaries
    hiddenimports += pkg_hidden

# uvicorn (loop/protocol impls) and pynput (per-OS backends) import submodules
# dynamically by name.
hiddenimports += collect_submodules("uvicorn")
hiddenimports += collect_submodules("pynput")
# pywebview's bundled HTTP server dependency.
hiddenimports += ["bottle"]

# On Windows, pywebview's EdgeChromium backend loads .NET via pythonnet (clr),
# which static analysis misses. No-op elsewhere.
if sys.platform == "win32":
    hiddenimports += ["clr"]
    try:
        pn_datas, pn_binaries, pn_hidden = collect_all("pythonnet")
        datas += pn_datas
        binaries += pn_binaries
        hiddenimports += pn_hidden
    except Exception:
        pass

# App resources: the built frontend and the default (FULL) pose model. Sources
# are absolute so the build works regardless of the current directory.
datas += [
    (str(PROJECT_ROOT / "frontend" / "dist"), "frontend/dist"),
    (str(PROJECT_ROOT / "models" / "pose_landmarker_full.task"), "models"),
]

# Platform-specific application icon.
if sys.platform == "darwin":
    APP_ICON = str(PROJECT_ROOT / "assets" / "poser-icon.icns")
elif sys.platform == "win32":
    APP_ICON = str(PROJECT_ROOT / "assets" / "poser-icon.ico")
else:
    APP_ICON = None

a = Analysis(
    [str(PROJECT_ROOT / "run_app.py")],
    pathex=[str(PROJECT_ROOT)],
    binaries=binaries,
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
    name="Poser",
    debug=False,
    bootloader_ignore_signals=False,
    strip=False,
    upx=False,
    console=False,
    disable_windowed_traceback=False,
    argv_emulation=False,
    target_arch=None,
    codesign_identity=None,
    entitlements_file=None,
    icon=APP_ICON,
)

coll = COLLECT(
    exe,
    a.binaries,
    a.datas,
    strip=False,
    upx=False,
    upx_exclude=[],
    name="Poser",
)

# macOS: wrap the onedir output in a .app bundle and declare the camera-usage
# string so the OS can prompt for webcam access.
if sys.platform == "darwin":
    app = BUNDLE(
        coll,
        name="Poser.app",
        icon=APP_ICON,
        bundle_identifier="com.h15a.poser",
        info_plist={
            "NSCameraUsageDescription": "Poser uses your camera to turn body poses into digital input.",
            "NSHighResolutionCapable": True,
            "LSApplicationCategoryType": "public.app-category.healthcare-fitness",
        },
    )