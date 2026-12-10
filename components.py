"""
components.py - small reusable pieces of screen: CSS, badges, cards, explainers.

app.py calls these so that every tab looks the same.
"""
from __future__ import annotations

import html
import re

import pandas as pd
import streamlit as st

from content import explain_md
from utils import AMBER, GREEN, NA, RED, STATUS_TEXT, title_case

# Status colours: ONLY ever mean good / caution / bad / not-rated.
COLORS = {GREEN: "#16A34A", AMBER: "#D97706", RED: "#DC2626", NA: "#94A3B8"}
CHIP_BG = {GREEN: "#DCFCE7", AMBER: "#FEF3C7", RED: "#FEE2E2", NA: "#E2E8F0"}
CHIP_FG = {GREEN: "#166534", AMBER: "#92400E", RED: "#991B1B", NA: "#334155"}
MARK = {GREEN: "\u2713", AMBER: "!", RED: "\u2715", NA: "\u2013"}
# Neutral brand colours (never used to mean good/bad)
TEAL, TEAL_DARK, TEAL_TINT = "#0F766E", "#115E59", "#F0FDFA"
BG, PANEL, BORDER, MUTED, INK = "#F8FAFC", "#FFFFFF", "#E2E8F0", "#475569", "#0F172A"

CSS = f"""
<style>
@import url('https://fonts.googleapis.com/css2?family=Source+Sans+3:wght@400;500;600;700&family=Source+Serif+4:wght@600;700&display=swap');
html {{ font-size: 115%; }}
html, body, .stApp, .stApp button, .stApp input, .stApp textarea, .stApp select {{ font-family:'Source Sans 3', 'Segoe UI', Calibri, Arial, sans-serif; font-variant-numeric:tabular-nums; }}
h1, h2, h3, h4, .ptitle, .hero-title, .sec-title, .co-name, .feat-t, .snap .title, .card .value, .score .num {{ font-family:'Source Serif 4', Georgia, 'Times New Roman', serif !important; }}
h1, h2, h3, h4, .ptitle, .hero-title {{ letter-spacing:0 !important; }}
.stApp {{ background:{BG}; color:{INK}; }}
.stApp, .stApp p, .stApp li, .stApp label, .stApp span {{ color:{INK}; }}
.stApp [data-testid="stCaptionContainer"], .stApp .stCaption {{ color:{MUTED}; }}
h1, h2, h3, h4 {{ color:{INK}; letter-spacing:-0.01em; font-weight:700; }}
a {{ color:{TEAL}; }} a:hover {{ color:{TEAL_DARK}; }}
.block-container {{ width:100%; max-width:1500px; margin-left:auto; margin-right:auto; padding:4.8rem 3rem 3rem; }}

/* ---------- top bar ---------- */
header[data-testid="stHeader"] {{ height:4.4rem; background:#FFFFFF; border-bottom:1px solid {BORDER}; box-shadow:none; }}
[data-testid="stToolbar"] {{ height:4.4rem; width:100%; padding:0 1.5rem; }}
nav[data-testid="stTopNav"] {{ width:100%; justify-content:space-evenly; gap:0.5rem; }}
[data-testid="stTopNavSection"], [data-testid="stTopNavSection"] * {{ font-size:1.05rem; font-weight:600; color:#334155; }}
[data-testid="stTopNavSection"] {{ padding:0.6rem 1.3rem; border-radius:8px; }}
[data-testid="stTopNavSection"]:hover {{ background:{TEAL_TINT}; }}
[data-testid="stTopNavSection"]:hover * {{ color:{TEAL}; }}
[data-testid="stTopNavLink"] {{ font-size:1.05rem; font-weight:600; }}

/* ---------- side menu ---------- */
[data-testid="stSidebar"] {{ background:#FFFFFF; border-right:1px solid {BORDER}; }}
[data-testid="stSidebar"][data-collapsed="false"] {{ min-width:330px; width:330px !important; }}
[data-testid="stSidebar"][data-collapsed="true"] {{ min-width:0 !important; width:0 !important; max-width:0 !important; border:0; overflow:hidden; }}
[data-testid="stSidebar"] [data-testid="stVerticalBlock"] {{ gap:0.45rem; }}
[data-testid="stSidebar"] [data-testid="stElementContainer"]:has([data-testid="stPageLink"]) {{ margin:0 !important; }}
[data-testid="stSidebar"] [data-testid="stPageLink-NavLink"] {{ padding:0.45rem 0.9rem; margin:0; min-height:0; line-height:1.3; border-radius:8px; border-left:3px solid transparent; }}
[data-testid="stSidebar"] [data-testid="stPageLink-NavLink"] * {{ font-size:1.02rem; font-weight:500; color:#334155; }}
[data-testid="stPageLink-NavLink"]:hover {{ background:#F1F5F9; }}
[data-testid="stPageLink-NavLink"][aria-current="page"] {{ background:{TEAL_TINT}; border-left-color:{TEAL}; }}
[data-testid="stPageLink-NavLink"][aria-current="page"] * {{ color:{TEAL} !important; font-weight:700; }}
.menu-h {{ color:#64748B; font-weight:700; font-size:0.74rem; letter-spacing:.08em; margin:1.3rem 4px 0.5rem; }}
.co-card {{ margin:4px 0 12px; }}
.co-name {{ color:{INK}; font-weight:700; font-size:1.3rem; margin-bottom:0.3rem; }}
.co-sub {{ color:{MUTED}; font-size:0.95rem; }}

/* ---------- page headings ---------- */
.crumb {{ color:{MUTED}; font-size:0.85rem; margin-bottom:6px; }}
.ptitle {{ font-size:2.2rem; font-weight:700; margin:0 0 4px; padding:0; color:{INK}; }}
.stApp .psub, .stApp .tagline {{ color:{MUTED}; }}
.psub {{ color:{MUTED}; font-size:1.08rem; margin:0 0 20px; }}
.sec-title {{ font-size:1.5rem; font-weight:700; color:{INK}; margin:44px 0 16px; }}
.muted {{ color:{MUTED}; font-size:0.9rem; }}

/* ---------- home ---------- */
.hero-pill {{ display:inline-block; color:{TEAL}; font-size:0.78rem; font-weight:700; letter-spacing:.08em; text-transform:uppercase; margin-top:26px; }}
.hero-title {{ font-size:3.1rem; font-weight:700; line-height:1.12; margin:10px 0 8px; color:{INK}; }}
.grad {{ color:{TEAL}; }}
.tagline {{ color:{MUTED}; font-size:1.2rem; margin-bottom:16px; max-width:46rem; }}
.feat {{ background:{PANEL}; border:1px solid {BORDER}; border-radius:14px; padding:20px; margin-bottom:6px; min-height:150px; }}
.feat-ic {{ width:36px; height:4px; border-radius:2px; background:{TEAL}; margin-bottom:14px; }}
.feat-t {{ color:{INK}; font-weight:700; font-size:1.08rem; }}
.feat-d {{ color:{MUTED}; font-size:0.95rem; margin-top:4px; line-height:1.55; }}
.step {{ width:32px; height:32px; border-radius:50%; background:{TEAL}; color:#fff; font-weight:700; display:flex; align-items:center; justify-content:center; margin-bottom:10px; }}
.foot-line {{ border-top:1px solid {BORDER}; margin-top:56px; padding-top:10px; }}
.foot-h {{ color:{INK}; font-weight:700; font-size:0.92rem; margin-bottom:6px; }}
.foot-t {{ color:{MUTED}; font-size:0.9rem; }}

/* ---------- tabs ---------- */
.stTabs [role="tablist"] {{ gap:4px; border-bottom:1px solid {BORDER}; overflow-x:auto; }}
.stTabs [role="tab"] {{ height:auto; padding:11px 16px; color:#475569; font-weight:500; white-space:nowrap; border-radius:0; }}
.stTabs [role="tab"] p {{ font-size:1rem; }}
.stTabs [role="tab"]:hover {{ color:{TEAL}; background:{TEAL_TINT}; }}
.stTabs [role="tab"][aria-selected="true"], .stTabs [role="tab"][aria-selected="true"] * {{ color:{TEAL} !important; font-weight:700; }}
.stTabs [role="tab"][aria-selected="true"] {{ border-bottom:3px solid {TEAL}; }}

/* ---------- cards ---------- */
.badge {{ display:inline-block; min-width:3.4rem; text-align:center; padding:3px 12px; border-radius:999px; font-weight:700; font-size:0.78rem; }}
.card {{ border:1px solid {BORDER}; border-left:5px solid #94A3B8; border-radius:12px; padding:14px 18px; background:{PANEL}; margin-bottom:8px; }}
.card .label {{ color:{MUTED}; font-size:0.9rem; }}
.card .value {{ color:{INK}; font-size:1.9rem; font-weight:700 !important; line-height:1.3; }}
.card .note {{ color:{MUTED}; font-size:0.85rem; }}
.snap {{ display:flex; gap:16px; align-items:center; border-radius:14px; padding:20px; background:{PANEL}; border:1px solid {BORDER}; height:100%; }}
.ring {{ flex:0 0 46px; width:46px; height:46px; border-radius:50%; display:flex; align-items:center; justify-content:center; font-weight:700; font-size:1.2rem; }}
.snap .title {{ font-weight:700; color:{INK}; font-size:1.08rem; }}
.snap .reason {{ color:{MUTED}; font-size:0.93rem; margin-top:4px; line-height:1.5; }}
.item {{ border-left:4px solid #94A3B8; padding:9px 14px; margin:6px 0; background:{PANEL}; border:1px solid {BORDER}; border-left-width:4px; border-radius:8px; color:{INK}; }}
.learn {{ background:{TEAL_TINT}; border:1px solid #CCFBF1; border-radius:12px; padding:16px 20px; margin:14px 0; color:#134E4A; }}
.vs {{ color:#64748B; font-weight:700; font-size:1.1rem; text-align:center; padding-bottom:10px; }}
.score {{ background:{PANEL}; border:1px solid {BORDER}; border-radius:14px; padding:18px; text-align:center; }}
.score.lead {{ border:2px solid {TEAL}; }}
.score .num {{ color:{INK}; font-size:2.5rem; font-weight:700; line-height:1.2; }}
.score .num span {{ font-size:1rem; color:{MUTED}; font-weight:500; }}
.dot {{ display:inline-block; width:9px; height:9px; border-radius:50%; margin-right:8px; }}

/* ---------- inputs ---------- */
[data-testid="InputInstructions"] {{ display:none !important; }}
.stTextInput input {{ background:#fff; border:1.5px solid #CBD5E1; border-radius:10px; color:{INK}; font-weight:600; font-size:1.05rem; }}
.stTextInput input:focus {{ border-color:{TEAL}; box-shadow:0 0 0 1px {TEAL}; }}
.stButton > button {{ border-radius:8px; border:1px solid #CBD5E1; background:#fff; color:#334155; font-weight:500; }}
.stButton > button:hover {{ border-color:{TEAL}; color:{TEAL}; background:{TEAL_TINT}; }}
.stFormSubmitButton > button {{ background:{TEAL}; border:0; border-radius:8px; font-weight:600; }}
.stFormSubmitButton > button, .stFormSubmitButton > button * {{ color:#fff !important; }}
.stFormSubmitButton > button:hover {{ background:{TEAL_DARK}; }}
[data-testid="stPills"] button, [data-testid="stPills"] [role="option"], button[kind="pills"], button[kind="pillsActive"] {{ border-radius:999px; }}
[data-testid="stForm"] {{ border:0; padding:0; }}
[data-testid="stMetric"] {{ background:{PANEL}; border:1px solid {BORDER}; border-radius:12px; padding:12px 16px; }}
[data-testid="stExpander"] {{ background:{PANEL}; border:1px solid {BORDER}; border-radius:12px; }}

/* ---------- tables ---------- */
.fs-table-wrap {{ overflow-x:auto; border:1px solid {BORDER}; border-radius:12px; background:#fff; }}
table.fs-table {{ width:100%; border-collapse:collapse; font-size:0.98rem; }}
table.fs-table th, table.fs-table td {{ padding:10px 16px; border-bottom:1px solid #E5E7EB; text-align:left; color:{INK}; white-space:nowrap; }}
table.fs-table thead th {{ background:#F3F4F6; color:#374151; font-size:0.78rem; letter-spacing:.06em; text-transform:uppercase; position:sticky; top:0; }}
table.fs-table tbody th {{ font-weight:600; background:#fff; position:sticky; left:0; }}
table.fs-table th.num, table.fs-table td.num {{ text-align:right; }}
table.fs-table td.na {{ color:#6B7280; text-align:right; }}
table.fs-table tbody tr:hover td, table.fs-table tbody tr:hover th {{ background:#F9FAFB; }}
table.fs-table tbody tr:last-child td, table.fs-table tbody tr:last-child th {{ border-bottom:0; }}
table.h2h {{ width:100%; border-collapse:collapse; font-size:0.95rem; }}
table.h2h th, table.h2h td {{ padding:10px 12px; text-align:left; border-bottom:1px solid #E5E7EB; color:{INK}; }}
table.h2h th {{ color:{MUTED}; font-weight:600; }}
table.h2h td.win {{ background:{TEAL_TINT}; font-weight:700; }}
table.gloss {{ width:100%; border-collapse:separate; border-spacing:0; background:{PANEL}; border:1px solid #E5E7EB; border-radius:12px; overflow:hidden; font-size:1rem; }}
table.gloss thead th {{ background:#F3F4F6; color:#374151; text-align:left; font-size:0.78rem; letter-spacing:.08em; text-transform:uppercase; padding:13px 18px; border-bottom:1px solid #E5E7EB; }}
table.gloss td {{ padding:14px 18px; border-bottom:1px solid #E5E7EB; vertical-align:top; color:{INK}; line-height:1.5; }}
table.gloss tbody tr:hover td {{ background:{TEAL_TINT}; }}
table.gloss tbody tr:last-child td {{ border-bottom:0; }}
table.gloss .g-term {{ font-weight:700; width:24%; white-space:nowrap; }}
table.gloss .g-mean {{ color:#334155; }}
table.gloss td:nth-child(2) {{ width:17%; white-space:nowrap; }}
.g-tag {{ display:inline-block; padding:3px 12px; border-radius:999px; background:#F3F4F6; border:1px solid #D1D5DB; color:#374151; font-size:0.78rem; font-weight:600; }}

/* ---------- keep the light look even if the visitor's theme is dark (e.g. old config) ---------- */
:root, html, body {{ color-scheme: light only; }}
button[kind="secondary"], button[kind="pills"], button[data-variant="secondary"], button[data-variant="pills"], [data-testid="stBaseButton-secondary"], [data-testid="stBaseButton-pills"] {{
    background:#FFFFFF !important; border:1px solid #CBD5E1 !important; border-radius:8px; }}
button[kind="secondary"] *, button[kind="pills"] *, button[data-variant="secondary"] *, button[data-variant="pills"] *, [data-testid="stBaseButton-secondary"] *, [data-testid="stBaseButton-pills"] * {{ color:{INK} !important; }}
button[kind="pills"], button[data-variant="pills"], [data-testid="stBaseButton-pills"], button[kind="pillsActive"], [data-testid="stBaseButton-pillsActive"] {{ border-radius:999px !important; }}
button[kind="pillsActive"], button[data-variant="pills"][aria-pressed="true"], [data-testid="stBaseButton-pillsActive"] {{ background:#CCFBF1 !important; border:1px solid {TEAL} !important; }}
button[kind="pillsActive"] *, button[data-variant="pills"][aria-pressed="true"] *, [data-testid="stBaseButton-pillsActive"] * {{ color:#134E4A !important; font-weight:600; }}
button[kind="secondary"]:hover, button[kind="pills"]:hover, button[data-variant="secondary"]:hover, button[data-variant="pills"]:hover {{ background:{TEAL_TINT} !important; border-color:{TEAL} !important; }}
button[kind="primary"], button[kind="primaryFormSubmit"], button[data-variant="primary"], button[data-variant="primaryFormSubmit"], [data-testid="stBaseButton-primary"], [data-testid="stBaseButton-primaryFormSubmit"] {{ background:{TEAL} !important; border:0 !important; }}
button[kind="primary"] *, button[kind="primaryFormSubmit"] *, button[data-variant="primary"] *, button[data-variant="primaryFormSubmit"] *, [data-testid="stBaseButton-primaryFormSubmit"] * {{ color:#FFFFFF !important; }}
[data-baseweb="input"], [data-baseweb="base-input"], [data-baseweb="select"] > div {{ background:#FFFFFF !important; }}
[data-baseweb="select"] div, [data-baseweb="input"] input, input, textarea {{ color:{INK} !important; -webkit-text-fill-color:{INK}; }}
input::placeholder {{ color:#6B7280 !important; -webkit-text-fill-color:#6B7280; }}
[data-baseweb="popover"] ul, [data-baseweb="menu"] {{ background:#FFFFFF !important; }}
[data-baseweb="popover"] li, [data-baseweb="popover"] li * {{ color:{INK} !important; }}
[data-testid="stExpander"] details, [data-testid="stExpander"] summary {{ background:#FFFFFF !important; }}
[data-testid="stExpander"] summary * {{ color:{INK} !important; }}
[data-testid="stMetric"] * {{ color:{INK} !important; }}
[data-testid="stSidebar"], [data-testid="stSidebarContent"] {{ background:#FFFFFF !important; }}
header[data-testid="stHeader"] {{ background:#FFFFFF !important; }}
[data-testid="stAlert"] * {{ color:{INK} !important; }}
[data-testid="stAlertContainer"]:has([data-testid="stAlertContentWarning"]) {{ background:#FEF3C7 !important; }}
[data-testid="stAlertContainer"]:has([data-testid="stAlertContentInfo"]) {{ background:#E0F2FE !important; }}
[data-testid="stAlertContainer"]:has([data-testid="stAlertContentError"]) {{ background:#FEE2E2 !important; }}
[data-testid="stAlertContainer"]:has([data-testid="stAlertContentSuccess"]) {{ background:#DCFCE7 !important; }}
code, [data-testid="stMarkdownContainer"] code {{ background:#EEF2F6 !important; color:#0F172A !important; border-radius:4px; padding:1px 6px; }}
[data-testid="stTooltipIcon"] svg, [data-testid="stTooltipHoverTarget"] svg {{ color:#64748B !important; }}
[data-testid="stExpander"] details {{ border:1px solid {BORDER} !important; border-radius:12px; }}

[data-testid="stMetricValue"], [data-testid="stMetricValue"] * {{ white-space:normal !important; overflow:visible !important; text-overflow:clip !important; overflow-wrap:anywhere; line-height:1.25; font-size:1.7rem !important; }}
/* ---------- phones and small screens ---------- */
[data-testid="stToolbarActions"], [data-testid="stAppDeployButton"], .stAppDeployButton {{ display:none !important; }}
@media (max-width: 768px) {{
  html {{ font-size:100%; }}
  .block-container {{ padding:4.6rem 1rem 2rem !important; }}
  .hero-title {{ font-size:2.1rem; }} .tagline {{ font-size:1.05rem; }}
  .ptitle {{ font-size:1.8rem; }} .psub {{ font-size:1rem; }}
  h2, h3 {{ font-size:1.35rem !important; }}
  .card .value {{ font-size:1.5rem; }} .score .num {{ font-size:2rem; }}
  .snap {{ padding:14px; gap:12px; }}
  table.fs-table {{ font-size:0.85rem; }}
  table.fs-table th, table.fs-table td {{ padding:8px 10px; }}
  table.fs-table tbody th {{ white-space:normal; min-width:7.5rem; max-width:7.5rem; width:7.5rem; font-size:0.82rem; line-height:1.25; box-shadow:2px 0 4px rgba(15,23,42,.08); }}
  table.fs-table thead th:first-child {{ min-width:7.5rem; }}
  table.gloss .g-term, table.gloss td:nth-child(2) {{ white-space:normal; }}
  table.gloss td, table.gloss thead th {{ padding:10px; }}
  table.gloss td:nth-child(2), table.gloss th:nth-child(2) {{ display:none; }}
  table.gloss .g-term {{ width:34%; }}
  table.h2h th, table.h2h td {{ padding:8px 6px; font-size:0.85rem; }}
  [data-testid="stSidebar"] [data-testid="stPageLink"], [data-testid="stSidebar"] .menu-h {{ display:none !important; }}
  [data-testid="stSidebarNavLink"][aria-current="page"] {{ background:{TEAL_TINT} !important; }}
  [data-testid="stSidebarNavLink"][aria-current="page"] * {{ color:{TEAL} !important; font-weight:700; }}
  [data-testid="stSidebar"][data-collapsed="false"] {{ min-width:80vw; width:80vw !important; }}
}}
</style>
"""


def inject_css():
    st.markdown(CSS, unsafe_allow_html=True)


def badge(status: str, text: str | None = None) -> str:
    """HTML for a coloured pill: green = Good, amber = Caution, red = Warning, grey = N/A."""
    return (f'<span class="badge" style="background:{CHIP_BG[status]}; color:{CHIP_FG[status]}">'
            f'{html.escape(text or STATUS_TEXT[status])}</span>')


def card(label: str, value: str, status: str, help_text: str = "", note: str = ""):
    """A ratio card: label, big value, status pill. Hover the card for a tooltip."""
    tip = html.escape(help_text, quote=True)
    st.markdown(
        f'<div class="card" title="{tip}" style="border-left-color:{COLORS[status]}">'
        f'<div class="label">{html.escape(title_case(label))}{" &nbsp; " + badge(status) if (status != NA or value == "N/A") else ""}</div>'
        f'<div class="value">{html.escape(value)}</div>'
        f'<div class="note">{html.escape(note)}</div></div>', unsafe_allow_html=True)


def trust_card(title: str, status: str, reason: str):
    """One of the three Trust Snapshot cards: status mark + short reason."""
    st.markdown(
        f'<div class="snap"><div class="ring" style="background:{CHIP_BG[status]}; color:{CHIP_FG[status]}">'
        f'{MARK[status]}</div>'
        f'<div><div class="title">{html.escape(title_case(title))} &nbsp;{badge(status)}</div>'
        f'<div class="reason">{html.escape(reason)}</div></div></div>', unsafe_allow_html=True)


def item(status: str, text: str):
    """One line in a list of strengths / warnings / checks."""
    st.markdown(f'<div class="item" style="border-left-color:{COLORS[status]}">{badge(status)} &nbsp;{html.escape(text)}</div>',
                unsafe_allow_html=True)


def explain(key: str, label: str = "Explain it simply"):
    """Beginner expander for any metric key in content.EXPLAIN."""
    with st.expander(label):
        st.markdown(explain_md(key))


def na_note(text: str):
    """Friendly explanation shown when something can't be calculated."""
    st.info(f"**N/A.** {text}")


class Raw(str):
    """A table cell that is already safe HTML (used for the coloured status dots)."""


def dot_cell(status: str, text: str) -> Raw:
    return Raw(f'<span class="dot" style="background:{COLORS[status]}"></span>{html.escape(text)}')


def _cell(v, digits):
    """(html, css class) for one table cell."""
    import numbers
    if isinstance(v, Raw):
        return str(v), ""
    if v is None or (isinstance(v, float) and pd.isna(v)):
        return "N/A", "na"
    if isinstance(v, numbers.Integral) and not isinstance(v, bool):
        return f"{int(v):,}", "num"
    if isinstance(v, numbers.Real):
        return f"{float(v):,.{digits}f}", "num"
    return html.escape(str(v)), ""


def html_table(df: pd.DataFrame, digits: int = 1, search: bool | None = None, key: str | None = None):
    """Plain neutral grey/white table (no blue), numbers right-aligned, N/A for holes.

    Tables with 8+ rows get a search box that filters the rows (row labels and text cells)."""
    import hashlib
    total = len(df)
    if search is None:
        search = total >= 8
    if search:
        sig = f"{list(df.index)[:6]}|{list(df.columns)}|{total}"
        k = key or "tbl_" + hashlib.md5(sig.encode()).hexdigest()[:10]
        q = st.text_input("Search This Table", key=k, placeholder="Type a word, e.g. revenue, debt, cash").strip().lower()
        if q:
            def hit(idx, row):
                texts = [str(idx)] + [html.unescape(re.sub(r"<[^>]+>", "", v)) if isinstance(v, str) else "" for v in row]
                return any(q in t.lower() for t in texts)
            df = df[[hit(i, r) for i, r in zip(df.index, df.values)]]
            st.caption(f"{len(df)} of {total} rows shown.")
            if df.empty:
                st.info("No row matches that word. Clear the search box to see every row.")
                return
    head = f"<th>{html.escape(str(df.index.name or ''))}</th>" + "".join(
        f"<th class='num'>{html.escape(str(c))}</th>" for c in df.columns)
    body = []
    for idx, row in df.iterrows():
        cells = ""
        for v in row:
            text, cls = _cell(v, digits)
            cells += f"<td class='{cls}'>{text}</td>"
        body.append(f"<tr><th scope='row'>{html.escape(str(idx))}</th>{cells}</tr>")
    st.markdown(f'<div class="fs-table-wrap"><table class="fs-table"><thead><tr>{head}</tr></thead>'
                f'<tbody>{"".join(body)}</tbody></table></div>', unsafe_allow_html=True)


def styled_table(df: pd.DataFrame, digits: int = 1):
    """Number table with thousands separators and N/A for holes."""
    html_table(df, digits)
