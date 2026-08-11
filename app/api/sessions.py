"""Active-patient selection and pose-session routes."""

from __future__ import annotations

import asyncio
import logging
from typing import Any

from fastapi import APIRouter, HTTPException
from fastapi.responses import FileResponse
from pydantic import BaseModel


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


class PatientSelection(BaseModel):
    patient_id: str


class SessionStart(BaseModel):
    patient_id: str | None = None


router = APIRouter()
logger = logging.getLogger(__name__)


@router.post("/patient/select")
def select_patient_body(data: PatientSelection) -> dict[str, Any]:
    """Select the requested active patient and return their serialised settings.

    Args:
        data: Validated or serialized input data (PatientSelection).

    Returns:
        dict[str, Any].

    """
    try:
        patient = server._select_active_patient(data.patient_id)
    except ValueError as exc:
        raise HTTPException(status_code=404, detail=str(exc)) from exc
    return {
        "selected_patient_id": patient.patient_id,
        "patient": server._patient_settings(patient),
    }


@router.post("/session/start")
async def start_session(
    data: SessionStart | None = None,
) -> dict[str, Any]:
    """Start session.

    Args:
        data: Validated or serialized input data (SessionStart | None).

    Returns:
        dict[str, Any].

    """
    if data is not None and data.patient_id is not None:
        try:
            server._select_active_patient(data.patient_id)
        except ValueError as exc:
            raise HTTPException(status_code=404, detail=str(exc)) from exc
    patient = server._active_patient_or_409()

    stats = server.session.start(
        patient.patient_id,
        matcher=server.matcher,
        controller=server.controller,
        sequencer=server.sequencer,
    )
    return {"started": True, "patient_id": patient.patient_id, "stats": stats}


@router.post("/session/end")
async def end_session() -> dict[str, Any]:
    """End session.

    Returns:
        dict[str, Any].

    """
    stats = server.session.end(
        matcher=server.matcher,
        controller=server.controller,
        sequencer=server.sequencer,
    )
    try:
        server.session.latest_report = await asyncio.to_thread(
            server._generate_session_report
        )
    except Exception:
        logger.exception("Failed to generate session report")
        server.session.latest_report = None

    return {
        "started": False,
        "patient_id": server.selected_patient_id,
        "stats": stats,
        "download_url": (
            "/session/stats/download"
            if server.session.latest_report is not None
            else None
        ),
    }


@router.get("/session/stats")
def get_session_stats() -> dict[str, Any]:
    """Return session stats.

    Returns:
        dict[str, Any].

    """
    return server.session.stats_dict()


@router.get("/session/stats/download")
def download_session_stats() -> FileResponse:
    """Download session stats.

    Returns:
        FileResponse.

    """
    report = server.session.latest_report
    if report is None or not report.exists():
        raise HTTPException(status_code=404, detail="No session report is available.")
    return FileResponse(
        path=report,
        filename=report.name,
        media_type=(
            "application/vnd.openxmlformats-officedocument.spreadsheetml.sheet"
        ),
    )


@router.get("/match")
def get_match() -> dict[str, Any]:
    """Return match.

    Returns:
        dict[str, Any].

    """
    return server.session.match_payload(server.selected_patient_id)
