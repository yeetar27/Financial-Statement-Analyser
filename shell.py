"""
shell.py - the parts every page shares: ticker box, side menu, page header, Back/Next buttons and footer.

app.py fills PAGES (a dict of st.Page objects) so pages can link to each other.
"""
from __future__ import annotations

import html

import streamlit as st

import sections
from analysis import analyse
from content import DISCLAIMER

PAGES: dict = {}  # key -> st.Page, filled in by app.py

EXAMPLES = [("AAPL", "Apple (US)"), ("MSFT", "Microsoft (US)"), ("TSLA", "Tesla (US)"),
            ("D05.SI", "DBS Group (Singapore bank)"), ("Z74.SI", "Singtel (Singapore)"), ("C6L.SI", "Singapore Airlines")]

# Side menu of the "Analyse" pages: (heading, [(page key, label)])
MENU = [("COMPANY", [("overview", "Overview"), ("statements", "Statements"), ("ratios", "Ratios"), ("dupont", "DuPont")]),
        ("TRUST", [("trust", "Trust Checks"), ("health", "Health Scores"), ("redflags", "Red Flags & Summary"), ("ai", "AI Summary")]),
        ("CASH", [("cashflow", "Free Cash Flow"), ("quarterly", "Quarterly & TTM")])]
ORDER = [k for _, items in MENU for k, _ in items]
LABEL = {k: lab for _, items in MENU for k, lab in items}


# ---------------------------------------------------------------- ticker state
def ticker() -> str:
    return st.session_state.get("ticker", "AAPL")


def set_ticker(t: str):
    st.session_state["ticker"] = t.strip().upper() or "AAPL"


def link(key: str, label: str | None = None, **kw):
    """A link to another page (does nothing if pages are not registered, e.g. in tests)."""
    if key in PAGES:
        st.page_link(PAGES[key], label=label or LABEL.get(key), **kw)


def ticker_form(prefix: str, goto: str | None = None, big: bool = False):
    """Ticker box + Analyse button. Keeps the ticker when you move between pages."""
    # No fixed key: the box always starts from the current ticker, on every page, and refreshes when it changes.
    with st.form(f"tf_{prefix}", border=False):
        if big:
            c_in, c_go = st.columns([5, 1], vertical_alignment="bottom")
            val = c_in.text_input("Ticker symbol", value=ticker(), placeholder="e.g. AAPL or D05.SI",
                                  help="US: AAPL, MSFT. Singapore: add .SI (e.g. D05.SI for DBS).")
            go = c_go.form_submit_button("Analyse", width="stretch")
        else:
            val = st.text_input("Ticker symbol", value=ticker(), help="US: AAPL. Singapore: add .SI (e.g. D05.SI).")
            go = st.form_submit_button("Analyse", width="stretch")
    if go:
        set_ticker(val)
        if goto in PAGES:
            st.switch_page(PAGES[goto])
        st.rerun()


def example_buttons(prefix: str, goto: str | None = None):
    def pick(t):
        set_ticker(t)
    cols = st.columns(len(EXAMPLES))
    for col, (t, desc) in zip(cols, EXAMPLES):
        clicked = col.button(t, key=f"ex_{prefix}_{t}", help=desc, width="stretch")
        if clicked:
            pick(t)
            if goto in PAGES:
                st.switch_page(PAGES[goto])
            st.rerun()


# ---------------------------------------------------------------- shared page parts
def page_header(section: str, title: str, subtitle: str = "", company: str = ""):
    crumb = " / ".join(x for x in ["Home", section, company, title] if x)
    st.markdown(f'<div class="crumb">{html.escape(crumb)}</div><h1 class="ptitle">{html.escape(title)}</h1>'
                + (f'<p class="psub">{html.escape(subtitle)}</p>' if subtitle else ""), unsafe_allow_html=True)


def page_nav(key: str):
    """Back / Next buttons at the bottom of an Analyse page."""
    i = ORDER.index(key)
    st.markdown("")
    c1, _, c2 = st.columns([2, 3, 2])
    with c1:
        if i > 0:
            link(ORDER[i - 1], f"← Back: {LABEL[ORDER[i - 1]]}")
    with c2:
        if i < len(ORDER) - 1:
            link(ORDER[i + 1], f"Next: {LABEL[ORDER[i + 1]]} →")


def footer():
    st.markdown('<div class="foot-line"></div>', unsafe_allow_html=True)
    c0, c1, c2, c3 = st.columns([3, 1.3, 1.3, 1.3])
    with c0:
        st.markdown('<div class="foot-h">FS Analyser</div><div class="foot-t">Checks whether the numbers can be '
                    'trusted, explained for beginners.</div>', unsafe_allow_html=True)
    with c1:
        st.markdown('<div class="foot-h">Analyse</div>', unsafe_allow_html=True)
        for k in ("overview", "ratios", "trust", "cashflow"):
            link(k)
    with c2:
        st.markdown('<div class="foot-h">Compare</div>', unsafe_allow_html=True)
        link("two", "Two stocks")
        link("peers", "Vs peers")
        link("side", "Up to 3 stocks")
    with c3:
        st.markdown('<div class="foot-h">Learn</div>', unsafe_allow_html=True)
        link("glossary", "Glossary")
        link("method", "Methodology")
        link("about", "About")
    st.caption(DISCLAIMER)


# ---------------------------------------------------------------- company pages
def get_analysis():
    t = ticker()
    with st.spinner(f"Fetching and analysing {t}..."):
        return analyse(t)


def side_menu(current: str, A=None):
    with st.sidebar:
        if current in PAGES:  # highlight the page you are on in a clearly different colour from the hover effect
            path = PAGES[current].url_path
            sel = f'[data-testid="stSidebar"] a[data-testid="stPageLink-NavLink"][href$="{path}"]'
            st.markdown(f"<style>{sel}, {sel}:hover {{ background:#F0FDFA !important; border-left-color:#0F766E !important; }}"
                        f"{sel} * {{ color:#0F766E !important; font-weight:700 !important; }}</style>", unsafe_allow_html=True)
        if A is not None and not A.error:
            d = A.data
            st.markdown(f'<div class="co-card"><div class="co-name">{html.escape(d.name)}</div>'
                        f'<div class="co-sub">{html.escape(d.ticker)} · {html.escape(str(d.currency))} · FY{A.year}</div></div>',
                        unsafe_allow_html=True)
        ticker_form("side")
        for heading, items in MENU:
            st.markdown(f'<div class="menu-h">{heading}</div>', unsafe_allow_html=True)
            for k, lab in items:
                link(k, lab)


def company_page(key: str, body, subtitle: str = ""):
    """Draw one Analyse page: side menu, header, the content, Back/Next, footer."""
    A = get_analysis()
    side_menu(key, A)
    if A.error:
        page_header("Analyse", LABEL[key])
        st.error(A.error)
        st.info("Try another ticker in the side menu, e.g. AAPL, MSFT or D05.SI.")
        footer()
        return
    sections.A = A
    d = A.data
    page_header("Analyse", LABEL[key], subtitle, company=d.name)
    try:
        body()
    except Exception as exc:  # last safety net: friendly message instead of a crash
        st.error("Sorry, this page hit an unexpected problem with this company's data.")
        st.caption(f"Technical detail: {type(exc).__name__}: {exc}")
    page_nav(key)
    footer()
