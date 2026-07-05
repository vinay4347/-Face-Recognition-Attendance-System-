"""Student registration screen."""

from __future__ import annotations

import queue
import threading
import logging
from tkinter import messagebox

import customtkinter as ctk

from config import load_settings
from database import DatabaseError, DatabaseManager
from face.register_face import FaceRegistrar
from face.trainer import FaceTrainer
from gui.common import frame_to_ctk_image, make_button


class RegisterStudentFrame(ctk.CTkFrame):
    """Collect student details, capture face images, and train the model."""

    fields = (
        ("student_id", "Student ID"),
        ("name", "Full Name"),
        ("department", "Department"),
        ("semester", "Semester"),
        ("section", "Section"),
        ("roll_number", "Roll Number"),
        ("email", "Email"),
        ("phone", "Phone Number"),
    )

    def __init__(self, parent, database: DatabaseManager) -> None:
        super().__init__(parent, corner_radius=0)
        self.database = database
        self.entries: dict[str, ctk.CTkEntry] = {}
        self.capture_queue: queue.Queue = queue.Queue()
        self.worker: threading.Thread | None = None
        self.preview_image = None
        self.capture_button: ctk.CTkButton | None = None
        self._build()

    def _build(self) -> None:
        self.grid_columnconfigure(0, weight=1)
        self.grid_columnconfigure(1, weight=1)
        ctk.CTkLabel(
            self,
            text="Register Student",
            font=ctk.CTkFont("Segoe UI", 28, "bold"),
        ).grid(row=0, column=0, columnspan=2, sticky="w", padx=28, pady=(26, 18))

        form = ctk.CTkFrame(self, corner_radius=8)
        form.grid(row=1, column=0, sticky="nsew", padx=28, pady=10)
        form.grid_columnconfigure((0, 1), weight=1)
        for index, (key, label) in enumerate(self.fields):
            ctk.CTkLabel(form, text=label).grid(row=index, column=0, padx=18, pady=8, sticky="w")
            entry = ctk.CTkEntry(form, height=36)
            entry.grid(row=index, column=1, padx=18, pady=8, sticky="ew")
            self.entries[key] = entry

        self.capture_button = make_button(form, "Save and Capture Faces", self.start_registration)
        self.capture_button.grid(
            row=len(self.fields),
            column=0,
            columnspan=2,
            padx=18,
            pady=18,
            sticky="ew",
        )

        preview = ctk.CTkFrame(self, corner_radius=8)
        preview.grid(row=1, column=1, sticky="nsew", padx=(0, 28), pady=10)
        preview.grid_columnconfigure(0, weight=1)
        self.video_label = ctk.CTkLabel(preview, text="Camera preview appears during capture.")
        self.video_label.grid(row=0, column=0, padx=18, pady=18, sticky="nsew")
        self.progress = ctk.CTkProgressBar(preview)
        self.progress.set(0)
        self.progress.grid(row=1, column=0, padx=18, pady=(0, 8), sticky="ew")
        self.status = ctk.CTkLabel(preview, text="Ready")
        self.status.grid(row=2, column=0, padx=18, pady=(0, 18))

    def start_registration(self) -> None:
        logging.info("Register button pressed")
        self.status.configure(text="Checking student details...")
        self.update_idletasks()
        if self.worker and self.worker.is_alive():
            messagebox.showinfo("Capture running", "Please wait until the current capture is complete.")
            return
        data = {key: self.entries[key].get().strip() for key, _label in self.fields}
        missing = [label for key, label in self.fields if not data[key]]
        if missing:
            self.status.configure(text="Missing required fields")
            messagebox.showwarning("Missing information", f"Please fill: {', '.join(missing)}.")
            return
        if self.database.student_exists(data["student_id"]):
            self.status.configure(text="Duplicate student ID")
            messagebox.showerror("Duplicate student", "This Student ID is already registered.")
            return

        settings = load_settings()
        self.progress.set(0)
        self.status.configure(text="Opening camera...")
        if self.capture_button is not None:
            self.capture_button.configure(state="disabled", text="Capturing...")
        self.update_idletasks()
        self.worker = threading.Thread(
            target=self._register_worker,
            args=(data, settings.camera_index, settings.liveness_required),
            daemon=True,
        )
        self.worker.start()
        self.after(100, self._poll_capture_queue)

    def _register_worker(self, data: dict[str, str], camera_index: int, liveness_required: bool) -> None:
        try:
            registrar = FaceRegistrar(camera_index=camera_index, sample_count=15)

            def progress(done, total, frame, message):
                self.capture_queue.put(("progress", done, total, frame, message))

            result = registrar.capture(
                data["student_id"],
                progress=progress,
                require_liveness=liveness_required,
            )
            data["encoding_path"] = str(result.encoding_path)
            data["photo_path"] = str(result.photo_path)
            self.database.add_student(data)
            trained = FaceTrainer(self.database).train()
            self.capture_queue.put(("done", result.captured_images, trained, None, None))
        except (RuntimeError, DatabaseError, ValueError) as exc:
            self.capture_queue.put(("error", str(exc), None, None, None))
        except Exception as exc:
            logging.exception("Student registration failed")
            self.capture_queue.put(("error", f"Unexpected registration error: {exc}", None, None, None))

    def _poll_capture_queue(self) -> None:
        while not self.capture_queue.empty():
            event, first, second, frame, message = self.capture_queue.get()
            if event == "progress":
                done, total = first, second
                self.progress.set(done / total)
                self.status.configure(text=f"Captured {done} of {total} images - {message}")
                self.preview_image = frame_to_ctk_image(frame, (520, 320))
                self.video_label.configure(image=self.preview_image, text="")
            elif event == "done":
                self.status.configure(text=f"Registration complete. Model trained with {second} students.")
                self.progress.set(1)
                if self.capture_button is not None:
                    self.capture_button.configure(state="normal", text="Save and Capture Faces")
                for entry in self.entries.values():
                    entry.delete(0, "end")
                messagebox.showinfo("Student registered", f"Captured {first} face samples successfully.")
            elif event == "error":
                self.status.configure(text="Capture failed")
                if self.capture_button is not None:
                    self.capture_button.configure(state="normal", text="Save and Capture Faces")
                messagebox.showerror("Registration failed", str(first))

        if self.worker and (self.worker.is_alive() or not self.capture_queue.empty()):
            self.after(100, self._poll_capture_queue)
        else:
            self.worker = None
            if self.capture_button is not None:
                self.capture_button.configure(state="normal", text="Save and Capture Faces")

    def stop(self) -> None:
        """Dashboard hook; capture worker releases the camera in its own finally block."""

        return
