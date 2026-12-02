"""Colors, chart styling and small layout helpers shared by both dashboard pages.

The same hex codes are set as the Streamlit theme in .streamlit/config.toml. Keep the two in sync.
"""

from __future__ import annotations

import html
from pathlib import Path

import altair as alt
import streamlit as st

PAPER = "#FAF8F4"  # page background
PAPER_DARK = "#F1EDE6"  # sidebar, cards, widgets
INK = "#1F2A37"  # body text
MUTED = "#5B6470"  # labels, captions, axis text
TEAL = "#1F6F6B"  # primary accent, "you have this"
TERRACOTTA = "#B4533C"  # "missing" in charts
TERRACOTTA_TEXT = "#A14A35"  # darker so small text passes AA on PAPER_DARK too
GREY = "#C9C3B8"  # context bars, inactive marks
GRID = "#E4DFD6"  # gridlines, hairlines
OCHRE = "#B8862B"  # one highlight per page, decoration only (too light for small text)

# For the one chart that needs several lines. Calm and ordered, not a rainbow.
SERIES = [TEAL, INK, TERRACOTTA, OCHRE, MUTED, GREY]

FONT = '"Source Sans", "Source Sans 3", "Source Sans Pro", sans-serif'
CSS_FILE = Path(__file__).with_name("style.css")


def inject_css() -> None:
    """Add app/style.css to the page. Call once per run, before anything is drawn."""
    st.html(f"<style>{CSS_FILE.read_text(encoding='utf-8')}</style>")


def style(chart: alt.TopLevelMixin) -> alt.TopLevelMixin:
    """Quiet axes, light gridlines, no frame. Use on every Altair chart."""
    return (
        chart.configure(font=FONT, background="transparent")
        .configure_view(stroke=None)
        .configure_axis(
            labelColor=MUTED,
            titleColor=MUTED,
            labelFontSize=12,
            titleFontSize=12,
            titleFontWeight="normal",
            gridColor=GRID,
            domain=False,
            tickColor=GRID,
            labelPadding=6,
        )
        .configure_axisY(ticks=False)
        .configure_legend(labelColor=INK, titleColor=MUTED, titleFontWeight="normal", labelFontSize=12, orient="bottom")
        .configure_title(color=INK, fontSize=13, fontWeight="normal", anchor="start")
    )


def label(text: str) -> None:
    """Small uppercase section label."""
    st.markdown(f'<p class="kicker">{html.escape(text)}</p>', unsafe_allow_html=True)


def note(text: str, tone: str = "plain") -> None:
    """One quiet note with a thin rule on the left. tone is "plain" or "gap"."""
    st.markdown(f'<div class="note note-{tone}">{html.escape(text)}</div>', unsafe_allow_html=True)
