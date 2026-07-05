"""Settings, backup, restore, and admin password screen."""

from __future__ import annotations

from pathlib import Path
from tkinter import filedialog, messagebox

import customtkinter as ctk

from config import AppSettings, load_settings, save_settings
from database import DatabaseManager
from face.camera import list_cameras
from gui.common import make_button


class SettingsFrame(ctk.CTkFrame):
    """Application settings and maintenance actions."""

    def __init__(self, parent, database: DatabaseManager, username: str) -> None:
        super().__init__(parent, corner_radius=0)
        self.database = database
        self.username = username
        self.settings = load_settings()
        self.cameras = list_cameras()
        self._build()

    def _build(self) -> None:
        self.grid_columnconfigure((0, 1), weight=1)
        ctk.CTkLabel(
            self,
            text="Settings",
            font=ctk.CTkFont("Segoe UI", 28, "bold"),
        ).grid(row=0, column=0, columnspan=2, sticky="w", padx=28, pady=(26, 18))

        app = ctk.CTkFrame(self, corner_radius=8)
        app.grid(row=1, column=0, sticky="nsew", padx=28, pady=10)
        app.grid_columnconfigure(1, weight=1)
        ctk.CTkLabel(app, text="Application", font=ctk.CTkFont("Segoe UI", 18, "bold")).grid(
            row=0,
            column=0,
            columnspan=2,
            padx=18,
            pady=16,
            sticky="w",
        )
        camera_values = [f"{item.index}: {item.name}" for item in self.cameras]
        self.camera_menu = ctk.CTkOptionMenu(app, values=camera_values)
        self.camera_menu.set(next((v for v in camera_values if v.startswith(f"{self.settings.camera_index}:")), camera_values[0]))
        self._row(app, 1, "Camera", self.camera_menu)

        self.threshold = ctk.CTkSlider(app, from_=0.35, to=0.7, number_of_steps=35)
        self.threshold.set(self.settings.recognition_threshold)
        self._row(app, 2, "Recognition threshold", self.threshold)

        self.mode = ctk.CTkOptionMenu(app, values=["Light", "Dark", "System"])
        self.mode.set(self.settings.appearance_mode)
        self._row(app, 3, "Theme", self.mode)

        self.auto_backup = ctk.CTkSwitch(app, text="Automatic daily backup")
        if self.settings.auto_backup:
            self.auto_backup.select()
        self.auto_backup.grid(row=4, column=0, columnspan=2, padx=18, pady=10, sticky="w")
        self.sound = ctk.CTkSwitch(app, text="Notification sound")
        if self.settings.notification_sound:
            self.sound.select()
        self.sound.grid(row=5, column=0, columnspan=2, padx=18, pady=10, sticky="w")
        self.liveness = ctk.CTkSwitch(app, text="Basic liveness check")
        if self.settings.liveness_required:
            self.liveness.select()
        self.liveness.grid(row=6, column=0, columnspan=2, padx=18, pady=10, sticky="w")
        make_button(app, "Save Settings", self.save_app_settings).grid(
            row=7,
            column=0,
            columnspan=2,
            padx=18,
            pady=18,
            sticky="ew",
        )

        maintenance = ctk.CTkFrame(self, corner_radius=8)
        maintenance.grid(row=1, column=1, sticky="nsew", padx=(0, 28), pady=10)
        maintenance.grid_columnconfigure(0, weight=1)
        ctk.CTkLabel(
            maintenance,
            text="Maintenance",
            font=ctk.CTkFont("Segoe UI", 18, "bold"),
        ).grid(row=0, column=0, padx=18, pady=16, sticky="w")
        make_button(maintenance, "Backup Database", self.backup_database).grid(row=1, column=0, padx=18, pady=8, sticky="ew")
        make_button(maintenance, "Restore Database", self.restore_database).grid(row=2, column=0, padx=18, pady=8, sticky="ew")
        make_button(maintenance, "Optimize Database", self.optimize_database).grid(row=3, column=0, padx=18, pady=8, sticky="ew")

        ctk.CTkLabel(
            maintenance,
            text="Change Admin Password",
            font=ctk.CTkFont("Segoe UI", 18, "bold"),
        ).grid(row=4, column=0, padx=18, pady=(28, 12), sticky="w")
        self.current_password = ctk.CTkEntry(maintenance, placeholder_text="Current password", show="*")
        self.current_password.grid(row=5, column=0, padx=18, pady=8, sticky="ew")
        self.new_password = ctk.CTkEntry(maintenance, placeholder_text="New password", show="*")
        self.new_password.grid(row=6, column=0, padx=18, pady=8, sticky="ew")
        make_button(maintenance, "Update Password", self.change_password).grid(
            row=7,
            column=0,
            padx=18,
            pady=12,
            sticky="ew",
        )

    @staticmethod
    def _row(parent, row: int, label: str, widget) -> None:
        ctk.CTkLabel(parent, text=label).grid(row=row, column=0, padx=18, pady=10, sticky="w")
        widget.grid(row=row, column=1, padx=18, pady=10, sticky="ew")

    def save_app_settings(self) -> None:
        camera_index = int(self.camera_menu.get().split(":", 1)[0])
        new_mode = self.mode.get()
        old_mode = self.settings.appearance_mode
        settings = AppSettings(
            camera_index=camera_index,
            recognition_threshold=float(self.threshold.get()),
            appearance_mode=new_mode,
            remember_username=self.settings.remember_username,
            auto_backup=bool(self.auto_backup.get()),
            notification_sound=bool(self.sound.get()),
            liveness_required=bool(self.liveness.get()),
        )
        save_settings(settings)
        self.settings = settings
        
        if new_mode != old_mode:
            messagebox.showinfo("Settings saved", "Application settings were saved. Restarting with new theme...")
            # Schedule the restart after the messagebox closes
            self.after(100, self._restart_for_theme_change)
        else:
            messagebox.showinfo("Settings saved", "Application settings were saved.")

    def _restart_for_theme_change(self) -> None:
        """Restart the app with the new theme."""
        root = self.winfo_toplevel()
        root.quit()
        root.destroy()

    def backup_database(self) -> None:
        path = filedialog.asksaveasfilename(
            defaultextension=".db",
            initialfile="attendance_backup.db",
            filetypes=[("SQLite database", "*.db")],
        )
        destination = self.database.backup_database(Path(path)) if path else self.database.backup_database()
        messagebox.showinfo("Backup complete", f"Database backup saved to:\n{destination}")

    def restore_database(self) -> None:
        path = filedialog.askopenfilename(filetypes=[("SQLite database", "*.db"), ("All files", "*.*")])
        if not path:
            return
        if messagebox.askyesno("Restore database", "Replace the current database with this backup?"):
            self.database.restore_database(Path(path))
            messagebox.showinfo("Restore complete", "Database restored successfully.")

    def optimize_database(self) -> None:
        self.database.optimize()
        messagebox.showinfo("Optimization complete", "Database optimization completed.")

    def change_password(self) -> None:
        current = self.current_password.get()
        new = self.new_password.get()
        if len(new) < 8:
            messagebox.showwarning("Weak password", "Use at least 8 characters for the new password.")
            return
        if self.database.change_admin_password(self.username, current, new):
            self.current_password.delete(0, "end")
            self.new_password.delete(0, "end")
            messagebox.showinfo("Password updated", "Admin password updated successfully.")
        else:
            messagebox.showerror("Password unchanged", "The current password is incorrect.")
