#!/usr/bin/env bash
#
# Build the Poser desktop app on macOS/Linux.
# Produces dist/Poser.app (macOS) or dist/Poser/ (Linux).
#
# Prereqs: an activated Python env with the runtime + build deps installed:
#   pip install -r requirements.txt -r requirements-build.txt
# and Node/npm on PATH. The pose model must exist at
# models/pose_landmarker_full.task (run `python -m app` once to download it).
set -euo pipefail
cd "$(dirname "$0")"

echo "==> Building frontend"
( cd frontend && npm ci && npm run build )

echo "==> Bundling with PyInstaller"
python -m PyInstaller --noconfirm Poser.spec

echo "==> Done. Output in ./dist"
