"""Admin login window."""

from __future__ import annotations

import customtkinter as ctk
from dataclasses import replace
from tkinter import messagebox

from config import APP_NAME, load_settings, save_settings
from database import DatabaseManager
from gui.common import make_button


class LoginWindow(ctk.CTk):
    """Secure admin login screen with remember-me support."""

    def __init__(self, database: DatabaseManager) -> None:
        super().__init__()
        self.database = database
        self.settings = load_settings()
        ctk.set_appearance_mode(self.settings.appearance_mode)
        self.geometry("980x620")
        self.minsize(760, 520)
        self._build()

    def _build(self) -> None:
        self.grid_columnconfigure((0, 1), weight=1)
        self.grid_rowconfigure(0, weight=1)

        hero = ctk.CTkFrame(self, fg_color="#eaf3ff", corner_radius=0)
        hero.grid(row=0, column=0, sticky="nsew")
        hero.grid_rowconfigure(0, weight=1)
        title = ctk.CTkLabel(
            hero,
            text=APP_NAME,
            font=ctk.CTkFont("Segoe UI", 30, "bold"),
            text_color="#0f3b74",
            wraplength=360,
        )
        title.grid(row=0, column=0, padx=50)
        subtitle = ctk.CTkLabel(
            hero,
            text="Secure desktop attendance with real-time recognition.",
            font=ctk.CTkFont("Segoe UI", 15),
            text_color="#335f92",
            wraplength=340,
        )
        subtitle.grid(row=1, column=0, padx=50, pady=(0, 80))

        panel = ctk.CTkFrame(self, corner_radius=0)
        panel.grid(row=0, column=1, sticky="nsew")
        panel.grid_columnconfigure(0, weight=1)
        ctk.CTkLabel(
            panel,
            text="Admin Login",
            font=ctk.CTkFont("Segoe UI", 28, "bold"),
        ).grid(row=0, column=0, pady=(105, 24))

        self.username = ctk.CTkEntry(panel, placeholder_text="Username", height=42)
        self.username.grid(row=1, column=0, padx=80, pady=8, sticky="ew")
        self.username.insert(0, self.settings.remember_username)
        self.password = ctk.CTkEntry(panel, placeholder_text="Password", show="*", height=42)
        self.password.grid(row=2, column=0, padx=80, pady=8, sticky="ew")
        self.remember = ctk.CTkCheckBox(panel, text="Remember Me")
        self.remember.grid(row=3, column=0, padx=80, pady=(8, 18), sticky="w")
        if self.settings.remember_username:
            self.remember.select()

        make_button(panel, "Login", self._login).grid(row=4, column=0, padx=80, sticky="ew")
        ctk.CTkLabel(
            panel,
            text="Default account: admin / admin123",
            font=ctk.CTkFont("Segoe UI", 12),
            text_color="#6b7280",
        ).grid(row=5, column=0, pady=18)
        self.bind("<Return>", lambda _event: self._login())

    def _login(self) -> None:
        username = self.username.get().strip()
        password = self.password.get()
        if not username or not password:
            messagebox.showwarning("Missing details", "Please enter your username and password.")
            return
        if not self.database.verify_admin(username, password):
            messagebox.showerror("Login failed", "The username or password is incorrect.")
            return

        settings = replace(self.settings)
        settings.remember_username = username if self.remember.get() else ""
        save_settings(settings)
        from gui.dashboard import DashboardWindow

        self.destroy()
        dashboard = DashboardWindow(self.database, username)
        dashboard.mainloop()
