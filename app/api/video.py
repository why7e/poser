"""Live video stream and runtime utility routes."""

from __future__ import annotations

import os
import signal
from typing import Any

from fastapi import APIRouter, BackgroundTasks
from fastapi.responses import StreamingResponse

from ..domain.landmarks import PoseLandmark


class _ServerProxy:
    def __getattr__(self, name: str) -> Any:
        """Resolve a backend attribute lazily to avoid circular imports.

        Args:
            name: Resource name (str).

        Returns:
            Any.

        """
        from . import server as backend

        return getattr(backend, name)


server = _ServerProxy()

router = APIRouter()


@router.get("/video")
def video_feed() -> StreamingResponse:
    """Stream the current camera frames as an MJPEG HTTP response.

    Returns:
        StreamingResponse.

    """
    return StreamingResponse(
        server._generate_mjpeg(),
        media_type="multipart/x-mixed-replace; boundary=frame",
    )


@router.post("/mirror")
def toggle_mirror() -> dict[str, bool]:
    """Toggle mirror.

    Returns:
        dict[str, bool].

    """
    server.config.mirror = not server.config.mirror
    return {"mirror": server.config.mirror}


@router.get("/status")
def get_status() -> dict[str, Any]:
    """Return status.

    Returns:
        dict[str, Any].

    """
    fps = (
        len(server.frame_times) / sum(server.frame_times) if server.frame_times else 0.0
    )
    with server.session.lock:
        total_hits = server.session.stats.total_hits
        target_hits = dict(server.session.stats.target_hits)
    return {
        "fps": round(fps, 1),
        "mirror": server.config.mirror,
        "selected_patient_id": server.selected_patient_id,
        "session_active": server.session.active,
        "persistence_error": server.persistence_error,
        "session_total_hits": total_hits,
        "session_target_hits": target_hits,
    }


@router.post("/quit")
def quit_app(background_tasks: BackgroundTasks) -> dict[str, str]:
    """Release held input and schedules process termination after returning an acknowledgement.

    Args:
        background_tasks: Background tasks (BackgroundTasks).

    Returns:
        dict[str, str].

    """
    server.controller.release_all()
    background_tasks.add_task(os.kill, os.getpid(), signal.SIGTERM)
    return {"status": "ok", "message": "Application shutting down."}


_LANDMARK_GROUPS = {
    PoseLandmark.LEFT_SHOULDER: "left_upper",
    PoseLandmark.LEFT_ELBOW: "left_upper",
    PoseLandmark.LEFT_WRIST: "left_upper",
    PoseLandmark.RIGHT_SHOULDER: "right_upper",
    PoseLandmark.RIGHT_ELBOW: "right_upper",
    PoseLandmark.RIGHT_WRIST: "right_upper",
    PoseLandmark.LEFT_HIP: "left_lower",
    PoseLandmark.LEFT_KNEE: "left_lower",
    PoseLandmark.LEFT_ANKLE: "left_lower",
    PoseLandmark.LEFT_HEEL: "left_lower",
    PoseLandmark.LEFT_FOOT_INDEX: "left_lower",
    PoseLandmark.RIGHT_HIP: "right_lower",
    PoseLandmark.RIGHT_KNEE: "right_lower",
    PoseLandmark.RIGHT_ANKLE: "right_lower",
    PoseLandmark.RIGHT_HEEL: "right_lower",
    PoseLandmark.RIGHT_FOOT_INDEX: "right_lower",
}


@router.get("/landmarks")
def list_landmarks() -> dict[str, Any]:
    """List landmarks.

    Returns:
        dict[str, Any].

    """
    return {
        "landmarks": [
            {
                "id": int(landmark),
                "name": landmark.name,
                "label": landmark.name.replace("_", " ").title(),
                "group": _LANDMARK_GROUPS[landmark],
            }
            for landmark in PoseLandmark
            if landmark in _LANDMARK_GROUPS
        ]
    }
