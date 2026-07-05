"""Real-time face recognition and attendance marking."""

from __future__ import annotations

from dataclasses import dataclass

import face_recognition
import numpy as np

from database import DatabaseManager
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

    def reload(self) -> None:
        """Reload known encodings from disk."""

        self.known_encodings, self.students = load_known_encodings()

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
            return RecognitionMatch("Unknown", "", 0.0, location)

        distances = face_recognition.face_distance(self.known_encodings, encoding)
        best_index = int(np.argmin(distances))
        best_distance = float(distances[best_index])
        confidence = max(0.0, min(100.0, (1.0 - best_distance) * 100.0))

        if best_distance > self.threshold:
            return RecognitionMatch("Unknown", "", confidence, location)

        student_meta = self.students[best_index]
        student = next(
            (row for row in self.database.get_students() if row["student_id"] == student_meta["student_id"]),
            None,
        )
        if student is None:
            return RecognitionMatch("Unknown", "", confidence, location)
        marked = self.database.mark_attendance(student)
        return RecognitionMatch(
            label=student_meta["name"],
            student_id=student_meta["student_id"],
            confidence=confidence,
            location=location,
            marked=marked,
        )
