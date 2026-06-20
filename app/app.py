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
from .renderer import SkeletonRenderer


def run(config: AppConfig | None = None) -> None:
    config = config or AppConfig()
    pipeline = PosePipeline(config)
    renderer = SkeletonRenderer(config.render)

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

            renderer.draw(frame, result)
            renderer.draw_fps(frame, fps)
            cv2.imshow(config.window_name, frame)

            key = cv2.waitKey(1) & 0xFF
            if key in (ord("q"), 27):  # q or ESC
                break
            if key == ord("m"):
                config.mirror = not config.mirror
    finally:
        pipeline.close()
        cv2.destroyAllWindows()


if __name__ == "__main__":
    run()
