"""Normalized relational SQLAlchemy ORM models for MedStock Analytics."""

from __future__ import annotations

from datetime import date, datetime, timezone
from typing import List, Optional

from sqlalchemy import (
    Boolean,
    CheckConstraint,
    Date,
    DateTime,
    Float,
    ForeignKey,
    Integer,
    String,
    Text,
    UniqueConstraint,
)
from sqlalchemy.orm import DeclarativeBase, Mapped, mapped_column, relationship


def _utc_now() -> datetime:
    """Return timezone-naive UTC timestamp for SQLite/MySQL portability."""
    return datetime.now(timezone.utc).replace(tzinfo=None)


class Base(DeclarativeBase):
    """Base declarative class for all MedStock Analytics ORM entities."""


class Medicine(Base):
    """Master catalog of medicines tracked by the inventory system."""

    __tablename__ = "medicines"
    __table_args__ = (
        CheckConstraint("minimum_stock_level >= 0", name="ck_medicine_min_stock_nonneg"),
        CheckConstraint("default_lead_time_days >= 0", name="ck_medicine_lead_time_nonneg"),
    )

    medicine_id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    medicine_code: Mapped[str] = mapped_column(String(50), unique=True, nullable=False, index=True)
    medicine_name: Mapped[str] = mapped_column(String(150), nullable=False, index=True)
    category: Mapped[str] = mapped_column(String(100), nullable=False, index=True)
    unit: Mapped[str] = mapped_column(String(50), nullable=False)
    minimum_stock_level: Mapped[float] = mapped_column(Float, nullable=False, default=10.0)
    default_lead_time_days: Mapped[int] = mapped_column(Integer, nullable=False, default=7)
    created_at: Mapped[datetime] = mapped_column(DateTime, nullable=False, default=_utc_now)
    is_demo: Mapped[bool] = mapped_column(Boolean, nullable=False, default=False)

    batches: Mapped[List["Batch"]] = relationship(back_populates="medicine")
    sale_items: Mapped[List["SaleItem"]] = relationship(back_populates="medicine")
    purchases: Mapped[List["Purchase"]] = relationship(back_populates="medicine")
    stock_movements: Mapped[List["StockMovement"]] = relationship(back_populates="medicine")

    def __repr__(self) -> str:
        return f"<Medicine(id={self.medicine_id}, code={self.medicine_code!r}, name={self.medicine_name!r})>"


class Supplier(Base):
    """Medicine suppliers with contact information and expected delivery lead time."""

    __tablename__ = "suppliers"
    __table_args__ = (
        CheckConstraint("lead_time_days >= 0", name="ck_supplier_lead_time_nonneg"),
    )

    supplier_id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    supplier_name: Mapped[str] = mapped_column(String(150), unique=True, nullable=False, index=True)
    contact_information: Mapped[Optional[str]] = mapped_column(String(255), nullable=True)
    lead_time_days: Mapped[int] = mapped_column(Integer, nullable=False, default=7)
    is_demo: Mapped[bool] = mapped_column(Boolean, nullable=False, default=False)

    batches: Mapped[List["Batch"]] = relationship(back_populates="supplier")
    purchases: Mapped[List["Purchase"]] = relationship(back_populates="supplier")

    def __repr__(self) -> str:
        return f"<Supplier(id={self.supplier_id}, name={self.supplier_name!r})>"


class Batch(Base):
    """Physical medicine batches with expiry date, unit cost, and remaining stock."""

    __tablename__ = "batches"
    __table_args__ = (
        UniqueConstraint("medicine_id", "batch_number", name="uq_medicine_batch_number"),
        CheckConstraint("quantity_received > 0", name="ck_batch_qty_received_pos"),
        CheckConstraint("quantity_on_hand >= 0", name="ck_batch_qty_on_hand_nonneg"),
        CheckConstraint("unit_cost >= 0", name="ck_batch_unit_cost_nonneg"),
        CheckConstraint("expiry_date > purchase_date", name="ck_batch_expiry_after_purchase"),
    )

    batch_id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    medicine_id: Mapped[int] = mapped_column(
        Integer, ForeignKey("medicines.medicine_id", ondelete="RESTRICT"), nullable=False, index=True
    )
    supplier_id: Mapped[int] = mapped_column(
        Integer, ForeignKey("suppliers.supplier_id", ondelete="RESTRICT"), nullable=False, index=True
    )
    batch_number: Mapped[str] = mapped_column(String(80), nullable=False)
    purchase_date: Mapped[date] = mapped_column(Date, nullable=False)
    expiry_date: Mapped[date] = mapped_column(Date, nullable=False, index=True)
    quantity_received: Mapped[float] = mapped_column(Float, nullable=False)
    quantity_on_hand: Mapped[float] = mapped_column(Float, nullable=False)
    unit_cost: Mapped[float] = mapped_column(Float, nullable=False)
    is_demo: Mapped[bool] = mapped_column(Boolean, nullable=False, default=False)

    medicine: Mapped["Medicine"] = relationship(back_populates="batches")
    supplier: Mapped["Supplier"] = relationship(back_populates="batches")
    sale_items: Mapped[List["SaleItem"]] = relationship(back_populates="allocated_batch")
    purchases: Mapped[List["Purchase"]] = relationship(back_populates="batch")
    stock_movements: Mapped[List["StockMovement"]] = relationship(back_populates="batch")

    def __repr__(self) -> str:
        return (
            f"<Batch(id={self.batch_id}, med_id={self.medicine_id}, "
            f"batch={self.batch_number!r}, on_hand={self.quantity_on_hand}, exp={self.expiry_date})>"
        )


class Sale(Base):
    """Sales invoice header kept separate from current inventory stock."""

    __tablename__ = "sales"

    sale_id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    sale_date: Mapped[date] = mapped_column(Date, nullable=False, index=True)
    invoice_number: Mapped[str] = mapped_column(String(80), unique=True, nullable=False, index=True)
    is_demo: Mapped[bool] = mapped_column(Boolean, nullable=False, default=False)

    items: Mapped[List["SaleItem"]] = relationship(
        back_populates="sale", cascade="all, delete-orphan"
    )

    def __repr__(self) -> str:
        return f"<Sale(id={self.sale_id}, invoice={self.invoice_number!r}, date={self.sale_date})>"


class SaleItem(Base):
    """Line-level sale allocations linking each sold quantity to its FEFO batch."""

    __tablename__ = "sale_items"
    __table_args__ = (
        CheckConstraint("quantity_sold > 0", name="ck_sale_item_qty_sold_pos"),
        CheckConstraint("selling_price >= 0", name="ck_sale_item_price_nonneg"),
        CheckConstraint("allocated_quantity >= 0", name="ck_sale_item_alloc_qty_nonneg"),
    )

    sale_item_id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    sale_id: Mapped[int] = mapped_column(
        Integer, ForeignKey("sales.sale_id", ondelete="CASCADE"), nullable=False, index=True
    )
    medicine_id: Mapped[int] = mapped_column(
        Integer, ForeignKey("medicines.medicine_id", ondelete="RESTRICT"), nullable=False, index=True
    )
    quantity_sold: Mapped[float] = mapped_column(Float, nullable=False)
    selling_price: Mapped[float] = mapped_column(Float, nullable=False)
    allocated_batch_id: Mapped[Optional[int]] = mapped_column(
        Integer, ForeignKey("batches.batch_id", ondelete="RESTRICT"), nullable=True, index=True
    )
    allocated_quantity: Mapped[float] = mapped_column(Float, nullable=False)

    sale: Mapped["Sale"] = relationship(back_populates="items")
    medicine: Mapped["Medicine"] = relationship(back_populates="sale_items")
    allocated_batch: Mapped[Optional["Batch"]] = relationship(back_populates="sale_items")

    def __repr__(self) -> str:
        return (
            f"<SaleItem(id={self.sale_item_id}, sale_id={self.sale_id}, "
            f"med_id={self.medicine_id}, qty={self.quantity_sold}, batch_id={self.allocated_batch_id})>"
        )


class Purchase(Base):
    """Historical supplier purchase records linked to generated/received batches."""

    __tablename__ = "purchases"
    __table_args__ = (
        CheckConstraint("quantity_purchased > 0", name="ck_purchase_qty_pos"),
        CheckConstraint("cost >= 0", name="ck_purchase_cost_nonneg"),
    )

    purchase_id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    supplier_id: Mapped[int] = mapped_column(
        Integer, ForeignKey("suppliers.supplier_id", ondelete="RESTRICT"), nullable=False, index=True
    )
    purchase_date: Mapped[date] = mapped_column(Date, nullable=False, index=True)
    medicine_id: Mapped[int] = mapped_column(
        Integer, ForeignKey("medicines.medicine_id", ondelete="RESTRICT"), nullable=False, index=True
    )
    batch_id: Mapped[int] = mapped_column(
        Integer, ForeignKey("batches.batch_id", ondelete="RESTRICT"), nullable=False, index=True
    )
    quantity_purchased: Mapped[float] = mapped_column(Float, nullable=False)
    cost: Mapped[float] = mapped_column(Float, nullable=False)
    is_demo: Mapped[bool] = mapped_column(Boolean, nullable=False, default=False)

    supplier: Mapped["Supplier"] = relationship(back_populates="purchases")
    medicine: Mapped["Medicine"] = relationship(back_populates="purchases")
    batch: Mapped["Batch"] = relationship(back_populates="purchases")

    def __repr__(self) -> str:
        return (
            f"<Purchase(id={self.purchase_id}, med_id={self.medicine_id}, "
            f"batch_id={self.batch_id}, qty={self.quantity_purchased})>"
        )


class StockMovement(Base):
    """Immutable audit log of all stock inflows and outflows at batch level."""

    __tablename__ = "stock_movements"
    __table_args__ = (
        CheckConstraint("quantity != 0", name="ck_stock_movement_nonzero"),
    )

    movement_id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    medicine_id: Mapped[int] = mapped_column(
        Integer, ForeignKey("medicines.medicine_id", ondelete="RESTRICT"), nullable=False, index=True
    )
    batch_id: Mapped[int] = mapped_column(
        Integer, ForeignKey("batches.batch_id", ondelete="RESTRICT"), nullable=False, index=True
    )
    movement_type: Mapped[str] = mapped_column(String(40), nullable=False, index=True)
    quantity: Mapped[float] = mapped_column(Float, nullable=False)
    movement_date: Mapped[datetime] = mapped_column(DateTime, nullable=False, default=_utc_now, index=True)
    reference: Mapped[Optional[str]] = mapped_column(String(120), nullable=True)
    notes: Mapped[Optional[str]] = mapped_column(Text, nullable=True)

    medicine: Mapped["Medicine"] = relationship(back_populates="stock_movements")
    batch: Mapped["Batch"] = relationship(back_populates="stock_movements")

    def __repr__(self) -> str:
        return (
            f"<StockMovement(id={self.movement_id}, type={self.movement_type!r}, "
            f"batch_id={self.batch_id}, qty={self.quantity})>"
        )
