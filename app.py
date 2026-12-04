"""Main Streamlit entrypoint for MedStock Analytics."""

from __future__ import annotations

import streamlit as st

from config import APP_NAME, PROJECT_METADATA
from utils.ui_helpers import configure_page, ensure_initialized


configure_page(page_title="Dashboard", page_icon="💊")

if not ensure_initialized():
    st.stop()

with st.sidebar:
    st.markdown(
        f"""
        <div class="sidebar-brand">
            <div class="sidebar-brand-title">💊 {APP_NAME}</div>
            <div class="sidebar-brand-sub">
                Predictive Medicine Inventory Analytics<br>
                {PROJECT_METADATA['university']} &bull; Group {PROJECT_METADATA['group_number']}
            </div>
        </div>
        """,
        unsafe_allow_html=True,
    )

pages = [
    st.Page("pages/1_Dashboard.py", title="Dashboard", icon="📊", default=True),
    st.Page("pages/2_Inventory.py", title="Inventory Management", icon="📦"),
    st.Page("pages/3_Sales_and_Purchases.py", title="Sales and Purchases", icon="🧾"),
    st.Page("pages/4_Demand_Forecasting.py", title="Demand Forecasting", icon="📈"),
    st.Page("pages/5_Expiry_Risk.py", title="Expiry Risk Analysis", icon="⏳"),
    st.Page("pages/6_Stock_Alerts.py", title="Stock Alerts and Replenishment", icon="🔔"),
    st.Page("pages/7_Data_Management.py", title="Data Import and Export", icon="🗂️"),
    st.Page("pages/8_Project_Information.py", title="About the Project", icon="ℹ️"),
]

pg = st.navigation(pages)

with st.sidebar:
    st.divider()
    st.caption(
        "Decision-support analytics only. Does not provide medical advice or execute automated orders."
    )

pg.run()
