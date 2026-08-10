"""Resolve filesystem locations in development and frozen builds.

These paths behave correctly when the app is frozen by PyInstaller.

Two kinds of location:

* :func:`resource_dir` - root for **read-only** assets bundled with the app
  (the built frontend, the pose model). When frozen these live in the temporary
  directory PyInstaller unpacks to (``sys._MEIPASS``); in development they are
  the project tree.
* :func:`user_data_path` - root for **writable** data the app produces at runtime
  (the pose library and captured pose images). A frozen app may be installed in a
  read-only location, so this points at a per-user data directory instead.
"""

from __future__ import annotations

import sys
from pathlib import Path

from platformdirs import user_data_dir

#: Human-facing application name, also used for the per-user data directory.
APP_NAME = "Poser"

#: Project root when running from source (one level above this package).
_PROJECT_ROOT = Path(__file__).resolve().parent.parent


def _is_frozen() -> bool:
    """Return whether the process is a PyInstaller-built executable.

    Returns:
        bool.

    """
    return getattr(sys, "frozen", False)


def resource_dir() -> Path:
    """Directory holding read-only bundled assets (frontend build, model file).

    Frozen: ``sys._MEIPASS`` (PyInstaller's unpack dir). Dev: the project root.

    Returns:
        Path.

    """
    if _is_frozen():
        return Path(sys._MEIPASS)  # type: ignore[attr-defined]
    return _PROJECT_ROOT


def user_data_path() -> Path:
    r"""Return the writable per-user directory for the pose library and images.

    Frozen: an OS-appropriate app-data dir (e.g. ``~/Library/Application
    Support/Poser`` on macOS, ``%LOCALAPPDATA%\\Poser`` on Windows). Dev: the
    project root, so ``python -m app`` keeps reading/writing ``poses.json`` and
    ``data/`` exactly where it always has. The directory is created if missing.

    Returns:
        Path.

    """
    if _is_frozen():
        path = Path(user_data_dir(APP_NAME, appauthor=False))
    else:
        path = _PROJECT_ROOT
    path.mkdir(parents=True, exist_ok=True)
    return path
