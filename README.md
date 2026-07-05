# AI Face Recognition Attendance System

A Windows desktop attendance application built with Python, CustomTkinter, OpenCV,
`face_recognition`, SQLite, Pandas, OpenPyXL, Pillow, NumPy, and Matplotlib.

## Features

- Secure admin login with salted PBKDF2 password hashing and remember-me support.
- Modern dashboard with total students, present today, absent today, attendance
  percentage, current date/time, and recent attendance.
- Student registration with profile details, webcam capture of 30 face images,
  averaged face encoding generation, and model training.
- Real-time webcam recognition for multiple faces with labels, confidence,
  unknown-face handling, FPS display, liveness heuristic, and automatic attendance.
- One attendance record per student per day, enforced by SQLite.
- Attendance records table with search, date filter, department filter, edit,
  delete, and refresh.
- Daily, weekly, monthly, student-wise, and department-wise reports.
- Export reports to Excel, CSV, and PDF with a department chart.
- Settings for camera selection, confidence threshold, light/dark mode, database
  backup/restore, admin password changes, notification sound, and liveness checks.
- Startup database backup, database optimization, friendly dialogs, and logging.

## Installation

Python 3.11 or 3.12 is recommended for the smoothest Windows install. On Windows,
installing `dlib` and `face_recognition` requires either Visual Studio Build Tools
with C++ support or a compatible prebuilt `dlib` wheel. Python 3.13 may attempt to
build `dlib` from source and fail if C++ build tools are not installed.

```powershell
pip install -r requirements.txt
python main.py
```

Default admin login:

```text
Username: admin
Password: admin123
```

Change the default password from Settings after the first login.

## Project Structure

```text
main.py                 Application entry point
config.py               Paths, constants, and JSON settings
database.py             SQLite schema and data access layer
gui/                    CustomTkinter screens
face/                   Camera, registration, training, and recognition modules
database/               SQLite database location
dataset/                Captured student face images
models/                 Student and aggregate face encodings
reports/                Suggested export location
assets/                 Images and branding assets
logs/                   Application log and backup marker
backups/                Automatic database backups
```

## User Manual

1. Launch the app with `python main.py`.
2. Log in with the admin account.
3. Open Register Student, enter all profile fields, then choose Save and Capture
   Faces. Keep exactly one face visible until the progress bar reaches 100%.
4. Open Take Attendance and start the camera. Recognized students are marked
   present automatically once per day.
5. Use Attendance Records to search, filter, edit, delete, and refresh rows.
6. Use Reports to generate a report and export it as Excel, CSV, or PDF.
7. Use Settings to select a camera, tune recognition threshold, toggle dark mode,
   back up or restore the database, optimize SQLite, and change the admin password.

## Operational Notes

- Use clear lighting and a front-facing camera for best accuracy.
- Lowering the recognition threshold makes matching stricter; raising it makes
  matching more permissive.
- The basic liveness option rejects blurry or low-texture frames, but it is not a
  replacement for dedicated anti-spoofing hardware or a trained liveness model.
- Attendance data is stored locally in `database/attendance.db`.
- Face encodings are stored locally in `models/`.
