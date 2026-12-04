"""Shared Pytest fixtures providing isolated per-test SQLite databases."""

from __future__ import annotations

from datetime import date, timedelta
from pathlib import Path
import sys

import pytest

# Ensure project root is importable regardless of pytest invocation working directory
PROJECT_ROOT = Path(__file__).resolve().parents[1]
if str(PROJECT_ROOT) not in sys.path:
    sys.path.insert(0, str(PROJECT_ROOT))

from database import build_engine, create_session_factory, init_db
from services.inventory_service import add_batch, add_medicine, add_supplier


@pytest.fixture()
def db_session(tmp_path: Path):
    """Provide a clean, isolated SQLite database session per test."""
    db_file = tmp_path / "test_medstock.db"
    engine = build_engine(f"sqlite:///{db_file.as_posix()}")
    init_db(engine)
    factory = create_session_factory(engine)
    session = factory()
    try:
        yield session
        session.commit()
    except Exception:
        session.rollback()
        raise
    finally:
        session.close()
        engine.dispose()


@pytest.fixture()
def sample_catalog(db_session):
    """Create a minimal medicine and supplier fixture for unit tests."""
    sup = add_supplier(
        db_session,
        supplier_name="Test Pharma Supply",
        contact_information="test@example.com",
        lead_time_days=5,
    )
    med = add_medicine(
        db_session,
        medicine_code="TST-001",
        medicine_name="Test Analgesic 500mg",
        category="Analgesics",
        unit="Strips",
        minimum_stock_level=20.0,
        default_lead_time_days=5,
    )
    db_session.flush()
    return {"session": db_session, "supplier": sup, "medicine": med, "today": date(2026, 12, 4)}
