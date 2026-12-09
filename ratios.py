"""
ratios.py - the 8 classic ratios (profitability, liquidity, leverage, growth).

Every ratio is a small function: (table `fin`, year) -> Metric.
The RATIOS dictionary at the bottom lists each one together with:
  * its green/amber/red cut-offs (RULES OF THUMB - they differ by industry!)
  * its plain-English formula, used by the Methodology tab.

To change a threshold, just edit `green_at` / `amber_at` in RATIOS.
"""
from __future__ import annotations

import pandas as pd

from utils import (Metric, NA, fmt_value, get, growth_metric, is_missing, safe_div, traffic_light)


# ---------------------------- Profitability -------------------------------
def gross_margin(fin, y) -> Metric:
    # Gross margin = gross profit / revenue  (how much of each $1 of sales is left after direct costs)
    return safe_div(get(fin, y, "gross_profit"), get(fin, y, "revenue"), "gross profit", "revenue")


def net_margin(fin, y) -> Metric:
    # Net margin = net income / revenue  (how much of each $1 of sales ends up as profit)
    return safe_div(get(fin, y, "net_income"), get(fin, y, "revenue"), "net income", "revenue")


def roe(fin, y) -> Metric:
    # ROE = net income / shareholders' equity  (profit earned on the owners' money)
    eq = get(fin, y, "equity")
    if eq is not None and eq <= 0:
        return Metric(None, "Shareholders' equity is zero or negative, so ROE is not meaningful.")
    return safe_div(get(fin, y, "net_income"), eq, "net income", "shareholders' equity")


def roa(fin, y) -> Metric:
    # ROA = net income / total assets  (profit earned on everything the company owns)
    return safe_div(get(fin, y, "net_income"), get(fin, y, "total_assets"), "net income", "total assets")


# ------------------------ Liquidity & leverage ----------------------------
def current_ratio(fin, y) -> Metric:
    # Current ratio = current assets / current liabilities  (can it pay bills due within a year?)
    return safe_div(get(fin, y, "current_assets"), get(fin, y, "current_liab"),
                    "current assets", "current liabilities")


def debt_to_equity(fin, y) -> Metric:
    # Debt-to-equity = total debt / shareholders' equity  (borrowed money for each $1 of owners' money)
    eq = get(fin, y, "equity")
    if eq is not None and eq <= 0:
        return Metric(None, "Shareholders' equity is zero or negative, so debt-to-equity is not meaningful "
                            "(this can happen after big share buybacks).")
    return safe_div(get(fin, y, "total_debt"), eq, "total debt", "shareholders' equity")


# ------------------------------- Growth -----------------------------------
def revenue_growth(fin, y) -> Metric:
    # Revenue growth = this year's revenue / last year's revenue - 1
    return growth_metric(fin, y, "revenue", "revenue")


def net_income_growth(fin, y) -> Metric:
    # Net income growth = this year's net income / last year's net income - 1
    return growth_metric(fin, y, "net_income", "net income")


# --------------------------------------------------------------------------
# Master list. unit: 'pct' shows 0.25 as 25%, 'x' shows 1.5 as 1.50x
# --------------------------------------------------------------------------
RATIOS = {
    "gross_margin": dict(
        label="Gross margin", group="Profitability", fn=gross_margin, unit="pct", higher_is_better=True,
        green_at=0.40, amber_at=0.20,
        formula="Gross profit ÷ Revenue", thresholds="Green ≥ 40% · Amber 20-40% · Red < 20%"),
    "net_margin": dict(
        label="Net margin", group="Profitability", fn=net_margin, unit="pct", higher_is_better=True,
        green_at=0.10, amber_at=0.03,
        formula="Net income ÷ Revenue", thresholds="Green ≥ 10% · Amber 3-10% · Red < 3%"),
    "roe": dict(
        label="Return on equity (ROE)", group="Profitability", fn=roe, unit="pct", higher_is_better=True,
        green_at=0.15, amber_at=0.08,
        formula="Net income ÷ Shareholders' equity (year-end)", thresholds="Green ≥ 15% · Amber 8-15% · Red < 8%"),
    "roa": dict(
        label="Return on assets (ROA)", group="Profitability", fn=roa, unit="pct", higher_is_better=True,
        green_at=0.05, amber_at=0.02,
        formula="Net income ÷ Total assets (year-end)", thresholds="Green ≥ 5% · Amber 2-5% · Red < 2%"),
    "current_ratio": dict(
        label="Current ratio", group="Liquidity", fn=current_ratio, unit="x", higher_is_better=True,
        green_at=1.5, amber_at=1.0,
        formula="Current assets ÷ Current liabilities", thresholds="Green ≥ 1.5x · Amber 1.0-1.5x · Red < 1.0x"),
    "debt_to_equity": dict(
        label="Debt-to-equity", group="Leverage", fn=debt_to_equity, unit="x", higher_is_better=False,
        green_at=1.0, amber_at=2.0,
        formula="Total debt ÷ Shareholders' equity", thresholds="Green ≤ 1.0x · Amber 1.0-2.0x · Red > 2.0x"),
    "revenue_growth": dict(
        label="Revenue growth", group="Growth", fn=revenue_growth, unit="pct", higher_is_better=True,
        green_at=0.05, amber_at=0.0,
        formula="This year's revenue ÷ Last year's revenue − 1", thresholds="Green ≥ 5% · Amber 0-5% · Red < 0%"),
    "net_income_growth": dict(
        label="Net income growth", group="Growth", fn=net_income_growth, unit="pct", higher_is_better=True,
        green_at=0.05, amber_at=0.0,
        formula="This year's net income ÷ Last year's net income − 1",
        thresholds="Green ≥ 5% · Amber 0-5% · Red < 0%"),
}
GROUPS = ["Profitability", "Liquidity", "Leverage", "Growth"]


def rate_ratio(key: str, value) -> str:
    """green / amber / red / na for one ratio value."""
    spec = RATIOS[key]
    return traffic_light(value, spec["green_at"], spec["amber_at"], spec["higher_is_better"])


def compute_ratios(fin: pd.DataFrame) -> dict:
    """{ratio_key: {year: Metric}} for every ratio and every year."""
    return {key: {y: spec["fn"](fin, y) for y in fin.index} for key, spec in RATIOS.items()}


def ratio_table(ratios: dict) -> pd.DataFrame:
    """Plain numbers (NaN where N/A): rows = years, columns = ratio keys. Used for charts."""
    return pd.DataFrame({k: {y: (m.value if m.ok else float("nan")) for y, m in per_year.items()}
                         for k, per_year in ratios.items()})


# --------------------------------------------------------------------------
# DuPont breakdown of ROE
# --------------------------------------------------------------------------
# ROE = Net margin x Asset turnover x Equity multiplier
#     = (Net income / Revenue) x (Revenue / Total assets) x (Total assets / Equity)
#         "how profitable"         "how efficient"            "how much borrowing"
DUPONT_LABELS = {"margin": "Net margin", "turnover": "Asset turnover", "leverage": "Equity multiplier"}


def dupont(fin, y) -> dict:
    """The three DuPont drivers (and their product, which equals ROE) for one year."""
    eq = get(fin, y, "equity")
    if eq is not None and eq <= 0:
        why = Metric(None, "Shareholders' equity is zero or negative, so the DuPont split is not meaningful.")
        return {"margin": why, "turnover": why, "leverage": why, "roe": why}
    margin = safe_div(get(fin, y, "net_income"), get(fin, y, "revenue"), "net income", "revenue")
    turnover = safe_div(get(fin, y, "revenue"), get(fin, y, "total_assets"), "revenue", "total assets")
    leverage = safe_div(get(fin, y, "total_assets"), eq, "total assets", "shareholders' equity")
    parts = [margin, turnover, leverage]
    prod = Metric(margin.value * turnover.value * leverage.value) if all(p.ok for p in parts) else \
        Metric(None, next(p.note for p in parts if not p.ok))
    return {"margin": margin, "turnover": turnover, "leverage": leverage, "roe": prod}


def dupont_insight(fin) -> str:
    """One plain-English sentence: which driver moved ROE the most between the first and last year?"""
    years = list(fin.index)
    if len(years) < 2:
        return "Needs at least two years of data to say what changed."
    first, last = dupont(fin, years[0]), dupont(fin, years[-1])
    if not all(d[k].ok for d in (first, last) for k in ("margin", "turnover", "leverage", "roe")):
        return "Could not explain the ROE change: some inputs are missing or not meaningful."
    if min(first["margin"].value, last["margin"].value) <= 0:
        return "Net margin was zero or negative in one of the years, so the change cannot be split into drivers."
    change = {k: last[k].value / first[k].value - 1 for k in ("margin", "turnover", "leverage")}
    top = max(change, key=lambda k: abs(change[k]))
    direction = "rose" if change[top] > 0 else "fell"
    extra = (" Higher ROE that comes mostly from more borrowing is riskier than ROE that comes from better margins."
             if top == "leverage" and change[top] > 0 else "")
    return (f"ROE went from {fmt_value(first['roe'].value, 'pct')} ({years[0]}) to {fmt_value(last['roe'].value, 'pct')} "
            f"({years[-1]}). The biggest driver was **{DUPONT_LABELS[top].lower()}**, which {direction} "
            f"{abs(change[top]) * 100:.0f}%.{extra}")
