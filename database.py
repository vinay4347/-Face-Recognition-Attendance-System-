"""SQLite data access layer for students, admins, attendance, and reports."""

from __future__ import annotations

import hashlib
import hmac
import os
import shutil
import sqlite3
from contextlib import contextmanager
from datetime import date, datetime, timedelta
from pathlib import Path
from typing import Any, Iterable

import pandas as pd

from config import (
    BACKUP_DIR,
    DATABASE_PATH,
    DEFAULT_ADMIN_PASSWORD,
    DEFAULT_ADMIN_USERNAME,
    ensure_directories,
)


class DatabaseError(RuntimeError):
    """Raised when a database operation cannot be completed."""


class DatabaseManager:
    """Small repository layer around SQLite with typed convenience methods."""

    def __init__(self, db_path: Path = DATABASE_PATH) -> None:
        ensure_directories()
        self.db_path = db_path
        self.initialize()

    @contextmanager
    def connection(self) -> Iterable[sqlite3.Connection]:
        """Open a SQLite connection with row dictionaries and safe commits."""

        conn = sqlite3.connect(self.db_path)
        conn.row_factory = sqlite3.Row
        try:
            yield conn
            conn.commit()
        except sqlite3.Error as exc:
            conn.rollback()
            raise DatabaseError(str(exc)) from exc
        finally:
            conn.close()

    def initialize(self) -> None:
        """Create tables and seed the default admin account."""

        with self.connection() as conn:
            conn.executescript(
                """
                CREATE TABLE IF NOT EXISTS students (
                    id INTEGER PRIMARY KEY AUTOINCREMENT,
                    student_id TEXT NOT NULL UNIQUE,
                    name TEXT NOT NULL,
                    department TEXT NOT NULL,
                    semester TEXT NOT NULL,
                    section TEXT NOT NULL,
                    roll_number TEXT NOT NULL,
                    email TEXT NOT NULL,
                    phone TEXT NOT NULL,
                    encoding_path TEXT NOT NULL,
                    photo_path TEXT,
                    created_at TEXT NOT NULL
                );

                CREATE TABLE IF NOT EXISTS attendance (
                    id INTEGER PRIMARY KEY AUTOINCREMENT,
                    student_id TEXT NOT NULL,
                    name TEXT NOT NULL,
                    department TEXT NOT NULL,
                    date TEXT NOT NULL,
                    time TEXT NOT NULL,
                    status TEXT NOT NULL DEFAULT 'Present',
                    UNIQUE(student_id, date)
                );

                CREATE TABLE IF NOT EXISTS admin (
                    username TEXT PRIMARY KEY,
                    password_hash TEXT NOT NULL,
                    salt TEXT NOT NULL,
                    created_at TEXT NOT NULL
                );

                CREATE INDEX IF NOT EXISTS idx_attendance_date
                    ON attendance(date);
                CREATE INDEX IF NOT EXISTS idx_attendance_department
                    ON attendance(department);
                """
            )
            exists = conn.execute(
                "SELECT username FROM admin WHERE username = ?",
                (DEFAULT_ADMIN_USERNAME,),
            ).fetchone()
            if not exists:
                salt, password_hash = self.hash_password(DEFAULT_ADMIN_PASSWORD)
                conn.execute(
                    """
                    INSERT INTO admin (username, password_hash, salt, created_at)
                    VALUES (?, ?, ?, ?)
                    """,
                    (
                        DEFAULT_ADMIN_USERNAME,
                        password_hash,
                        salt,
                        datetime.now().isoformat(timespec="seconds"),
                    ),
                )

    @staticmethod
    def hash_password(password: str, salt: str | None = None) -> tuple[str, str]:
        """Hash a password using PBKDF2-HMAC-SHA256."""

        salt = salt or os.urandom(16).hex()
        digest = hashlib.pbkdf2_hmac(
            "sha256",
            password.encode("utf-8"),
            bytes.fromhex(salt),
            200_000,
        ).hex()
        return salt, digest

    def verify_admin(self, username: str, password: str) -> bool:
        """Return True when username and password match an admin account."""

        with self.connection() as conn:
            row = conn.execute(
                "SELECT password_hash, salt FROM admin WHERE username = ?",
                (username.strip(),),
            ).fetchone()
        if not row:
            return False
        _, candidate = self.hash_password(password, row["salt"])
        return hmac.compare_digest(candidate, row["password_hash"])

    def change_admin_password(
        self,
        username: str,
        current_password: str,
        new_password: str,
    ) -> bool:
        """Change an admin password after validating the existing password."""

        if not self.verify_admin(username, current_password):
            return False
        salt, password_hash = self.hash_password(new_password)
        with self.connection() as conn:
            conn.execute(
                "UPDATE admin SET password_hash = ?, salt = ? WHERE username = ?",
                (password_hash, salt, username),
            )
        return True

    def add_student(self, data: dict[str, str]) -> None:
        """Insert a student profile."""

        with self.connection() as conn:
            conn.execute(
                """
                INSERT INTO students (
                    student_id, name, department, semester, section, roll_number,
                    email, phone, encoding_path, photo_path, created_at
                )
                VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
                """,
                (
                    data["student_id"],
                    data["name"],
                    data["department"],
                    data["semester"],
                    data["section"],
                    data["roll_number"],
                    data["email"],
                    data["phone"],
                    data["encoding_path"],
                    data.get("photo_path", ""),
                    datetime.now().isoformat(timespec="seconds"),
                ),
            )

    def update_student_encoding(
        self,
        student_id: str,
        encoding_path: str,
        photo_path: str = "",
    ) -> None:
        """Update generated face asset paths for a student."""

        with self.connection() as conn:
            conn.execute(
                """
                UPDATE students
                SET encoding_path = ?, photo_path = ?
                WHERE student_id = ?
                """,
                (encoding_path, photo_path, student_id),
            )

    def student_exists(self, student_id: str) -> bool:
        """Return True if a student ID is already registered."""

        with self.connection() as conn:
            row = conn.execute(
                "SELECT 1 FROM students WHERE student_id = ?",
                (student_id.strip(),),
            ).fetchone()
        return row is not None

    def get_students(self) -> list[sqlite3.Row]:
        """Return all registered students ordered by name."""

        with self.connection() as conn:
            return list(conn.execute("SELECT * FROM students ORDER BY name"))

    def get_student_count(self) -> int:
        """Return number of registered students."""

        with self.connection() as conn:
            return int(conn.execute("SELECT COUNT(*) FROM students").fetchone()[0])

    def mark_attendance(self, student: sqlite3.Row) -> bool:
        """Mark a student present once per day. Return True for a new record."""

        now = datetime.now()
        with self.connection() as conn:
            cursor = conn.execute(
                """
                INSERT OR IGNORE INTO attendance
                    (student_id, name, department, date, time, status)
                VALUES (?, ?, ?, ?, ?, 'Present')
                """,
                (
                    student["student_id"],
                    student["name"],
                    student["department"],
                    now.date().isoformat(),
                    now.strftime("%H:%M:%S"),
                ),
            )
            return cursor.rowcount > 0

    def attendance_for_day(self, target_date: date | None = None) -> list[sqlite3.Row]:
        """Return attendance rows for a date."""

        target = (target_date or date.today()).isoformat()
        with self.connection() as conn:
            return list(
                conn.execute(
                    "SELECT * FROM attendance WHERE date = ? ORDER BY time DESC",
                    (target,),
                )
            )

    def recent_attendance(self, limit: int = 8) -> list[sqlite3.Row]:
        """Return latest attendance records."""

        with self.connection() as conn:
            return list(
                conn.execute(
                    """
                    SELECT * FROM attendance
                    ORDER BY date DESC, time DESC
                    LIMIT ?
                    """,
                    (limit,),
                )
            )

    def search_attendance(
        self,
        query: str = "",
        target_date: str = "",
        department: str = "",
    ) -> list[sqlite3.Row]:
        """Search attendance by text, date, and department filters."""

        clauses: list[str] = []
        params: list[Any] = []
        if query:
            clauses.append("(student_id LIKE ? OR name LIKE ? OR status LIKE ?)")
            pattern = f"%{query}%"
            params.extend([pattern, pattern, pattern])
        if target_date:
            clauses.append("date = ?")
            params.append(target_date)
        if department and department != "All":
            clauses.append("department = ?")
            params.append(department)
        where = f"WHERE {' AND '.join(clauses)}" if clauses else ""
        with self.connection() as conn:
            return list(
                conn.execute(
                    f"""
                    SELECT * FROM attendance
                    {where}
                    ORDER BY date DESC, time DESC
                    """,
                    params,
                )
            )

    def update_attendance_record(
        self,
        record_id: int,
        date_value: str,
        time_value: str,
        status: str,
    ) -> None:
        """Edit an attendance record."""

        with self.connection() as conn:
            conn.execute(
                """
                UPDATE attendance
                SET date = ?, time = ?, status = ?
                WHERE id = ?
                """,
                (date_value, time_value, status, record_id),
            )

    def delete_attendance_record(self, record_id: int) -> None:
        """Delete one attendance record."""

        with self.connection() as conn:
            conn.execute("DELETE FROM attendance WHERE id = ?", (record_id,))

    def departments(self) -> list[str]:
        """Return department names from students and attendance records."""

        with self.connection() as conn:
            rows = conn.execute(
                """
                SELECT department FROM students
                UNION
                SELECT department FROM attendance
                ORDER BY department
                """
            ).fetchall()
        return [row["department"] for row in rows if row["department"]]

    def dashboard_stats(self) -> dict[str, Any]:
        """Return aggregate metrics for dashboard cards."""

        today = date.today().isoformat()
        with self.connection() as conn:
            total = int(conn.execute("SELECT COUNT(*) FROM students").fetchone()[0])
            present = int(
                conn.execute(
                    "SELECT COUNT(*) FROM attendance WHERE date = ? AND status = 'Present'",
                    (today,),
                ).fetchone()[0]
            )
        absent = max(total - present, 0)
        percentage = round((present / total) * 100, 1) if total else 0.0
        return {
            "total_students": total,
            "present_today": present,
            "absent_today": absent,
            "attendance_percentage": percentage,
            "recent": self.recent_attendance(),
        }

    def report_dataframe(
        self,
        report_type: str,
        student_id: str = "",
        department: str = "",
    ) -> pd.DataFrame:
        """Build a report dataframe for daily, weekly, monthly, and filtered views."""

        today = date.today()
        if report_type == "Daily":
            start = today
        elif report_type == "Weekly":
            start = today - timedelta(days=6)
        elif report_type == "Monthly":
            start = today.replace(day=1)
        else:
            start = date(2000, 1, 1)

        clauses = ["date >= ?"]
        params: list[Any] = [start.isoformat()]
        if student_id:
            clauses.append("student_id = ?")
            params.append(student_id)
        if department and department != "All":
            clauses.append("department = ?")
            params.append(department)

        with self.connection() as conn:
            rows = conn.execute(
                f"""
                SELECT student_id, name, department, date, time, status
                FROM attendance
                WHERE {' AND '.join(clauses)}
                ORDER BY date DESC, time DESC
                """,
                params,
            ).fetchall()
        return pd.DataFrame([dict(row) for row in rows])

    def backup_database(self, destination: Path | None = None) -> Path:
        """Copy the SQLite database to the backups folder or a selected path."""

        BACKUP_DIR.mkdir(parents=True, exist_ok=True)
        timestamp = datetime.now().strftime("%Y%m%d_%H%M%S")
        destination = destination or BACKUP_DIR / f"attendance_backup_{timestamp}.db"
        shutil.copy2(self.db_path, destination)
        return destination

    def restore_database(self, source: Path) -> None:
        """Restore a database file and re-initialize expected schema."""

        if not source.exists():
            raise DatabaseError("Selected backup file does not exist.")
        shutil.copy2(source, self.db_path)
        self.initialize()

    def optimize(self) -> None:
        """Run SQLite maintenance commands."""

        with self.connection() as conn:
            conn.execute("PRAGMA optimize")
            conn.execute("VACUUM")
