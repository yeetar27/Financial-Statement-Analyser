"""
app.py - the entry point. It only sets up the website's pages and the navigation bar.
Run it with:  streamlit run app.py

  views.py     one small function per page
  sections.py  what each page shows (no navigation code)
  shell.py     shared pieces: side menu, ticker box, header, Back/Next, footer
"""
import streamlit as st

import components as ui
import shell
import views

st.set_page_config(page_title="FS Analyser", page_icon="assets/icon.png", layout="wide")
st.logo("assets/logo.svg", icon_image="assets/icon.png", size="large")
ui.inject_css()
st.session_state.setdefault("ticker", "AAPL")


def P(fn, title, path, icon=None, default=False):
    return st.Page(fn, title=title, url_path=path, icon=icon, default=default)


shell.PAGES.update({
    "home": P(views.home, "Home", "home", default=True),
    "overview": P(views.overview, "Overview", "overview"), "statements": P(views.statements, "Statements", "statements"),
    "ratios": P(views.ratios, "Ratios", "ratios"), "dupont": P(views.dupont, "DuPont", "dupont"),
    "trust": P(views.trust, "Trust Checks", "trust-checks"), "health": P(views.health, "Health Scores", "health-scores"),
    "redflags": P(views.redflags, "Red Flags & Summary", "red-flags"), "ai": P(views.ai, "AI Summary", "ai-summary"),
    "cashflow": P(views.cashflow, "Free Cash Flow", "cash-flow"), "quarterly": P(views.quarterly, "Quarterly & TTM", "quarterly"),
    "two": P(views.two, "Two stocks", "compare-two"), "peers": P(views.peers, "Vs peers", "compare-peers"),
    "side": P(views.side, "Up to 3 stocks", "compare-three"),
    "glossary": P(views.glossary, "Glossary", "glossary"), "method": P(views.method, "Methodology", "methodology"),
    "about": P(views.about, "About", "about"),
})
G = shell.PAGES
nav = st.navigation({
    "Home": [G["home"]],
    "Analyse": [G[k] for k in shell.ORDER],
    "Compare": [G["two"], G["peers"], G["side"]],
    "Learn": [G["glossary"], G["method"]],
    "About": [G["about"]],
}, position="top")
nav.run()
