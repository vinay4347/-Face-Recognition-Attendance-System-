"""Build the aggregated recognition model from registered students."""

from __future__ import annotations

from pathlib import Path

from database import DatabaseManager
from face.utils import load_pickle, save_known_encodings


class FaceTrainer:
    """Collect per-student encoding files into one fast lookup file."""

    def __init__(self, database: DatabaseManager) -> None:
        self.database = database

    def train(self) -> int:
        """Rebuild the face_encodings.pkl model and return encoded student count."""

        encodings = []
        students = []
        for row in self.database.get_students():
            encoding_path = Path(row["encoding_path"])
            if not encoding_path.exists():
                continue
            payload = load_pickle(encoding_path)
            encodings.append(payload["encoding"])
            students.append(
                {
                    "student_id": row["student_id"],
                    "name": row["name"],
                    "department": row["department"],
                }
            )
        save_known_encodings(encodings, students)
        return len(encodings)
