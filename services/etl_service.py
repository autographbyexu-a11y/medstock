"""Reusable ETL pipeline for CSV/Excel templates, validation, transformation, and DB loading."""

from __future__ import annotations

from dataclasses import dataclass, field
from datetime import date, datetime, time
from io import BytesIO
from pathlib import Path
from typing import Any, BinaryIO, Dict, List, Optional, Tuple, Union

import numpy as np
import pandas as pd
from sqlalchemy import select
from sqlalchemy.orm import Session

from config import PROCESSED_DATA_DIR, RAW_DATA_DIR, REPORTS_DIR, TEMPLATES_DIR
from models.database_models import (
    Batch,
    Medicine,
    Sale,
    SaleItem,
    Supplier,
)
from services.exceptions import ValidationError
from services.inventory_service import add_batch, add_medicine, add_supplier
from services.sales_service import record_purchase, record_sale


TEMPLATE_SCHEMAS: Dict[str, Dict[str, Any]] = {
    "medicines": {
        "display_name": "Medicine Master",
        "required_columns": [
            "medicine_code",
            "medicine_name",
            "category",
            "unit",
            "minimum_stock_level",
            "default_lead_time_days",
        ],
        "aliases": {
            "med_code": "medicine_code",
            "code": "medicine_code",
            "med_name": "medicine_name",
            "name": "medicine_name",
            "min_stock": "minimum_stock_level",
            "min_stock_level": "minimum_stock_level",
            "lead_time": "default_lead_time_days",
            "lead_time_days": "default_lead_time_days",
        },
        "sample_rows": [
            {
                "medicine_code": "MED-101",
                "medicine_name": "Paracetamol 650mg",
                "category": "Analgesics",
                "unit": "Strips",
                "minimum_stock_level": 30,
                "default_lead_time_days": 5,
            },
            {
                "medicine_code": "MED-102",
                "medicine_name": "Pantoprazole 40mg",
                "category": "Gastrointestinal",
                "unit": "Strips",
                "minimum_stock_level": 25,
                "default_lead_time_days": 7,
            },
        ],
    },
    "suppliers": {
        "display_name": "Supplier Master",
        "required_columns": [
            "supplier_name",
            "contact_information",
            "lead_time_days",
        ],
        "aliases": {
            "supplier": "supplier_name",
            "name": "supplier_name",
            "contact": "contact_information",
            "contact_info": "contact_information",
            "phone_or_email": "contact_information",
            "lead_time": "lead_time_days",
        },
        "sample_rows": [
            {
                "supplier_name": "NorthStar Pharma Supply",
                "contact_information": "+91-98000-11223 | orders@northstar.example",
                "lead_time_days": 5,
            },
            {
                "supplier_name": "HealthBridge Distributors",
                "contact_information": "+91-98000-44556 | desk@healthbridge.example",
                "lead_time_days": 8,
            },
        ],
    },
    "batches": {
        "display_name": "Batch Inventory",
        "required_columns": [
            "medicine_code",
            "supplier_name",
            "batch_number",
            "purchase_date",
            "expiry_date",
            "quantity_received",
            "quantity_on_hand",
            "unit_cost",
        ],
        "aliases": {
            "med_code": "medicine_code",
            "supplier": "supplier_name",
            "batch_no": "batch_number",
            "batch": "batch_number",
            "qty_received": "quantity_received",
            "qty_on_hand": "quantity_on_hand",
            "cost_per_unit": "unit_cost",
        },
        "sample_rows": [
            {
                "medicine_code": "MED-001",
                "supplier_name": "MedLine Pharma Distributors",
                "batch_number": "BATCH-IMP-001",
                "purchase_date": "2026-10-15",
                "expiry_date": "2027-10-15",
                "quantity_received": 120,
                "quantity_on_hand": 95,
                "unit_cost": 18.5,
            }
        ],
    },
    "sales": {
        "display_name": "Historical Sales",
        "required_columns": [
            "sale_date",
            "invoice_number",
            "medicine_code",
            "quantity_sold",
            "selling_price",
        ],
        "optional_columns": ["batch_number"],
        "aliases": {
            "date": "sale_date",
            "invoice": "invoice_number",
            "invoice_no": "invoice_number",
            "med_code": "medicine_code",
            "quantity": "quantity_sold",
            "qty": "quantity_sold",
            "qty_sold": "quantity_sold",
            "price": "selling_price",
            "unit_price": "selling_price",
            "batch_no": "batch_number",
        },
        "sample_rows": [
            {
                "sale_date": "2026-11-20",
                "invoice_number": "IMP-INV-0001",
                "medicine_code": "MED-001",
                "quantity_sold": 5,
                "selling_price": 24.0,
                "batch_number": "",
            }
        ],
    },
    "purchases": {
        "display_name": "Purchases",
        "required_columns": [
            "purchase_date",
            "supplier_name",
            "medicine_code",
            "batch_number",
            "expiry_date",
            "quantity_purchased",
            "unit_cost",
        ],
        "aliases": {
            "date": "purchase_date",
            "supplier": "supplier_name",
            "med_code": "medicine_code",
            "batch_no": "batch_number",
            "batch": "batch_number",
            "qty_purchased": "quantity_purchased",
            "quantity": "quantity_purchased",
            "qty": "quantity_purchased",
            "cost_per_unit": "unit_cost",
        },
        "sample_rows": [
            {
                "purchase_date": "2026-11-25",
                "supplier_name": "MedLine Pharma Distributors",
                "medicine_code": "MED-001",
                "batch_number": "PO-BATCH-901",
                "expiry_date": "2028-02-28",
                "quantity_purchased": 100,
                "unit_cost": 18.0,
            }
        ],
    },
}


@dataclass
class ETLResult:
    """Summary and artifacts returned by ETL validation and transformation."""

    dataset_type: str
    total_rows: int
    accepted_count: int
    rejected_count: int
    accepted_df: pd.DataFrame
    rejected_df: pd.DataFrame
    errors: List[Dict[str, Any]] = field(default_factory=list)
    raw_path: Optional[Path] = None
    processed_path: Optional[Path] = None
    quality_report_path: Optional[Path] = None


def standardize_column_name(col: Any) -> str:
    """Normalize arbitrary CSV/Excel header into snake_case identifier."""
    text = str(col).strip().lower()
    for ch in (" ", "-", "/", "."):
        text = text.replace(ch, "_")
    while "__" in text:
        text = text.replace("__", "_")
    return text.strip("_")


def standardize_dataframe_columns(df: pd.DataFrame, dataset_type: str) -> pd.DataFrame:
    """Standardize header names and apply known column aliases without changing cell data."""
    if dataset_type not in TEMPLATE_SCHEMAS:
        raise ValidationError(f"Unsupported dataset type '{dataset_type}'.")
    schema = TEMPLATE_SCHEMAS[dataset_type]
    aliases: Dict[str, str] = schema.get("aliases", {})

    renamed: Dict[Any, str] = {}
    for col in df.columns:
        norm = standardize_column_name(col)
        renamed[col] = aliases.get(norm, norm)
    return df.rename(columns=renamed)


def read_tabular_file(
    file_source: Union[str, Path, bytes, BytesIO, BinaryIO],
    filename: Optional[str] = None,
) -> Tuple[pd.DataFrame, bytes, str]:
    """Read CSV or Excel source without converting strings prematurely; return (df, raw_bytes, ext)."""
    if isinstance(file_source, (str, Path)):
        path = Path(file_source)
        if not path.exists():
            raise ValidationError(f"File not found: {path}")
        raw_bytes = path.read_bytes()
        inferred_name = filename or path.name
    elif isinstance(file_source, bytes):
        raw_bytes = file_source
        inferred_name = filename or "upload.csv"
    else:
        raw_bytes = file_source.read()
        if hasattr(file_source, "seek"):
            file_source.seek(0)
        inferred_name = filename or getattr(file_source, "name", "upload.csv")

    ext = Path(inferred_name).suffix.lower()
    buffer = BytesIO(raw_bytes)
    try:
        if ext == ".csv":
            df = pd.read_csv(buffer, dtype=str, keep_default_na=True)
        elif ext in {".xlsx", ".xls"}:
            df = pd.read_excel(buffer, dtype=str, keep_default_na=True, engine="openpyxl")
        else:
            raise ValidationError(
                f"Unsupported file format '{ext or 'unknown'}'. Please upload a .csv or .xlsx file."
            )
    except ValidationError:
        raise
    except Exception as exc:
        raise ValidationError(f"Failed to read '{inferred_name}': {exc}") from exc

    return df, raw_bytes, ext


def _is_missing(val: Any) -> bool:
    if val is None:
        return True
    if isinstance(val, float) and np.isnan(val):
        return True
    if pd.isna(val):
        return True
    if isinstance(val, str) and val.strip() == "":
        return True
    return False


def _parse_strict_date(val: Any, field_name: str) -> Tuple[Optional[date], Optional[str]]:
    if _is_missing(val):
        return None, f"{field_name} is missing."
    if isinstance(val, datetime):
        return val.date(), None
    if isinstance(val, date):
        return val, None

    text = str(val).strip()
    # Strip trailing time portion from Excel/ISO datetimes e.g. '2026-10-15 00:00:00'
    for fmt in ("%Y-%m-%d", "%Y/%m/%d", "%d-%m-%Y", "%d/%m/%Y", "%Y-%m-%d %H:%M:%S"):
        try:
            return datetime.strptime(text, fmt).date(), None
        except ValueError:
            continue
    return None, f"{field_name} '{text}' is not a valid date (use YYYY-MM-DD)."


def _parse_numeric(
    val: Any,
    field_name: str,
    allow_zero: bool = True,
    integer_only: bool = False,
) -> Tuple[Optional[float], Optional[str]]:
    if _is_missing(val):
        return None, f"{field_name} is missing."
    text = str(val).strip().replace(",", "")
    try:
        num = float(text)
    except ValueError:
        return None, f"{field_name} '{val}' is not a valid number."
    if not np.isfinite(num):
        return None, f"{field_name} must be a finite number."
    if num < 0:
        return None, f"{field_name} cannot be negative ({num:g})."
    if not allow_zero and num <= 0:
        return None, f"{field_name} must be greater than zero ({num:g})."
    if integer_only:
        if abs(num - round(num)) > 1e-6:
            return None, f"{field_name} must be a whole integer ({num:g})."
        return float(int(round(num))), None
    return round(num, 4), None


def validate_and_transform(
    df_raw: pd.DataFrame,
    dataset_type: str,
    session: Optional[Session] = None,
    raw_bytes: Optional[bytes] = None,
    source_ext: str = ".csv",
    save_artifacts: bool = True,
) -> ETLResult:
    """Validate and standardize an uploaded dataset without silently discarding bad rows."""
    if dataset_type not in TEMPLATE_SCHEMAS:
        raise ValidationError(f"Unsupported dataset type '{dataset_type}'.")

    schema = TEMPLATE_SCHEMAS[dataset_type]
    df = standardize_dataframe_columns(df_raw.copy(), dataset_type)

    missing_cols = [c for c in schema["required_columns"] if c not in df.columns]
    if missing_cols:
        raise ValidationError(
            f"Missing required column(s) for {schema['display_name']}: {', '.join(missing_cols)}"
        )

    existing_med_codes: set[str] = set()
    existing_suppliers_lower: Dict[str, str] = {}
    existing_batches: set[Tuple[str, str]] = set()
    existing_invoices: set[str] = set()

    if session is not None:
        meds = session.scalars(select(Medicine)).all()
        existing_med_codes = {m.medicine_code.upper(): m.medicine_id for m in meds}  # type: ignore[assignment]
        med_id_to_code = {m.medicine_id: m.medicine_code.upper() for m in meds}

        sups = session.scalars(select(Supplier)).all()
        existing_suppliers_lower = {s.supplier_name.lower(): s.supplier_name for s in sups}

        for b in session.scalars(select(Batch)).all():
            code = med_id_to_code.get(b.medicine_id, "")
            if code:
                existing_batches.add((code, b.batch_number))

        existing_invoices = {
            inv for inv in session.scalars(select(Sale.invoice_number)).all()
        }

    accepted_rows: List[Dict[str, Any]] = []
    rejected_rows: List[Dict[str, Any]] = []
    errors: List[Dict[str, Any]] = []

    seen_keys: set[Any] = set()

    for idx, row in df.iterrows():
        row_num = int(idx) + 2  # 1-based data row + header row
        row_errors: List[str] = []
        cleaned: Dict[str, Any] = {}

        if dataset_type == "medicines":
            code = "" if _is_missing(row["medicine_code"]) else str(row["medicine_code"]).strip().upper()
            name = "" if _is_missing(row["medicine_name"]) else str(row["medicine_name"]).strip()
            cat = "" if _is_missing(row["category"]) else str(row["category"]).strip()
            unit = "" if _is_missing(row["unit"]) else str(row["unit"]).strip()

            if not code:
                row_errors.append("medicine_code is missing.")
            if not name:
                row_errors.append("medicine_name is missing.")
            if not cat:
                row_errors.append("category is missing.")
            if not unit:
                row_errors.append("unit is missing.")

            min_stock, err_ms = _parse_numeric(row["minimum_stock_level"], "minimum_stock_level", allow_zero=True)
            if err_ms:
                row_errors.append(err_ms)

            lead_days, err_lt = _parse_numeric(
                row["default_lead_time_days"], "default_lead_time_days", allow_zero=True, integer_only=True
            )
            if err_lt:
                row_errors.append(err_lt)

            if code:
                if code in seen_keys:
                    row_errors.append(f"Duplicate medicine_code '{code}' inside uploaded file.")
                elif code in existing_med_codes:
                    row_errors.append(f"Medicine code '{code}' already exists in database.")

            if not row_errors:
                seen_keys.add(code)
                cleaned = {
                    "medicine_code": code,
                    "medicine_name": name,
                    "category": cat,
                    "unit": unit,
                    "minimum_stock_level": float(min_stock),
                    "default_lead_time_days": int(lead_days),
                }

        elif dataset_type == "suppliers":
            sup_name = "" if _is_missing(row["supplier_name"]) else str(row["supplier_name"]).strip()
            contact = "" if _is_missing(row["contact_information"]) else str(row["contact_information"]).strip()
            if not sup_name:
                row_errors.append("supplier_name is missing.")
            lead_days, err_lt = _parse_numeric(
                row["lead_time_days"], "lead_time_days", allow_zero=True, integer_only=True
            )
            if err_lt:
                row_errors.append(err_lt)

            if sup_name:
                key = sup_name.lower()
                if key in seen_keys:
                    row_errors.append(f"Duplicate supplier_name '{sup_name}' inside uploaded file.")
                elif key in existing_suppliers_lower:
                    row_errors.append(f"Supplier '{sup_name}' already exists in database.")

            if not row_errors:
                seen_keys.add(sup_name.lower())
                cleaned = {
                    "supplier_name": sup_name,
                    "contact_information": contact,
                    "lead_time_days": int(lead_days),
                }

        elif dataset_type == "batches":
            med_code = "" if _is_missing(row["medicine_code"]) else str(row["medicine_code"]).strip().upper()
            sup_name = "" if _is_missing(row["supplier_name"]) else str(row["supplier_name"]).strip()
            batch_no = "" if _is_missing(row["batch_number"]) else str(row["batch_number"]).strip()

            if not med_code:
                row_errors.append("medicine_code is missing.")
            elif session is not None and med_code not in existing_med_codes:
                row_errors.append(f"Unknown medicine_code '{med_code}' (not found in Medicines master).")

            if not sup_name:
                row_errors.append("supplier_name is missing.")
            elif session is not None and sup_name.lower() not in existing_suppliers_lower:
                row_errors.append(f"Unknown supplier_name '{sup_name}' (not found in Suppliers master).")

            if not batch_no:
                row_errors.append("batch_number is missing.")

            p_date, err_p = _parse_strict_date(row["purchase_date"], "purchase_date")
            e_date, err_e = _parse_strict_date(row["expiry_date"], "expiry_date")
            if err_p:
                row_errors.append(err_p)
            if err_e:
                row_errors.append(err_e)
            if p_date and e_date and e_date <= p_date:
                row_errors.append(
                    f"Invalid expiry_date ({e_date}): must be strictly after purchase_date ({p_date})."
                )

            q_rec, err_qr = _parse_numeric(row["quantity_received"], "quantity_received", allow_zero=False)
            q_hand, err_qh = _parse_numeric(row["quantity_on_hand"], "quantity_on_hand", allow_zero=True)
            u_cost, err_uc = _parse_numeric(row["unit_cost"], "unit_cost", allow_zero=True)
            if err_qr:
                row_errors.append(err_qr)
            if err_qh:
                row_errors.append(err_qh)
            if err_uc:
                row_errors.append(err_uc)
            if q_rec is not None and q_hand is not None and q_hand > q_rec:
                row_errors.append(
                    f"quantity_on_hand ({q_hand:g}) cannot exceed quantity_received ({q_rec:g})."
                )

            if med_code and batch_no:
                key = (med_code, batch_no)
                if key in seen_keys:
                    row_errors.append(
                        f"Duplicate batch '{batch_no}' for medicine '{med_code}' inside uploaded file."
                    )
                elif key in existing_batches:
                    row_errors.append(
                        f"Batch '{batch_no}' for medicine '{med_code}' already exists in database."
                    )

            if not row_errors:
                seen_keys.add((med_code, batch_no))
                cleaned = {
                    "medicine_code": med_code,
                    "supplier_name": existing_suppliers_lower.get(sup_name.lower(), sup_name),
                    "batch_number": batch_no,
                    "purchase_date": p_date,
                    "expiry_date": e_date,
                    "quantity_received": float(q_rec),
                    "quantity_on_hand": float(q_hand),
                    "unit_cost": float(u_cost),
                }

        elif dataset_type == "sales":
            s_date, err_sd = _parse_strict_date(row["sale_date"], "sale_date")
            if err_sd:
                row_errors.append(err_sd)

            inv_no = "" if _is_missing(row["invoice_number"]) else str(row["invoice_number"]).strip()
            med_code = "" if _is_missing(row["medicine_code"]) else str(row["medicine_code"]).strip().upper()
            batch_no = (
                ""
                if "batch_number" not in df.columns or _is_missing(row.get("batch_number"))
                else str(row.get("batch_number")).strip()
            )

            if not inv_no:
                row_errors.append("invoice_number is missing.")
            elif inv_no in existing_invoices:
                row_errors.append(f"Invoice number '{inv_no}' already exists in database.")

            if not med_code:
                row_errors.append("medicine_code is missing.")
            elif session is not None and med_code not in existing_med_codes:
                row_errors.append(f"Unknown medicine_code '{med_code}' (not found in Medicines master).")

            q_sold, err_qs = _parse_numeric(row["quantity_sold"], "quantity_sold", allow_zero=False)
            price, err_sp = _parse_numeric(row["selling_price"], "selling_price", allow_zero=True)
            if err_qs:
                row_errors.append(err_qs)
            if err_sp:
                row_errors.append(err_sp)

            if batch_no and med_code and session is not None and (med_code, batch_no) not in existing_batches:
                row_errors.append(
                    f"Specified batch_number '{batch_no}' does not exist for medicine '{med_code}'."
                )

            if inv_no and med_code:
                dup_key = (inv_no, med_code, batch_no)
                if dup_key in seen_keys:
                    row_errors.append(
                        f"Duplicate sale line ({inv_no}, {med_code}, {batch_no or 'no-batch'}) in file."
                    )

            if not row_errors:
                seen_keys.add((inv_no, med_code, batch_no))
                cleaned = {
                    "sale_date": s_date,
                    "invoice_number": inv_no,
                    "medicine_code": med_code,
                    "quantity_sold": float(q_sold),
                    "selling_price": float(price),
                    "batch_number": batch_no,
                }

        elif dataset_type == "purchases":
            p_date, err_pd = _parse_strict_date(row["purchase_date"], "purchase_date")
            e_date, err_ed = _parse_strict_date(row["expiry_date"], "expiry_date")
            if err_pd:
                row_errors.append(err_pd)
            if err_ed:
                row_errors.append(err_ed)
            if p_date and e_date and e_date <= p_date:
                row_errors.append(
                    f"Invalid expiry_date ({e_date}): must be strictly after purchase_date ({p_date})."
                )

            sup_name = "" if _is_missing(row["supplier_name"]) else str(row["supplier_name"]).strip()
            med_code = "" if _is_missing(row["medicine_code"]) else str(row["medicine_code"]).strip().upper()
            batch_no = "" if _is_missing(row["batch_number"]) else str(row["batch_number"]).strip()

            if not sup_name:
                row_errors.append("supplier_name is missing.")
            elif session is not None and sup_name.lower() not in existing_suppliers_lower:
                row_errors.append(f"Unknown supplier_name '{sup_name}' (not found in Suppliers master).")

            if not med_code:
                row_errors.append("medicine_code is missing.")
            elif session is not None and med_code not in existing_med_codes:
                row_errors.append(f"Unknown medicine_code '{med_code}' (not found in Medicines master).")

            if not batch_no:
                row_errors.append("batch_number is missing.")

            q_pur, err_qp = _parse_numeric(row["quantity_purchased"], "quantity_purchased", allow_zero=False)
            u_cost, err_uc = _parse_numeric(row["unit_cost"], "unit_cost", allow_zero=True)
            if err_qp:
                row_errors.append(err_qp)
            if err_uc:
                row_errors.append(err_uc)

            if med_code and batch_no:
                key = (med_code, batch_no)
                if key in seen_keys:
                    row_errors.append(
                        f"Duplicate purchase batch '{batch_no}' for '{med_code}' inside uploaded file."
                    )
                elif key in existing_batches:
                    row_errors.append(
                        f"Batch '{batch_no}' for medicine '{med_code}' already exists in database."
                    )

            if not row_errors:
                seen_keys.add((med_code, batch_no))
                cleaned = {
                    "purchase_date": p_date,
                    "supplier_name": existing_suppliers_lower.get(sup_name.lower(), sup_name),
                    "medicine_code": med_code,
                    "batch_number": batch_no,
                    "expiry_date": e_date,
                    "quantity_purchased": float(q_pur),
                    "unit_cost": float(u_cost),
                }

        if row_errors:
            err_msg = " | ".join(row_errors)
            rej = dict(row.to_dict())
            rej["row_number"] = row_num
            rej["validation_errors"] = err_msg
            rejected_rows.append(rej)
            errors.append({"row_number": row_num, "errors": err_msg})
        else:
            accepted_rows.append(cleaned)

    accepted_df = pd.DataFrame(accepted_rows)
    rejected_df = pd.DataFrame(rejected_rows)

    raw_path: Optional[Path] = None
    processed_path: Optional[Path] = None
    quality_report_path: Optional[Path] = None

    if save_artifacts:
        ts = datetime.now().strftime("%Y%m%d_%H%M%S")
        if raw_bytes is not None:
            raw_path = RAW_DATA_DIR / f"{dataset_type}_{ts}{source_ext or '.csv'}"
            raw_path.write_bytes(raw_bytes)
        else:
            raw_path = RAW_DATA_DIR / f"{dataset_type}_{ts}.csv"
            df_raw.to_csv(raw_path, index=False)

        processed_path = PROCESSED_DATA_DIR / f"{dataset_type}_cleaned_{ts}.csv"
        accepted_df.to_csv(processed_path, index=False)

        quality_report_path = REPORTS_DIR / f"data_quality_{dataset_type}_{ts}.csv"
        if not rejected_df.empty:
            rejected_df.to_csv(quality_report_path, index=False)
        else:
            pd.DataFrame(
                [{"status": "All rows passed validation", "total_rows": len(df)}]
            ).to_csv(quality_report_path, index=False)

    return ETLResult(
        dataset_type=dataset_type,
        total_rows=int(len(df)),
        accepted_count=int(len(accepted_df)),
        rejected_count=int(len(rejected_df)),
        accepted_df=accepted_df,
        rejected_df=rejected_df,
        errors=errors,
        raw_path=raw_path,
        processed_path=processed_path,
        quality_report_path=quality_report_path,
    )


def commit_etl_result(
    session: Session,
    etl_result: ETLResult,
    sales_deduct_inventory: bool = False,
) -> Dict[str, int]:
    """Persist validated rows from an ETLResult into the relational database."""
    df = etl_result.accepted_df
    if df.empty:
        return {"inserted": 0}

    dtype = etl_result.dataset_type
    inserted = 0

    if dtype == "medicines":
        for _, r in df.iterrows():
            add_medicine(
                session=session,
                medicine_code=r["medicine_code"],
                medicine_name=r["medicine_name"],
                category=r["category"],
                unit=r["unit"],
                minimum_stock_level=float(r["minimum_stock_level"]),
                default_lead_time_days=int(r["default_lead_time_days"]),
            )
            inserted += 1

    elif dtype == "suppliers":
        for _, r in df.iterrows():
            add_supplier(
                session=session,
                supplier_name=r["supplier_name"],
                contact_information=r["contact_information"],
                lead_time_days=int(r["lead_time_days"]),
            )
            inserted += 1

    elif dtype == "batches":
        med_map = {m.medicine_code.upper(): m.medicine_id for m in session.scalars(select(Medicine)).all()}
        sup_map = {s.supplier_name.lower(): s.supplier_id for s in session.scalars(select(Supplier)).all()}
        for _, r in df.iterrows():
            add_batch(
                session=session,
                medicine_id=med_map[r["medicine_code"].upper()],
                supplier_id=sup_map[r["supplier_name"].lower()],
                batch_number=r["batch_number"],
                purchase_date=r["purchase_date"],
                expiry_date=r["expiry_date"],
                quantity_received=float(r["quantity_received"]),
                quantity_on_hand=float(r["quantity_on_hand"]),
                unit_cost=float(r["unit_cost"]),
                movement_type="OPENING_STOCK",
                notes="Imported via Batch Inventory ETL",
            )
            inserted += 1

    elif dtype == "purchases":
        med_map = {m.medicine_code.upper(): m.medicine_id for m in session.scalars(select(Medicine)).all()}
        sup_map = {s.supplier_name.lower(): s.supplier_id for s in session.scalars(select(Supplier)).all()}
        for _, r in df.iterrows():
            record_purchase(
                session=session,
                supplier_id=sup_map[r["supplier_name"].lower()],
                medicine_id=med_map[r["medicine_code"].upper()],
                batch_number=r["batch_number"],
                purchase_date=r["purchase_date"],
                expiry_date=r["expiry_date"],
                quantity_purchased=float(r["quantity_purchased"]),
                unit_cost=float(r["unit_cost"]),
                reference=f"ETL-PO-{r['batch_number']}",
            )
            inserted += 1

    elif dtype == "sales":
        med_map = {m.medicine_code.upper(): m.medicine_id for m in session.scalars(select(Medicine)).all()}
        batch_map = {
            (b.medicine_id, b.batch_number): b.batch_id
            for b in session.scalars(select(Batch)).all()
        }
        grouped = df.groupby("invoice_number", sort=False)
        for inv_no, group in grouped:
            sale_date = group.iloc[0]["sale_date"]
            if sales_deduct_inventory:
                items = [
                    {
                        "medicine_id": med_map[r["medicine_code"].upper()],
                        "quantity": float(r["quantity_sold"]),
                        "selling_price": float(r["selling_price"]),
                    }
                    for _, r in group.iterrows()
                ]
                record_sale(
                    session=session,
                    sale_date=sale_date,
                    items=items,
                    invoice_number=str(inv_no),
                )
                inserted += len(items)
            else:
                sale = Sale(sale_date=sale_date, invoice_number=str(inv_no), is_demo=False)
                session.add(sale)
                session.flush()
                for _, r in group.iterrows():
                    med_id = med_map[r["medicine_code"].upper()]
                    b_no = str(r.get("batch_number", "") or "").strip()
                    batch_id = batch_map.get((med_id, b_no)) if b_no else None
                    qty = float(r["quantity_sold"])
                    sale_item = SaleItem(
                        sale_id=sale.sale_id,
                        medicine_id=med_id,
                        quantity_sold=qty,
                        selling_price=float(r["selling_price"]),
                        allocated_batch_id=batch_id,
                        allocated_quantity=qty if batch_id is not None else 0.0,
                    )
                    session.add(sale_item)
                    inserted += 1
                session.flush()

    return {"inserted": inserted}


def get_template_dataframe(dataset_type: str) -> pd.DataFrame:
    """Return a clean sample template DataFrame for the requested dataset type."""
    if dataset_type not in TEMPLATE_SCHEMAS:
        raise ValidationError(f"Unknown template type '{dataset_type}'.")
    schema = TEMPLATE_SCHEMAS[dataset_type]
    cols = schema["required_columns"] + schema.get("optional_columns", [])
    return pd.DataFrame(schema["sample_rows"], columns=cols)


def get_template_bytes(dataset_type: str, file_format: str = "csv") -> bytes:
    """Generate downloadable CSV or Excel template bytes."""
    df = get_template_dataframe(dataset_type)
    if file_format.lower() == "csv":
        return df.to_csv(index=False).encode("utf-8")
    if file_format.lower() in {"xlsx", "excel"}:
        buf = BytesIO()
        with pd.ExcelWriter(buf, engine="openpyxl") as writer:
            df.to_excel(writer, index=False, sheet_name=dataset_type[:31])
        return buf.getvalue()
    raise ValidationError(f"Unsupported export format '{file_format}'.")


def generate_all_template_files(output_dir: Optional[Path] = None) -> List[Path]:
    """Write CSV and Excel templates for all 5 master/transactional datasets to disk."""
    target_dir = output_dir or TEMPLATES_DIR
    target_dir.mkdir(parents=True, exist_ok=True)
    written: List[Path] = []
    for key in TEMPLATE_SCHEMAS:
        csv_path = target_dir / f"{key}_template.csv"
        xlsx_path = target_dir / f"{key}_template.xlsx"
        csv_path.write_bytes(get_template_bytes(key, "csv"))
        xlsx_path.write_bytes(get_template_bytes(key, "xlsx"))
        written.extend([csv_path, xlsx_path])
    return written
