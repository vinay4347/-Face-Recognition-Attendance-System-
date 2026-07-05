"""Real-time face recognition and attendance marking."""

from __future__ import annotations

from dataclasses import dataclass

import numpy as np

from database import DatabaseError, DatabaseManager
from face.utils import draw_label, face_locations_and_encodings, has_basic_liveness, load_known_encodings


@dataclass(slots=True)
class RecognitionMatch:
    """One detected face recognition result."""

    label: str
    student_id: str
    confidence: float
    location: tuple[int, int, int, int]
    marked: bool = False


class FaceRecognizer:
    """Recognize faces against the trained model and mark attendance."""

    OPENCV_DEFAULT_THRESHOLD = 1.4

    def __init__(
        self,
        database: DatabaseManager,
        threshold: float = 0.52,
        require_liveness: bool = False,
    ) -> None:
        self.database = database
        self.threshold = threshold
        self.require_liveness = require_liveness
        self.known_encodings, self.students = load_known_encodings()
        self.student_lookup = self._load_student_lookup()

    def reload(self) -> None:
        """Reload known encodings and database-backed student details."""

        self.known_encodings, self.students = load_known_encodings()
        self.student_lookup = self._load_student_lookup()

    def _load_student_lookup(self) -> dict[str, dict[str, str]]:
        """Return registered students keyed by student ID for quick matching."""

        return {
            row["student_id"]: {
                "student_id": row["student_id"],
                "name": row["name"],
                "department": row["department"],
            }
            for row in self.database.get_students()
        }

    def process_frame(self, frame: np.ndarray) -> tuple[np.ndarray, list[RecognitionMatch]]:
        """Recognize all faces in a frame and draw labels."""

        locations, encodings = face_locations_and_encodings(frame)
        results: list[RecognitionMatch] = []
        live = has_basic_liveness(frame) if self.require_liveness else True

        for location, encoding in zip(locations, encodings):
            match = self._match_face(encoding, location, live)
            results.append(match)
            color = (33, 150, 83) if match.student_id else (231, 76, 60)
            status = "Marked" if match.marked else f"{match.confidence:.0f}%"
            draw_label(frame, location, f"{match.label} {status}", color)
        return frame, results

    def _match_face(
        self,
        encoding: np.ndarray,
        location: tuple[int, int, int, int],
        live: bool,
    ) -> RecognitionMatch:
        """Match one face encoding to a known student."""

        if not live:
            return RecognitionMatch("Liveness failed", "", 0.0, location)
        if not self.known_encodings:
            return RecognitionMatch("No trained faces", "", 0.0, location)

        known = np.asarray(self.known_encodings, dtype=np.float32)
        distances = np.linalg.norm(known - encoding.astype(np.float32), axis=1)
        best_index = int(np.argmin(distances))
        best_distance = float(distances[best_index])
        threshold = self._effective_threshold()
        confidence = max(0.0, min(100.0, (1.0 - best_distance / max(threshold, 0.001)) * 100.0))

        if best_distance > threshold:
            return RecognitionMatch("Unknown", "", confidence, location)

        student_meta = self.students[best_index]
        student = self.student_lookup.get(student_meta["student_id"])
        if student is None:
            return RecognitionMatch("Student not found", "", confidence, location)
        try:
            marked = self.database.mark_attendance(student)
        except DatabaseError:
            return RecognitionMatch("Attendance error", student["student_id"], confidence, location)
        return RecognitionMatch(
            label=student["name"],
            student_id=student["student_id"],
            confidence=confidence,
            location=location,
            marked=marked,
        )

    def _effective_threshold(self) -> float:
        """Map legacy face_recognition settings to OpenCV descriptor distance."""

        if self.threshold <= 0.75:
            return self.OPENCV_DEFAULT_THRESHOLD
        return self.threshold
