"""Camera abstraction used by GUI screens."""

from __future__ import annotations

from dataclasses import dataclass

import cv2
import numpy as np


@dataclass(slots=True)
class CameraInfo:
    """Information about an available camera index."""

    index: int
    name: str


class Camera:
    """Small wrapper around cv2.VideoCapture with friendly errors."""

    def __init__(self, index: int = 0) -> None:
        self.index = index
        self.capture: cv2.VideoCapture | None = None

    def open(self) -> None:
        """Open the selected camera."""

        self.capture = cv2.VideoCapture(self.index, cv2.CAP_DSHOW)
        if not self.capture.isOpened():
            self.capture.release()
            self.capture = cv2.VideoCapture(self.index)
        if not self.capture.isOpened():
            raise RuntimeError(f"Camera {self.index} is unavailable.")
        self.capture.set(cv2.CAP_PROP_FRAME_WIDTH, 960)
        self.capture.set(cv2.CAP_PROP_FRAME_HEIGHT, 540)

    def read(self) -> np.ndarray:
        """Read one frame from the camera."""

        if self.capture is None or not self.capture.isOpened():
            raise RuntimeError("Camera is not open.")
        ok, frame = self.capture.read()
        if not ok or frame is None:
            raise RuntimeError("Unable to read from the camera.")
        return frame

    def release(self) -> None:
        """Release the camera."""

        if self.capture is not None:
            self.capture.release()
            self.capture = None


def list_cameras(max_index: int = 5) -> list[CameraInfo]:
    """Probe likely camera indexes without keeping them open."""

    cameras: list[CameraInfo] = []
    for index in range(max_index):
        cap = cv2.VideoCapture(index, cv2.CAP_DSHOW)
        if cap.isOpened():
            cameras.append(CameraInfo(index=index, name=f"Camera {index}"))
        cap.release()
    return cameras or [CameraInfo(index=0, name="Camera 0")]
