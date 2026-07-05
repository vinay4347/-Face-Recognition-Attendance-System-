"""Build the aggregated recognition model from registered students."""

from __future__ import annotations

from pathlib import Path

import cv2

from database import DatabaseManager
from config import DATASET_DIR
from face.utils import face_locations_and_encodings, load_pickle, save_known_encodings


class FaceTrainer:
    """Collect per-student encoding files into one fast lookup file."""

    def __init__(self, database: DatabaseManager) -> None:
        self.database = database

    def train(self) -> int:
        """Rebuild the face_encodings.pkl model and return encoded student count."""

        encodings = []
        students = []
        for row in self.database.get_students():
            for encoding in self._student_encodings(row):
                encodings.append(encoding)
                students.append(
                    {
                        "student_id": row["student_id"],
                        "name": row["name"],
                        "department": row["department"],
                    }
                )
        save_known_encodings(encodings, students)
        return len(encodings)

    def _student_encodings(self, row) -> list:
        """Load saved sample encodings, rebuilding from dataset images when needed."""

        encoding_path = Path(row["encoding_path"])
        if encoding_path.exists():
            payload = load_pickle(encoding_path)
            saved_encodings = payload.get("encodings")
            if saved_encodings:
                return saved_encodings
            if "encoding" in payload:
                rebuilt = self._encodings_from_images(row["student_id"])
                if rebuilt:
                    return rebuilt
                return [payload["encoding"]]
        return self._encodings_from_images(row["student_id"])

    @staticmethod
    def _encodings_from_images(student_id: str) -> list:
        """Recreate descriptors from captured registration images."""

        student_dir = DATASET_DIR / student_id
        encodings = []
        for image_path in sorted(student_dir.glob("*.jpg")):
            frame = cv2.imread(str(image_path))
            if frame is None:
                continue
            _locations, frame_encodings = face_locations_and_encodings(frame)
            if frame_encodings:
                encodings.append(frame_encodings[0])
        return encodings
