"""Reusable CustomTkinter widgets and helpers."""

from __future__ import annotations

import tkinter as tk
from tkinter import ttk

import customtkinter as ctk
from PIL import Image
import cv2

from config import THEME_BLUE, THEME_BLUE_DARK


def make_button(parent: ctk.CTkBaseClass, text: str, command) -> ctk.CTkButton:
    """Create a consistent primary button."""

    return ctk.CTkButton(
        parent,
        text=text,
        command=command,
        corner_radius=8,
        fg_color=THEME_BLUE,
        hover_color=THEME_BLUE_DARK,
        height=38,
    )


def table(parent: tk.Widget, columns: tuple[str, ...]) -> ttk.Treeview:
    """Create a styled Treeview table."""

    style = ttk.Style()
    style.theme_use("default")
    style.configure("Treeview", rowheight=30, font=("Segoe UI", 10))
    style.configure("Treeview.Heading", font=("Segoe UI Semibold", 10))
    tree = ttk.Treeview(parent, columns=columns, show="headings", height=10)
    for column in columns:
        tree.heading(column, text=column)
        tree.column(column, anchor="center", width=130)
    return tree


def frame_to_ctk_image(frame, size: tuple[int, int]) -> ctk.CTkImage:
    """Convert a BGR OpenCV frame into a CTkImage."""

    rgb = cv2.cvtColor(frame, cv2.COLOR_BGR2RGB)
    image = Image.fromarray(rgb)
    image.thumbnail(size, Image.Resampling.LANCZOS)
    return ctk.CTkImage(light_image=image, dark_image=image, size=image.size)
