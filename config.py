"""Central configuration for MedStock Analytics."""

from __future__ import annotations

import os
from dataclasses import dataclass
from pathlib import Path


BASE_DIR: Path = Path(__file__).resolve().parent


def _load_dotenv(dotenv_path: Path) -> None:
    """Load simple KEY=VALUE pairs from a .env file without overriding existing env vars."""
    if not dotenv_path.exists():
        return
    try:
        for raw_line in dotenv_path.read_text(encoding="utf-8").splitlines():
            line = raw_line.strip()
            if not line or line.startswith("#") or "=" not in line:
                continue
            key, value = line.split("=", 1)
            key = key.strip()
            value = value.strip().strip('"').strip("'")
            if key and key not in os.environ:
                os.environ[key] = value
    except OSError:
        # Keep configuration resilient if .env cannot be read
        pass


_load_dotenv(BASE_DIR / ".env")


def _resolve_database_url(raw_url: str) -> str:
    """Resolve relative SQLite file paths against BASE_DIR so scripts/notebooks share one DB."""
    if raw_url.startswith("sqlite:///") and not raw_url.startswith("sqlite:///:memory:"):
        db_part = raw_url[len("sqlite:///") :]
        db_path = Path(db_part)
        if not db_path.is_absolute():
            resolved = (BASE_DIR / db_path).resolve()
            return f"sqlite:///{resolved.as_posix()}"
    return raw_url


def _env_bool(name: str, default: bool) -> bool:
    val = os.getenv(name)
    if val is None:
        return default
    return val.strip().lower() in {"1", "true", "yes", "on"}


def _env_int(name: str, default: int) -> int:
    val = os.getenv(name)
    if val is None:
        return default
    try:
        return int(val)
    except ValueError:
        return default


def _env_float(name: str, default: float) -> float:
    val = os.getenv(name)
    if val is None:
        return default
    try:
        return float(val)
    except ValueError:
        return default


@dataclass(frozen=True)
class ExpiryThresholds:
    """Configurable thresholds for batch-level expiry risk classification."""

    approaching_expiry_days: int = _env_int("APPROACHING_EXPIRY_DAYS", 90)
    high_risk_pct: float = _env_float("HIGH_RISK_PCT_THRESHOLD", 50.0)
    high_risk_days: int = _env_int("HIGH_RISK_DAYS_THRESHOLD", 30)
    medium_risk_pct: float = _env_float("MEDIUM_RISK_PCT_THRESHOLD", 15.0)
    medium_risk_days: int = _env_int("MEDIUM_RISK_DAYS_THRESHOLD", 60)
    policy_buffer_days: int = _env_int("EXPIRY_POLICY_BUFFER_DAYS", 0)


@dataclass(frozen=True)
class ReplenishmentConfig:
    """Configurable defaults for shortage prediction and reorder calculation."""

    default_safety_stock_days: int = _env_int("DEFAULT_SAFETY_STOCK_DAYS", 7)
    excess_stock_days_threshold: int = _env_int("EXCESS_STOCK_DAYS_THRESHOLD", 90)
    use_minimum_stock_floor: bool = True


# Paths
DATA_DIR: Path = BASE_DIR / "data"
RAW_DATA_DIR: Path = DATA_DIR / "raw"
PROCESSED_DATA_DIR: Path = DATA_DIR / "processed"
TEMPLATES_DIR: Path = DATA_DIR / "templates"
DEMO_DATA_DIR: Path = DATA_DIR / "demo"
REPORTS_DIR: Path = BASE_DIR / "reports"
VISUALIZATIONS_DIR: Path = BASE_DIR / "visualizations"

for _directory in (
    DATA_DIR,
    RAW_DATA_DIR,
    PROCESSED_DATA_DIR,
    TEMPLATES_DIR,
    DEMO_DATA_DIR,
    REPORTS_DIR,
    VISUALIZATIONS_DIR,
):
    _directory.mkdir(parents=True, exist_ok=True)


# Core application settings
APP_NAME: str = "MedStock Analytics"
APP_SUBTITLE: str = "An Intelligent Medicine Inventory Analytics and Predictive Stock Management System"
DATABASE_URL: str = _resolve_database_url(
    os.getenv("DATABASE_URL", "sqlite:///medstock_analytics.db")
)
AUTO_SEED_DEMO_DATA: bool = _env_bool("AUTO_SEED_DEMO_DATA", True)
DEMO_RANDOM_SEED: int = _env_int("DEMO_RANDOM_SEED", 42)
CURRENCY_SYMBOL: str = os.getenv("CURRENCY_SYMBOL", "₹")

DEFAULT_EXPIRY_THRESHOLDS = ExpiryThresholds()
DEFAULT_REPLENISHMENT_CONFIG = ReplenishmentConfig()

# Academic project metadata (strictly fixed facts; role mappings remain user-editable)
PROJECT_METADATA = {
    "title": APP_NAME,
    "full_title": APP_SUBTITLE,
    "university": "GLA University, Mathura",
    "department": "Department of Computer Science and Engineering",
    "course": "B.Tech CSE",
    "session": "2026-27",
    "group_number": "G411",
    "supervisor": "Mr. Tapan Kant",
    "members": [
        "Ankit Sengar",
        "Bharat Kumar",
        "Om Babu",
        "Parth Ranjan Gaur",
        "Shwetank",
    ],
}

TEAM_ROLE_DEFINITIONS = [
    {
        "role_key": "member_1_data_engineer",
        "slot_label": "Member 1 - Data Engineer",
        "responsibilities": [
            "Dataset collection.",
            "Pandas preprocessing.",
            "Database design.",
            "Data quality.",
        ],
    },
    {
        "role_key": "member_2_data_analyst",
        "slot_label": "Member 2 - Data Analyst",
        "responsibilities": [
            "EDA.",
            "Statistical reports.",
            "Sales and expiry trends.",
            "Visualizations.",
        ],
    },
    {
        "role_key": "member_3_ml_developer",
        "slot_label": "Member 3 - ML Developer",
        "responsibilities": [
            "Demand forecasting.",
            "Model comparison.",
            "MAE and RMSE evaluation.",
            "Forecast integration.",
        ],
    },
    {
        "role_key": "member_4_backend_developer",
        "slot_label": "Member 4 - Backend Developer",
        "responsibilities": [
            "Inventory logic.",
            "Batch and stock operations.",
            "Expiry and shortage alerts.",
            "Database integration.",
        ],
    },
    {
        "role_key": "member_5_dashboard_developer",
        "slot_label": "Member 5 - Dashboard Developer",
        "responsibilities": [
            "Streamlit UI.",
            "Dashboard and filters.",
            "Reports.",
            "Integration and testing.",
        ],
    },
]
