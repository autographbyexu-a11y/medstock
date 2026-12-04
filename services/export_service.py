"""CSV and Excel export utilities for reports and data-quality logs."""

from __future__ import annotations

from io import BytesIO
from pathlib import Path
from typing import Optional

import pandas as pd

from config import REPORTS_DIR


def dataframe_to_csv_bytes(df: pd.DataFrame) -> bytes:
    """Serialize DataFrame to UTF-8 CSV bytes."""
    return df.to_csv(index=False).encode("utf-8")


def dataframe_to_excel_bytes(
    df: pd.DataFrame,
    sheet_name: str = "Report",
    report_title: str = "MedStock Analytics Report",
    include_synthetic_notice: bool = False,
) -> bytes:
    """Serialize DataFrame to an Excel (.xlsx) workbook with an optional Metadata sheet."""
    buf = BytesIO()
    safe_sheet = (sheet_name or "Report")[:31]
    with pd.ExcelWriter(buf, engine="openpyxl") as writer:
        df.to_excel(writer, index=False, sheet_name=safe_sheet)
        meta_rows = [
            {"Field": "Application", "Value": "MedStock Analytics"},
            {"Field": "Report", "Value": report_title},
            {"Field": "Row Count", "Value": len(df)},
            {
                "Field": "Data Provenance",
                "Value": (
                    "Contains SYNTHETIC DEMO DATA records (for demonstration only)"
                    if include_synthetic_notice
                    else "User / Database records"
                ),
            },
            {
                "Field": "Disclaimer",
                "Value": "Inventory analytics decision-support only. No medical diagnosis or auto-purchasing.",
            },
        ]
        pd.DataFrame(meta_rows).to_excel(writer, index=False, sheet_name="Metadata")
    return buf.getvalue()


def get_latest_data_quality_report(reports_dir: Optional[Path] = None) -> tuple[pd.DataFrame, Optional[Path]]:
    """Load the most recent ETL data-quality CSV report if present."""
    target = reports_dir or REPORTS_DIR
    files = sorted(target.glob("data_quality_*.csv"), key=lambda p: p.stat().st_mtime, reverse=True)
    if not files:
        return (
            pd.DataFrame(
                [
                    {
                        "status": "No ETL imports executed yet.",
                        "note": "Upload a CSV or Excel file in Data Import & Export to generate a data-quality report.",
                    }
                ]
            ),
            None,
        )
    latest = files[0]
    return pd.read_csv(latest), latest
