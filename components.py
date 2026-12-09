"""
components.py - small reusable pieces of screen: CSS, badges, cards, explainers.

app.py calls these so that every tab looks the same.
"""
from __future__ import annotations

import html

import pandas as pd
import streamlit as st

from content import explain_md
from utils import AMBER, GREEN, NA, RED, STATUS_TEXT

COLORS = {GREEN: "#16A34A", AMBER: "#D97706", RED: "#DC2626", NA: "#94A3B8"}
TINTS = {GREEN: "#F0FDF4", AMBER: "#FFFBEB", RED: "#FEF2F2", NA: "#F8FAFC"}
NAVY = "#1F3A5F"

CSS = f"""
<style>
.block-container {{ padding-top: 1.6rem; }}
h1, h2, h3 {{ color: {NAVY}; }}
.tagline {{ color:#475569; font-size:1.05rem; margin-top:-0.6rem; }}
.badge {{ display:inline-block; padding:2px 12px; border-radius:999px; color:white; font-weight:600; font-size:0.8rem; }}
.card {{ border:1px solid #E2E8F0; border-left:6px solid #94A3B8; border-radius:10px; padding:12px 16px;
         background:white; margin-bottom:8px; }}
.card .label {{ color:#64748B; font-size:0.85rem; }}
.card .value {{ color:{NAVY}; font-size:1.7rem; font-weight:700; line-height:1.3; }}
.card .note {{ color:#64748B; font-size:0.8rem; }}
.snap {{ border-radius:12px; padding:16px 18px; border:1px solid #E2E8F0; }}
.snap .title {{ font-weight:700; color:{NAVY}; font-size:1.05rem; }}
.snap .reason {{ color:#334155; font-size:0.88rem; margin-top:6px; }}
.item {{ border-left:5px solid #94A3B8; padding:6px 12px; margin:6px 0; background:#F8FAFC; border-radius:4px; }}
</style>
"""


def inject_css():
    st.markdown(CSS, unsafe_allow_html=True)


def badge(status: str, text: str | None = None) -> str:
    """HTML for a coloured pill: green = Good, amber = Caution, red = Warning, grey = N/A."""
    return f'<span class="badge" style="background:{COLORS[status]}">{html.escape(text or STATUS_TEXT[status])}</span>'


def card(label: str, value: str, status: str, help_text: str = "", note: str = ""):
    """A ratio card: label, big value, status pill. Hover the card for a tooltip."""
    tip = html.escape(help_text, quote=True)
    st.markdown(
        f'<div class="card" title="{tip}" style="border-left-color:{COLORS[status]}">'
        f'<div class="label">{html.escape(label)} &nbsp; {badge(status)}</div>'
        f'<div class="value">{html.escape(value)}</div>'
        f'<div class="note">{html.escape(note)}</div></div>', unsafe_allow_html=True)


def trust_card(title: str, status: str, reason: str):
    """One of the three Trust Snapshot badges."""
    st.markdown(
        f'<div class="snap" style="background:{TINTS[status]}; border-left:8px solid {COLORS[status]}">'
        f'<div class="title">{html.escape(title)}</div>'
        f'<div style="margin-top:6px">{badge(status)}</div>'
        f'<div class="reason">{html.escape(reason)}</div></div>', unsafe_allow_html=True)


def item(status: str, text: str):
    """One line in a list of strengths / warnings / checks."""
    st.markdown(f'<div class="item" style="border-left-color:{COLORS[status]}">{badge(status)} &nbsp;{html.escape(text)}</div>',
                unsafe_allow_html=True)


def explain(key: str, label: str = "Explain it simply"):
    """Beginner expander for any metric key in content.EXPLAIN."""
    with st.expander(f"💡 {label}"):
        st.markdown(explain_md(key))


def na_note(text: str):
    """Friendly explanation shown when something can't be calculated."""
    st.info(f"**N/A.** {text}", icon="ℹ️")


def styled_table(df: pd.DataFrame, digits: int = 1):
    """Number table with thousands separators and N/A for holes."""
    st.dataframe(df.style.format(f"{{:,.{digits}f}}", na_rep="N/A"), width="stretch")
