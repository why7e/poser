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
excludes = []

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

# On Windows, use pywebview's Qt backend instead of EdgeChromium/WinForms.
# EdgeChromium goes through pythonnet and has failed to load Python.Runtime.dll
# in frozen GitHub Actions artifacts on user machines.
if sys.platform == "win32":
    excludes += ["clr", "pythonnet"]
    qt_datas, qt_binaries, qt_hidden = collect_all("PySide6")
    datas += qt_datas
    binaries += qt_binaries
    hiddenimports += qt_hidden

# App resources: the built frontend and the default (FULL) pose model. Sources
# are absolute so the build works regardless of the current directory.
datas += [
    (str(PROJECT_ROOT / "frontend" / "dist"), "frontend/dist"),
    (str(PROJECT_ROOT / "models" / "pose_landmarker_full.task"), "models"),
]

a = Analysis(
    [str(PROJECT_ROOT / "run_app.py")],
    pathex=[str(PROJECT_ROOT)],
    binaries=binaries,
    datas=datas,
    hiddenimports=hiddenimports,
    hookspath=[],
    hooksconfig={},
    runtime_hooks=[],
    excludes=excludes,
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
        icon=None,
        bundle_identifier="com.h15a.poser",
        info_plist={
            "NSCameraUsageDescription": "Poser uses your camera to turn body poses into digital input.",
            "NSHighResolutionCapable": True,
            "LSApplicationCategoryType": "public.app-category.healthcare-fitness",
        },
    )
