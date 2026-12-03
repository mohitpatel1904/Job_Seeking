"""Streamlit app: check a resume against the German tech job market, plus a market overview.

Run:  streamlit run app/dashboard.py
"""

import sys
from pathlib import Path

import streamlit as st

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from app import market_page, resume_page, theme  # noqa: E402

st.set_page_config(page_title="German tech job market", layout="wide")
theme.inject_css()

pages = [
    st.Page(resume_page.render, title="Check my resume", url_path="resume", default=True),
    st.Page(market_page.render, title="Market overview", url_path="market"),
]
st.navigation(pages).run()
