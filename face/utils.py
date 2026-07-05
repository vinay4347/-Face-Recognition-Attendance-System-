"""Shared OpenCV face helpers and lightweight liveness checks."""

from __future__ import annotations

import pickle
from pathlib import Path
from typing import Any

import cv2
import numpy as np

from config import ENCODINGS_FILE, MODELS_DIR


FACE_SIZE = (96, 96)
CASCADE_PATH = Path(cv2.data.haarcascades) / "haarcascade_frontalface_default.xml"
FACE_CASCADE = cv2.CascadeClassifier(str(CASCADE_PATH))
ALT_CASCADE_PATH = Path(cv2.data.haarcascades) / "haarcascade_frontalface_alt2.xml"
ALT_FACE_CASCADE = cv2.CascadeClassifier(str(ALT_CASCADE_PATH))


def save_pickle(path: Path, payload: Any) -> None:
    """Write a Python object to disk."""

    path.parent.mkdir(parents=True, exist_ok=True)
    with path.open("wb") as file:
        pickle.dump(payload, file)


def load_pickle(path: Path) -> Any:
    """Load a Python object from disk."""

    with path.open("rb") as file:
        return pickle.load(file)


def load_known_encodings(path: Path = ENCODINGS_FILE) -> tuple[list[np.ndarray], list[dict[str, str]]]:
    """Load aggregated known face encodings and student metadata."""

    if not path.exists():
        return [], []
    data = load_pickle(path)
    return data.get("encodings", []), data.get("students", [])


def save_known_encodings(
    encodings: list[np.ndarray],
    students: list[dict[str, str]],
    path: Path = ENCODINGS_FILE,
) -> None:
    """Persist aggregated known encodings and matching student metadata."""

    MODELS_DIR.mkdir(parents=True, exist_ok=True)
    save_pickle(path, {"encodings": encodings, "students": students})


def face_descriptor(face_image: np.ndarray) -> np.ndarray:
    """Build a compact grayscale descriptor for a cropped face."""

    if face_image.ndim == 3:
        gray = cv2.cvtColor(face_image, cv2.COLOR_BGR2GRAY)
    else:
        gray = face_image
    gray = cv2.equalizeHist(gray)
    resized = cv2.resize(gray, FACE_SIZE, interpolation=cv2.INTER_AREA)
    descriptor = resized.astype(np.float32) / 255.0
    descriptor -= float(descriptor.mean())
    norm = float(np.linalg.norm(descriptor))
    if norm > 0:
        descriptor /= norm
    return descriptor.flatten()


def face_locations_and_encodings(frame: np.ndarray) -> tuple[list[tuple[int, int, int, int]], list[np.ndarray]]:
    """Return face bounding boxes and OpenCV descriptors for a BGR frame."""

    if FACE_CASCADE.empty() and ALT_FACE_CASCADE.empty():
        raise RuntimeError("OpenCV face detector could not be loaded.")

    gray = cv2.cvtColor(frame, cv2.COLOR_BGR2GRAY)
    gray = cv2.equalizeHist(gray)
    detections = _detect_faces(gray)

    locations: list[tuple[int, int, int, int]] = []
    encodings: list[np.ndarray] = []
    for x, y, width, height in sorted(detections, key=lambda item: item[2] * item[3], reverse=True):
        top, right, bottom, left = y, x + width, y + height, x
        face = frame[top:bottom, left:right]
        if face.size == 0:
            continue
        locations.append((top, right, bottom, left))
        encodings.append(face_descriptor(face))
    return locations, encodings


def _detect_faces(gray: np.ndarray) -> list[tuple[int, int, int, int]]:
    """Try strict and relaxed OpenCV face detector settings."""

    detector_configs = (
        (FACE_CASCADE, 1.1, 5, (80, 80)),
        (FACE_CASCADE, 1.08, 4, (60, 60)),
        (FACE_CASCADE, 1.05, 3, (45, 45)),
        (ALT_FACE_CASCADE, 1.08, 4, (60, 60)),
        (ALT_FACE_CASCADE, 1.05, 3, (45, 45)),
    )
    for cascade, scale_factor, min_neighbors, min_size in detector_configs:
        if cascade.empty():
            continue
        detections = cascade.detectMultiScale(
            gray,
            scaleFactor=scale_factor,
            minNeighbors=min_neighbors,
            minSize=min_size,
        )
        if len(detections):
            return [tuple(map(int, detection)) for detection in detections]
    return []


def laplacian_sharpness(frame: np.ndarray) -> float:
    """Estimate image sharpness to reject blurry spoof-like frames."""

    gray = cv2.cvtColor(frame, cv2.COLOR_BGR2GRAY)
    return float(cv2.Laplacian(gray, cv2.CV_64F).var())


def has_basic_liveness(frame: np.ndarray) -> bool:
    """Basic liveness heuristic based on sharpness and scene texture."""

    gray = cv2.cvtColor(frame, cv2.COLOR_BGR2GRAY)
    contrast = float(gray.std())
    return laplacian_sharpness(frame) > 45.0 and contrast > 18.0


def draw_label(
    frame: np.ndarray,
    location: tuple[int, int, int, int],
    label: str,
    color: tuple[int, int, int],
) -> None:
    """Draw a face bounding box and readable label."""

    top, right, bottom, left = location
    cv2.rectangle(frame, (left, top), (right, bottom), color, 2)
    cv2.rectangle(frame, (left, max(top - 32, 0)), (right, top), color, cv2.FILLED)
    cv2.putText(
        frame,
        label,
        (left + 6, max(top - 10, 18)),
        cv2.FONT_HERSHEY_SIMPLEX,
        0.55,
        (255, 255, 255),
        1,
        cv2.LINE_AA,
    )
