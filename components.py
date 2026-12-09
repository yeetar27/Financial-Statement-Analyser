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

# Status colours: ONLY ever mean good / caution / bad / not-rated.
COLORS = {GREEN: "#4ADE80", AMBER: "#FBBF24", RED: "#F87171", NA: "#94A3B8"}
GLOW = {GREEN: "rgba(74,222,128,.35)", AMBER: "rgba(251,191,36,.35)", RED: "rgba(248,113,113,.35)", NA: "rgba(148,163,184,.2)"}
# Neutral brand colours (never used to mean good/bad)
VIOLET, CYAN, PINK = "#A78BFA", "#67E8F9", "#E879F9"
BG, PANEL, BORDER, MUTED = "#0A0F1F", "#121A33", "#243055", "#9CA3AF"

CSS = f"""
<style>
.stApp {{ background: radial-gradient(900px 500px at 15% -10%, #1E1B4B 0%, transparent 60%), {BG}; }}
.block-container {{ padding-top: 3.6rem; max-width: 1200px; }}
header[data-testid="stHeader"] {{ background: transparent; }}
h1, h2, h3, h4 {{ color:#fff; letter-spacing:-0.01em; }}
a {{ color:{CYAN}; }}

/* ---------- hero ---------- */
.brand {{ display:flex; align-items:center; gap:10px; margin-bottom:6px; }}
.logo {{ width:38px; height:38px; border-radius:11px; background:linear-gradient(135deg,#22D3EE,{VIOLET});
         color:{BG}; font-weight:800; font-size:19px; display:flex; align-items:center; justify-content:center; }}
.brand .name {{ font-weight:700; font-size:1.2rem; color:#fff; }}
.hero-title {{ font-size:2.5rem; font-weight:800; line-height:1.15; margin:18px 0 4px; color:#fff; }}
.grad {{ background:linear-gradient(90deg,#22D3EE,{PINK}); -webkit-background-clip:text; background-clip:text; color:transparent; }}
.tagline {{ color:{MUTED}; font-size:1.05rem; margin-bottom:14px; }}

/* ---------- tabs at the top ---------- */
.stTabs [role="tablist"] {{ gap:6px; background:#0F1730; border:1px solid {BORDER}; border-radius:16px; padding:6px; overflow-x:auto; }}
.stTabs [role="tab"] {{ height:auto; padding:11px 18px; border-radius:11px; color:#C7D2FE; font-weight:500; white-space:nowrap; }}
.stTabs [role="tab"] p {{ font-size:0.98rem; }}
.stTabs [role="tab"]:hover {{ background:rgba(167,139,250,.12); color:#fff; }}
.stTabs [role="tab"][aria-selected="true"] {{ background:linear-gradient(90deg,#22D3EE,{VIOLET}); color:{BG} !important; font-weight:700; box-shadow:0 0 18px rgba(103,232,249,.25); }}
.stTabs [aria-selected="true"] p {{ color:{BG} !important; font-weight:700; }}
.stTabs [role="tab"]::after, .stTabs [role="tab"]::before {{ display:none !important; }}
.stTabs div:has(> [role="tablist"]) {{ border-bottom:0 !important; box-shadow:none !important; }}
.stTabs [role="tablist"] > :not([role="tab"]) {{ display:none !important; }}
.stTabs .stTabs [role="tablist"] {{ background:transparent; border:0; border-bottom:1px solid {BORDER}; border-radius:0; padding:0 0 6px; }}
.stTabs .stTabs [role="tab"] {{ padding:8px 14px; }}
.stTabs .stTabs [role="tab"][aria-selected="true"] {{ box-shadow:none; }}

/* ---------- cards ---------- */
.badge {{ display:inline-block; padding:2px 12px; border-radius:999px; color:{BG}; font-weight:700; font-size:0.78rem; }}
.card {{ border:1px solid {BORDER}; border-left:6px solid #94A3B8; border-radius:14px; padding:12px 16px; background:{PANEL}; margin-bottom:8px; }}
.card .label {{ color:{MUTED}; font-size:0.85rem; }}
.card .value {{ color:#fff; font-size:1.7rem; font-weight:700; line-height:1.3; }}
.card .note {{ color:{MUTED}; font-size:0.8rem; }}
.snap {{ display:flex; gap:18px; align-items:center; border-radius:20px; padding:20px; background:{PANEL}; border:1px solid {BORDER}; height:100%; }}
.ring {{ flex:0 0 92px; width:92px; height:92px; border-radius:50%; border:9px solid #94A3B8; display:flex; align-items:center;
         justify-content:center; font-weight:700; font-size:0.85rem; text-align:center; }}
.snap .title {{ font-weight:700; color:#fff; font-size:1.05rem; }}
.snap .reason {{ color:{MUTED}; font-size:0.86rem; margin-top:6px; line-height:1.45; }}
.item {{ border-left:5px solid #94A3B8; padding:8px 12px; margin:6px 0; background:{PANEL}; border-radius:8px; color:#E5E7EB; }}
.learn {{ background:linear-gradient(90deg,#1E1B4B,#0C4A6E); border:1px solid #2B3A6B; border-radius:18px; padding:16px 20px; margin:14px 0; color:#C7D2FE; }}

/* ---------- inputs & misc ---------- */
.stTextInput input {{ background:{PANEL}; border:1px solid #2B3A6B; border-radius:12px; color:#fff; font-weight:600; }}
.stButton > button, .stFormSubmitButton > button {{ border-radius:12px; border:1px solid #2B3A6B; background:{PANEL}; color:#C7D2FE; }}
.stButton > button:hover {{ border-color:{CYAN}; color:{CYAN}; }}
.stFormSubmitButton > button {{ background:linear-gradient(90deg,#22D3EE,{VIOLET}); color:{BG}; font-weight:700; border:0; }}
.stFormSubmitButton > button:hover {{ color:{BG}; box-shadow:0 0 18px rgba(103,232,249,.4); }}
[data-testid="stForm"] {{ border:0; padding:0; }}
[data-testid="stMetric"] {{ background:{PANEL}; border:1px solid {BORDER}; border-radius:14px; padding:12px 16px; }}
[data-testid="stExpander"] {{ background:{PANEL}; border:1px solid {BORDER}; border-radius:14px; }}
/* ---------- website pages ---------- */
[data-testid="stSidebar"] {{ background:#0D1428; border-right:1px solid {BORDER}; }}
.crumb {{ color:{MUTED}; font-size:0.82rem; margin-bottom:6px; }}
.ptitle {{ font-size:2.1rem; font-weight:800; margin:0 0 4px; padding:0; }}
.psub {{ color:{MUTED}; font-size:1.02rem; margin:0 0 18px; }}
.co-card {{ margin:4px 0 12px; }}
.co-name {{ color:#fff; font-weight:700; font-size:1.15rem; }}
.co-sub {{ color:{MUTED}; font-size:0.82rem; }}
.menu-h {{ color:#6B7280; font-weight:600; font-size:0.7rem; letter-spacing:.08em; margin:16px 4px 4px; }}
[data-testid="stPageLink-NavLink"] {{ border-radius:10px; }}
[data-testid="stPageLink-NavLink"]:hover {{ background:rgba(167,139,250,.14); }}
[data-testid="stPageLink-NavLink"][aria-current="page"] {{ background:linear-gradient(90deg,#22D3EE,{VIOLET}); }}
[data-testid="stPageLink-NavLink"][aria-current="page"] * {{ color:{BG} !important; font-weight:700; }}
.hero-pill {{ display:inline-block; border:1px solid #2B3A6B; border-radius:999px; padding:5px 14px; color:{CYAN}; font-size:0.82rem; margin-top:30px; }}
.sec-title {{ font-size:1.6rem; font-weight:700; color:#fff; margin:48px 0 16px; }}
.feat {{ background:{PANEL}; border:1px solid {BORDER}; border-radius:18px; padding:20px; margin-bottom:6px; min-height:150px; }}
.feat-ic {{ width:40px; height:40px; border-radius:12px; background:linear-gradient(135deg,rgba(34,211,238,.3),rgba(167,139,250,.3)); border:1px solid #2B3A6B; margin-bottom:12px; }}
.feat-t {{ color:#fff; font-weight:700; font-size:1.05rem; }}
.feat-d {{ color:{MUTED}; font-size:0.9rem; margin-top:4px; line-height:1.5; }}
.step {{ width:34px; height:34px; border-radius:50%; background:#1E1B4B; color:{CYAN}; font-weight:700; display:flex; align-items:center; justify-content:center; margin-bottom:10px; }}
.foot-line {{ border-top:1px solid {BORDER}; margin-top:56px; padding-top:8px; }}
.foot-h {{ color:#fff; font-weight:700; font-size:0.9rem; margin-bottom:6px; }}
.foot-t {{ color:{MUTED}; font-size:0.88rem; }}
.vs {{ color:{PINK}; font-weight:800; font-size:1.2rem; text-align:center; padding-bottom:10px; }}
.score {{ background:{PANEL}; border:1px solid {BORDER}; border-radius:18px; padding:18px; text-align:center; }}
.score.lead {{ border-color:{CYAN}; box-shadow:0 0 24px rgba(103,232,249,.2); }}
.score .num {{ color:#fff; font-size:2.6rem; font-weight:800; line-height:1.2; }}
.score .num span {{ font-size:1rem; color:{MUTED}; font-weight:500; }}
.muted {{ color:{MUTED}; font-size:0.85rem; }}
table.h2h {{ width:100%; border-collapse:collapse; font-size:0.92rem; }}
table.h2h th, table.h2h td {{ padding:9px 12px; text-align:left; border-bottom:1px solid {BORDER}; color:#E5E7EB; }}
table.h2h th {{ color:{MUTED}; font-weight:500; }}
table.h2h td.win {{ background:rgba(103,232,249,.10); color:#fff; font-weight:700; }}
.dot {{ display:inline-block; width:9px; height:9px; border-radius:50%; margin-right:8px; }}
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
    """One of the three Trust Snapshot cards: glowing status ring + short reason."""
    c = COLORS[status]
    st.markdown(
        f'<div class="snap"><div class="ring" style="border-color:{c}; color:{c}; box-shadow:0 0 24px {GLOW[status]}">'
        f'{html.escape(STATUS_TEXT[status])}</div>'
        f'<div><div class="title">{html.escape(title)}</div>'
        f'<div class="reason">{html.escape(reason)}</div></div></div>', unsafe_allow_html=True)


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
