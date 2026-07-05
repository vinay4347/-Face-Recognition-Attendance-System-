"""Live attendance camera and attendance record management screens."""

from __future__ import annotations

import time
from tkinter import messagebox, simpledialog
from typing import Any
import winsound

import customtkinter as ctk

from config import load_settings
from database import DatabaseManager
from gui.common import frame_to_ctk_image, make_button, table


class AttendanceCameraFrame(ctk.CTkFrame):
    """Real-time webcam face recognition screen."""

    def __init__(self, parent, database: DatabaseManager) -> None:
        super().__init__(parent, corner_radius=0)
        self.database = database
        self.settings = load_settings()
        self.camera: Any | None = None
        self.recognizer: Any | None = None
        self.running = False
        self.last_frame_time = time.time()
        self._build()

    def _build(self) -> None:
        self.grid_columnconfigure(0, weight=1)
        self.grid_rowconfigure(1, weight=1)
        ctk.CTkLabel(
            self,
            text="Take Attendance",
            font=ctk.CTkFont("Segoe UI", 28, "bold"),
        ).grid(row=0, column=0, sticky="w", padx=28, pady=(26, 12))
        self.video_label = ctk.CTkLabel(self, text="Start the camera to begin recognition.")
        self.video_label.grid(row=1, column=0, sticky="nsew", padx=28, pady=10)
        controls = ctk.CTkFrame(self, fg_color="transparent")
        controls.grid(row=2, column=0, padx=28, pady=14, sticky="ew")
        make_button(controls, "Start Camera", self.start).pack(side="left", padx=(0, 10))
        make_button(controls, "Stop Camera", self.stop).pack(side="left")
        self.status = ctk.CTkLabel(controls, text="Ready")
        self.status.pack(side="right")

    def start(self) -> None:
        if self.running:
            return
        try:
            from face.camera import Camera
            from face.recognize import FaceRecognizer

            self.recognizer = FaceRecognizer(
                self.database,
                threshold=self.settings.recognition_threshold,
                require_liveness=self.settings.liveness_required,
            )
            self.camera = Camera(self.settings.camera_index)
            self.camera.open()
            trained = self._prepare_recognizer()
            if trained == 0:
                self.camera.release()
                self.camera = None
                messagebox.showwarning(
                    "No trained faces",
                    "No registered face encodings were found. Register a student first, "
                    "or recapture the student's face if registration did not complete.",
                )
                return
            self.running = True
            self.status.configure(text="Camera running")
            self._loop()
        except RuntimeError as exc:
            messagebox.showerror("Camera unavailable", str(exc))
        except ModuleNotFoundError as exc:
            missing = exc.name or "required package"
            messagebox.showerror(
                "Dependency missing",
                f"The '{missing}' package is not installed in this Python environment. "
                "Install the packages from requirements.txt, then restart the app.",
            )

    def _prepare_recognizer(self) -> int:
        """Ensure the aggregate recognition model exists before attendance starts."""

        from face.trainer import FaceTrainer

        if self.recognizer is None:
            return 0
        if self.database.get_student_count():
            FaceTrainer(self.database).train()
        self.recognizer.reload()
        return len(self.recognizer.known_encodings)

    def _loop(self) -> None:
        if not self.running or self.camera is None:
            return
        try:
            frame = self.camera.read()
            processed, matches = self.recognizer.process_frame(frame)
            now = time.time()
            fps = 1.0 / max(now - self.last_frame_time, 0.001)
            self.last_frame_time = now
            marked = [match for match in matches if match.marked]
            already_marked = [match for match in matches if match.student_id and not match.marked]
            if marked and self.settings.notification_sound:
                winsound.MessageBeep(winsound.MB_ICONASTERISK)
            names = ", ".join(match.label for match in marked)
            message = f"FPS {fps:.1f}"
            if names:
                message += f" | Marked: {names}"
            elif already_marked:
                message += f" | Already marked today: {', '.join(match.label for match in already_marked)}"
            elif matches:
                message += f" | {matches[0].label}"
            self.status.configure(text=message)
            self.video_label.configure(image=frame_to_ctk_image(processed, (900, 520)), text="")
        except RuntimeError as exc:
            self.stop()
            messagebox.showerror("Camera error", str(exc))
            return
        self.after(20, self._loop)

    def stop(self) -> None:
        self.running = False
        if self.camera is not None:
            self.camera.release()
            self.camera = None
        if self.winfo_exists():
            self.status.configure(text="Camera stopped")


class AttendanceRecordsFrame(ctk.CTkFrame):
    """Search, filter, edit, delete, and refresh attendance rows."""

    def __init__(self, parent, database: DatabaseManager) -> None:
        super().__init__(parent, corner_radius=0)
        self.database = database
        self._build()
        self.refresh()

    def _build(self) -> None:
        self.grid_columnconfigure(0, weight=1)
        self.grid_rowconfigure(2, weight=1)
        ctk.CTkLabel(
            self,
            text="Attendance Records",
            font=ctk.CTkFont("Segoe UI", 28, "bold"),
        ).grid(row=0, column=0, sticky="w", padx=28, pady=(26, 12))
        filters = ctk.CTkFrame(self, fg_color="transparent")
        filters.grid(row=1, column=0, padx=28, pady=8, sticky="ew")
        filters.grid_columnconfigure(0, weight=1)
        self.search = ctk.CTkEntry(filters, placeholder_text="Search by student, name, or status")
        self.search.grid(row=0, column=0, padx=(0, 8), sticky="ew")
        self.date_filter = ctk.CTkEntry(filters, placeholder_text="YYYY-MM-DD")
        self.date_filter.grid(row=0, column=1, padx=8)
        self.department = ctk.CTkOptionMenu(filters, values=["All"] + self.database.departments())
        self.department.grid(row=0, column=2, padx=8)
        make_button(filters, "Search", self.refresh).grid(row=0, column=3, padx=8)
        make_button(filters, "Refresh", self.clear_filters).grid(row=0, column=4, padx=8)

        self.tree = table(self, ("ID", "Student ID", "Name", "Department", "Date", "Time", "Status"))
        self.tree.grid(row=2, column=0, sticky="nsew", padx=28, pady=10)
        actions = ctk.CTkFrame(self, fg_color="transparent")
        actions.grid(row=3, column=0, padx=28, pady=(0, 18), sticky="w")
        make_button(actions, "Edit Selected", self.edit_selected).pack(side="left", padx=(0, 10))
        make_button(actions, "Delete Selected", self.delete_selected).pack(side="left")

    def refresh(self) -> None:
        self.tree.delete(*self.tree.get_children())
        rows = self.database.search_attendance(
            self.search.get().strip(),
            self.date_filter.get().strip(),
            self.department.get(),
        )
        for row in rows:
            self.tree.insert(
                "",
                "end",
                values=(row["id"], row["student_id"], row["name"], row["department"], row["date"], row["time"], row["status"]),
            )

    def clear_filters(self) -> None:
        self.search.delete(0, "end")
        self.date_filter.delete(0, "end")
        self.department.set("All")
        self.refresh()

    def _selected_values(self):
        item = self.tree.selection()
        if not item:
            messagebox.showinfo("No selection", "Please select a record first.")
            return None
        return self.tree.item(item[0], "values")

    def edit_selected(self) -> None:
        values = self._selected_values()
        if not values:
            return
        record_id = int(values[0])
        new_date = simpledialog.askstring("Edit date", "Date (YYYY-MM-DD)", initialvalue=values[4])
        if not new_date:
            return
        new_time = simpledialog.askstring("Edit time", "Time (HH:MM:SS)", initialvalue=values[5])
        if not new_time:
            return
        status = simpledialog.askstring("Edit status", "Status", initialvalue=values[6]) or values[6]
        self.database.update_attendance_record(record_id, new_date, new_time, status)
        self.refresh()

    def delete_selected(self) -> None:
        values = self._selected_values()
        if not values:
            return
        if messagebox.askyesno("Delete record", "Delete the selected attendance record?"):
            self.database.delete_attendance_record(int(values[0]))
            self.refresh()
