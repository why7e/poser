"""Transactional storage for exercise-calibration drafts."""

from __future__ import annotations

import threading
from dataclasses import dataclass

from ..domain.exercise import Exercise


@dataclass(slots=True)
class ExerciseDraft:
    """An isolated exercise calibration waiting to be committed."""

    exercise: Exercise
    overwrite: bool


class CalibrationService:
    """Keep draft exercises and captured JPEGs outside the live library."""

    def __init__(self) -> None:
        """Initialize the instance from the supplied dependencies and settings.

        Returns:
            None.

        """
        self.lock = threading.RLock()
        self.drafts: dict[tuple[str, str], ExerciseDraft] = {}
        self.images: dict[str, bytes] = {}

    @staticmethod
    def key(patient_id: str, exercise_name: str) -> tuple[str, str]:
        """Build the canonical patient-scoped key for a calibration draft.

        Args:
            patient_id: Patient identifier (str).
            exercise_name: Exercise name (str).

        Returns:
            tuple[str, str].

        """
        return patient_id, exercise_name.strip()

    def get(self, patient_id: str, exercise_name: str) -> ExerciseDraft | None:
        """Return the matching calibration draft when one exists.

        Args:
            patient_id: Patient identifier (str).
            exercise_name: Exercise name (str).

        Returns:
            ExerciseDraft | None.

        """
        return self.drafts.get(self.key(patient_id, exercise_name))

    def replace(
        self,
        patient_id: str,
        exercise: Exercise,
        *,
        overwrite: bool,
    ) -> ExerciseDraft:
        """Replace an abandoned draft and return the new isolated calibration.

        Args:
            patient_id: Patient identifier (str).
            exercise: Exercise being processed (Exercise).
            overwrite: Overwrite (bool).

        Returns:
            ExerciseDraft.

        """
        with self.lock:
            self.discard(patient_id, exercise.name)
            draft = ExerciseDraft(exercise=exercise, overwrite=overwrite)
            self.drafts[self.key(patient_id, exercise.name)] = draft
            return draft

    def capture(self, pose_name: str, frame: bytes) -> None:
        """Associate encoded camera bytes with a draft pose until the calibration is committed.

        Args:
            pose_name: Pose identifier (str).
            frame: Current image frame (bytes).

        Returns:
            None.

        """
        with self.lock:
            self.images[pose_name] = frame

    def rename_capture(self, old_name: str, new_name: str) -> None:
        """Rename capture.

        Args:
            old_name: Old name (str).
            new_name: New name (str).

        Returns:
            None.

        """
        with self.lock:
            frame = self.images.pop(old_name, None)
            if frame is not None:
                self.images[new_name] = frame

    def discard(self, patient_id: str, exercise_name: str) -> bool:
        """Discard one draft and its pending images, reporting whether the draft existed.

        Args:
            patient_id: Patient identifier (str).
            exercise_name: Exercise name (str).

        Returns:
            bool.

        """
        with self.lock:
            draft = self.drafts.pop(self.key(patient_id, exercise_name), None)
            if draft is None:
                return False
            for pose in (draft.exercise.start_pose, draft.exercise.target_pose):
                if pose is not None:
                    self.images.pop(pose.pose_name, None)
            return True

    def discard_patient(self, patient_id: str) -> None:
        """Discard patient.

        Args:
            patient_id: Patient identifier (str).

        Returns:
            None.

        """
        with self.lock:
            exercise_names = [
                exercise_name
                for draft_patient_id, exercise_name in self.drafts
                if draft_patient_id == patient_id
            ]
            for exercise_name in exercise_names:
                self.discard(patient_id, exercise_name)

    def clear(self) -> None:
        """Discard all calibration drafts and pending images.

        Returns:
            None.

        """
        with self.lock:
            self.drafts.clear()
            self.images.clear()
