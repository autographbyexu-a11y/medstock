"""Sales (with FEFO batch allocation) and purchase transaction services."""

from __future__ import annotations

from datetime import date, datetime, time
from typing import Dict, Iterable, List, Optional
import uuid

import pandas as pd
from sqlalchemy import select
from sqlalchemy.orm import Session

from models.database_models import (
    Batch,
    Medicine,
    Purchase,
    Sale,
    SaleItem,
    StockMovement,
    Supplier,
)
from services.exceptions import InsufficientStockError, NotFoundError, ValidationError
from services.inventory_service import add_batch


def generate_invoice_number(sale_date: date) -> str:
    """Create a unique invoice identifier for manual sales."""
    token = uuid.uuid4().hex[:6].upper()
    return f"INV-{sale_date.strftime('%Y%m%d')}-{token}"


def preview_fefo_allocation(
    session: Session,
    medicine_id: int,
    quantity_needed: float,
    as_of_date: Optional[date] = None,
    pending_deductions: Optional[Dict[int, float]] = None,
) -> List[Dict]:
    """Compute FEFO batch allocation plan without modifying database rows.

    Expired batches (expiry_date <= as_of_date) are strictly excluded.
    """
    ref_date = as_of_date or date.today()
    qty_needed = float(quantity_needed)
    if qty_needed <= 0:
        raise ValidationError("Sale quantity must be greater than zero.")

    medicine = session.get(Medicine, medicine_id)
    if medicine is None:
        raise NotFoundError(f"Medicine ID {medicine_id} does not exist.")

    # Fetch non-expired batches sorted strictly by First Expiry, First Out (FEFO)
    usable_batches = session.scalars(
        select(Batch)
        .where(
            Batch.medicine_id == medicine_id,
            Batch.quantity_on_hand > 0,
            Batch.expiry_date > ref_date,
        )
        .order_by(Batch.expiry_date.asc(), Batch.purchase_date.asc(), Batch.batch_id.asc())
    ).all()

    deductions = pending_deductions or {}
    allocations: List[Dict] = []
    remaining = qty_needed
    total_usable_available = 0.0

    for batch in usable_batches:
        already_used = float(deductions.get(batch.batch_id, 0.0))
        effective_avail = max(0.0, float(batch.quantity_on_hand) - already_used)
        if effective_avail <= 0:
            continue
        total_usable_available += effective_avail
        if remaining <= 1e-9:
            continue

        take = min(effective_avail, remaining)
        allocations.append(
            {
                "batch_id": batch.batch_id,
                "batch_number": batch.batch_number,
                "expiry_date": batch.expiry_date,
                "available_before": round(effective_avail, 4),
                "allocated_quantity": round(take, 4),
            }
        )
        remaining = round(remaining - take, 4)

    if remaining > 1e-6:
        expired_batches = session.scalars(
            select(Batch).where(
                Batch.medicine_id == medicine_id,
                Batch.quantity_on_hand > 0,
                Batch.expiry_date <= ref_date,
            )
        ).all()
        expired_qty = sum(b.quantity_on_hand for b in expired_batches)
        extra = (
            f" ({expired_qty:g} expired unit(s) were excluded by safety policy.)"
            if expired_qty > 0
            else ""
        )
        raise InsufficientStockError(
            f"Insufficient usable stock for '{medicine.medicine_name}': requested {qty_needed:g} "
            f"{medicine.unit}, but only {total_usable_available:g} usable non-expired unit(s) "
            f"available as of {ref_date}.{extra}"
        )

    return allocations


def record_sale(
    session: Session,
    sale_date: date,
    items: Iterable[Dict],
    invoice_number: Optional[str] = None,
    is_demo: bool = False,
) -> Sale:
    """Record a multi-line sale inside a single transaction using FEFO batch allocation."""
    item_list = list(items)
    if not item_list:
        raise ValidationError("A sale must contain at least one medicine item.")

    inv_no = (invoice_number or "").strip() or generate_invoice_number(sale_date)
    existing_sale = session.scalar(select(Sale).where(Sale.invoice_number == inv_no))
    if existing_sale is not None:
        raise ValidationError(f"Invoice number '{inv_no}' already exists.")

    sale = Sale(sale_date=sale_date, invoice_number=inv_no, is_demo=is_demo)
    session.add(sale)
    session.flush()

    pending_deductions: Dict[int, float] = {}

    for line in item_list:
        med_id = int(line["medicine_id"])
        qty = float(line["quantity"])
        selling_price = float(line["selling_price"])
        if qty <= 0:
            raise ValidationError("Sale item quantity must be greater than zero.")
        if selling_price < 0:
            raise ValidationError("Selling price cannot be negative.")

        allocations = preview_fefo_allocation(
            session=session,
            medicine_id=med_id,
            quantity_needed=qty,
            as_of_date=sale_date,
            pending_deductions=pending_deductions,
        )

        for alloc in allocations:
            batch = session.get(Batch, alloc["batch_id"])
            alloc_qty = float(alloc["allocated_quantity"])
            if batch is None or batch.quantity_on_hand - alloc_qty < -1e-9:
                raise InsufficientStockError(
                    f"Batch stock changed unexpectedly for batch ID {alloc['batch_id']}."
                )
            batch.quantity_on_hand = max(0.0, round(batch.quantity_on_hand - alloc_qty, 4))
            pending_deductions[batch.batch_id] = pending_deductions.get(batch.batch_id, 0.0) + alloc_qty

            # Store one SaleItem per FEFO batch allocation so SUM(quantity_sold) == SUM(allocated_quantity)
            sale_item = SaleItem(
                sale_id=sale.sale_id,
                medicine_id=med_id,
                quantity_sold=alloc_qty,
                selling_price=selling_price,
                allocated_batch_id=batch.batch_id,
                allocated_quantity=alloc_qty,
            )
            session.add(sale_item)

            movement = StockMovement(
                medicine_id=med_id,
                batch_id=batch.batch_id,
                movement_type="SALE",
                quantity=-alloc_qty,
                movement_date=datetime.combine(sale_date, time(14, 0)),
                reference=inv_no,
                notes=f"FEFO sale allocation from batch {batch.batch_number} (exp {batch.expiry_date})",
            )
            session.add(movement)

    session.flush()
    return sale


def record_purchase(
    session: Session,
    supplier_id: int,
    medicine_id: int,
    batch_number: str,
    purchase_date: date,
    expiry_date: date,
    quantity_purchased: float,
    unit_cost: float,
    reference: Optional[str] = None,
    is_demo: bool = False,
) -> Purchase:
    """Create a new batch and linked purchase record transactionally."""
    qty = float(quantity_purchased)
    cost_per_unit = float(unit_cost)
    if qty <= 0:
        raise ValidationError("Quantity purchased must be greater than zero.")
    if cost_per_unit < 0:
        raise ValidationError("Unit cost cannot be negative.")

    batch = add_batch(
        session=session,
        medicine_id=medicine_id,
        supplier_id=supplier_id,
        batch_number=batch_number,
        purchase_date=purchase_date,
        expiry_date=expiry_date,
        quantity_received=qty,
        unit_cost=cost_per_unit,
        quantity_on_hand=qty,
        movement_type="PURCHASE",
        reference=reference or f"PO-{batch_number}",
        notes=f"Supplier purchase received for batch {batch_number}",
        is_demo=is_demo,
    )

    purchase = Purchase(
        supplier_id=supplier_id,
        purchase_date=purchase_date,
        medicine_id=medicine_id,
        batch_id=batch.batch_id,
        quantity_purchased=qty,
        cost=round(qty * cost_per_unit, 2),
        is_demo=is_demo,
    )
    session.add(purchase)
    session.flush()
    return purchase


def get_sales_history_df(
    session: Session,
    start_date: Optional[date] = None,
    end_date: Optional[date] = None,
    medicine_ids: Optional[List[int]] = None,
    categories: Optional[List[str]] = None,
) -> pd.DataFrame:
    """Return flattened sales & batch-allocation history as a DataFrame."""
    stmt = (
        select(Sale, SaleItem, Medicine, Batch)
        .join(SaleItem, Sale.sale_id == SaleItem.sale_id)
        .join(Medicine, SaleItem.medicine_id == Medicine.medicine_id)
        .outerjoin(Batch, SaleItem.allocated_batch_id == Batch.batch_id)
        .order_by(Sale.sale_date.desc(), Sale.sale_id.desc(), SaleItem.sale_item_id.asc())
    )
    if start_date is not None:
        stmt = stmt.where(Sale.sale_date >= start_date)
    if end_date is not None:
        stmt = stmt.where(Sale.sale_date <= end_date)
    if medicine_ids:
        stmt = stmt.where(Medicine.medicine_id.in_(medicine_ids))
    if categories:
        stmt = stmt.where(Medicine.category.in_(categories))

    rows = session.execute(stmt).all()
    records = [
        {
            "sale_id": sale.sale_id,
            "sale_item_id": item.sale_item_id,
            "sale_date": sale.sale_date,
            "invoice_number": sale.invoice_number,
            "medicine_id": med.medicine_id,
            "medicine_code": med.medicine_code,
            "medicine_name": med.medicine_name,
            "category": med.category,
            "unit": med.unit,
            "quantity_sold": round(item.quantity_sold, 2),
            "selling_price": round(item.selling_price, 2),
            "line_revenue": round(item.quantity_sold * item.selling_price, 2),
            "allocated_batch_id": item.allocated_batch_id,
            "batch_number": batch.batch_number if batch is not None else "Historical Log",
            "batch_expiry_date": batch.expiry_date if batch is not None else None,
            "allocated_quantity": round(item.allocated_quantity, 2),
            "is_demo": sale.is_demo,
        }
        for sale, item, med, batch in rows
    ]
    return pd.DataFrame(
        records,
        columns=[
            "sale_id",
            "sale_item_id",
            "sale_date",
            "invoice_number",
            "medicine_id",
            "medicine_code",
            "medicine_name",
            "category",
            "unit",
            "quantity_sold",
            "selling_price",
            "line_revenue",
            "allocated_batch_id",
            "batch_number",
            "batch_expiry_date",
            "allocated_quantity",
            "is_demo",
        ],
    )


def get_purchases_history_df(
    session: Session,
    start_date: Optional[date] = None,
    end_date: Optional[date] = None,
    supplier_ids: Optional[List[int]] = None,
    medicine_ids: Optional[List[int]] = None,
    categories: Optional[List[str]] = None,
) -> pd.DataFrame:
    """Return supplier purchase history joined with medicine and batch details."""
    stmt = (
        select(Purchase, Medicine, Supplier, Batch)
        .join(Medicine, Purchase.medicine_id == Medicine.medicine_id)
        .join(Supplier, Purchase.supplier_id == Supplier.supplier_id)
        .join(Batch, Purchase.batch_id == Batch.batch_id)
        .order_by(Purchase.purchase_date.desc(), Purchase.purchase_id.desc())
    )
    if start_date is not None:
        stmt = stmt.where(Purchase.purchase_date >= start_date)
    if end_date is not None:
        stmt = stmt.where(Purchase.purchase_date <= end_date)
    if supplier_ids:
        stmt = stmt.where(Supplier.supplier_id.in_(supplier_ids))
    if medicine_ids:
        stmt = stmt.where(Medicine.medicine_id.in_(medicine_ids))
    if categories:
        stmt = stmt.where(Medicine.category.in_(categories))

    rows = session.execute(stmt).all()
    records = [
        {
            "purchase_id": pur.purchase_id,
            "purchase_date": pur.purchase_date,
            "supplier_id": sup.supplier_id,
            "supplier_name": sup.supplier_name,
            "lead_time_days": sup.lead_time_days,
            "medicine_id": med.medicine_id,
            "medicine_code": med.medicine_code,
            "medicine_name": med.medicine_name,
            "category": med.category,
            "batch_id": batch.batch_id,
            "batch_number": batch.batch_number,
            "expiry_date": batch.expiry_date,
            "quantity_purchased": round(pur.quantity_purchased, 2),
            "unit_cost": round(batch.unit_cost, 2),
            "total_cost": round(pur.cost, 2),
            "is_demo": pur.is_demo,
        }
        for pur, med, sup, batch in rows
    ]
    return pd.DataFrame(
        records,
        columns=[
            "purchase_id",
            "purchase_date",
            "supplier_id",
            "supplier_name",
            "lead_time_days",
            "medicine_id",
            "medicine_code",
            "medicine_name",
            "category",
            "batch_id",
            "batch_number",
            "expiry_date",
            "quantity_purchased",
            "unit_cost",
            "total_cost",
            "is_demo",
        ],
    )
