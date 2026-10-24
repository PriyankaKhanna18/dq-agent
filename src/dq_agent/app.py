"""Streamlit entry point: landing page, rule review and data quality dashboard.

Run:  .venv/bin/streamlit run src/dq_agent/app.py
"""
from __future__ import annotations

import streamlit as st

st.set_page_config(page_title="DQ Rule Agent", page_icon="🛡️", layout="wide")

pages = [
    st.Page("ui/home.py", title="Home", icon="🏠", default=True),
    st.Page("review_app.py", title="Review rules", icon="📝"),
    st.Page("ui/rules.py", title="All rules", icon="📋"),
    st.Page("ui/dashboard.py", title="Data quality dashboard", icon="📊"),
]
st.navigation(pages, position="top").run()
