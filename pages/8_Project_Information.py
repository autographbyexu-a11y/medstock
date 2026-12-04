"""Page 8: About the Project, Academic Details, Editable Team Contributions, and Methodology."""

from __future__ import annotations

import json
from pathlib import Path
from typing import Dict

import pandas as pd
import streamlit as st

from config import PROJECT_METADATA, REPORTS_DIR, TEAM_ROLE_DEFINITIONS
from utils.ui_helpers import configure_page, ensure_initialized, render_page_header


configure_page("About the Project", "ℹ️")
if not ensure_initialized():
    st.stop()

render_page_header(
    f"About {PROJECT_METADATA['title']}",
    PROJECT_METADATA["full_title"],
    show_demo_notice=True,
)

ROLE_ASSIGNMENTS_PATH: Path = REPORTS_DIR / "team_roles.json"


def _load_role_assignments() -> Dict[str, str]:
    default = {r["role_key"]: "Unassigned" for r in TEAM_ROLE_DEFINITIONS}
    if not ROLE_ASSIGNMENTS_PATH.exists():
        return default
    try:
        loaded = json.loads(ROLE_ASSIGNMENTS_PATH.read_text(encoding="utf-8"))
        if isinstance(loaded, dict):
            for k in default:
                if k in loaded and isinstance(loaded[k], str):
                    default[k] = loaded[k]
    except Exception:
        pass
    return default


def _save_role_assignments(assignments: Dict[str, str]) -> None:
    ROLE_ASSIGNMENTS_PATH.parent.mkdir(parents=True, exist_ok=True)
    ROLE_ASSIGNMENTS_PATH.write_text(json.dumps(assignments, indent=2), encoding="utf-8")


# Academic Details Card
c1, c2 = st.columns(2)
with c1:
    st.subheader("Academic Details")
    st.markdown(
        f"""
        - **Project Title:** {PROJECT_METADATA['title']}
        - **Full Title:** {PROJECT_METADATA['full_title']}
        - **University:** {PROJECT_METADATA['university']}
        - **Department:** {PROJECT_METADATA['department']}
        - **Course & Session:** {PROJECT_METADATA['course']}, Session {PROJECT_METADATA['session']}
        - **Group Number:** {PROJECT_METADATA['group_number']}
        - **Supervisor:** {PROJECT_METADATA['supervisor']}
        """
    )

current_assignments = _load_role_assignments()
role_lookup = {}
for role in TEAM_ROLE_DEFINITIONS:
    assigned_member = current_assignments.get(role["role_key"], "Unassigned")
    if assigned_member != "Unassigned":
        role_lookup[assigned_member] = role["slot_label"]

with c2:
    st.subheader("Project Group Members (Group G411)")
    for idx, member in enumerate(PROJECT_METADATA["members"], start=1):
        assigned_title = role_lookup.get(member, "")
        suffix = f" — *{assigned_title}*" if assigned_title else ""
        st.markdown(f"{idx}. **{member}**{suffix}")

st.markdown("---")

# Team Role Allocation Summary & Editable Matrix
st.subheader("Team Contributions & Role Allocation")
summary_rows = [
    {
        "Role / Position": role["slot_label"],
        "Assigned Member": current_assignments.get(role["role_key"], "Unassigned"),
        "Key Responsibilities": "; ".join(role["responsibilities"]),
    }
    for role in TEAM_ROLE_DEFINITIONS
]
st.dataframe(pd.DataFrame(summary_rows), width="stretch", hide_index=True)

student_options = ["Unassigned"] + list(PROJECT_METADATA["members"])

with st.expander("Edit / Reassign Team Roles", expanded=False):
    st.caption("Update role assignments below and save to `reports/team_roles.json`.")
    with st.form("team_contributions_form"):
        updated_assignments: Dict[str, str] = {}
        for role in TEAM_ROLE_DEFINITIONS:
            r1, r2 = st.columns([1.4, 1.0])
            with r1:
                st.markdown(f"**{role['slot_label']}**")
                st.markdown("\n".join(f"- {item}" for item in role["responsibilities"]))
            with r2:
                cur_val = current_assignments.get(role["role_key"], "Unassigned")
                idx = student_options.index(cur_val) if cur_val in student_options else 0
                chosen = st.selectbox(
                    f"Assigned Member ({role['slot_label']})",
                    options=student_options,
                    index=idx,
                    key=f"role_sel_{role['role_key']}",
                )
                updated_assignments[role["role_key"]] = chosen
            st.divider()

        if st.form_submit_button("Save Team Role Assignments", type="primary"):
            try:
                _save_role_assignments(updated_assignments)
                st.success("Team contribution assignments saved.")
                st.rerun()
            except OSError as exc:
                st.error(f"Could not save team role assignments: {exc}")

st.markdown("---")

# System Scope, Formulas & Guardrails
m1, m2 = st.columns(2)
with m1:
    st.subheader("Core Analytical Methodologies")
    st.markdown(
        """
        - **FEFO Stock Allocation:** Every sale consumes usable non-expired batches sorted strictly
          by earliest `expiry_date` first. Expired batches (`expiry_date <= sale_date`) are excluded.
        - **Demand Forecasting:** Daily demand is evaluated chronologically (no random split) across
          Moving Average (7-day baseline), Statsmodels Exponential Smoothing, and Ridge Regression with
          lag & calendar features (when >= 30 training days exist). Missing store-activity days are treated
          as reporting gaps rather than zero sales.
        - **Batch Expiry-Risk Engine:** Simulates day-by-day FEFO consumption of forecast demand so the
          same demand is never counted twice across competing batches.
        - **Replenishment Formula:**
          `Indicative Reorder = max(0, (Forecast Daily Demand × Lead Time) + Safety Stock - Usable Inventory)`.
        """
    )

with m2:
    st.subheader("System Guardrails & Limitations")
    st.markdown(
        """
        - **Non-Clinical Scope:** Does NOT provide medical diagnosis, dosage guidance, treatment advice,
          or medicine substitution recommendations.
        - **Human-in-the-Loop Purchasing:** Generates indicative reorder suggestions only; never places
          supplier orders automatically.
        - **Synthetic Data Transparency:** Pre-seeded demo datasets are generated using a fixed random
          seed (`42`) and clearly labelled as **SYNTHETIC DEMO DATA**.
        - **No Guaranteed Outcomes:** Analytical alerts and forecast metrics depend on historical data
          quality and do not claim guaranteed reductions in expiry or stockouts without real-world validation.
        """
    )
