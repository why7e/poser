"""Track pose-session repetitions and export them to Excel."""

from __future__ import annotations

from collections import defaultdict
from dataclasses import dataclass
from datetime import datetime
from pathlib import Path
from typing import Any

from openpyxl import Workbook
from openpyxl.styles import Alignment, Font, PatternFill
from copy import deepcopy


@dataclass(slots=True)
class SessionHit:
    """One completed target-pose repetition."""

    exercise_name: str
    pose_name: str
    hit_number: int
    timestamp: datetime
    score: float
    mean_error_deg: float
    max_error_deg: float


class SessionStats:
    """Statistics for the current or most recently completed session."""

    def __init__(self) -> None:
        # Session metadata
        """Initialize the instance from the supplied dependencies and settings.

        Returns:
            None.

        """
        self.patient_id: str | None = None
        self.started_at: datetime | None = None
        self.ended_at: datetime | None = None

        self.target_hits: dict[str, int] = defaultdict(int)
        self.hit_records: list[SessionHit] = []

    @property
    def total_hits(self) -> int:
        """Return the total number of completed repetitions.

        Returns:
            int.

        """
        return len(self.hit_records)

    def start(self, patient_id: str) -> None:
        """Start a new session and clear the previous session's data.

        Args:
            patient_id: Patient identifier (str).

        Returns:
            None.

        """
        self.patient_id = patient_id
        self.started_at = datetime.now()
        self.ended_at = None
        self.target_hits.clear()
        self.hit_records.clear()

    def end(self) -> None:
        """Mark the current session as finished.

        Returns:
            None.

        """
        if self.started_at is not None and self.ended_at is None:
            self.ended_at = datetime.now()

    def record(self, match: Any) -> int:
        """Record one completed target-pose repetition.

        The PoseSequencer should call this only when decision.tap is produced.

        Returns the repetition count for the matching exercise.

        Args:
            match: Match (Any).

        Returns:
            int.

        """
        if self.started_at is None:
            return 0

        if match is None:
            return 0

        exercise_name = getattr(match, "exercise_name", None)
        pose_name = getattr(match, "name", None)
        pose_type = getattr(match, "pose_type", None)

        if not exercise_name:
            return 0

        # Only target poses count as completed repetitions
        if pose_type not in {None, "target"}:
            return 0

        # Update the repetition count for this exercise
        self.target_hits[exercise_name] += 1
        hit_number = self.target_hits[exercise_name]

        # Store detailed statistics for this completed repetition
        self.hit_records.append(
            SessionHit(
                exercise_name=exercise_name,
                pose_name=pose_name or exercise_name,
                hit_number=hit_number,
                timestamp=datetime.now(),
                score=self._safe_float(getattr(match, "score", 0.0)),
                mean_error_deg=self._safe_float(getattr(match, "mean_error_deg", 0.0)),
                max_error_deg=self._safe_float(getattr(match, "max_error_deg", 0.0)),
            )
        )

        return hit_number

    def to_dict(self) -> dict[str, Any]:
        """Return JSON-compatible session data.

        Returns:
            dict[str, Any].

        """
        duration_seconds: float | None = None

        if self.started_at is not None:
            effective_end = self.ended_at or datetime.now()
            duration_seconds = (effective_end - self.started_at).total_seconds()

        return {
            "patient_id": self.patient_id,
            "started_at": (
                self.started_at.isoformat() if self.started_at is not None else None
            ),
            "ended_at": (
                self.ended_at.isoformat() if self.ended_at is not None else None
            ),
            "duration_seconds": (
                round(duration_seconds, 2) if duration_seconds is not None else None
            ),
            "total_hits": self.total_hits,
            "target_hits": dict(self.target_hits),
            "hits": [
                {
                    "exercise_name": hit.exercise_name,
                    "pose_name": hit.pose_name,
                    "hit_number": hit.hit_number,
                    "timestamp": hit.timestamp.isoformat(),
                    "score": hit.score,
                    "mean_error_deg": hit.mean_error_deg,
                    "max_error_deg": hit.max_error_deg,
                }
                for hit in self.hit_records
            ],
        }

    def export_excel(
        self,
        output_path: str | Path,
        *,
        patient: Any | None = None,
    ) -> Path:
        """Export the session statistics to an Excel workbook.

        Args:
            output_path: Destination filesystem path (str | Path).
            patient: Patient being processed (Any | None).

        Returns:
            Path.

        """
        if self.started_at is None:
            raise ValueError("No session statistics are available.")

        output_path = Path(output_path)
        output_path.parent.mkdir(parents=True, exist_ok=True)

        effective_end = self.ended_at or datetime.now()
        session_duration = effective_end - self.started_at

        workbook = Workbook()

        header_fill = PatternFill(
            fill_type="solid",
            fgColor="FFD966",
        )

        self._create_summary_sheet(
            workbook=workbook,
            patient=patient,
            effective_end=effective_end,
            session_duration=session_duration,
            header_fill=header_fill,
        )

        self._create_detail_sheet(
            workbook=workbook,
            header_fill=header_fill,
        )

        workbook.save(output_path)
        return output_path

    def _create_summary_sheet(
        self,
        *,
        workbook: Workbook,
        patient: Any | None,
        effective_end: datetime,
        session_duration: Any,
        header_fill: PatternFill,
    ) -> None:
        """Create summary sheet.

        Args:
            workbook: Workbook (Workbook).
            patient: Patient being processed (Any | None).
            effective_end: Effective end (datetime).
            session_duration: Session duration (Any).
            header_fill: Header fill (PatternFill).

        Returns:
            None.

        """
        sheet = workbook.active
        sheet.title = "Session Summary"

        sheet.append(["Pose Session Report"])
        sheet.append([])
        sheet.append(["Patient ID", self.patient_id])

        if patient is not None:
            sheet.append(
                [
                    "Patient name",
                    getattr(patient, "full_name", ""),
                ]
            )
            sheet.append(
                [
                    "MRN",
                    getattr(patient, "mrn", ""),
                ]
            )
            sheet.append(
                [
                    "Rehabilitation type",
                    getattr(patient, "rehabilitation_type", ""),
                ]
            )

        sheet.append(["Session started", self.started_at])
        sheet.append(["Session ended", effective_end])
        sheet.append(["Session duration", session_duration])
        sheet.append(["Total repetitions", self.total_hits])
        sheet.append([])

        sheet.append(["Exercise", "Completed repetitions"])
        summary_header_row = sheet.max_row

        for exercise_name, count in sorted(self.target_hits.items()):
            sheet.append([exercise_name, count])
        ### Sheet Formatting ###

        # The cell that contains "Pose Session Report"
        sheet["A1"].font = Font(
            size=16,
            bold=True,
        )

        # The row containing Exercise | Completed repetitions
        for cell in sheet[summary_header_row]:
            cell.font = Font(bold=True)
            cell.fill = header_fill
            cell.alignment = Alignment(horizontal="center")

        for row_number in range(1, sheet.max_row + 1):
            label = sheet.cell(
                row=row_number,
                column=1,
            ).value

            value_cell = sheet.cell(
                row=row_number,
                column=2,
            )
            # Format date/time cells
            if label in {
                "Session started",
                "Session ended",
            }:
                value_cell.number_format = "dd/mm/yyyy hh:mm:ss"
            # Format duration
            if label == "Session duration":
                value_cell.number_format = "[h]:mm:ss"
        # Set column widths
        sheet.column_dimensions["A"].width = 28
        sheet.column_dimensions["B"].width = 26

    def _create_detail_sheet(
        self,
        *,
        workbook: Workbook,
        header_fill: PatternFill,
    ) -> None:
        """Create detail sheet.

        Args:
            workbook: Workbook (Workbook).
            header_fill: Header fill (PatternFill).

        Returns:
            None.

        """
        sheet = workbook.create_sheet("Repetition Details")

        headers = [
            "Exercise",
            "Target pose",
            "Repetition",
            "Timestamp",
            "Score",
            "Mean error (degrees)",
            "Maximum error (degrees)",
        ]

        sheet.append(headers)

        for hit in self.hit_records:
            sheet.append(
                [
                    hit.exercise_name,
                    hit.pose_name,
                    hit.hit_number,
                    hit.timestamp,
                    hit.score,
                    hit.mean_error_deg,
                    hit.max_error_deg,
                ]
            )

        # Header row style
        for cell in sheet[1]:
            cell.font = Font(bold=True)
            cell.fill = header_fill
            cell.alignment = Alignment(horizontal="center")

        for row_number in range(
            2,
            sheet.max_row + 1,
        ):
            sheet.cell(
                row=row_number,
                column=4,
            ).number_format = "dd/mm/yyyy hh:mm:ss"

            sheet.cell(
                row=row_number,
                column=5,
            ).number_format = "0.00%"

            sheet.cell(
                row=row_number,
                column=6,
            ).number_format = "0.00"

            sheet.cell(
                row=row_number,
                column=7,
            ).number_format = "0.00"

        widths = {
            "A": 28,
            "B": 38,
            "C": 14,
            "D": 22,
            "E": 12,
            "F": 22,
            "G": 25,
        }

        for column, width in widths.items():
            sheet.column_dimensions[column].width = width

        sheet.freeze_panes = "A2"
        sheet.auto_filter.ref = sheet.dimensions

    def copy(self) -> "SessionStats":
        """Create an independent snapshot of the session statistics.

        Returns:
            'SessionStats'.

        """
        snapshot = SessionStats()

        snapshot.patient_id = self.patient_id
        snapshot.started_at = self.started_at
        snapshot.ended_at = self.ended_at
        snapshot.target_hits = defaultdict(
            int,
            dict(self.target_hits),
        )
        snapshot.hit_records = deepcopy(self.hit_records)

        return snapshot

    @staticmethod
    def _safe_float(value: Any) -> float:
        """Convert float.

        Args:
            value: Value (Any).

        Returns:
            float.

        """
        try:
            return float(value)
        except (TypeError, ValueError):
            return 0.0
