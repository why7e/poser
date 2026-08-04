"""
Test entry point: live skeleton preview in an OpenCV window, no pose engine
implemented.

Controls:
    q / ESC   quit
    m         toggle mirror
"""

from __future__ import annotations

import time
from collections import deque

import cv2

from .config import AppConfig, APP_NAME
from .exercise import Exercise
from .pipeline import PosePipeline
from .pose_matcher import PoseMatcher
from .pose_sequencer import PoseSequencer
from .renderer import SkeletonRenderer
from .input_controller import InputController
from .database import DatabaseSchemaError
from .patients import Patient, PatientLibrary


class _PatientExercises:
    def __init__(self, patient: Patient) -> None:
        self._patient = patient

    @property
    def exercises(self) -> tuple[Exercise, ...]:
        return tuple(self._patient.exercises.values())


def run(config: AppConfig | None = None) -> None:
    config = config or AppConfig()
    pipeline = PosePipeline(config)
    patient_library = PatientLibrary()

    try:
        patient_library.load()
    except FileNotFoundError:
        print(f"[{APP_NAME}] No patient library found, starting fresh.")
    except (DatabaseSchemaError, ValueError) as error:
        print(f"[{APP_NAME}] Patient database could not be loaded: {error}")

    matcher = None
    if patient_library.patients:
        # This windowed preview has no patient picker; the FastAPI application
        # is the primary entry point and supports explicit patient selection.
        matcher = PoseMatcher(
            _PatientExercises(patient_library.patients[0]), config.matcher
        )
    renderer = SkeletonRenderer(config.render)
    controller = InputController(config.input)
    sequencer = PoseSequencer(config.sequencer)



    # Smooth FPS over a short window of recent frame intervals.
    frame_times: deque[float] = deque(maxlen=30)
    last = time.monotonic()

    print(f"[{APP_NAME}] Starting preview. Press 'q' or ESC to quit, 'm' to mirror.")
    try:
        for frame, result in pipeline.stream():
            now = time.monotonic()
            frame_times.append(now - last)
            last = now
            fps = len(frame_times) / sum(frame_times) if frame_times else 0.0

            # Rank poses, run the sequencer, then hold/tap the resulting keys
            ranked = matcher.rank(result) if matcher is not None else []
            decision = sequencer.update(ranked)
            controller.update(decision.hold)
            if decision.tap is not None:
                controller.tap(decision.tap.keystroke)

            renderer.draw(frame, result)
            renderer.draw_fps(frame, fps)
            renderer.show_pose_name(frame, decision.best)

            # Mirrored only for the viewer; the model already saw the true frame.
            if config.mirror:
                frame = cv2.flip(frame, 1)
            cv2.imshow(config.window_name, frame)

            key = cv2.waitKey(1) & 0xFF
            if key in (ord("q"), 27):  # q or ESC
                break
            if key == ord("m"):
                config.mirror = not config.mirror
    finally:
        controller.release_all()
        pipeline.close()
        cv2.destroyAllWindows()


if __name__ == "__main__":
    run()
