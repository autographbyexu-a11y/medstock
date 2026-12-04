"""Shared UI helpers, styling, database bootstrap, and export controls for Streamlit pages."""

from __future__ import annotations

from typing import Any, Dict, List, Optional

import pandas as pd
import streamlit as st
from sqlalchemy import func, select

from config import APP_NAME, AUTO_SEED_DEMO_DATA, CURRENCY_SYMBOL, TEMPLATES_DIR
from database import DatabaseConnectionError, get_session, init_db
from models.database_models import Batch, Medicine, Purchase, Sale, Supplier
from services.demo_data_service import SYNTHETIC_NOTICE, seed_synthetic_demo_data
from services.etl_service import generate_all_template_files
from services.export_service import dataframe_to_csv_bytes, dataframe_to_excel_bytes


_CUSTOM_CSS = """
<style>
/* Healthcare Inventory Analytics Theme */
.block-container {
    padding-top: 1.5rem;
    padding-bottom: 2.5rem;
}

.medstock-header {
    background: linear-gradient(135deg, #0F766E 0%, #115E59 100%);
    color: #FFFFFF;
    padding: 1.15rem 1.5rem;
    border-radius: 12px;
    margin-bottom: 1rem;
    box-shadow: 0 2px 8px rgba(15, 118, 110, 0.14);
}

.medstock-header h1 {
    margin: 0;
    font-size: 1.55rem;
    font-weight: 700;
    color: #FFFFFF;
}

.medstock-header p {
    margin: 0.25rem 0 0 0;
    font-size: 0.92rem;
    color: #CCFBF1;
}

.demo-banner {
    background-color: #F0FDFA;
    border: 1px solid #99F6E4;
    border-left: 5px solid #0F766E;
    color: #134E4A;
    padding: 0.65rem 1rem;
    border-radius: 8px;
    font-size: 0.86rem;
    margin-bottom: 1rem;
}

.guardrail-note {
    background-color: #FFFBEB;
    border: 1px solid #FDE68A;
    border-left: 5px solid #D97706;
    color: #78350F;
    padding: 0.65rem 1rem;
    border-radius: 8px;
    font-size: 0.86rem;
    margin-bottom: 1rem;
}

.kpi-card {
    background-color: #FFFFFF;
    border: 1px solid #E2E8F0;
    border-top: 4px solid #0F766E;
    border-radius: 10px;
    padding: 1rem 1.1rem;
    box-shadow: 0 1px 3px rgba(15, 23, 42, 0.05);
    min-height: 118px;
    display: flex;
    flex-direction: column;
    justify-content: space-between;
    margin-bottom: 0.75rem;
}

.kpi-card.warn {
    border-top-color: #D97706;
}

.kpi-card.danger {
    border-top-color: #DC2626;
}

.kpi-card.ok {
    border-top-color: #059669;
}

.kpi-label {
    font-size: 0.8rem;
    font-weight: 600;
    color: #475569;
    text-transform: uppercase;
    letter-spacing: 0.03em;
    margin-bottom: 0.35rem;
}

.kpi-value {
    font-size: clamp(1.25rem, 1.8vw, 1.65rem);
    font-weight: 700;
    color: #0F172A;
    line-height: 1.15;
}

.kpi-sub {
    font-size: 0.78rem;
    color: #64748B;
    margin-top: 0.35rem;
}

.sidebar-brand {
    background: #F0FDFA;
    border: 1px solid #CCFBF1;
    border-radius: 10px;
    padding: 0.8rem 0.9rem;
    margin-bottom: 0.75rem;
}

.sidebar-brand-title {
    color: #0F766E;
    font-weight: 700;
    font-size: 1.08rem;
}

.sidebar-brand-sub {
    color: #475569;
    font-size: 0.78rem;
    margin-top: 0.15rem;
}

div[data-testid="stDataFrame"] {
    border-radius: 8px;
}
</style>
"""


def configure_page(page_title: str, page_icon: str = "💊") -> None:
    """Safely configure Streamlit page settings and inject unified healthcare CSS."""
    try:
        st.set_page_config(
            page_title=f"{page_title} | {APP_NAME}",
            page_icon=page_icon,
            layout="wide",
            initial_sidebar_state="expanded",
        )
    except Exception:
        # Already configured by app.py st.navigation entrypoint
        pass
    st.markdown(_CUSTOM_CSS, unsafe_allow_html=True)


def ensure_initialized() -> bool:
    """Initialize DB tables, template files, and optional SYNTHETIC DEMO DATA on empty DB."""
    try:
        init_db()
        if not (TEMPLATES_DIR / "medicines_template.csv").exists():
            generate_all_template_files(TEMPLATES_DIR)

        if AUTO_SEED_DEMO_DATA:
            with get_session() as session:
                seed_synthetic_demo_data(session)
        return True
    except DatabaseConnectionError as exc:
        st.error(f"Database Connection Error: {exc}")
        st.info(
            "Verify DATABASE_URL in your .env file (default: sqlite:///medstock_analytics.db). "
            "If using MySQL, ensure the server is running and PyMySQL is installed."
        )
        return False
    except Exception as exc:
        st.error(f"Application initialization failed: {exc}")
        return False


def has_synthetic_demo_records() -> bool:
    """Check whether any synthetic demo records exist across core database tables."""
    try:
        with get_session() as session:
            for model in (Medicine, Supplier, Batch, Sale, Purchase):
                cnt = session.scalar(select(func.count()).select_from(model).where(model.is_demo.is_(True))) or 0
                if cnt > 0:
                    return True
            return False
    except Exception:
        return False


def render_page_header(
    title: str,
    subtitle: str,
    show_demo_notice: bool = True,
) -> None:
    """Render styled dark-teal header banner and single non-duplicated synthetic-data notice."""
    st.markdown(
        f"""
        <div class="medstock-header">
            <h1>{title}</h1>
            <p>{subtitle}</p>
        </div>
        """,
        unsafe_allow_html=True,
    )
    if show_demo_notice and has_synthetic_demo_records():
        body = SYNTHETIC_NOTICE.replace("SYNTHETIC DEMO DATA:", "").strip()
        st.markdown(
            f"""
            <div class="demo-banner">
                <strong>SYNTHETIC DEMO DATA:</strong> {body}
                &nbsp;|&nbsp; <em>Decision-support only: no medical diagnosis, dosage guidance, or automated purchasing.</em>
            </div>
            """,
            unsafe_allow_html=True,
        )


def render_kpi_cards(cards: List[Dict[str, Any]], columns_per_row: Optional[int] = None) -> None:
    """Render balanced responsive rows of clean metric cards."""
    if not cards:
        return
    per_row = columns_per_row or (3 if len(cards) == 6 else len(cards))
    for start in range(0, len(cards), per_row):
        row_cards = cards[start : start + per_row]
        cols = st.columns(len(row_cards), gap="medium")
        for col, card in zip(cols, row_cards):
            variant = card.get("variant", "")
            cls = f"kpi-card {variant}".strip()
            sub = card.get("sub", "")
            with col:
                st.markdown(
                    f"""
                    <div class="{cls}">
                        <div class="kpi-label">{card['label']}</div>
                        <div class="kpi-value">{card['value']}</div>
                        <div class="kpi-sub">{sub}</div>
                    </div>
                    """,
                    unsafe_allow_html=True,
                )


def render_export_buttons(
    df: pd.DataFrame,
    filename_prefix: str,
    sheet_name: str,
    report_title: str,
    include_synthetic_notice: Optional[bool] = None,
    key_prefix: str = "export",
) -> None:
    """Render side-by-side CSV and Excel export download buttons."""
    if include_synthetic_notice is None:
        include_synthetic_notice = has_synthetic_demo_records()

    c1, c2 = st.columns(2)
    with c1:
        st.download_button(
            label="Download CSV",
            data=dataframe_to_csv_bytes(df),
            file_name=f"{filename_prefix}.csv",
            mime="text/csv",
            key=f"{key_prefix}_csv",
            width="stretch",
        )
    with c2:
        st.download_button(
            label="Download Excel (.xlsx)",
            data=dataframe_to_excel_bytes(
                df,
                sheet_name=sheet_name,
                report_title=report_title,
                include_synthetic_notice=include_synthetic_notice,
            ),
            file_name=f"{filename_prefix}.xlsx",
            mime="application/vnd.openxmlformats-officedocument.spreadsheetml.sheet",
            key=f"{key_prefix}_xlsx",
            width="stretch",
        )


def format_currency(amount: float) -> str:
    """Format numeric value with configured currency symbol."""
    return f"{CURRENCY_SYMBOL}{amount:,.2f}"


def apply_plotly_theme(fig, height: int = 400):
    """Apply consistent crisp healthcare analytics styling to Plotly figures without label collisions."""
    fig.update_layout(
        template="plotly_white",
        height=height,
        margin=dict(l=30, r=36, t=82, b=52),
        title=dict(
            font=dict(size=15, color="#0F172A"),
            x=0.0,
            xanchor="left",
            automargin=True,
            pad=dict(b=18),
        ),
        font=dict(color="#1E293B", size=12),
        legend=dict(
            orientation="h",
            yanchor="bottom",
            y=1.02,
            xanchor="left",
            x=0.0,
            bgcolor="rgba(255,255,255,0.92)",
        ),
        xaxis=dict(automargin=True, showgrid=True, gridcolor="#F1F5F9"),
        yaxis=dict(automargin=True, showgrid=True, gridcolor="#E2E8F0"),
    )
    return fig
