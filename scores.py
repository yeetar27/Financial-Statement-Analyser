"""
scores.py - two classic "health check" scores.

  * Piotroski F-score (0-9): nine yes/no tests of improving financial strength.
  * Altman Z-score: a single number that estimates bankruptcy risk (original 1968 model).

Both compare the LATEST year with the year before (Piotroski) or look at the latest year (Altman).
"""
from __future__ import annotations

from dataclasses import dataclass, field
from typing import Optional

from utils import AMBER, GREEN, NA, RED, Metric, fmt_value, get, is_missing, prev_year, safe_div

# =========================================================================
# Piotroski F-score
# =========================================================================
@dataclass
class Test:
    key: str                  # key into content.EXPLAIN
    group: str                # Profitability / Leverage & liquidity / Efficiency
    name: str
    passed: Optional[bool]    # True / False / None (= could not be tested)
    detail: str               # numbers behind the answer, or why it could not be tested


@dataclass
class PiotroskiResult:
    year: Optional[int] = None
    tests: list = field(default_factory=list)
    score: int = 0
    available: int = 0        # how many of the 9 tests could be run

    @property
    def status(self) -> str:
        # Classic reading: 8-9 strong, 3-7 average, 0-2 weak. Scaled if some tests are N/A.
        if self.available < 5:
            return NA
        share = self.score / self.available
        return GREEN if share >= 0.85 else AMBER if share >= 0.30 else RED

    @property
    def interpretation(self) -> str:
        if self.available < 5:
            return "Too few tests could be run (missing data) to give a reliable reading."
        return {GREEN: "Strong: the financial position is solid and improving.",
                AMBER: "Average: a mix of improving and weakening signals.",
                RED: "Weak: most signals are going the wrong way."}[self.status]


def _roa(fin, y) -> Metric:
    # ROA = net income / total assets (year-end)
    return safe_div(get(fin, y, "net_income"), get(fin, y, "total_assets"), "net income", "total assets")


def _lev(fin, y) -> Metric:
    # Leverage = long-term debt / total assets
    return safe_div(get(fin, y, "lt_debt"), get(fin, y, "total_assets"), "long-term debt", "total assets")


def _cur(fin, y) -> Metric:
    # Current ratio = current assets / current liabilities
    return safe_div(get(fin, y, "current_assets"), get(fin, y, "current_liab"),
                    "current assets", "current liabilities")


def _gm(fin, y) -> Metric:
    # Gross margin = gross profit / revenue
    return safe_div(get(fin, y, "gross_profit"), get(fin, y, "revenue"), "gross profit", "revenue")


def _turn(fin, y) -> Metric:
    # Asset turnover = revenue / total assets
    return safe_div(get(fin, y, "revenue"), get(fin, y, "total_assets"), "revenue", "total assets")


def _compare(key, group, name, cur: Metric, old: Metric, better, unit="pct", digits=2) -> Test:
    """Generic 'did X improve vs last year?' test. `better(cur, old)` -> bool."""
    for m in (cur, old):
        if not m.ok:
            return Test(key, group, name, None, "Cannot test. " + m.note)
    txt = f"{fmt_value(old.value, unit, digits)} → {fmt_value(cur.value, unit, digits)}"
    return Test(key, group, name, bool(better(cur.value, old.value)), txt)


def piotroski(fin) -> PiotroskiResult:
    if len(fin) == 0:
        return PiotroskiResult()
    y = fin.index[-1]
    p = prev_year(fin, y)
    res = PiotroskiResult(year=y)
    P, L, E = "Profitability", "Leverage & liquidity", "Operating efficiency"
    tests = []

    # --- Profitability (4 tests) ---
    # F1: ROA > 0 (the company made a profit relative to its size)
    roa_t = _roa(fin, y)
    tests.append(Test("p1", P, "Positive return on assets", (roa_t.value > 0) if roa_t.ok else None,
                      fmt_value(roa_t.value, "pct", 1) if roa_t.ok else "Cannot test. " + roa_t.note))
    # F2: operating cash flow > 0
    cfo = get(fin, y, "op_cash_flow")
    tests.append(Test("p2", P, "Positive operating cash flow", (cfo > 0) if cfo is not None else None,
                      fmt_value(cfo / 1e6, "num", 0) + " m" if cfo is not None else "Cannot test. Missing operating cash flow."))
    # F3: ROA this year > ROA last year
    if p is not None:
        tests.append(_compare("p3", P, "Return on assets improved", roa_t, _roa(fin, p), lambda a, b: a > b))
    else:
        tests.append(Test("p3", P, "Return on assets improved", None, "Cannot test. Needs the previous year."))
    # F4: operating cash flow > net income ("accrual" test: cash beats paper profit)
    ni = get(fin, y, "net_income")
    if cfo is None or ni is None:
        tests.append(Test("p4", P, "Cash flow higher than net income", None, "Cannot test. Missing cash flow or net income."))
    else:
        tests.append(Test("p4", P, "Cash flow higher than net income", cfo > ni,
                          f"CFO {cfo / 1e6:,.0f} m vs net income {ni / 1e6:,.0f} m"))

    # --- Leverage & liquidity (3 tests) ---
    if p is not None:
        # F5: long-term debt / assets went DOWN (or the company has no debt at all)
        def lower_or_none(a, b):
            return a < b or (a == 0 and b == 0)
        tests.append(_compare("p5", L, "Debt level fell", _lev(fin, y), _lev(fin, p), lower_or_none))
        # F6: current ratio went UP
        tests.append(_compare("p6", L, "Current ratio improved", _cur(fin, y), _cur(fin, p),
                              lambda a, b: a > b, unit="x"))
        # F7: no meaningful new shares issued (share count not more than 0.5% above last year; allows for rounding)
        s_t, s_p = get(fin, y, "shares"), get(fin, p, "shares")
        if s_t is None or s_p is None:
            tests.append(Test("p7", L, "No new shares issued", None, "Cannot test. Missing share count."))
        else:
            tests.append(Test("p7", L, "No new shares issued", s_t <= s_p * 1.005,
                              f"{s_p / 1e6:,.0f} m → {s_t / 1e6:,.0f} m shares"))
        # --- Operating efficiency (2 tests) ---
        # F8: gross margin went UP
        tests.append(_compare("p8", E, "Gross margin improved", _gm(fin, y), _gm(fin, p), lambda a, b: a > b))
        # F9: asset turnover (sales per $ of assets) went UP
        tests.append(_compare("p9", E, "Asset turnover improved", _turn(fin, y), _turn(fin, p),
                              lambda a, b: a > b, unit="x"))
    else:
        for key, grp, nm in (("p5", L, "Debt level fell"), ("p6", L, "Current ratio improved"),
                             ("p7", L, "No new shares issued"), ("p8", E, "Gross margin improved"),
                             ("p9", E, "Asset turnover improved")):
            tests.append(Test(key, grp, nm, None, "Cannot test. Needs the previous year."))

    res.tests = tests
    res.available = sum(t.passed is not None for t in tests)
    res.score = sum(bool(t.passed) for t in tests if t.passed is not None)
    return res


# =========================================================================
# Altman Z-score (original model for listed manufacturers)
# =========================================================================
ALTMAN_SAFE, ALTMAN_DISTRESS = 2.99, 1.81   # > 2.99 safe, 1.81-2.99 grey, < 1.81 distress


@dataclass
class AltmanResult:
    year: Optional[int] = None
    parts: dict = field(default_factory=dict)      # {name: (ratio, weight)}
    score: Optional[float] = None
    note: str = ""

    @property
    def zone(self) -> str:
        if self.score is None:
            return "N/A"
        return "Safe" if self.score > ALTMAN_SAFE else "Grey" if self.score >= ALTMAN_DISTRESS else "Distress"

    @property
    def status(self) -> str:
        return {"Safe": GREEN, "Grey": AMBER, "Distress": RED}.get(self.zone, NA)


def altman(fin, market_cap) -> AltmanResult:
    if len(fin) == 0:
        return AltmanResult(note="No data.")
    y = fin.index[-1]
    res = AltmanResult(year=y)
    ta = get(fin, y, "total_assets")
    ca, cl = get(fin, y, "current_assets"), get(fin, y, "current_liab")
    wc = None if ca is None or cl is None else ca - cl      # working capital = current assets - current liabilities
    items = [
        # name, numerator, denominator, label for missing messages, weight
        ("Working capital / Total assets", wc, ta, "working capital (needs current assets & liabilities)", 1.2),
        ("Retained earnings / Total assets", get(fin, y, "retained_earn"), ta, "retained earnings", 1.4),
        ("EBIT / Total assets", get(fin, y, "ebit"), ta, "EBIT (operating profit)", 3.3),
        ("Market value of equity / Total liabilities",
         None if is_missing(market_cap) else market_cap, get(fin, y, "total_liab"), "market capitalisation or total liabilities", 0.6),
        ("Sales / Total assets", get(fin, y, "revenue"), ta, "revenue", 1.0),
    ]
    total = 0.0
    for name, num, den, label, weight in items:
        m = safe_div(num, den, label, "total assets" if "assets" in name.split("/")[1] else "total liabilities")
        if not m.ok:
            res.note = f"Cannot calculate '{name}'. {m.note}"
            return res
        res.parts[name] = (m.value, weight)
        total += weight * m.value
    # Z = 1.2*(WC/TA) + 1.4*(RE/TA) + 3.3*(EBIT/TA) + 0.6*(Market cap/Total liabilities) + 1.0*(Sales/TA)
    res.score = total
    return res


def financial_health_rating(pio: PiotroskiResult, alt: AltmanResult, is_financial: bool):
    """
    Trust Snapshot badge #3.
      red   : Piotroski weak OR Altman in distress
      green : Piotroski strong/OK-high AND (Altman safe, or Altman not applicable)
      amber : everything else
    """
    z_status = NA if is_financial else alt.status
    p_status = pio.status
    if p_status == NA and z_status == NA:
        return NA, "Not enough data (or not applicable) to rate financial health."
    if p_status == RED or z_status == RED:
        return RED, f"Piotroski {pio.score}/{pio.available}" + (f", Altman zone: {alt.zone}." if z_status != NA else ".")
    if p_status in (GREEN, NA) and z_status in (GREEN, NA):
        return GREEN, f"Piotroski {pio.score}/{pio.available}" + (f", Altman zone: {alt.zone}." if z_status != NA else ".")
    return AMBER, f"Piotroski {pio.score}/{pio.available}" + (f", Altman zone: {alt.zone}." if z_status != NA else ".")
