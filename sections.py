"""
sections.py - the content of every page (what used to be tabs). No navigation code here: see app.py and shell.py.

`A` is the current company's Analysis. shell.py sets it before a page is drawn.
"""
from __future__ import annotations

import html

import streamlit as st

import ai_summary
import cashflow as cf
import charts
import peers
import quarterly
import components as ui
import quality
import ratios as rt
from analysis import analyse, latest_numbers
from content import (EXPLAIN, GENERAL_LIMITATIONS, GLOSSARY, METHOD_OTHER, STATEMENT_EXPLAIN,
                     explain_md, tooltip)
from data import fetch_quarterly, statement_for_display
from utils import AMBER, GREEN, NA, RED, fmt_money, fmt_value, is_missing, title_case

A = None  # set by shell.company_page() before each page is drawn


# ==========================================================================
# Helper
# ==========================================================================
def ratio_card(key: str, year, a=None):
    """Show one ratio as a card (value + green/amber/red + hover tooltip)."""
    a = a or A
    spec, m = rt.RATIOS[key], a.ratios[key][year]
    if m.ok:
        ui.card(spec["label"], fmt_value(m.value, spec["unit"]), rt.rate_ratio(key, m.value),
                tooltip(key), spec["thresholds"])
    else:
        ui.card(spec["label"], "N/A", NA, tooltip(key), m.note)


# ==========================================================================
# Tab 1: Overview
# ==========================================================================
def tab_overview():
    d = A.data
    st.subheader(d.name if d.name == d.ticker else f"{d.name} ({d.ticker})")
    if d.info_missing:
        st.info("Yahoo Finance would not share this company's details (name, sector, market cap) right now. "
                "This often happens on shared servers that make many requests. The financial statements and all "
                "scores still work, but the Altman Z-score needs market cap and is skipped. Click the ticker again "
                "or wait a minute and retry.")
    c1, c2, c3, c4 = st.columns(4)
    c1.metric("Sector", d.sector, help="The broad part of the economy the company works in.")
    c2.metric("Reporting currency", d.currency, help="Currency the financial statements are in.")
    c3.metric("Market cap", fmt_money(d.market_cap, d.info.get("currency", "")),
              help="Share price × number of shares: what the stock market says the company is worth today.")
    c4.metric("Latest fiscal year", str(A.year), help=f"Years analysed: {', '.join(str(y) for y in A.fin.index)}")
    st.caption(f"Industry: {d.industry}  ·  Years of data analysed: {len(A.fin)}")

    st.markdown("### Trust Snapshot")
    cols = st.columns(3)
    for col, (title, (status, reason)) in zip(cols, A.snapshot.items()):
        with col:
            ui.trust_card(title, status, reason)
    with st.expander("How are these three badges decided?"):
        st.markdown(
            "- **Earnings quality**: Is profit backed by real cash? (cash conversion, accruals and 4 red-flag checks)\n"
            "- **Manipulation risk**: Does the pattern in the numbers resemble past earnings manipulators? (Beneish M-score)\n"
            "- **Financial health**: Is the company getting stronger, and is bankruptcy risk low? (Piotroski + Altman)\n\n"
            "Green = good, amber = caution, red = warning, grey = could not be rated. "
            "These are **hints for further reading, not verdicts**. Details are in the other tabs.")
    if A.is_financial:
        st.warning("This looks like a bank, insurer or other financial company. Its statements work differently "
                   "(deposits and loans instead of inventory and sales), so the Beneish, Altman and several "
                   "ratios are **not suitable** and are shown for reference only.")

    if d.description:
        st.markdown("### About the Company")
        st.write(d.description[:600] + ("..." if len(d.description) > 600 else ""))
        if len(d.description) > 600:
            with st.expander("Read the full description"):
                st.write(d.description)


# ==========================================================================
# Tab 2: Financial statements
# ==========================================================================
def tab_statements():
    st.caption(f"Figures in millions of {A.data.currency}, latest year first. "
               "Per-share and share-count rows are not converted. Empty cells show N/A.")
    sub = st.tabs(["Income Statement", "Balance Sheet", "Cash Flow"])
    for tab, key, df in zip(sub, ("income", "balance", "cashflow"), (A.data.income, A.data.balance, A.data.cashflow)):
        with tab:
            with st.expander("What is this?", expanded=False):
                st.markdown(STATEMENT_EXPLAIN[key])
            table = statement_for_display(df)
            if table.empty:
                ui.na_note("Yahoo Finance has no data for this statement for this company.")
            else:
                ui.styled_table(table)


# ==========================================================================
# Tab 3: Ratios
# ==========================================================================
def tab_ratios():
    st.caption(f"Cards show the latest year ({A.year}). Charts show the trend. Colours are rules of thumb "
               "that vary by industry (see Methodology).")
    for group in rt.GROUPS:
        st.markdown(f"### {title_case(group)}")
        keys = [k for k, s in rt.RATIOS.items() if s["group"] == group]
        cols = st.columns(2)
        for i, key in enumerate(keys):
            spec = rt.RATIOS[key]
            with cols[i % 2]:
                ratio_card(key, A.year)
                fig = charts.trend_line(list(A.ratio_df.index), list(A.ratio_df[key]), spec["unit"])
                if fig is not None:
                    st.plotly_chart(fig, theme=None, width="stretch", key=f"trend_{key}")
                else:
                    st.caption("No trend chart: not enough data.")
                ui.explain(key)


def tab_dupont():
    st.markdown("**Return on Equity (ROE) = Net Margin × Asset Turnover × Equity Multiplier**")
    st.caption("Two companies can earn the same ROE for different reasons: they keep more profit from each sale, they use "
               "their assets harder, or they borrow more. This page shows which of the three is behind the number.")
    yrs = list(A.fin.index)
    dp = {yrs_: A.dupont[yrs_] for yrs_ in yrs}
    st.markdown(rt.dupont_insight(A.fin))
    cols = st.columns(4)
    spec = [("margin", "Net Margin", "pct", "Profit kept from each $1 of sales"),
            ("turnover", "Asset Turnover", "x", "Sales earned from each $1 of assets"),
            ("leverage", "Equity Multiplier", "x", "Assets funded per $1 of owners' money"),
            ("roe", "Return on Equity", "pct", "Net income ÷ owners' equity")]
    for col, (k, label, unit, blurb) in zip(cols, spec):
        with col:
            vals = [dp[y_][k].value if dp[y_][k].ok else float("nan") for y_ in yrs]
            m_latest = dp[A.year][k]
            ui.card(label, fmt_value(m_latest.value, unit) if m_latest.ok else "N/A", NA,
                    "", blurb if m_latest.ok else m_latest.note)
            fig = charts.trend_line(yrs, vals, unit, height=180)
            if fig is not None:
                st.plotly_chart(fig, theme=None, width="stretch", key=f"dupont_{k}")
    ui.explain("dupont", "Explain the DuPont Breakdown Simply")


# ==========================================================================
# Tab: Free cash flow
# ==========================================================================
def tab_cashflow():
    y, fin = A.year, A.fin
    st.markdown("**Free Cash Flow (FCF)** equals operating cash flow minus capital spending (capex), the money spent on "
                "equipment and buildings. It is the cash that could go to shareholders or repay debt.")
    fig = charts.fcf_chart(list(fin.index), list(fin["op_cash_flow"]), list(fin["capex"]),
                           list(fin["free_cash_flow"]), A.data.currency)
    st.plotly_chart(fig, theme=None, width="stretch", key="fcf_chart")
    if fin["capex"].isna().all():
        ui.na_note("Yahoo Finance reports no capital expenditure line for this company (normal for banks and some "
                   "service firms), so free cash flow cannot be calculated.")
    cols = st.columns(2)
    for i, (key, (label, _, unit, rater, formula)) in enumerate(cf.FCF_METRICS.items()):
        m = A.fcf[key][y]
        with cols[i % 2]:
            shown = (fmt_money(m.value, "") if unit == "num" else fmt_value(m.value, unit)) if m.ok else "N/A"
            ui.card(f"{label} ({y})", shown, rater(m.value) if (m.ok and rater and not A.is_financial) else NA, tooltip(key),
                    formula if m.ok else m.note)
            ui.explain(key)
    with st.expander("See every year"):
        import pandas as pd
        rows = {}
        for key, (label, _, unit, _, _) in cf.FCF_METRICS.items():
            scale = 1e-6 if unit == "num" else 100 if unit == "pct" else 1
            rows[label + (" (m)" if unit == "num" else " (%)" if unit == "pct" else " (x)")] = {
                yr: (m.value * scale if m.ok else float("nan")) for yr, m in A.fcf[key].items()}
        ui.styled_table(pd.DataFrame(rows).sort_index(ascending=False), 2)


# ==========================================================================
# Tab: Quarterly & TTM
# ==========================================================================
def tab_quarterly():
    st.markdown("**TTM** stands for trailing twelve months: the latest four quarters added together.")
    with st.spinner("Fetching quarterly statements..."):
        q = quarterly.analyse_quarterly(fetch_quarterly(A.data.ticker))
    if q.error:
        ui.na_note(q.error + " (Some companies, e.g. many in Singapore, report half-yearly, so quarters may be missing.)")
        return
    for note in q.notes:
        st.caption(note)
    st.caption(f"Latest quarter: {q.latest.strftime('%Y-%m-%d')} · quarters available: {len(q.table)}")
    cols = st.columns(2)
    for i, (name, (m, unit, status)) in enumerate(q.ttm.items()):
        with cols[i % 2]:
            ui.card(name, fmt_value(m.value, unit) if m.ok else "N/A", status if m.ok else NA, tooltip("ttm"),
                    "" if m.ok else m.note)
    st.markdown("**Latest Quarter vs the Same Quarter a Year Ago**")
    c1, c2 = st.columns(2)
    for col, (label, m) in zip((c1, c2), q.yoy.items()):
        with col:
            ui.card(f"{label} growth (year on year)", fmt_value(m.value, "pct") if m.ok else "N/A",
                    rt.rate_ratio("revenue_growth", m.value) if m.ok else NA, "", "" if m.ok else m.note)
    st.plotly_chart(charts.quarterly_bars(q.table, A.data.currency), theme=None, width="stretch", key="q_bars")
    with st.expander("Quarterly table (millions, latest first)"):
        tbl = q.table[["revenue", "gross_profit", "net_income", "op_cash_flow", "capex", "free_cash_flow"]].copy() / 1e6
        tbl.index = [d.strftime("%Y-%m-%d") for d in tbl.index]
        ui.styled_table(tbl.sort_index(ascending=False))
    ui.explain("ttm", "Explain TTM simply")


# ==========================================================================
# Tab 4: Earnings quality
# ==========================================================================
def tab_quality():
    y = A.year
    st.markdown("Profit is partly accounting opinion, while cash is a fact. When the two drift apart, look closer.")

    fin = A.fin
    fig = charts.ni_vs_cfo(list(fin.index), list(fin["net_income"]), list(fin["op_cash_flow"]), A.data.currency)
    st.plotly_chart(fig, theme=None, width="stretch", key="ni_cfo")
    st.caption("Bottom chart: red bar = profit is bigger than cash (worth a question); green bar = cash is at least as big as profit.")

    st.markdown("### Cash Conversion and Accruals")
    c1, c2 = st.columns(2)
    cc, acc = A.cash_conv[y], A.accruals[y]
    with c1:
        if cc.ok:
            ui.card("Cash conversion (CFO ÷ net income)", fmt_value(cc.value, "x"),
                    NA if A.is_financial else quality.rate_cash_conversion(cc.value), tooltip("cash_conversion"),
                    "Green ≥ 1.0x · Amber 0.8-1.0x · Red < 0.8x")
        else:
            ui.card("Cash conversion (CFO ÷ net income)", "N/A", NA, tooltip("cash_conversion"), cc.note)
        ui.explain("cash_conversion")
    with c2:
        if acc.ok:
            ui.card("Accruals ratio", fmt_value(acc.value, "pct"), NA if A.is_financial else quality.rate_accruals(acc.value),
                    tooltip("accruals"), "Green ≤ 5% · Amber 5-10% · Red > 10% of avg. assets")
        else:
            ui.card("Accruals ratio", "N/A", NA, tooltip("accruals"), acc.note)
        ui.explain("accruals")
    with st.expander("See these two ratios for every year"):
        import pandas as pd
        hist = pd.DataFrame({
            "Cash conversion (x)": {yr: m.value if m.ok else float("nan") for yr, m in A.cash_conv.items()},
            "Accruals ratio (%)": {yr: m.value * 100 if m.ok else float("nan") for yr, m in A.accruals.items()},
        }).sort_index(ascending=False)
        ui.styled_table(hist, 2)

    st.markdown(f"### Red-Flag Checks (Latest Year: {y})")
    for c in A.checks:
        ui.item(c.status, f"{c.name} {c.detail}")
        ui.explain(c.key, f"Why this check matters")

    # ----- Beneish -----
    b = A.beneish
    st.markdown("### Beneish M-Score")
    st.warning("The M-score is a **statistical indicator, not proof of manipulation**. Many honest companies "
               "(fast growers, acquirers) score badly. It also **does not suit banks and insurers**.")
    if A.is_financial:
        st.error("This looks like a financial company, so treat the M-score as unreliable.")
    ui.explain("beneish", "What is the Beneish M-score?")

    left, right = st.columns([1, 2])
    with left:
        if b.score is not None:
            ui.card(f"M-score ({b.year})", f"{b.score:.2f}", NA if A.is_financial else b.status,
                    tooltip("beneish"), f"Cut-off {quality.BENEISH_THRESHOLD}: above it = warning")
            if b.status == RED:
                st.error(f"Above {quality.BENEISH_THRESHOLD}: the numbers resemble past manipulators. "
                         "Investigate the components, do not conclude.")
            elif b.status == AMBER:
                st.warning("Below the cut-off but close to it.")
            else:
                st.success(f"Comfortably below {quality.BENEISH_THRESHOLD}: no manipulation pattern detected.")
        else:
            ui.card(f"M-score ({b.year})", "N/A", NA, tooltip("beneish"), "")
            ui.na_note(b.note or "Could not be calculated.")
    with right:
        fig = charts.mscore_history(b.history, quality.BENEISH_THRESHOLD)
        if fig is not None:
            st.plotly_chart(fig, theme=None, width="stretch", key="mscore_hist")

    st.markdown("**The 8 Components** (each compares this year with last year; 1.0 means 'no change'):")
    if b.neutral:
        st.caption("Missing inputs for: " + ", ".join(b.neutral) +
                   ". A neutral value (1.0) was used for these so the rest of the score could be shown.")
    for k in quality.BENEISH_COMPONENTS:
        m = b.components.get(k)
        c1, c2, c3 = st.columns([1, 1.1, 5])
        c1.markdown(f"**{k}**")
        if m is not None and m.ok:
            c2.markdown(f"`{m.value:.3f}`")
        else:
            c2.markdown("`N/A`" + (" → neutral" if k in b.neutral else ""))
        what, why, good = EXPLAIN[k]
        c3.markdown(f"{what}  \n*{good}*" + ("" if m is None or m.ok else f"  \n:grey[{m.note}]"))


# ==========================================================================
# Tab 5: Health scores
# ==========================================================================
def tab_health():
    # ---------- Piotroski ----------
    p = A.piotroski
    st.markdown("### Piotroski F-Score (0 to 9)")
    ui.explain("piotroski", "What is the Piotroski F-score?")
    c1, c2 = st.columns([1, 2])
    with c1:
        ui.card(f"F-score ({p.year})", f"{p.score} / {p.available}" if p.available else "N/A", p.status,
                tooltip("piotroski"), "8-9 strong · 3-7 average · 0-2 weak")
    with c2:
        st.write(p.interpretation)
        if p.available < 9:
            st.caption(f"Only {p.available} of 9 tests could be run because some data is missing.")
    st.markdown("**Checklist**")
    group = None
    for t in p.tests:
        if t.group != group:
            group = t.group
            st.markdown(f"*{group}*")
        icon = (ui.badge(GREEN, "Pass") if t.passed else ui.badge(RED, "Fail") if t.passed is False else ui.badge(NA, "N/A"))
        c1, c2 = st.columns([3, 3])
        c1.markdown(f"{icon} &nbsp;**{t.name}**", unsafe_allow_html=True)
        c2.caption(t.detail)
    with st.expander("Explain each test simply"):
        for t in p.tests:
            st.markdown(f"**{t.name}**: {EXPLAIN[t.key][0]} {EXPLAIN[t.key][1]}")

    # ---------- Altman ----------
    z = A.altman
    st.markdown("### Altman Z-Score")
    st.warning("The Z-score was built for listed manufacturers. It is **not suitable for banks, insurers and other "
               "financial companies**, and less reliable for software/service firms.")
    ui.explain("altman", "What is the Altman Z-score?")
    if A.is_financial:
        st.error("This looks like a financial company: ignore the Z-score.")
    if z.score is None:
        ui.card(f"Z-score ({z.year})", "N/A", NA, tooltip("altman"), "")
        ui.na_note(z.note or "Could not be calculated.")
        return
    c1, c2 = st.columns([1, 2])
    with c1:
        ui.card(f"Z-score ({z.year}): {z.zone} zone", f"{z.score:.2f}", NA if A.is_financial else z.status,
                tooltip("altman"), "Safe > 2.99 · Grey 1.81-2.99 · Distress < 1.81")
    with c2:
        st.plotly_chart(charts.altman_gauge(z.score), theme=None, width="stretch", key="altman_gauge")
    import pandas as pd
    rows = [{"Ratio": n, "Value": v, "Weight": w, "Contribution": v * w} for n, (v, w) in z.parts.items()]
    df = pd.DataFrame(rows).set_index("Ratio")
    st.markdown("**How the Score Is Built** (contribution = value × weight; the contributions add up to Z):")
    ui.styled_table(df, 3)
    st.caption("Market value of equity uses today's market cap against the latest annual balance sheet.")


# ==========================================================================
# Tab 6: Summary & red flags (+ optional AI)
# ==========================================================================
def summary_block():
    c1, c2 = st.columns(2)
    with c1:
        st.markdown("### Strengths")
        if A.strengths:
            for s in A.strengths:
                ui.item(GREEN, s)
        else:
            st.caption("No clear strengths were detected with the available data.")
    with c2:
        st.markdown("### Warning Signs")
        if A.warnings:
            for status, s in A.warnings:
                ui.item(status, s)
        else:
            st.caption("No warning signs were detected with the available data.")
    st.caption("These lists are generated automatically by simple rules on the calculated numbers. "
               "They are prompts for further reading, not conclusions.")


MAX_AI_PER_SESSION = 5


@st.cache_data(show_spinner=False, ttl=24 * 3600)
def _cached_ai(ticker: str, year: int, _analysis):
    """One AI call per company and year per day, so repeat visitors never cost extra."""
    return ai_summary.generate_summary(_analysis)


def ai_block():
    """Dedicated AI Summary page. Needs an OpenRouter key; without one it says the feature is off (no setup notes)."""
    if ai_summary.get_api_key() is None:
        st.info("The AI summary is not switched on for this site. Everything else works without it.")
        st.markdown("The **Red Flags & Summary** page already lists the main strengths and warnings, found by fixed rules.")
        return
    st.markdown(f"The AI reads the numbers already calculated for **{html.escape(A.data.name)}** and explains them in plain "
                "English. It only sees these figures, it is told not to give buy or sell advice, and it can still make mistakes.")
    used = st.session_state.get("ai_used", 0)
    state_key = f"ai_{A.data.ticker}_{A.year}"
    if st.button("Write the AI Summary", type="primary", disabled=used >= MAX_AI_PER_SESSION and state_key not in st.session_state):
        if state_key not in st.session_state:
            st.session_state["ai_used"] = used + 1
        with st.spinner("The AI is reading the numbers..."):
            st.session_state[state_key] = _cached_ai(A.data.ticker, int(A.year), A)
    if used >= MAX_AI_PER_SESSION:
        st.caption("You have used the limit of AI summaries for this visit. Reload the page to start again.")
    if state_key in st.session_state:
        ok, text = st.session_state[state_key]
        if ok:
            st.markdown(f'<div class="learn">{html.escape(text).replace(chr(10), "<br>")}</div>', unsafe_allow_html=True)
            st.caption("AI-written from the calculated numbers only. Educational only, not financial advice.")
        else:
            st.error(text)
    with st.expander("Exactly what is sent to the AI"):
        st.json(ai_summary.build_facts(A))


# ==========================================================================
# Tab 7: Compare
# ==========================================================================
def _parse_tickers(text: str):
    out = []
    for t in text.replace(",", " ").split():
        t = t.upper()
        if t not in out:
            out.append(t)
    return out[:3]


def compare_vs_peers():
    st.caption("What counts as good depends on the industry, so we compare with the median of up to five peers.")
    suggested = peers.suggest_peers(A.data.info, A.data.ticker)
    text = st.text_input("Peer tickers (edit freely, max 5)", value=", ".join(suggested), key=f"peers_{A.data.ticker}",
                         help="Suggested from the company's sector. Replace with companies you consider comparable.")
    chosen = [t for t in _parse_tickers_n(text, peers.MAX_PEERS) if t != A.data.ticker]
    if not chosen:
        st.info("Enter at least one peer ticker (no automatic suggestion was available for this sector).")
        return
    with st.spinner("Loading peers..."):
        table, used, problems = peers.compare_to_peers(A, chosen)
    for p in problems:
        st.warning(p)
    if not used:
        st.info("None of the peers could be loaded.")
        return
    st.caption(f"Peers used: {', '.join(used)} (each compared on its own latest fiscal year)")
    shown = []
    for r in table.itertuples():
        status, text_v = r.verdict
        unit = r.unit
        digits = 1 if unit == "pct" else 2
        shown.append({"Metric": title_case(r.label), "This company": fmt_value(r.company, unit, digits),
                      "Peer median": fmt_value(r.median, unit, digits), "Peers with data": r.n,
                      "Verdict": ui.dot_cell(status, text_v)})
    ui.html_table(__import__("pandas").DataFrame(shown).set_index("Metric"))
    st.caption("Green dot: better than peers. Red dot: worse than peers. Grey dot: in line (within 10%) or not enough data.")
    pct = table[(table.unit == "pct") & table.company.notna() & table["median"].notna()]
    if len(pct):
        st.plotly_chart(charts.peer_bars(list(pct.label), [v * 100 for v in pct.company],
                                         [v * 100 for v in pct["median"]], A.data.ticker),
                        width="stretch", key="peer_bar", theme=None)
    if A.is_financial:
        st.warning("Financial companies should be compared with other banks/insurers only.")
    ui.explain("peers", "Explain peer comparison simply")


def _parse_tickers_n(text: str, n: int):
    out = []
    for t in text.replace(",", " ").split():
        t = t.upper()
        if t not in out:
            out.append(t)
    return out[:n]


def compare_side_by_side():
    st.caption("Ratios have no units, so they can be compared across currencies.")
    default = f"{A.data.ticker}, " + ("AAPL" if A.data.ticker == "MSFT" else "MSFT")
    text = st.text_input("Tickers (2 to 3, separated by commas)", value=default, key=f"cmp_{A.data.ticker}")
    tickers = _parse_tickers(text)
    if len(tickers) < 2:
        st.info("Enter at least two tickers.")
        return
    results = {}
    with st.spinner("Loading companies..."):
        for t in tickers:
            r = analyse(t)
            if r.error:
                st.warning(f"**{t}**: {r.error}")
            else:
                results[t] = r
    if len(results) < 2:
        st.info("Need at least two valid companies to compare.")
        return

    nums = {t: latest_numbers(r) for t, r in results.items()}
    labels = list(next(iter(nums.values())).keys())
    table = {}
    for t, d in nums.items():
        col = {}
        for lab in labels:
            v, unit, status = d[lab]
            col[title_case(lab)] = ui.dot_cell(status, fmt_value(v, unit, 1 if unit == 'pct' else 2))
        table[f"{t} ({results[t].year})"] = col
    ui.html_table(__import__("pandas").DataFrame(table))
    st.caption("Green dot: good. Amber dot: caution. Red dot: warning. Grey dot: N/A or not suitable. Compared on each company's latest fiscal year.")
    if any(r.is_financial for r in results.values()) and not all(r.is_financial for r in results.values()):
        st.warning("You are comparing a financial company with a non-financial one. Their ratios are not directly comparable.")

    metric = st.selectbox("Chart This Metric", labels, index=labels.index("Cash conversion"), format_func=title_case)
    vals, stats, texts = [], [], []
    for t in results:
        v, unit, status = nums[t][metric]
        scale = 100 if unit == "pct" else 1
        vals.append(None if v is None else v * scale)
        stats.append(status)
        texts.append(fmt_value(v, unit, 1 if unit == "pct" else 2))
    st.plotly_chart(charts.compare_bar(list(results), vals, stats, texts, metric + (" (%)" if "%" in texts[0] else "")),
                    width="stretch", key="cmp_bar", theme=None)
    ui.explain(next((k for k, s in rt.RATIOS.items() if s["label"] == metric), "cash_conversion"),
               "Explain this metric")


# ==========================================================================
# Tab 8: Methodology
# ==========================================================================
def glossary_block():
    """Searchable A-Z table: Term | Where it belongs | Plain-English meaning."""
    import html as _h

    from content import GLOSSARY_CATEGORY
    cats = sorted(set(GLOSSARY_CATEGORY.values()))
    q = st.text_input("Search a Term or Meaning", key="gloss_q", placeholder="e.g. equity, cash, debt").strip().lower()
    picked = st.pills("Filter by Category (pick one or more, or none to show all)", cats, selection_mode="multi", key="gloss_cats") or []
    rows = []
    for term in sorted(GLOSSARY, key=str.lower):
        meaning, tag = GLOSSARY[term], GLOSSARY_CATEGORY.get(term, "Analysis")
        if (q and q not in term.lower() and q not in meaning.lower()) or (picked and tag not in picked):
            continue
        rows.append(f'<tr><td class="g-term">{_h.escape(title_case(term))}</td>'
                    f'<td><span class="g-tag">{_h.escape(tag)}</span></td><td class="g-mean">{_h.escape(meaning)}</td></tr>')
    st.caption(f"{len(rows)} of {len(GLOSSARY)} terms shown, A to Z.")
    if not rows:
        st.info("No match. Try another word or clear the category filter.")
        return
    st.markdown('<table class="gloss"><thead><tr><th>Term</th><th>Category</th><th>What It Means</th></tr></thead><tbody>'
                + "".join(rows) + "</tbody></table>", unsafe_allow_html=True)


def tab_methodology():
    q = st.text_input("Search the Methodology", key="method_q",
                      placeholder="e.g. margin, cash, Beneish, formula").strip().lower()
    hit = lambda *parts: (not q) or any(q in str(p).lower() for p in parts)  # noqa: E731
    shown = 0
    if not q:
        st.markdown("### General Limitations")
        for line in GENERAL_LIMITATIONS:
            st.markdown(f"- {line}")
    if any(hit(sp["label"], sp["group"], sp["formula"], sp["thresholds"], explain_md(k_)) for k_, sp in rt.RATIOS.items()):
        st.markdown("### Ratios")
    for key, spec in rt.RATIOS.items():
        if not hit(spec["label"], spec["group"], spec["formula"], spec["thresholds"], explain_md(key)):
            continue
        shown += 1
        with st.expander(f"{title_case(spec['label'])}  ·  {spec['group']}", expanded=bool(q)):
            st.markdown(f"**Formula:** {spec['formula']}")
            st.markdown(explain_md(key))
            st.markdown(f"**Thresholds (rules of thumb):** {spec['thresholds']}")
            st.markdown("**Data source:** Yahoo Finance annual statements via `yfinance`.")
            st.markdown("**Limitations:** thresholds differ by industry; one year of data can be unusual; "
                        "missing line items produce N/A.")
    if any(hit(m["name"], m["formula"], m["meaning"], m["thresholds"], m["limits"]) for m in METHOD_OTHER):
        st.markdown("### Earnings Quality, Scores and Badges")
    for m in METHOD_OTHER:
        if not hit(m["name"], m["formula"], m["meaning"], m["thresholds"], m["limits"]):
            continue
        shown += 1
        with st.expander(m["name"], expanded=bool(q)):
            st.markdown(f"**Formula:** {m['formula']}")
            st.markdown(f"**Plain English:** {m['meaning']}")
            st.markdown(f"**Thresholds:** {m['thresholds']}")
            st.markdown("**Data source:** Yahoo Finance annual statements via `yfinance`.")
            st.markdown(f"**Limitations:** {m['limits']}")
    if any(hit(k_, explain_md(k_)) for k_ in quality.BENEISH_COMPONENTS):
        st.markdown("### The 8 Beneish Components")
    for k in quality.BENEISH_COMPONENTS:
        if not hit(k, explain_md(k)):
            continue
        shown += 1
        with st.expander(k, expanded=bool(q)):
            st.markdown(explain_md(k))
    if q and not shown:
        st.info("No match. Try another word, or clear the search box.")




# ==========================================================================
# Compare two stocks (head to head)
# ==========================================================================
def _winner(label: str, va, vb, sa, sb):
    """'a', 'b' or None (level / not comparable). Lower is better for debt, accruals and M-score."""
    if va is None or vb is None or is_missing(va) or is_missing(vb) or sa == NA or sb == NA:
        return None
    if abs(va - vb) <= 0.01 * max(abs(va), abs(vb), 1e-9):
        return None
    a_higher = va > vb
    return ("b" if a_higher else "a") if label in peers.LOWER_IS_BETTER else ("a" if a_higher else "b")


def compare_two(default_a: str, default_b: str = "MSFT"):
    import html as _h

    import pandas as pd
    pair = st.session_state.get("h2h_pair") or (default_a, default_b if default_a != default_b else "AAPL")
    st.caption("Enter two tickers and press Compare. Lower is better for debt, accruals and the M-score.")
    with st.form("h2h_form", border=False):
        c1, cv, c2, c3 = st.columns([4, 1, 4, 2], vertical_alignment="bottom")
        ta = c1.text_input("Stock 1", value=pair[0])
        cv.markdown('<div class="vs">VS</div>', unsafe_allow_html=True)
        tb = c2.text_input("Stock 2", value=pair[1])
        go = c3.form_submit_button("Compare", width="stretch")
    if go:
        st.session_state["h2h_pair"] = (ta.strip().upper(), tb.strip().upper())
        st.rerun()
    ta, tb = pair[0].upper(), pair[1].upper()
    if ta == tb:
        st.info("Choose two different tickers.")
        return
    with st.spinner("Loading both companies..."):
        ra, rb = analyse(ta), analyse(tb)
    bad = False
    for t, r in ((ta, ra), (tb, rb)):
        if r.error:
            st.warning(f"**{t}**: {r.error}")
            bad = True
    if bad:
        return
    na_, nb_ = latest_numbers(ra), latest_numbers(rb)
    rows, wa, wb, level = [], 0, 0, 0
    for label in na_:
        va, ua, sa = na_[label]
        vb, ub, sb = nb_.get(label, (None, ua, NA))
        w = _winner(label, va, vb, sa, sb)
        wa += w == "a"
        wb += w == "b"
        level += w is None
        d = 1 if ua == "pct" else 2

        def cell(v, st_, win):
            txt = "N/A" if v is None or is_missing(v) else fmt_value(v, ua, d)
            dot = f'<span class="dot" style="background:{ui.COLORS[st_]}"></span>'
            return f'<td class="{"win" if win else ""}">{dot}{_h.escape(txt)}{" ✓" if win else ""}</td>'
        rows.append(f"<tr><td>{_h.escape(title_case(label))}</td>{cell(va, sa, w == 'a')}{cell(vb, sb, w == 'b')}</tr>")
    lead = ta if wa > wb else tb if wb > wa else None
    c1, c2 = st.columns(2)
    for col, t, n, r, mine in ((c1, ta, wa, ra, lead == ta), (c2, tb, wb, rb, lead == tb)):
        col.markdown(f'<div class="score{" lead" if mine else ""}"><div class="muted">{_h.escape(r.data.name)}</div>'
                     f'<div class="num">{n} <span>wins</span></div>'
                     f'<div class="muted">{_h.escape(t)} · FY{r.year}</div></div>', unsafe_allow_html=True)
    st.markdown("")
    left, right = st.columns([3, 2])
    with left:
        st.markdown(f'<table class="h2h"><tr><th>Metric</th><th>{_h.escape(ta)}</th><th>{_h.escape(tb)}</th></tr>'
                    + "".join(rows) + "</table>", unsafe_allow_html=True)
    with right:
        labels = [l for l, (v, u, s) in na_.items() if u == "pct" and v is not None and nb_.get(l, (None,))[0] is not None]
        if labels:
            st.plotly_chart(charts.head_to_head(labels, [na_[l][0] * 100 for l in labels],
                                                [nb_[l][0] * 100 for l in labels], ta, tb),
                            width="stretch", key="h2h_chart", theme=None)
    st.caption(f"{level} metric(s) are level or could not be compared. Dots show each company's own green / amber / red rating. "
               "Winning more rows does not make a company a better investment: different industries have different norms.")
    if ra.is_financial != rb.is_financial:
        st.warning("One is a financial company (bank or insurer) and the other is not. Their ratios are not directly comparable.")
