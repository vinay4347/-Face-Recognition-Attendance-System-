"""Shared face-recognition helpers and lightweight liveness checks."""

from __future__ import annotations

import pickle
from pathlib import Path
from typing import Any

import cv2
import face_recognition
import numpy as np

from config import ENCODINGS_FILE, MODELS_DIR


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


def frame_to_rgb(frame: np.ndarray) -> np.ndarray:
    """Convert an OpenCV BGR frame to RGB for face_recognition."""

    return cv2.cvtColor(frame, cv2.COLOR_BGR2RGB)


def face_locations_and_encodings(frame: np.ndarray) -> tuple[list[tuple[int, int, int, int]], list[np.ndarray]]:
    """Return face bounding boxes and encodings for a BGR frame."""

    rgb = frame_to_rgb(frame)
    locations = face_recognition.face_locations(rgb, model="hog")
    encodings = face_recognition.face_encodings(rgb, locations)
    return locations, encodings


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
