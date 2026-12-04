"""Domain exceptions for validation and inventory business rules."""

from __future__ import annotations


class MedStockError(Exception):
    """Base exception for MedStock Analytics business logic."""


class ValidationError(MedStockError):
    """Raised when user input or imported data fails validation."""


class BusinessRuleError(MedStockError):
    """Raised when an operation violates inventory integrity rules."""


class NotFoundError(MedStockError):
    """Raised when a referenced database entity does not exist."""


class InsufficientStockError(BusinessRuleError):
    """Raised when usable non-expired inventory cannot satisfy requested quantity."""
