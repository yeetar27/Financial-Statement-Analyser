"""
quarterly.py - the last few QUARTERS and TTM ("trailing twelve months") numbers.

TTM = the sum of the latest 4 quarters. It is more up to date than the last annual report.
  * Flow items (revenue, profit, cash flow) are SUMMED over 4 quarters.
  * Balance-sheet items (assets, debt, equity) are taken from the LATEST quarter.
"""
from __future__ import annotations

from dataclasses import dataclass, field

import pandas as pd

import cashflow as cf
import ratios as rt
from data import QuarterlyData, standardise_quarterly
from utils import Metric, get, safe_div, traffic_light

_FLOW = {"revenue": "revenue", "gross_profit": "gross profit", "net_income": "net income",
         "op_cash_flow": "operating cash flow", "free_cash_flow": "free cash flow"}


@dataclass
class QuarterlyAnalysis:
    table: pd.DataFrame = field(default_factory=pd.DataFrame)   # rows = quarter-end dates, oldest -> newest
    ttm: dict = field(default_factory=dict)                     # {name: (Metric, unit, status)}
    flows: dict = field(default_factory=dict)                   # TTM totals {col: Metric}
    yoy: dict = field(default_factory=dict)                     # latest quarter vs same quarter last year
    error: str = ""
    notes: list = field(default_factory=list)

    @property
    def latest(self):
        return self.table.index[-1] if len(self.table) else None


def _ttm_sum(table, col, label) -> Metric:
    # TTM = sum of the latest 4 quarters
    if len(table) < 4:
        return Metric(None, f"Needs 4 quarters of data; only {len(table)} available.")
    vals = [get(table, d, col) for d in table.index[-4:]]
    if any(v is None for v in vals):
        return Metric(None, f"Missing input: {label} for at least one of the last 4 quarters.")
    return Metric(sum(vals))


def analyse_quarterly(q: QuarterlyData) -> QuarterlyAnalysis:
    if q.error:
        return QuarterlyAnalysis(error=q.error)
    table = standardise_quarterly(q)
    if table.empty:
        return QuarterlyAnalysis(error="No usable quarterly figures were found.")
    res = QuarterlyAnalysis(table=table)
    last = table.index[-1]
    res.flows = {col: _ttm_sum(table, col, label) for col, label in _FLOW.items()}
    f = res.flows
    val = lambda k: f[k].value if f[k].ok else None  # noqa: E731

    def add(name, metric, unit, status):
        res.ttm[name] = (metric, unit, status)

    # TTM ratios: flows over 4 quarters divided by (latest-quarter) balance sheet where needed
    gm = safe_div(val("gross_profit"), val("revenue"), "TTM gross profit", "TTM revenue")
    nm = safe_div(val("net_income"), val("revenue"), "TTM net income", "TTM revenue")
    eq = get(table, last, "equity")
    roe = (Metric(None, "Equity is zero or negative.") if eq is not None and eq <= 0
           else safe_div(val("net_income"), eq, "TTM net income", "latest equity"))
    roa = safe_div(val("net_income"), get(table, last, "total_assets"), "TTM net income", "latest total assets")
    ni_v = val("net_income")
    cc = (Metric(None, "TTM net income is zero or negative, so this ratio is not meaningful.")
          if ni_v is not None and ni_v <= 0 else safe_div(val("op_cash_flow"), ni_v, "TTM operating cash flow", "TTM net income"))
    fm = safe_div(val("free_cash_flow"), val("revenue"), "TTM free cash flow", "TTM revenue")
    cur = rt.current_ratio(table, last)
    de = rt.debt_to_equity(table, last)

    from quality import rate_cash_conversion  # local import: avoids a circular import
    add("Gross margin (TTM)", gm, "pct", rt.rate_ratio("gross_margin", gm.value))
    add("Net margin (TTM)", nm, "pct", rt.rate_ratio("net_margin", nm.value))
    add("ROE (TTM)", roe, "pct", rt.rate_ratio("roe", roe.value))
    add("ROA (TTM)", roa, "pct", rt.rate_ratio("roa", roa.value))
    add("Current ratio (latest quarter)", cur, "x", rt.rate_ratio("current_ratio", cur.value))
    add("Debt-to-equity (latest quarter)", de, "x", rt.rate_ratio("debt_to_equity", de.value))
    add("Cash conversion (TTM)", cc, "x", rate_cash_conversion(cc.value))
    add("FCF margin (TTM)", fm, "pct", cf.rate_fcf_margin(fm.value))

    # Year-on-year growth of the latest quarter vs the same quarter a year earlier (needs 5 quarters)
    for col, label in (("revenue", "Revenue"), ("net_income", "Net income")):
        if len(table) >= 5:
            cur_v, old_v = get(table, table.index[-1], col), get(table, table.index[-5], col)
            if cur_v is None or old_v is None:
                res.yoy[label] = Metric(None, f"Missing input: {label.lower()}.")
            elif old_v <= 0:
                res.yoy[label] = Metric(None, "The year-ago quarter was zero or negative, so growth is not meaningful.")
            else:
                res.yoy[label] = Metric(cur_v / old_v - 1)
        else:
            res.yoy[label] = Metric(None, "Needs 5 quarters of data to compare with the same quarter last year.")
    if len(table) < 4:
        res.notes.append(f"Yahoo returned only {len(table)} quarter(s); TTM figures need 4.")
    return res
