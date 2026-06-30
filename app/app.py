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
from .pipeline import PosePipeline
from .pose_matcher import PoseMatcher
from .renderer import SkeletonRenderer
from .pose_matcher import PoseMatcher
from .input_controller import InputController


def run(config: AppConfig | None = None) -> None:
    config = config or AppConfig()
    pipeline = PosePipeline(config)
    matcher = PoseMatcher(config.matcher)
    try:
        matcher.load()
    except FileNotFoundError:
        pass
    renderer = SkeletonRenderer(config.render)
    matcher = PoseMatcher(config.matcher)
    controller = InputController()

     # Load saved poses if any exist
    try:
        matcher.load()
    except FileNotFoundError:
        print(f"[{APP_NAME}] No pose library found, starting fresh.")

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

            # Match the current pose and update the held key accordingly
            match_result = matcher.match(result)
            controller.update(match_result)
            
            renderer.draw(frame, result)
            renderer.draw_fps(frame, fps)
            renderer.show_pose_name(frame, match)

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
