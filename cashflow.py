"""
cashflow.py - FREE CASH FLOW: the cash left over after the company pays to keep its business running.

  Free cash flow (FCF) = operating cash flow - capital expenditure (capex)

Each metric is a function (table `fin`, year) -> Metric, just like ratios.py.
"""
from __future__ import annotations

import pandas as pd

from utils import Metric, get, safe_div, traffic_light


def capex_abs(fin, y):
    """Capex as a positive number (Yahoo stores it as negative cash out)."""
    c = get(fin, y, "capex")
    return None if c is None else abs(c)


def fcf(fin, y) -> Metric:
    # FCF = operating cash flow - capex
    v = get(fin, y, "free_cash_flow")
    if v is None:
        missing = [n for col, n in (("op_cash_flow", "operating cash flow"), ("capex", "capital expenditure"))
                   if get(fin, y, col) is None]
        return Metric(None, "Missing input: " + " and ".join(missing) + ".")
    return Metric(v)


def fcf_margin(fin, y) -> Metric:
    # FCF margin = free cash flow / revenue  (cash left from each $1 of sales)
    m = fcf(fin, y)
    return safe_div(m.value if m.ok else None, get(fin, y, "revenue"), "free cash flow", "revenue")


def fcf_conversion(fin, y) -> Metric:
    # FCF conversion = free cash flow / net income  (how much profit is left as spare cash)
    ni = get(fin, y, "net_income")
    if ni is not None and ni <= 0:
        return Metric(None, "Net income is zero or negative, so this ratio is not meaningful.")
    m = fcf(fin, y)
    return safe_div(m.value if m.ok else None, ni, "free cash flow", "net income")


def capex_intensity(fin, y) -> Metric:
    # Capex intensity = capex / revenue  (how much of each $1 of sales is reinvested in equipment)
    return safe_div(capex_abs(fin, y), get(fin, y, "revenue"), "capital expenditure", "revenue")


def capex_to_depreciation(fin, y) -> Metric:
    # Capex / depreciation: above 1 = spending more than assets wear out (growing); well below 1 = under-investing
    return safe_div(capex_abs(fin, y), get(fin, y, "depreciation"), "capital expenditure", "depreciation")


# Rules of thumb for the colours
def rate_fcf(v) -> str:
    # Positive FCF green, negative red (a company can be loss-making by choice while growing: read with care)
    return traffic_light(v, 0.0, -1e-9, higher_is_better=True) if v is not None else "na"


def rate_fcf_margin(v) -> str:
    # Green >= 10% of sales, amber 3-10%, red < 3%
    return traffic_light(v, 0.10, 0.03, True)


def rate_fcf_conversion(v) -> str:
    # Green >= 80% of profit becomes spare cash, amber 50-80%, red < 50%
    return traffic_light(v, 0.80, 0.50, True)


# key -> (label, function, unit, rating function or None, formula text)
FCF_METRICS = {
    "fcf": ("Free cash flow", fcf, "num", rate_fcf, "Operating cash flow − Capex"),
    "fcf_margin": ("FCF margin", fcf_margin, "pct", rate_fcf_margin, "Free cash flow ÷ Revenue"),
    "fcf_conversion": ("FCF conversion", fcf_conversion, "pct", rate_fcf_conversion, "Free cash flow ÷ Net income"),
    "capex_intensity": ("Capex intensity", capex_intensity, "pct", None, "Capex ÷ Revenue"),
    "capex_to_dep": ("Capex ÷ depreciation", capex_to_depreciation, "x", None, "Capex ÷ Depreciation"),
}


def compute_fcf(fin: pd.DataFrame) -> dict:
    """{metric_key: {year: Metric}}"""
    return {k: {y: spec[1](fin, y) for y in fin.index} for k, spec in FCF_METRICS.items()}
