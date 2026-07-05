"""Main dashboard shell and sidebar navigation."""

from __future__ import annotations

from datetime import datetime
from tkinter import messagebox

import customtkinter as ctk

from database import DatabaseManager
from gui.common import make_button, table


class DashboardWindow(ctk.CTk):
    """Primary application window after admin authentication."""

    def __init__(self, database: DatabaseManager, username: str) -> None:
        super().__init__()
        self.database = database
        self.username = username
        self.title("AI Face Recognition Attendance")
        self.geometry("1240x760")
        self.minsize(1060, 680)
        self.active_frame: ctk.CTkFrame | None = None
        self._build()
        self.show_dashboard()

    def _build(self) -> None:
        self.grid_columnconfigure(1, weight=1)
        self.grid_rowconfigure(0, weight=1)
        self.sidebar = ctk.CTkFrame(self, width=230, corner_radius=0, fg_color="#0f3b74")
        self.sidebar.grid(row=0, column=0, sticky="nsew")
        self.sidebar.grid_propagate(False)

        ctk.CTkLabel(
            self.sidebar,
            text="Attendance",
            text_color="white",
            font=ctk.CTkFont("Segoe UI", 24, "bold"),
        ).pack(pady=(28, 24))

        nav = [
            ("Dashboard", self.show_dashboard),
            ("Register Student", self.show_register),
            ("Take Attendance", self.show_camera),
            ("Attendance Records", self.show_records),
            ("Reports", self.show_reports),
            ("Settings", self.show_settings),
        ]
        for text, command in nav:
            ctk.CTkButton(
                self.sidebar,
                text=text,
                command=command,
                height=40,
                corner_radius=8,
                fg_color="transparent",
                hover_color="#19518f",
                anchor="w",
            ).pack(fill="x", padx=16, pady=4)

        ctk.CTkButton(
            self.sidebar,
            text="Logout",
            command=self.logout,
            height=40,
            corner_radius=8,
            fg_color="#ef4444",
            hover_color="#dc2626",
        ).pack(side="bottom", fill="x", padx=16, pady=20)

        self.content = ctk.CTkFrame(self, corner_radius=0)
        self.content.grid(row=0, column=1, sticky="nsew")
        self.content.grid_rowconfigure(0, weight=1)
        self.content.grid_columnconfigure(0, weight=1)

    def _swap(self, frame: ctk.CTkFrame) -> None:
        if self.active_frame is not None:
            if hasattr(self.active_frame, "stop"):
                self.active_frame.stop()
            self.active_frame.destroy()
        self.active_frame = frame
        self.active_frame.grid(row=0, column=0, sticky="nsew")

    def show_dashboard(self) -> None:
        self._swap(DashboardHomeFrame(self.content, self.database))

    def show_register(self) -> None:
        try:
            from gui.register import RegisterStudentFrame
        except ModuleNotFoundError as exc:
            self._show_missing_face_dependency(exc)
            return

        self._swap(RegisterStudentFrame(self.content, self.database))

    def show_camera(self) -> None:
        try:
            from gui.attendance import AttendanceCameraFrame
        except ModuleNotFoundError as exc:
            self._show_missing_face_dependency(exc)
            return

        self._swap(AttendanceCameraFrame(self.content, self.database))

    def show_records(self) -> None:
        from gui.attendance import AttendanceRecordsFrame

        self._swap(AttendanceRecordsFrame(self.content, self.database))

    def show_reports(self) -> None:
        from gui.reports import ReportsFrame

        self._swap(ReportsFrame(self.content, self.database))

    def show_settings(self) -> None:
        from gui.settings import SettingsFrame

        self._swap(SettingsFrame(self.content, self.database, self.username))

    def logout(self) -> None:
        self.destroy()
        from gui.login import LoginWindow

        LoginWindow(self.database).mainloop()

    @staticmethod
    def _show_missing_face_dependency(exc: ModuleNotFoundError) -> None:
        missing = exc.name or "face_recognition"
        messagebox.showerror(
            "Face recognition dependency missing",
            f"The '{missing}' package is not installed. Install dlib/face_recognition "
            "with a compatible Python version or Visual Studio C++ Build Tools, then restart the app.",
        )


class DashboardHomeFrame(ctk.CTkFrame):
    """Dashboard cards with live clock and recent attendance."""

    def __init__(self, parent, database: DatabaseManager) -> None:
        super().__init__(parent, corner_radius=0)
        self.database = database
        self.grid_columnconfigure((0, 1, 2, 3), weight=1)
        self.grid_rowconfigure(3, weight=1)
        self._build()
        self.refresh()

    def _build(self) -> None:
        self.title = ctk.CTkLabel(
            self,
            text="Dashboard",
            font=ctk.CTkFont("Segoe UI", 28, "bold"),
        )
        self.title.grid(row=0, column=0, sticky="w", padx=28, pady=(26, 4))
        self.clock = ctk.CTkLabel(self, text="", font=ctk.CTkFont("Segoe UI", 14))
        self.clock.grid(row=0, column=3, padx=28, pady=(26, 4), sticky="e")

        self.cards: dict[str, ctk.CTkLabel] = {}
        labels = [
            ("total_students", "Total Registered Students"),
            ("present_today", "Present Today"),
            ("absent_today", "Absent Today"),
            ("attendance_percentage", "Attendance Percentage"),
        ]
        for index, (key, text) in enumerate(labels):
            card = ctk.CTkFrame(self, corner_radius=8, fg_color="#ffffff")
            card.grid(row=1, column=index, padx=14 if index else 28, pady=22, sticky="nsew")
            ctk.CTkLabel(card, text=text, text_color="#475569").pack(anchor="w", padx=16, pady=(16, 6))
            value = ctk.CTkLabel(card, text="0", font=ctk.CTkFont("Segoe UI", 28, "bold"))
            value.pack(anchor="w", padx=16, pady=(0, 16))
            self.cards[key] = value

        ctk.CTkLabel(
            self,
            text="Recent Attendance",
            font=ctk.CTkFont("Segoe UI", 18, "bold"),
        ).grid(row=2, column=0, columnspan=4, sticky="w", padx=28)
        self.tree = table(self, ("Student ID", "Name", "Department", "Date", "Time", "Status"))
        self.tree.grid(row=3, column=0, columnspan=4, sticky="nsew", padx=28, pady=14)
        make_button(self, "Refresh", self.refresh).grid(row=4, column=0, padx=28, pady=(0, 20), sticky="w")

    def refresh(self) -> None:
        stats = self.database.dashboard_stats()
        for key, value in stats.items():
            if key == "recent":
                continue
            display = f"{value}%" if key == "attendance_percentage" else str(value)
            self.cards[key].configure(text=display)
        self.tree.delete(*self.tree.get_children())
        for row in stats["recent"]:
            self.tree.insert(
                "",
                "end",
                values=(row["student_id"], row["name"], row["department"], row["date"], row["time"], row["status"]),
            )
        self.clock.configure(text=datetime.now().strftime("%A, %d %B %Y  %I:%M:%S %p"))
        self.after(1000, self.refresh_clock)

    def refresh_clock(self) -> None:
        if self.winfo_exists():
            self.clock.configure(text=datetime.now().strftime("%A, %d %B %Y  %I:%M:%S %p"))
            self.after(1000, self.refresh_clock)
