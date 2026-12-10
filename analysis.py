"""
analysis.py - the "conductor". It calls data.py, ratios.py, quality.py and scores.py
in order and bundles every result into ONE object (`Analysis`) that app.py can display.

Also builds the Trust Snapshot and the flat "latest numbers" table used by the Compare tab.
"""
from __future__ import annotations

from dataclasses import dataclass, field
from typing import Optional

import pandas as pd

import cashflow as cf
import quality
import ratios as rt
import scores
from data import CompanyData, fetch_company, standardise
from summary import build_summary
from utils import NA, Metric


@dataclass
class Analysis:
    data: CompanyData
    fin: pd.DataFrame = field(default_factory=pd.DataFrame)
    error: Optional[str] = None
    ratios: dict = field(default_factory=dict)         # {key: {year: Metric}}
    ratio_df: pd.DataFrame = field(default_factory=pd.DataFrame)
    cash_conv: dict = field(default_factory=dict)      # {year: Metric}
    accruals: dict = field(default_factory=dict)       # {year: Metric}
    fcf: dict = field(default_factory=dict)            # {metric_key: {year: Metric}}
    dupont: dict = field(default_factory=dict)         # {year: {margin, turnover, leverage, roe}}
    checks: list = field(default_factory=list)
    beneish: quality.BeneishResult = field(default_factory=quality.BeneishResult)
    piotroski: scores.PiotroskiResult = field(default_factory=scores.PiotroskiResult)
    altman: scores.AltmanResult = field(default_factory=scores.AltmanResult)
    snapshot: dict = field(default_factory=dict)       # {name: (status, reason)}
    strengths: list = field(default_factory=list)
    warnings: list = field(default_factory=list)

    @property
    def year(self):
        """Latest fiscal year in the table."""
        return self.fin.index[-1] if len(self.fin) else None

    @property
    def is_financial(self) -> bool:
        """Bank/insurer? Uses Yahoo's sector; if that is unavailable, guesses from the statements
        (banks report no gross profit and no current assets)."""
        if self.data.sector != "N/A" or self.data.industry != "N/A":
            return self.data.is_financial
        if self.fin.empty:
            return False
        return bool(self.fin["gross_profit"].isna().all() and self.fin["current_assets"].isna().all()
                    and self.fin["total_liab"].notna().any())


def analyse_data(data: CompanyData) -> Analysis:
    """Run every calculation on already-downloaded data. Never raises for missing data."""
    if data.error:
        return Analysis(data=data, error=data.error)
    fin = standardise(data)
    if fin.empty:
        return Analysis(data=data, error="Yahoo Finance returned statements but none had usable annual figures.")

    a = Analysis(data=data, fin=fin)
    y = fin.index[-1]
    a.ratios = rt.compute_ratios(fin)
    a.ratio_df = rt.ratio_table(a.ratios)
    a.cash_conv = {yr: quality.cash_conversion(fin, yr) for yr in fin.index}
    a.accruals = {yr: quality.accruals_ratio(fin, yr) for yr in fin.index}
    a.fcf = cf.compute_fcf(fin)
    a.dupont = {yr: rt.dupont(fin, yr) for yr in fin.index}
    a.checks = quality.run_checks(fin, y)
    a.beneish = quality.beneish(fin)
    a.piotroski = scores.piotroski(fin)
    a.altman = scores.altman(fin, data.market_cap)

    eq_status, eq_reason = quality.earnings_quality_rating(a.cash_conv[y], a.accruals[y], a.checks, data.is_financial)
    mn_status, mn_reason = quality.manipulation_rating(a.beneish, data.is_financial)
    fh_status, fh_reason = scores.financial_health_rating(a.piotroski, a.altman, data.is_financial)
    a.snapshot = {"Earnings quality": (eq_status, eq_reason),
                  "Manipulation risk": (mn_status, mn_reason),
                  "Financial health": (fh_status, fh_reason)}
    a.strengths, a.warnings = build_summary(a)
    return a


def analyse(ticker: str) -> Analysis:
    """Download (cached) + analyse one ticker."""
    return analyse_data(fetch_company(ticker))


# --------------------------------------------------------------------------
# Flat list of the latest numbers: used by the Compare tab and the AI summary
# --------------------------------------------------------------------------
def latest_numbers(a: Analysis) -> dict:
    """{label: (value or None, unit, status)} for the latest fiscal year."""
    out = {}
    if a.error:
        return out
    y = a.year
    for key, spec in rt.RATIOS.items():
        m: Metric = a.ratios[key][y]
        out[spec["label"]] = (m.value if m.ok else None, spec["unit"], rt.rate_ratio(key, m.value))
    cc, acc = a.cash_conv[y], a.accruals[y]
    out["Cash conversion"] = (cc.value if cc.ok else None, "x", NA if a.is_financial else quality.rate_cash_conversion(cc.value) if cc.ok else NA)
    out["Accruals ratio"] = (acc.value if acc.ok else None, "pct", NA if a.is_financial else quality.rate_accruals(acc.value) if acc.ok else NA)
    fm, fc = a.fcf["fcf_margin"][y], a.fcf["fcf_conversion"][y]
    out["FCF margin"] = (fm.value if fm.ok else None, "pct", NA if a.is_financial else cf.rate_fcf_margin(fm.value) if fm.ok else NA)
    out["FCF conversion"] = (fc.value if fc.ok else None, "pct", NA if a.is_financial else cf.rate_fcf_conversion(fc.value) if fc.ok else NA)
    b = a.beneish
    out["Beneish M-score"] = (b.score, "num", NA if a.is_financial else b.status)
    p = a.piotroski
    out["Piotroski F-score"] = (float(p.score) if p.available else None, "int", p.status)
    z = a.altman
    out["Altman Z-score"] = (z.score, "num", NA if a.is_financial else z.status)
    return out
