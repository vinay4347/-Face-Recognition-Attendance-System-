"""Attendance report generation and export screen."""

from __future__ import annotations

from datetime import datetime
from pathlib import Path
from tkinter import filedialog, messagebox

import customtkinter as ctk
import matplotlib.pyplot as plt
from matplotlib.backends.backend_pdf import PdfPages
import pandas as pd

from config import REPORTS_DIR
from database import DatabaseManager
from gui.common import make_button, table


class ReportsFrame(ctk.CTkFrame):
    """Generate daily, weekly, monthly, student-wise, and department reports."""

    def __init__(self, parent, database: DatabaseManager) -> None:
        super().__init__(parent, corner_radius=0)
        self.database = database
        self.dataframe = pd.DataFrame()
        self._build()
        self.generate()

    def _build(self) -> None:
        self.grid_columnconfigure(0, weight=1)
        self.grid_rowconfigure(2, weight=1)
        ctk.CTkLabel(
            self,
            text="Reports",
            font=ctk.CTkFont("Segoe UI", 28, "bold"),
        ).grid(row=0, column=0, sticky="w", padx=28, pady=(26, 12))

        filters = ctk.CTkFrame(self, fg_color="transparent")
        filters.grid(row=1, column=0, sticky="ew", padx=28, pady=8)
        self.report_type = ctk.CTkOptionMenu(
            filters,
            values=["Daily", "Weekly", "Monthly", "Student-wise", "Department-wise"],
        )
        self.report_type.grid(row=0, column=0, padx=(0, 8))
        self.student_id = ctk.CTkEntry(filters, placeholder_text="Student ID")
        self.student_id.grid(row=0, column=1, padx=8)
        self.department = ctk.CTkOptionMenu(filters, values=["All"] + self.database.departments())
        self.department.grid(row=0, column=2, padx=8)
        make_button(filters, "Generate", self.generate).grid(row=0, column=3, padx=8)
        make_button(filters, "Excel", self.export_excel).grid(row=0, column=4, padx=8)
        make_button(filters, "CSV", self.export_csv).grid(row=0, column=5, padx=8)
        make_button(filters, "PDF", self.export_pdf).grid(row=0, column=6, padx=8)

        self.tree = table(self, ("Student ID", "Name", "Department", "Date", "Time", "Status"))
        self.tree.grid(row=2, column=0, sticky="nsew", padx=28, pady=10)
        self.summary = ctk.CTkLabel(self, text="")
        self.summary.grid(row=3, column=0, sticky="w", padx=28, pady=(0, 16))

    def generate(self) -> None:
        report_type = self.report_type.get()
        student_id = self.student_id.get().strip() if report_type == "Student-wise" else ""
        department = self.department.get() if report_type == "Department-wise" else ""
        self.dataframe = self.database.report_dataframe(report_type, student_id, department)
        self.tree.delete(*self.tree.get_children())
        for row in self.dataframe.to_dict("records"):
            self.tree.insert(
                "",
                "end",
                values=(
                    row.get("student_id", ""),
                    row.get("name", ""),
                    row.get("department", ""),
                    row.get("date", ""),
                    row.get("time", ""),
                    row.get("status", ""),
                ),
            )
        total = len(self.dataframe)
        departments = self.dataframe["department"].nunique() if total else 0
        self.summary.configure(text=f"Rows: {total} | Departments: {departments}")

    def _default_path(self, suffix: str) -> Path:
        REPORTS_DIR.mkdir(parents=True, exist_ok=True)
        stamp = datetime.now().strftime("%Y%m%d_%H%M%S")
        return REPORTS_DIR / f"attendance_{self.report_type.get().lower()}_{stamp}.{suffix}"

    def _ensure_data(self) -> bool:
        if self.dataframe.empty:
            messagebox.showinfo("No data", "Generate a report with attendance rows before exporting.")
            return False
        return True

    def export_excel(self) -> None:
        if not self._ensure_data():
            return
        path = filedialog.asksaveasfilename(
            defaultextension=".xlsx",
            initialfile=self._default_path("xlsx").name,
            filetypes=[("Excel workbook", "*.xlsx")],
        )
        if path:
            self.dataframe.to_excel(path, index=False)
            messagebox.showinfo("Export complete", f"Saved Excel report to:\n{path}")

    def export_csv(self) -> None:
        if not self._ensure_data():
            return
        path = filedialog.asksaveasfilename(
            defaultextension=".csv",
            initialfile=self._default_path("csv").name,
            filetypes=[("CSV file", "*.csv")],
        )
        if path:
            self.dataframe.to_csv(path, index=False)
            messagebox.showinfo("Export complete", f"Saved CSV report to:\n{path}")

    def export_pdf(self) -> None:
        if not self._ensure_data():
            return
        path = filedialog.asksaveasfilename(
            defaultextension=".pdf",
            initialfile=self._default_path("pdf").name,
            filetypes=[("PDF report", "*.pdf")],
        )
        if not path:
            return
        with PdfPages(path) as pdf:
            fig, ax = plt.subplots(figsize=(10, 5))
            counts = self.dataframe.groupby("department")["student_id"].count()
            counts.plot(kind="bar", ax=ax, color="#1f6feb")
            ax.set_title("Attendance by Department")
            ax.set_ylabel("Present Count")
            ax.set_xlabel("Department")
            fig.tight_layout()
            pdf.savefig(fig)
            plt.close(fig)

            fig, ax = plt.subplots(figsize=(10, 5))
            ax.axis("off")
            table_data = self.dataframe.head(25).values.tolist()
            ax.table(
                cellText=table_data,
                colLabels=list(self.dataframe.columns),
                loc="center",
                cellLoc="center",
            )
            ax.set_title("Attendance Records")
            fig.tight_layout()
            pdf.savefig(fig)
            plt.close(fig)
        messagebox.showinfo("Export complete", f"Saved PDF report to:\n{path}")
