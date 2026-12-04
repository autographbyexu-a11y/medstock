"""Inventory, medicine, supplier, batch, and stock movement operations."""

from __future__ import annotations

from datetime import date, datetime, time, timezone
from typing import Optional

import pandas as pd
from sqlalchemy import func, select
from sqlalchemy.orm import Session

from models.database_models import (
    Batch,
    Medicine,
    Purchase,
    SaleItem,
    StockMovement,
    Supplier,
)
from services.exceptions import BusinessRuleError, NotFoundError, ValidationError


def _clean_text(value: str, field_name: str) -> str:
    cleaned = (value or "").strip()
    if not cleaned:
        raise ValidationError(f"{field_name} cannot be empty.")
    return cleaned


def add_medicine(
    session: Session,
    medicine_code: str,
    medicine_name: str,
    category: str,
    unit: str,
    minimum_stock_level: float = 10.0,
    default_lead_time_days: int = 7,
    is_demo: bool = False,
) -> Medicine:
    """Create a new medicine in the master catalog after validating inputs."""
    code = _clean_text(medicine_code, "Medicine code").upper()
    name = _clean_text(medicine_name, "Medicine name")
    cat = _clean_text(category, "Category")
    unit_clean = _clean_text(unit, "Unit")

    if minimum_stock_level < 0:
        raise ValidationError("Minimum stock level cannot be negative.")
    if default_lead_time_days < 0:
        raise ValidationError("Default lead time days cannot be negative.")

    existing = session.scalar(select(Medicine).where(Medicine.medicine_code == code))
    if existing is not None:
        raise ValidationError(f"Medicine code '{code}' already exists.")

    medicine = Medicine(
        medicine_code=code,
        medicine_name=name,
        category=cat,
        unit=unit_clean,
        minimum_stock_level=float(minimum_stock_level),
        default_lead_time_days=int(default_lead_time_days),
        is_demo=is_demo,
    )
    session.add(medicine)
    session.flush()
    return medicine


def update_medicine(
    session: Session,
    medicine_id: int,
    medicine_code: Optional[str] = None,
    medicine_name: Optional[str] = None,
    category: Optional[str] = None,
    unit: Optional[str] = None,
    minimum_stock_level: Optional[float] = None,
    default_lead_time_days: Optional[int] = None,
) -> Medicine:
    """Update an existing medicine record."""
    medicine = session.get(Medicine, medicine_id)
    if medicine is None:
        raise NotFoundError(f"Medicine ID {medicine_id} was not found.")

    if medicine_code is not None:
        code = _clean_text(medicine_code, "Medicine code").upper()
        conflict = session.scalar(
            select(Medicine).where(
                Medicine.medicine_code == code, Medicine.medicine_id != medicine_id
            )
        )
        if conflict is not None:
            raise ValidationError(f"Medicine code '{code}' is already used by another medicine.")
        medicine.medicine_code = code

    if medicine_name is not None:
        medicine.medicine_name = _clean_text(medicine_name, "Medicine name")
    if category is not None:
        medicine.category = _clean_text(category, "Category")
    if unit is not None:
        medicine.unit = _clean_text(unit, "Unit")
    if minimum_stock_level is not None:
        if minimum_stock_level < 0:
            raise ValidationError("Minimum stock level cannot be negative.")
        medicine.minimum_stock_level = float(minimum_stock_level)
    if default_lead_time_days is not None:
        if default_lead_time_days < 0:
            raise ValidationError("Default lead time days cannot be negative.")
        medicine.default_lead_time_days = int(default_lead_time_days)

    session.flush()
    return medicine


def delete_medicine(session: Session, medicine_id: int) -> None:
    """Safely delete a medicine only if not referenced by batches, sales, purchases, or movements."""
    medicine = session.get(Medicine, medicine_id)
    if medicine is None:
        raise NotFoundError(f"Medicine ID {medicine_id} was not found.")

    batch_count = session.scalar(
        select(func.count(Batch.batch_id)).where(Batch.medicine_id == medicine_id)
    ) or 0
    sale_count = session.scalar(
        select(func.count(SaleItem.sale_item_id)).where(SaleItem.medicine_id == medicine_id)
    ) or 0
    purchase_count = session.scalar(
        select(func.count(Purchase.purchase_id)).where(Purchase.medicine_id == medicine_id)
    ) or 0
    movement_count = session.scalar(
        select(func.count(StockMovement.movement_id)).where(StockMovement.medicine_id == medicine_id)
    ) or 0

    if any((batch_count, sale_count, purchase_count, movement_count)):
        raise BusinessRuleError(
            f"Cannot delete '{medicine.medicine_name}' ({medicine.medicine_code}): "
            f"referenced by {batch_count} batch(es), {sale_count} sale line(s), "
            f"{purchase_count} purchase(s), and {movement_count} stock movement(s)."
        )

    session.delete(medicine)
    session.flush()


def add_supplier(
    session: Session,
    supplier_name: str,
    contact_information: Optional[str] = None,
    lead_time_days: int = 7,
    is_demo: bool = False,
) -> Supplier:
    """Create a new supplier after validating uniqueness and lead time."""
    name = _clean_text(supplier_name, "Supplier name")
    if lead_time_days < 0:
        raise ValidationError("Supplier lead time days cannot be negative.")

    existing = session.scalar(
        select(Supplier).where(func.lower(Supplier.supplier_name) == name.lower())
    )
    if existing is not None:
        raise ValidationError(f"Supplier '{name}' already exists.")

    supplier = Supplier(
        supplier_name=name,
        contact_information=(contact_information or "").strip() or None,
        lead_time_days=int(lead_time_days),
        is_demo=is_demo,
    )
    session.add(supplier)
    session.flush()
    return supplier


def add_batch(
    session: Session,
    medicine_id: int,
    supplier_id: int,
    batch_number: str,
    purchase_date: date,
    expiry_date: date,
    quantity_received: float,
    unit_cost: float,
    quantity_on_hand: Optional[float] = None,
    movement_type: str = "OPENING_STOCK",
    reference: Optional[str] = None,
    notes: Optional[str] = None,
    is_demo: bool = False,
) -> Batch:
    """Create a batch with validation and log its initial stock movement."""
    medicine = session.get(Medicine, medicine_id)
    if medicine is None:
        raise NotFoundError(f"Medicine ID {medicine_id} does not exist.")

    supplier = session.get(Supplier, supplier_id)
    if supplier is None:
        raise NotFoundError(f"Supplier ID {supplier_id} does not exist.")

    batch_no = _clean_text(batch_number, "Batch number")
    if quantity_received <= 0:
        raise ValidationError("Quantity received must be greater than zero.")
    on_hand = float(quantity_received) if quantity_on_hand is None else float(quantity_on_hand)
    if on_hand < 0:
        raise ValidationError("Quantity on hand cannot be negative.")
    if on_hand > float(quantity_received):
        raise ValidationError("Quantity on hand cannot exceed quantity received.")
    if unit_cost < 0:
        raise ValidationError("Unit cost cannot be negative.")
    if expiry_date <= purchase_date:
        raise ValidationError("Expiry date must be strictly after the purchase date.")

    duplicate = session.scalar(
        select(Batch).where(Batch.medicine_id == medicine_id, Batch.batch_number == batch_no)
    )
    if duplicate is not None:
        raise ValidationError(
            f"Batch '{batch_no}' already exists for medicine '{medicine.medicine_name}'."
        )

    batch = Batch(
        medicine_id=medicine_id,
        supplier_id=supplier_id,
        batch_number=batch_no,
        purchase_date=purchase_date,
        expiry_date=expiry_date,
        quantity_received=float(quantity_received),
        quantity_on_hand=on_hand,
        unit_cost=float(unit_cost),
        is_demo=is_demo,
    )
    session.add(batch)
    session.flush()

    if on_hand > 0:
        movement = StockMovement(
            medicine_id=medicine_id,
            batch_id=batch.batch_id,
            movement_type=movement_type,
            quantity=on_hand,
            movement_date=datetime.combine(purchase_date, time(9, 0)),
            reference=reference or batch_no,
            notes=notes or f"Initial stock added for batch {batch_no}",
        )
        session.add(movement)
        session.flush()

    return batch


def adjust_stock(
    session: Session,
    batch_id: int,
    adjustment_quantity: float,
    adjustment_type: str,
    reason: str,
    reference: Optional[str] = None,
    movement_date: Optional[datetime] = None,
) -> Batch:
    """Adjust batch stock quantity with documented reason while preventing negative stock."""
    allowed_types = {"ADJUSTMENT_IN", "ADJUSTMENT_OUT", "EXPIRED_WRITE_OFF"}
    if adjustment_type not in allowed_types:
        raise ValidationError(
            f"Unsupported adjustment type '{adjustment_type}'. Must be one of {sorted(allowed_types)}."
        )

    batch = session.get(Batch, batch_id)
    if batch is None:
        raise NotFoundError(f"Batch ID {batch_id} does not exist.")

    qty = float(adjustment_quantity)
    if qty <= 0:
        raise ValidationError("Adjustment quantity must be greater than zero.")

    clean_reason = _clean_text(reason, "Adjustment reason")

    if adjustment_type == "ADJUSTMENT_IN":
        batch.quantity_on_hand = round(batch.quantity_on_hand + qty, 4)
        signed_qty = qty
    else:
        if batch.quantity_on_hand - qty < -1e-9:
            raise BusinessRuleError(
                f"Negative stock prevented: batch '{batch.batch_number}' only has "
                f"{batch.quantity_on_hand:g} units on hand (cannot deduct {qty:g})."
            )
        batch.quantity_on_hand = max(0.0, round(batch.quantity_on_hand - qty, 4))
        signed_qty = -qty

    movement = StockMovement(
        medicine_id=batch.medicine_id,
        batch_id=batch.batch_id,
        movement_type=adjustment_type,
        quantity=signed_qty,
        movement_date=movement_date or datetime.now(timezone.utc).replace(tzinfo=None),
        reference=reference or f"ADJ-{batch.batch_number}",
        notes=clean_reason,
    )
    session.add(movement)
    session.flush()
    return batch


def list_medicines_df(
    session: Session,
    search: Optional[str] = None,
    category: Optional[str] = None,
) -> pd.DataFrame:
    """Return medicines catalog as a DataFrame."""
    stmt = select(Medicine).order_by(Medicine.medicine_name.asc())
    rows = session.scalars(stmt).all()
    records = [
        {
            "medicine_id": m.medicine_id,
            "medicine_code": m.medicine_code,
            "medicine_name": m.medicine_name,
            "category": m.category,
            "unit": m.unit,
            "minimum_stock_level": m.minimum_stock_level,
            "default_lead_time_days": m.default_lead_time_days,
            "created_at": m.created_at,
            "is_demo": m.is_demo,
        }
        for m in rows
    ]
    df = pd.DataFrame(records)
    if df.empty:
        return pd.DataFrame(
            columns=[
                "medicine_id",
                "medicine_code",
                "medicine_name",
                "category",
                "unit",
                "minimum_stock_level",
                "default_lead_time_days",
                "created_at",
                "is_demo",
            ]
        )
    if search:
        s = search.strip().lower()
        df = df[
            df["medicine_name"].str.lower().str.contains(s, regex=False)
            | df["medicine_code"].str.lower().str.contains(s, regex=False)
        ]
    if category and category != "All":
        df = df[df["category"] == category]
    return df.reset_index(drop=True)


def list_suppliers_df(session: Session) -> pd.DataFrame:
    """Return suppliers master table as a DataFrame."""
    rows = session.scalars(select(Supplier).order_by(Supplier.supplier_name.asc())).all()
    records = [
        {
            "supplier_id": s.supplier_id,
            "supplier_name": s.supplier_name,
            "contact_information": s.contact_information or "",
            "lead_time_days": s.lead_time_days,
            "is_demo": s.is_demo,
        }
        for s in rows
    ]
    if not records:
        return pd.DataFrame(
            columns=["supplier_id", "supplier_name", "contact_information", "lead_time_days", "is_demo"]
        )
    return pd.DataFrame(records)


def get_batch_inventory_df(
    session: Session,
    as_of_date: Optional[date] = None,
    approaching_days: int = 90,
    search: Optional[str] = None,
    category: Optional[str] = None,
    supplier_id: Optional[int] = None,
    status_filter: Optional[str] = None,
    include_zero_stock: bool = True,
) -> pd.DataFrame:
    """Return enriched batch-level stock DataFrame with expiry and usability status."""
    ref_date = as_of_date or date.today()
    stmt = (
        select(Batch, Medicine, Supplier)
        .join(Medicine, Batch.medicine_id == Medicine.medicine_id)
        .join(Supplier, Batch.supplier_id == Supplier.supplier_id)
        .order_by(Batch.expiry_date.asc(), Medicine.medicine_name.asc())
    )
    rows = session.execute(stmt).all()

    records = []
    for batch, med, sup in rows:
        if not include_zero_stock and batch.quantity_on_hand <= 0:
            continue
        days_rem = (batch.expiry_date - ref_date).days
        # Expired policy: batches with expiry_date <= as_of_date are unusable.
        is_usable = batch.quantity_on_hand > 0 and days_rem > 0
        if batch.quantity_on_hand <= 0:
            status = "Depleted"
        elif days_rem <= 0:
            status = "Expired"
        elif days_rem <= approaching_days:
            status = "Approaching Expiry"
        else:
            status = "Active"

        records.append(
            {
                "batch_id": batch.batch_id,
                "medicine_id": med.medicine_id,
                "medicine_code": med.medicine_code,
                "medicine_name": med.medicine_name,
                "category": med.category,
                "unit": med.unit,
                "supplier_id": sup.supplier_id,
                "supplier_name": sup.supplier_name,
                "batch_number": batch.batch_number,
                "purchase_date": batch.purchase_date,
                "expiry_date": batch.expiry_date,
                "days_remaining": days_rem,
                "quantity_received": round(batch.quantity_received, 2),
                "quantity_on_hand": round(batch.quantity_on_hand, 2),
                "unit_cost": round(batch.unit_cost, 2),
                "stock_value": round(batch.quantity_on_hand * batch.unit_cost, 2),
                "is_usable": is_usable,
                "batch_status": status,
                "is_demo": batch.is_demo,
            }
        )

    columns = [
        "batch_id",
        "medicine_id",
        "medicine_code",
        "medicine_name",
        "category",
        "unit",
        "supplier_id",
        "supplier_name",
        "batch_number",
        "purchase_date",
        "expiry_date",
        "days_remaining",
        "quantity_received",
        "quantity_on_hand",
        "unit_cost",
        "stock_value",
        "is_usable",
        "batch_status",
        "is_demo",
    ]
    df = pd.DataFrame(records, columns=columns)
    if df.empty:
        return df

    if search:
        s = search.strip().lower()
        df = df[
            df["medicine_name"].str.lower().str.contains(s, regex=False)
            | df["medicine_code"].str.lower().str.contains(s, regex=False)
            | df["batch_number"].str.lower().str.contains(s, regex=False)
        ]
    if category and category != "All":
        df = df[df["category"] == category]
    if supplier_id is not None:
        df = df[df["supplier_id"] == supplier_id]
    if status_filter and status_filter != "All":
        df = df[df["batch_status"] == status_filter]
    return df.reset_index(drop=True)


def get_medicine_stock_summary_df(
    session: Session,
    as_of_date: Optional[date] = None,
) -> pd.DataFrame:
    """Summarize usable vs expired stock at medicine level."""
    ref_date = as_of_date or date.today()
    meds_df = list_medicines_df(session)
    batches_df = get_batch_inventory_df(session, as_of_date=ref_date, include_zero_stock=True)
    if meds_df.empty:
        return pd.DataFrame(
            columns=[
                "medicine_id",
                "medicine_code",
                "medicine_name",
                "category",
                "unit",
                "minimum_stock_level",
                "default_lead_time_days",
                "usable_stock",
                "expired_stock",
                "total_on_hand",
                "usable_batch_count",
                "expired_batch_count",
                "earliest_usable_expiry",
                "usable_stock_value",
                "is_demo",
            ]
        )

    rows = []
    for _, med in meds_df.iterrows():
        med_id = int(med["medicine_id"])
        mb = batches_df[batches_df["medicine_id"] == med_id] if not batches_df.empty else pd.DataFrame()
        if mb.empty:
            usable_qty = 0.0
            expired_qty = 0.0
            usable_val = 0.0
            usable_batches = 0
            expired_batches = 0
            earliest_exp = None
        else:
            usable_mask = (mb["quantity_on_hand"] > 0) & (mb["days_remaining"] > 0)
            expired_mask = (mb["quantity_on_hand"] > 0) & (mb["days_remaining"] <= 0)
            usable_df = mb[usable_mask]
            expired_df = mb[expired_mask]
            usable_qty = float(usable_df["quantity_on_hand"].sum())
            expired_qty = float(expired_df["quantity_on_hand"].sum())
            usable_val = float(usable_df["stock_value"].sum())
            usable_batches = int(len(usable_df))
            expired_batches = int(len(expired_df))
            earliest_exp = usable_df["expiry_date"].min() if not usable_df.empty else None

        rows.append(
            {
                "medicine_id": med_id,
                "medicine_code": med["medicine_code"],
                "medicine_name": med["medicine_name"],
                "category": med["category"],
                "unit": med["unit"],
                "minimum_stock_level": float(med["minimum_stock_level"]),
                "default_lead_time_days": int(med["default_lead_time_days"]),
                "usable_stock": round(usable_qty, 2),
                "expired_stock": round(expired_qty, 2),
                "total_on_hand": round(usable_qty + expired_qty, 2),
                "usable_batch_count": usable_batches,
                "expired_batch_count": expired_batches,
                "earliest_usable_expiry": earliest_exp,
                "usable_stock_value": round(usable_val, 2),
                "is_demo": bool(med["is_demo"]),
            }
        )
    return pd.DataFrame(rows)


def get_stock_movements_df(
    session: Session,
    medicine_id: Optional[int] = None,
    start_date: Optional[date] = None,
    end_date: Optional[date] = None,
    limit: int = 500,
) -> pd.DataFrame:
    """Return batch stock movement audit log."""
    stmt = (
        select(StockMovement, Medicine, Batch)
        .join(Medicine, StockMovement.medicine_id == Medicine.medicine_id)
        .join(Batch, StockMovement.batch_id == Batch.batch_id)
        .order_by(StockMovement.movement_date.desc(), StockMovement.movement_id.desc())
    )
    if medicine_id is not None:
        stmt = stmt.where(StockMovement.medicine_id == medicine_id)
    if start_date is not None:
        stmt = stmt.where(StockMovement.movement_date >= datetime.combine(start_date, time.min))
    if end_date is not None:
        stmt = stmt.where(StockMovement.movement_date <= datetime.combine(end_date, time.max))
    if limit:
        stmt = stmt.limit(limit)

    rows = session.execute(stmt).all()
    records = [
        {
            "movement_id": mv.movement_id,
            "movement_date": mv.movement_date,
            "medicine_id": med.medicine_id,
            "medicine_code": med.medicine_code,
            "medicine_name": med.medicine_name,
            "batch_id": batch.batch_id,
            "batch_number": batch.batch_number,
            "movement_type": mv.movement_type,
            "quantity": round(mv.quantity, 2),
            "reference": mv.reference or "",
            "notes": mv.notes or "",
        }
        for mv, med, batch in rows
    ]
    return pd.DataFrame(
        records,
        columns=[
            "movement_id",
            "movement_date",
            "medicine_id",
            "medicine_code",
            "medicine_name",
            "batch_id",
            "batch_number",
            "movement_type",
            "quantity",
            "reference",
            "notes",
        ],
    )
