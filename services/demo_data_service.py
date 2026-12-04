"""Deterministic SYNTHETIC DEMO DATA generator for MedStock Analytics.

Clearly labelled as SYNTHETIC DEMO DATA; never presented as real pharmacy data.
"""

from __future__ import annotations

from datetime import date, timedelta
from pathlib import Path
from typing import Dict, List, Optional

import numpy as np
import pandas as pd
from sqlalchemy import func, select
from sqlalchemy.orm import Session

from config import DEMO_DATA_DIR, DEMO_RANDOM_SEED
from models.database_models import Medicine
from services.inventory_service import (
    add_medicine,
    add_supplier,
    get_batch_inventory_df,
    list_medicines_df,
    list_suppliers_df,
)
from services.sales_service import (
    get_purchases_history_df,
    get_sales_history_df,
    record_purchase,
    record_sale,
)


SYNTHETIC_NOTICE = (
    "SYNTHETIC DEMO DATA: Generated algorithmically using a fixed random seed "
    "for academic demonstration only. Not real clinical or pharmacy records."
)

# 15 realistic pharmacy SKUs across diverse therapeutic/operational categories and demand profiles
_DEMO_MEDICINE_SPECS = [
    {
        "code": "MED-001",
        "name": "Paracetamol 500mg",
        "category": "Analgesics",
        "unit": "Strips",
        "min_stock": 40.0,
        "lead_time": 4,
        "supplier_idx": 0,
        "unit_cost": 14.0,
        "selling_price": 22.0,
        "pattern": "high_steady",
        "base_demand": 7.5,
        "days_active": 180,
        "ending_batches": [("CURRENT-A", 140, 210), ("CURRENT-B", 180, 360)],
    },
    {
        "code": "MED-002",
        "name": "Amoxicillin 500mg",
        "category": "Antibiotics",
        "unit": "Strips",
        "min_stock": 25.0,
        "lead_time": 5,
        "supplier_idx": 0,
        "unit_cost": 42.0,
        "selling_price": 65.0,
        "pattern": "moderate_steady",
        "base_demand": 4.2,
        "days_active": 180,
        "ending_batches": [("CURRENT-A", 80, 150), ("CURRENT-B", 100, 310)],
    },
    {
        "code": "MED-003",
        "name": "Metformin 500mg",
        "category": "Antidiabetics",
        "unit": "Strips",
        "min_stock": 35.0,
        "lead_time": 5,
        "supplier_idx": 1,
        "unit_cost": 18.0,
        "selling_price": 28.0,
        "pattern": "high_steady",
        "base_demand": 6.2,
        "days_active": 180,
        "ending_batches": [("CURRENT-A", 120, 180), ("CURRENT-B", 140, 340)],
    },
    {
        "code": "MED-004",
        "name": "Amlodipine 5mg",
        "category": "Antihypertensives",
        "unit": "Strips",
        "min_stock": 30.0,
        "lead_time": 6,
        "supplier_idx": 1,
        "unit_cost": 16.0,
        "selling_price": 25.0,
        "pattern": "moderate_steady",
        "base_demand": 4.6,
        "days_active": 180,
        "ending_batches": [("CURRENT-A", 95, 220)],
    },
    {
        "code": "MED-005",
        "name": "Azithromycin 500mg",
        "category": "Antibiotics",
        "unit": "Strips",
        "min_stock": 20.0,
        "lead_time": 7,
        "supplier_idx": 1,
        "unit_cost": 55.0,
        "selling_price": 82.0,
        "pattern": "growing",
        "base_demand": 3.0,
        "days_active": 180,
        "ending_batches": [("CURRENT-A", 90, 190)],
    },
    {
        "code": "MED-006",
        "name": "Cetirizine 10mg",
        "category": "Antihistamines",
        "unit": "Strips",
        "min_stock": 25.0,
        "lead_time": 4,
        "supplier_idx": 0,
        "unit_cost": 12.0,
        "selling_price": 19.0,
        "pattern": "weekly_cyclic",
        "base_demand": 4.0,
        "days_active": 180,
        "ending_batches": [("CURRENT-A", 90, 260)],
    },
    {
        "code": "MED-007",
        "name": "Omeprazole 20mg",
        "category": "Gastrointestinal",
        "unit": "Capsules",
        "min_stock": 30.0,
        "lead_time": 5,
        "supplier_idx": 0,
        "unit_cost": 22.0,
        "selling_price": 34.0,
        "pattern": "moderate_steady",
        "base_demand": 4.5,
        "days_active": 180,
        "ending_batches": [("CURRENT-A", 110, 200)],
    },
    {
        "code": "MED-008",
        "name": "Cough Relief Syrup 100ml",
        "category": "Respiratory",
        "unit": "Bottles",
        "min_stock": 20.0,
        "lead_time": 6,
        "supplier_idx": 1,
        "unit_cost": 48.0,
        "selling_price": 76.0,
        "pattern": "seasonal",
        "base_demand": 3.8,
        "days_active": 180,
        # Batch expiring in 45 days with 190 units -> noticeable medium/high expiry exposure
        "ending_batches": [("NEAR-EXP", 190, 45), ("FRESH-A", 60, 270)],
    },
    {
        "code": "MED-009",
        "name": "Vitamin C Chewable",
        "category": "Vitamins & Supplements",
        "unit": "Bottles",
        "min_stock": 15.0,
        "lead_time": 7,
        "supplier_idx": 2,
        "unit_cost": 65.0,
        "selling_price": 98.0,
        "pattern": "moderate_steady",
        "base_demand": 2.4,
        "days_active": 180,
        "ending_batches": [("CURRENT-A", 85, 290)],
    },
    {
        "code": "MED-010",
        "name": "Oral Rehydration Salts",
        "category": "Gastrointestinal",
        "unit": "Sachets",
        "min_stock": 45.0,
        "lead_time": 4,
        "supplier_idx": 0,
        "unit_cost": 11.0,
        "selling_price": 18.0,
        "pattern": "high_steady",
        "base_demand": 6.5,
        "days_active": 180,
        # Intentionally low usable stock (< min_stock_level=45) -> Critical Low Stock alert
        "ending_batches": [("LOW-STK", 22, 180)],
    },
    {
        "code": "MED-011",
        "name": "Salbutamol Inhaler",
        "category": "Respiratory",
        "unit": "Inhalers",
        "min_stock": 18.0,
        "lead_time": 10,
        "supplier_idx": 2,
        "unit_cost": 95.0,
        "selling_price": 140.0,
        "pattern": "moderate_steady",
        "base_demand": 3.4,
        "days_active": 180,
        # Usable stock 34 > min_stock 18, but < reorder_point (~40.9) -> Potential Stockout
        "ending_batches": [("RISK-STK", 34, 240)],
    },
    {
        "code": "MED-012",
        "name": "Hydrocortisone Cream 1%",
        "category": "Dermatology",
        "unit": "Tubes",
        "min_stock": 10.0,
        "lead_time": 10,
        "supplier_idx": 2,
        "unit_cost": 36.0,
        "selling_price": 55.0,
        "pattern": "slow_moving",
        "base_demand": 0.45,
        "days_active": 180,
        # Slow-moving large batch expiring in 28 days -> High Expiry Risk & Excess Stock
        "ending_batches": [("SLOW-EXP", 95, 28), ("SLOW-B", 40, 260)],
    },
    {
        "code": "MED-013",
        "name": "Povidone Iodine Solution 100ml",
        "category": "Antiseptics",
        "unit": "Bottles",
        "min_stock": 12.0,
        "lead_time": 7,
        "supplier_idx": 1,
        "unit_cost": 32.0,
        "selling_price": 50.0,
        "pattern": "slow_moving",
        "base_demand": 0.65,
        "days_active": 180,
        # Includes 1 expired batch (-12 days) + 1 nearing-expiry batch (+50 days)
        "ending_batches": [("EXP-OLD", 18, -12), ("MED-EXP", 52, 50), ("FRESH", 30, 300)],
    },
    {
        "code": "MED-014",
        "name": "Multivitamin Drops 30ml",
        "category": "Vitamins & Supplements",
        "unit": "Bottles",
        "min_stock": 10.0,
        "lead_time": 8,
        "supplier_idx": 2,
        "unit_cost": 44.0,
        "selling_price": 68.0,
        "pattern": "slow_moving",
        "base_demand": 0.85,
        "days_active": 180,
        # Includes 1 expired batch (-5 days) + healthy active batch
        "ending_batches": [("EXP-DROP", 14, -5), ("ACTIVE-DROP", 45, 210)],
    },
    {
        "code": "MED-015",
        "name": "Calcium + D3 Tablets",
        "category": "Vitamins & Supplements",
        "unit": "Strips",
        "min_stock": 15.0,
        "lead_time": 6,
        "supplier_idx": 1,
        "unit_cost": 38.0,
        "selling_price": 58.0,
        "pattern": "insufficient_history",
        "base_demand": 2.0,
        "days_active": 6,
        "ending_batches": [("NEW-SKU", 75, 320)],
    },
]

_DEMO_SUPPLIERS = [
    {
        "name": "MedLine Pharma Distributors",
        "contact": "+91-90000-10101 | supply@medline-demo.example",
        "lead_time": 4,
    },
    {
        "name": "Apex Healthcare Supply",
        "contact": "+91-90000-20202 | orders@apexhealth-demo.example",
        "lead_time": 7,
    },
    {
        "name": "Surya Generic Wholesalers",
        "contact": "+91-90000-30303 | desk@suryageneric-demo.example",
        "lead_time": 10,
    },
]


def _simulate_daily_quantity(
    rng: np.random.Generator,
    pattern: str,
    base_demand: float,
    day_index: int,
    total_days: int,
    day_date: date,
) -> int:
    """Generate deterministic daily synthetic demand for a given pattern."""
    weekday = day_date.weekday()  # 0=Mon..6=Sun
    weekday_factor = 0.72 if weekday == 6 else (1.15 if weekday in (0, 4) else 1.0)

    if pattern == "high_steady":
        mean = base_demand * weekday_factor
        return int(max(0, rng.poisson(mean)))
    if pattern == "moderate_steady":
        mean = base_demand * weekday_factor
        return int(max(0, rng.poisson(mean)))
    if pattern == "growing":
        progress = day_index / max(1, total_days - 1)
        mean = (base_demand + 3.2 * progress) * weekday_factor
        return int(max(0, rng.poisson(mean)))
    if pattern == "weekly_cyclic":
        cycle = 1.0 + 0.35 * np.sin(2.0 * np.pi * weekday / 7.0)
        mean = base_demand * cycle
        return int(max(0, rng.poisson(mean)))
    if pattern == "seasonal":
        wave = 1.0 + 0.45 * np.sin(2.0 * np.pi * day_index / 90.0 - 0.8)
        mean = max(0.5, base_demand * wave * weekday_factor)
        return int(max(0, rng.poisson(mean)))
    if pattern == "slow_moving":
        return int(rng.poisson(base_demand))
    if pattern == "insufficient_history":
        return int(max(1, rng.poisson(base_demand)))
    return int(max(0, rng.poisson(base_demand)))


def database_is_empty(session: Session) -> bool:
    """Return True if the medicines table currently contains no records."""
    count = session.scalar(select(func.count(Medicine.medicine_id))) or 0
    return count == 0


def export_demo_csv_snapshot(session: Session, output_dir: Optional[Path] = None) -> List[Path]:
    """Write labelled SYNTHETIC DEMO DATA CSV snapshots and README into data/demo/."""
    target_dir = output_dir or DEMO_DATA_DIR
    target_dir.mkdir(parents=True, exist_ok=True)

    written: List[Path] = []
    datasets = {
        "demo_medicines.csv": list_medicines_df(session),
        "demo_suppliers.csv": list_suppliers_df(session),
        "demo_batches.csv": get_batch_inventory_df(session, include_zero_stock=True),
        "demo_sales.csv": get_sales_history_df(session),
        "demo_purchases.csv": get_purchases_history_df(session),
    }
    for fname, df in datasets.items():
        fpath = target_dir / fname
        df.to_csv(fpath, index=False)
        written.append(fpath)

    readme_path = target_dir / "README_DEMO.md"
    readme_path.write_text(
        "# SYNTHETIC DEMO DATA\n\n"
        f"{SYNTHETIC_NOTICE}\n\n"
        f"- Random Seed: `{DEMO_RANDOM_SEED}`\n"
        "- Contains 15 synthetic medicine SKUs, 3 suppliers, multi-batch expiry profiles, "
        "and ~180 days of simulated historical transactions.\n"
        "- Do not treat these files as real pharmacy sales or clinical data.\n",
        encoding="utf-8",
    )
    written.append(readme_path)
    return written


def seed_synthetic_demo_data(
    session: Session,
    reference_date: Optional[date] = None,
    seed: int = DEMO_RANDOM_SEED,
    export_csvs: bool = True,
) -> Dict[str, int]:
    """Populate an empty database with reproducible SYNTHETIC DEMO DATA.

    Returns counts of created records, or zeros if database already has data.
    """
    if not database_is_empty(session):
        return {"seeded": 0, "medicines": 0, "suppliers": 0, "batches": 0, "sales": 0}

    ref_date = reference_date or date.today()
    rng = np.random.default_rng(seed)

    suppliers = [
        add_supplier(
            session=session,
            supplier_name=s["name"],
            contact_information=s["contact"],
            lead_time_days=s["lead_time"],
            is_demo=True,
        )
        for s in _DEMO_SUPPLIERS
    ]

    # Pick 4 deterministic store-closed / reporting-gap days across the 180-day window
    # so the forecasting module explicitly detects and handles missing store-activity days.
    closed_offsets = {35, 78, 121, 156}

    med_objs: Dict[str, Medicine] = {}
    daily_plans: Dict[str, List[tuple[date, int]]] = {}
    total_batches = 0
    total_sales = 0

    for spec in _DEMO_MEDICINE_SPECS:
        med = add_medicine(
            session=session,
            medicine_code=spec["code"],
            medicine_name=spec["name"],
            category=spec["category"],
            unit=spec["unit"],
            minimum_stock_level=spec["min_stock"],
            default_lead_time_days=spec["lead_time"],
            is_demo=True,
        )
        med_objs[spec["code"]] = med
        sup = suppliers[spec["supplier_idx"]]
        days_active = int(spec["days_active"])

        # Simulate historical daily demand for [ref_date - days_active, ref_date - 1]
        med_daily: List[tuple[date, int]] = []
        for offset in range(days_active, 0, -1):
            day_date = ref_date - timedelta(days=offset)
            day_idx = days_active - offset
            if offset in closed_offsets and days_active > 30:
                continue
            qty = _simulate_daily_quantity(
                rng=rng,
                pattern=spec["pattern"],
                base_demand=spec["base_demand"],
                day_index=day_idx,
                total_days=days_active,
                day_date=day_date,
            )
            if qty > 0:
                med_daily.append((day_date, qty))
        daily_plans[spec["code"]] = med_daily

        total_hist_sold = sum(q for _, q in med_daily)

        # Create historical batches to cover simulated historical sales cleanly via FEFO
        if total_hist_sold > 0:
            hist_start = ref_date - timedelta(days=days_active + 10)
            mid_point = ref_date - timedelta(days=max(15, days_active // 2))
            if days_active > 45:
                q1 = int(np.ceil(total_hist_sold * 0.55))
                q2 = int(total_hist_sold - q1)
                record_purchase(
                    session=session,
                    supplier_id=sup.supplier_id,
                    medicine_id=med.medicine_id,
                    batch_number=f"DEMO-{spec['code']}-H1",
                    purchase_date=hist_start,
                    expiry_date=ref_date + timedelta(days=90),
                    quantity_purchased=float(q1),
                    unit_cost=spec["unit_cost"],
                    reference=f"DEMO-PO-{spec['code']}-H1",
                    is_demo=True,
                )
                total_batches += 1
                if q2 > 0:
                    record_purchase(
                        session=session,
                        supplier_id=sup.supplier_id,
                        medicine_id=med.medicine_id,
                        batch_number=f"DEMO-{spec['code']}-H2",
                        purchase_date=mid_point,
                        expiry_date=ref_date + timedelta(days=150),
                        quantity_purchased=float(q2),
                        unit_cost=spec["unit_cost"],
                        reference=f"DEMO-PO-{spec['code']}-H2",
                        is_demo=True,
                    )
                    total_batches += 1
            else:
                record_purchase(
                    session=session,
                    supplier_id=sup.supplier_id,
                    medicine_id=med.medicine_id,
                    batch_number=f"DEMO-{spec['code']}-H1",
                    purchase_date=hist_start,
                    expiry_date=ref_date + timedelta(days=180),
                    quantity_purchased=float(total_hist_sold),
                    unit_cost=spec["unit_cost"],
                    reference=f"DEMO-PO-{spec['code']}-H1",
                    is_demo=True,
                )
                total_batches += 1

    # Replay historical sales chronologically grouped by date into realistic daily invoices
    sales_by_date: Dict[date, List[Dict]] = {}
    spec_by_code = {s["code"]: s for s in _DEMO_MEDICINE_SPECS}
    for code, day_list in daily_plans.items():
        med = med_objs[code]
        price = spec_by_code[code]["selling_price"]
        for d, qty in day_list:
            sales_by_date.setdefault(d, []).append(
                {"medicine_id": med.medicine_id, "quantity": float(qty), "selling_price": price}
            )

    for idx, d in enumerate(sorted(sales_by_date.keys()), start=1):
        inv_no = f"DEMO-INV-{d.strftime('%Y%m%d')}-{idx:03d}"
        record_sale(
            session=session,
            sale_date=d,
            items=sales_by_date[d],
            invoice_number=inv_no,
            is_demo=True,
        )
        total_sales += 1

    # Now add the current/ending inventory batches (active, nearing expiry, and expired demos)
    for spec in _DEMO_MEDICINE_SPECS:
        med = med_objs[spec["code"]]
        sup = suppliers[spec["supplier_idx"]]
        for b_suffix, qty, exp_offset_days in spec["ending_batches"]:
            exp_date = ref_date + timedelta(days=int(exp_offset_days))
            # Ensure purchase_date is strictly before expiry_date even for already-expired batches
            p_date = min(ref_date - timedelta(days=12), exp_date - timedelta(days=180))
            record_purchase(
                session=session,
                supplier_id=sup.supplier_id,
                medicine_id=med.medicine_id,
                batch_number=f"DEMO-{spec['code']}-{b_suffix}",
                purchase_date=p_date,
                expiry_date=exp_date,
                quantity_purchased=float(qty),
                unit_cost=spec["unit_cost"],
                reference=f"DEMO-PO-{spec['code']}-{b_suffix}",
                is_demo=True,
            )
            total_batches += 1

    session.flush()

    if export_csvs:
        export_demo_csv_snapshot(session)

    return {
        "seeded": 1,
        "medicines": len(med_objs),
        "suppliers": len(suppliers),
        "batches": total_batches,
        "sales": total_sales,
    }
