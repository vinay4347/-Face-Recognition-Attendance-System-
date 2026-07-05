"""Application entry point."""

from __future__ import annotations

import logging
from datetime import date

import customtkinter as ctk

from config import APP_NAME, LOGS_DIR, load_settings, ensure_directories
from database import DatabaseManager
from gui.login import LoginWindow


def configure_logging() -> None:
    """Configure file logging for troubleshooting production installs."""

    ensure_directories()
    logging.basicConfig(
        filename=LOGS_DIR / "app.log",
        level=logging.INFO,
        format="%(asctime)s [%(levelname)s] %(name)s: %(message)s",
    )


def main() -> None:
    """Start the desktop application."""

    configure_logging()
    ctk.set_default_color_theme("blue")
    settings = load_settings()
    ctk.set_appearance_mode(settings.appearance_mode)
    database = DatabaseManager()
    marker = LOGS_DIR / "last_backup.txt"
    backed_up_today = marker.exists() and marker.read_text(encoding="utf-8").strip() == date.today().isoformat()
    if settings.auto_backup and not backed_up_today:
        try:
            database.backup_database()
            marker.write_text(date.today().isoformat(), encoding="utf-8")
        except OSError as exc:
            logging.warning("Automatic database backup failed: %s", exc)
    app = LoginWindow(database)
    app.title(APP_NAME)
    app.mainloop()


if __name__ == "__main__":
    main()
