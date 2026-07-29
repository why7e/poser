"""
Top-level entry point for the packaged executable.

PyInstaller analyses and launches this script (see ``Poser.spec``).
"""

from __future__ import annotations

from app.desktop import main

if __name__ == "__main__":
    main()
