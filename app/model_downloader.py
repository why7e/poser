"""
Loads MediaPipe pose estimation model. Download if not available (on first run)
"""

from __future__ import annotations

import urllib.request
from pathlib import Path

from .config import ModelConfig, ModelVariant, APP_NAME

_BASE = "https://storage.googleapis.com/mediapipe-models/pose_landmarker"
_MODEL_URLS: dict[ModelVariant, str] = {
    ModelVariant.LITE: f"{_BASE}/pose_landmarker_lite/float16/latest/pose_landmarker_lite.task",
    ModelVariant.FULL: f"{_BASE}/pose_landmarker_full/float16/latest/pose_landmarker_full.task",
    ModelVariant.HEAVY: f"{_BASE}/pose_landmarker_heavy/float16/latest/pose_landmarker_heavy.task",
}


def ensure_model(config: ModelConfig) -> Path:
    """Return the local path to the model file, downloading it if missing."""
    path = config.resolve_path()
    if path.exists() and path.stat().st_size > 0:
        return path

    url = _MODEL_URLS[config.variant]
    path.parent.mkdir(parents=True, exist_ok=True)
    print(f"Downloading {config.variant.value} pose model ->\n  {url}")

    tmp = path.with_suffix(path.suffix + ".part")
    try:
        urllib.request.urlretrieve(url, tmp)
        tmp.replace(path)
    except Exception:
        tmp.unlink(missing_ok=True)
        raise
    print(f"[{APP_NAME}] Saved model to {path}")
    return path
