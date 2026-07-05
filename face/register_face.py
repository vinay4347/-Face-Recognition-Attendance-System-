"""Student face image capture and encoding generation."""

from __future__ import annotations

from dataclasses import dataclass
from pathlib import Path
from typing import Callable

import cv2
import numpy as np

from config import DATASET_DIR, MODELS_DIR
from face.camera import Camera
from face.utils import face_locations_and_encodings, has_basic_liveness, save_pickle


ProgressCallback = Callable[[int, int, np.ndarray], None]


@dataclass(slots=True)
class RegistrationResult:
    """Face registration output paths."""

    encoding_path: Path
    photo_path: Path
    captured_images: int


class FaceRegistrar:
    """Capture one student's face samples and produce an averaged encoding."""

    def __init__(self, camera_index: int = 0, sample_count: int = 30) -> None:
        self.camera_index = camera_index
        self.sample_count = sample_count

    def capture(
        self,
        student_id: str,
        progress: ProgressCallback | None = None,
        require_liveness: bool = False,
    ) -> RegistrationResult:
        """Capture face samples for a student using the webcam."""

        student_dir = DATASET_DIR / student_id
        student_dir.mkdir(parents=True, exist_ok=True)
        camera = Camera(self.camera_index)
        encodings: list[np.ndarray] = []
        photo_path = student_dir / "profile.jpg"

        try:
            camera.open()
            captured = 0
            attempts = 0
            while captured < self.sample_count and attempts < self.sample_count * 35:
                attempts += 1
                frame = camera.read()
                locations, frame_encodings = face_locations_and_encodings(frame)

                if len(locations) != 1:
                    if progress:
                        progress(captured, self.sample_count, frame)
                    continue
                if require_liveness and not has_basic_liveness(frame):
                    if progress:
                        progress(captured, self.sample_count, frame)
                    continue

                captured += 1
                image_path = student_dir / f"{captured:03d}.jpg"
                cv2.imwrite(str(image_path), frame)
                if captured == 1:
                    cv2.imwrite(str(photo_path), frame)
                encodings.append(frame_encodings[0])
                if progress:
                    progress(captured, self.sample_count, frame)

            if not encodings:
                raise RuntimeError("No usable face samples were captured.")
            if len(encodings) < max(5, self.sample_count // 3):
                raise RuntimeError("Too few clear face samples were captured. Please try again.")

            average_encoding = np.mean(encodings, axis=0)
            encoding_path = MODELS_DIR / f"{student_id}.pkl"
            save_pickle(encoding_path, {"student_id": student_id, "encoding": average_encoding})
            return RegistrationResult(
                encoding_path=encoding_path,
                photo_path=photo_path,
                captured_images=len(encodings),
            )
        finally:
            camera.release()
