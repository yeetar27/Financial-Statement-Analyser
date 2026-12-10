"""
views.py - one small function per page. app.py turns each into a st.Page.
"""
from __future__ import annotations

import streamlit as st

import sections as S
import shell
from content import DISCLAIMER


# ------------------------------------------------------------------ Home
def home():
    st.markdown('<div class="hero-pill">Free · Built for accounting beginners</div>'
                '<div class="hero-title">Can the numbers be <span class="grad">trusted?</span></div>'
                '<div class="tagline">Type a company ticker and see whether its profit is backed by real cash, '
                'in plain English.</div>', unsafe_allow_html=True)
    shell.ticker_form("home", goto="overview", big=True)
    st.caption("Try an example:")
    shell.example_buttons("home", goto="overview")

    st.markdown('<div class="sec-title">What would you like to do?</div>', unsafe_allow_html=True)
    c1, c2, c3 = st.columns(3)
    for col, (title, text, k, label) in zip((c1, c2, c3), [
            ("Analyse a company", "Statements, ratios, trust checks and cash flow, one page each.", "overview", "Start analysing →"),
            ("Compare two stocks", "Head to head, with a clear winner on each metric.", "two", "Compare stocks →"),
            ("Learn the basics", "A glossary and plain-English guides for every score.", "glossary", "Open the glossary →")]):
        with col:
            st.markdown(f'<div class="feat"><div class="feat-ic"></div><div class="feat-t">{title}</div>'
                        f'<div class="feat-d">{text}</div></div>', unsafe_allow_html=True)
            shell.link(k, label)

    st.markdown('<div class="sec-title">How it works</div>', unsafe_allow_html=True)
    s1, s2, s3 = st.columns(3)
    for col, (n, t, d) in zip((s1, s2, s3), [
            ("1", "Pick a company", "US tickers like AAPL, or Singapore tickers ending in .SI."),
            ("2", "Read three badges", "Earnings quality, manipulation risk and financial health."),
            ("3", "Go deeper", "Open any page to see exactly why a badge is green, amber or red.")]):
        col.markdown(f'<div class="step">{n}</div><div class="feat-t">{t}</div><div class="feat-d">{d}</div>',
                     unsafe_allow_html=True)
    shell.footer()


# ------------------------------------------------------------------ Analyse
def overview():
    shell.company_page("overview", S.tab_overview, "Three quick answers: can the numbers be trusted?")


def statements():
    shell.company_page("statements", S.tab_statements, "The raw income statement, balance sheet and cash flow statement.")


def ratios():
    shell.company_page("ratios", S.tab_ratios, "How profitable, how safe and how fast-growing.")


def dupont():
    shell.company_page("dupont", S.tab_dupont, "What drives the return on equity (ROE)?")


def trust():
    shell.company_page("trust", S.tab_quality, "Is the reported profit backed by real cash?")


def health():
    shell.company_page("health", S.tab_health, "Piotroski and Altman scores: is the company getting stronger, and safe from bankruptcy?")


def redflags():
    shell.company_page("redflags", S.summary_block, "What looks good and what looks risky, found automatically.")


def ai():
    shell.company_page("ai", S.ai_block, "A plain-English explanation of the numbers, written by an AI.")


def cashflow():
    shell.company_page("cashflow", S.tab_cashflow, "How much real cash is left after the company reinvests in itself.")


def quarterly():
    shell.company_page("quarterly", S.tab_quarterly, "A more up-to-date view than the annual report.")


# ------------------------------------------------------------------ Compare
def _compare_page(title: str, subtitle: str, body_fn):
    A = shell.get_analysis()
    S.A = A if not A.error else None
    shell.page_header("Compare", title, subtitle)
    if A.error:
        st.error(A.error)
    else:
        body_fn()
    shell.footer()


def two():
    shell.page_header("Compare", "Two stocks", "Head to head, with the better number in each row highlighted.")
    S.compare_two(shell.ticker())
    shell.footer()


def peers():
    _compare_page("Vs industry peers", "Is this company stronger or weaker than similar companies?", S.compare_vs_peers)


def side():
    _compare_page("Up to 3 stocks", "Compare up to three companies side by side.", S.compare_side_by_side)


# ------------------------------------------------------------------ Learn / About
def glossary():
    shell.page_header("Learn", "Glossary", "Basic accounting words in plain English.")
    S.glossary_block()
    shell.footer()


def method():
    shell.page_header("Learn", "Methodology", "Every formula, its colour rules, data source and limits.")
    S.tab_methodology()
    shell.footer()


def about():
    shell.page_header("About", "About this tool", "What it is, where the data comes from, and what it cannot do.")
    st.markdown(
        "**FS Analyser** helps beginners read financial statements and check whether a company's reported profit "
        "looks trustworthy. Every score has a plain-English explanation next to it.\n\n"
        "**Data:** Yahoo Finance through the `yfinance` library (US and Singapore tickers). Data can be wrong, late or "
        "missing; missing items show as N/A rather than being guessed.\n\n"
        "**Colours:** green = good, amber = caution, red = warning, grey = could not be rated. "
        "They are rules of thumb that vary by industry.\n\n"
        "**Not suitable for:** banks and insurers need different measures; the Beneish M-score and Altman Z-score are "
        "marked unreliable for them.")
    st.info(DISCLAIMER)
    shell.footer()
