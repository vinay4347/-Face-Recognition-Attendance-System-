"""Application configuration, paths, and persisted user settings."""

from __future__ import annotations

import json
import os
from dataclasses import asdict, dataclass
from pathlib import Path


APP_NAME = "AI Face Recognition Attendance"
BASE_DIR = Path(__file__).resolve().parent
DATABASE_DIR = BASE_DIR / "database"
DATASET_DIR = BASE_DIR / "dataset"
MODELS_DIR = BASE_DIR / "models"
REPORTS_DIR = BASE_DIR / "reports"
ASSETS_DIR = BASE_DIR / "assets"
LOGS_DIR = BASE_DIR / "logs"
DATABASE_PATH = DATABASE_DIR / "attendance.db"
SETTINGS_PATH = BASE_DIR / "settings.json"
BACKUP_DIR = BASE_DIR / "backups"
ENCODINGS_FILE = MODELS_DIR / "face_encodings.pkl"

os.environ.setdefault("MPLCONFIGDIR", str(LOGS_DIR / "matplotlib"))

DEFAULT_ADMIN_USERNAME = "admin"
DEFAULT_ADMIN_PASSWORD = "admin123"

THEME_BLUE = "#1f6feb"
THEME_BLUE_DARK = "#1158c7"
THEME_BG_LIGHT = "#f7faff"
THEME_PANEL_LIGHT = "#ffffff"
THEME_TEXT = "#1f2937"


@dataclass(slots=True)
class AppSettings:
    """Settings stored in settings.json and editable from the Settings page."""

    camera_index: int = 0
    recognition_threshold: float = 0.52
    appearance_mode: str = "Light"
    remember_username: str = ""
    auto_backup: bool = True
    notification_sound: bool = True
    liveness_required: bool = False


def ensure_directories() -> None:
    """Create runtime directories used by the application."""

    for path in (
        DATABASE_DIR,
        DATASET_DIR,
        MODELS_DIR,
        REPORTS_DIR,
        ASSETS_DIR,
        LOGS_DIR,
        BACKUP_DIR,
    ):
        path.mkdir(parents=True, exist_ok=True)


def load_settings() -> AppSettings:
    """Load settings from disk, falling back to defaults if the file is absent."""

    ensure_directories()
    if not SETTINGS_PATH.exists():
        settings = AppSettings()
        save_settings(settings)
        return settings

    try:
        data = json.loads(SETTINGS_PATH.read_text(encoding="utf-8"))
        defaults = asdict(AppSettings())
        defaults.update({key: data[key] for key in defaults.keys() & data.keys()})
        return AppSettings(**defaults)
    except (OSError, json.JSONDecodeError, TypeError, ValueError):
        settings = AppSettings()
        save_settings(settings)
        return settings


def save_settings(settings: AppSettings) -> None:
    """Persist settings to settings.json."""

    ensure_directories()
    SETTINGS_PATH.write_text(
        json.dumps(asdict(settings), indent=2),
        encoding="utf-8",
    )
