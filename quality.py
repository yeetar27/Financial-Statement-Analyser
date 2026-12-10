"""
quality.py - EARNINGS QUALITY: "is the profit backed by real cash?"

Contains:
  * cash conversion ratio and accruals ratio
  * four red-flag checks (receivables, inventory, smooth margins, profit-up/cash-down)
  * the Beneish M-score (8 variables)
  * the two Trust Snapshot ratings that come from this file (earnings quality, manipulation risk)

All thresholds are rules of thumb and are written next to the code that uses them.
"""
from __future__ import annotations

from dataclasses import dataclass, field
from statistics import pstdev
from typing import Optional


from utils import (AMBER, GREEN, NA, RED, Metric, fmt_value, get, growth_metric, is_missing,
                   prev_year, safe_div, traffic_light)

# =========================================================================
# 1. Cash conversion & accruals
# =========================================================================
def cash_conversion(fin, y) -> Metric:
    # Cash conversion = operating cash flow / net income  (cash earned per $1 of reported profit)
    ni, cfo = get(fin, y, "net_income"), get(fin, y, "op_cash_flow")
    if ni is not None and ni <= 0:
        return Metric(None, "Net income is zero or negative, so this ratio is not meaningful. "
                            "Look at the chart to compare profit and cash directly.")
    return safe_div(cfo, ni, "operating cash flow", "net income")


def rate_cash_conversion(v) -> str:
    # Rule of thumb: >= 1.0 green (cash at least matches profit), 0.8-1.0 amber, < 0.8 red
    return traffic_light(v, 1.0, 0.8, higher_is_better=True)


def accruals_ratio(fin, y) -> Metric:
    # Accruals ratio = (net income - operating cash flow) / average total assets
    # Average total assets = (this year's total assets + last year's total assets) / 2
    p = prev_year(fin, y)
    if p is None:
        return Metric(None, "Needs the previous year's total assets (to take an average), which is not available.")
    ni, cfo = get(fin, y, "net_income"), get(fin, y, "op_cash_flow")
    ta, ta_prev = get(fin, y, "total_assets"), get(fin, p, "total_assets")
    missing = [n for v, n in ((ni, "net income"), (cfo, "operating cash flow"),
                              (ta, f"total assets ({y})"), (ta_prev, f"total assets ({p})")) if v is None]
    if missing:
        return Metric(None, "Missing input: " + ", ".join(missing) + ".")
    avg_assets = (ta + ta_prev) / 2
    return safe_div(ni - cfo, avg_assets, "profit-minus-cash", "average total assets")


def rate_accruals(v) -> str:
    # Rule of thumb: <= 5% of assets green (negative is fine: cash > profit), 5-10% amber, > 10% red
    return traffic_light(v, 0.05, 0.10, higher_is_better=False)


# =========================================================================
# 2. Red-flag checks
# =========================================================================
@dataclass
class Check:
    key: str      # key into content.EXPLAIN
    name: str
    status: str   # green / amber / red / na
    detail: str   # one plain-English sentence


def _pct(x) -> str:
    return fmt_value(x, "pct", 0)


def _compare_growth(fin, y, col, label, key, name) -> Check:
    """Shared logic: did `col` grow faster than revenue? (receivables / inventory checks)"""
    g_item = growth_metric(fin, y, col, label)
    g_rev = growth_metric(fin, y, "revenue", "revenue")
    if not g_item.ok or not g_rev.ok:
        why = g_item.note if not g_item.ok else g_rev.note
        if get(fin, y, col) is None and all(get(fin, yy, col) is None for yy in fin.index):
            why = (f"This company reports no {label} line (normal for banks, software and service firms), "
                   "so the check does not apply.")
        return Check(key, name, NA, why)
    gap = g_item.value - g_rev.value  # percentage-point gap
    # Rule of thumb: gap <= 5 points green, 5-15 amber, > 15 red
    status = traffic_light(gap, 0.05, 0.15, higher_is_better=False)
    verb = "faster than" if gap > 0 else "slower than (or in line with)"
    return Check(key, name, status,
                 f"{label.capitalize()} grew {_pct(g_item.value)} vs revenue {_pct(g_rev.value)}: "
                 f"{label} grew {verb} sales.")


def check_receivables(fin, y) -> Check:
    # Flag if receivables growth - revenue growth is large (customers may not be paying / sales may be pulled forward)
    return _compare_growth(fin, y, "receivables", "receivables", "receivables_check",
                           "Receivables growing faster than revenue?")


def check_inventory(fin, y) -> Check:
    # Flag if inventory growth - revenue growth is large (unsold stock piling up)
    return _compare_growth(fin, y, "inventory", "inventory", "inventory_check",
                           "Inventory growing faster than sales?")


def check_smooth_margins(fin) -> Check:
    name = "Margins suspiciously smooth?"
    margins = []
    for y in fin.index:
        m = safe_div(get(fin, y, "net_income"), get(fin, y, "revenue"), "net income", "revenue")
        if m.ok:
            margins.append(m.value)
    if len(margins) < 3:
        return Check("smooth_margins", name, NA, "Needs at least 3 years of net margins, which are not available.")
    # Standard deviation of net margin across years, in percentage points.
    # Rule of thumb: under 0.5 points of movement is unusually steady -> amber ("take a closer look")
    spread = pstdev(margins) * 100
    if spread < 0.5:
        return Check("smooth_margins", name, AMBER,
                     f"Net margin barely moved ({spread:.2f} points across {len(margins)} years). "
                     "Real businesses are usually a bit bumpy; check whether this is just a very stable business.")
    return Check("smooth_margins", name, GREEN,
                 f"Net margin varies naturally ({spread:.1f} points across {len(margins)} years).")


def check_profit_vs_cash(fin, y) -> Check:
    name = "Profit rising while cash flow falls?"
    g_ni = growth_metric(fin, y, "net_income", "net income")
    cfo, p = get(fin, y, "op_cash_flow"), prev_year(fin, y)
    cfo_prev = get(fin, p, "op_cash_flow") if p is not None else None
    if not g_ni.ok:
        return Check("profit_cash_divergence", name, NA, g_ni.note)
    if cfo is None or cfo_prev is None:
        return Check("profit_cash_divergence", name, NA, "Missing input: operating cash flow for two years.")
    cfo_change = (cfo - cfo_prev) / abs(cfo_prev) if cfo_prev else float("nan")
    ni_up, cfo_down = g_ni.value > 0, cfo < cfo_prev
    if ni_up and cfo_down:
        return Check("profit_cash_divergence", name, RED,
                     f"Net income rose {_pct(g_ni.value)} but operating cash flow FELL {_pct(abs(cfo_change))}.")
    # Rule of thumb: profit growing 20+ points faster than cash flow is worth a look (amber)
    if not is_missing(cfo_change) and g_ni.value - cfo_change > 0.20:
        return Check("profit_cash_divergence", name, AMBER,
                     f"Net income grew {_pct(g_ni.value)} but cash flow grew only {_pct(cfo_change)}.")
    return Check("profit_cash_divergence", name, GREEN,
                 f"Profit ({_pct(g_ni.value)}) and operating cash flow ({_pct(cfo_change)}) are moving together "
                 "or cash is doing better.")


def run_checks(fin, y) -> list:
    return [check_receivables(fin, y), check_inventory(fin, y),
            check_smooth_margins(fin), check_profit_vs_cash(fin, y)]


# =========================================================================
# 3. Beneish M-score
# =========================================================================
BENEISH_THRESHOLD = -1.78   # M-score above this = pattern looks like past manipulators
BENEISH_AMBER_FROM = -2.22  # we add an amber band just below the line ("close to the cut-off")
BENEISH_COMPONENTS = ["DSRI", "GMI", "AQI", "SGI", "DEPI", "SGAI", "LVGI", "TATA"]
# Coefficients from Beneish (1999): M = -4.84 + 0.920*DSRI + 0.528*GMI + 0.404*AQI + 0.892*SGI
#                                       + 0.115*DEPI - 0.172*SGAI + 4.679*TATA - 0.327*LVGI
_COEF = dict(DSRI=0.920, GMI=0.528, AQI=0.404, SGI=0.892, DEPI=0.115, SGAI=-0.172, TATA=4.679, LVGI=-0.327)
_INTERCEPT = -4.84
_NEUTRAL = 1.0           # "no change" value for an index (TATA's neutral value is 0)
_OPTIONAL = ["DSRI", "AQI", "DEPI", "SGAI"]   # may be set to neutral if their data is missing
_MAX_NEUTRAL = 2


def _ratio_of_ratios(a_num, a_den, b_num, b_den, names) -> Metric:
    """(a_num/a_den) / (b_num/b_den) with friendly missing-input handling."""
    first = safe_div(a_num, a_den, names[0], names[1])
    second = safe_div(b_num, b_den, names[2], names[3])
    if not first.ok:
        return first
    if not second.ok:
        return second
    if second.value == 0:
        return Metric(None, "The base-year value is zero, so the index can't be calculated.")
    return Metric(first.value / second.value)


def beneish_components(fin, y) -> dict:
    """The 8 Beneish indices for year y (compares year y with the year before)."""
    p = prev_year(fin, y)
    if p is None:
        return {k: Metric(None, "Needs the previous year's figures.") for k in BENEISH_COMPONENTS}
    g = lambda yr, c: get(fin, yr, c)  # noqa: E731 (short helper)
    rev_t, rev_p = g(y, "revenue"), g(p, "revenue")
    comp = {}

    # DSRI = (receivables/sales this year) / (receivables/sales last year)
    #        >1 means customers are taking longer to pay relative to sales
    comp["DSRI"] = _ratio_of_ratios(g(y, "receivables"), rev_t, g(p, "receivables"), rev_p,
                                    ("receivables", "revenue", "receivables (prior yr)", "revenue (prior yr)"))

    # GMI = last year's gross margin / this year's gross margin
    #       >1 means the gross margin got worse (more pressure to "help" the numbers)
    gm_t = safe_div(g(y, "gross_profit"), rev_t, "gross profit", "revenue")
    gm_p = safe_div(g(p, "gross_profit"), rev_p, "gross profit (prior yr)", "revenue (prior yr)")
    if not gm_t.ok:
        comp["GMI"] = gm_t
    elif not gm_p.ok:
        comp["GMI"] = gm_p
    elif gm_t.value == 0:
        comp["GMI"] = Metric(None, "Gross margin is zero this year, so GMI can't be calculated.")
    else:
        comp["GMI"] = Metric(gm_p.value / gm_t.value)

    # AQI = (1 - (current assets + net PP&E)/total assets) this year / same thing last year
    #       i.e. share of assets that are "soft" (not cash-like, not machinery). >1 = more soft assets
    def hard_share(yr):
        return safe_div((g(yr, "current_assets") or float("nan")) + (g(yr, "ppe") or float("nan")),
                        g(yr, "total_assets"), "current assets and PP&E", "total assets")
    h_t, h_p = hard_share(y), hard_share(p)
    if not h_t.ok or not h_p.ok:
        comp["AQI"] = h_t if not h_t.ok else h_p
    elif (1 - h_p.value) == 0:
        comp["AQI"] = Metric(None, "Prior-year soft-asset share is zero.")
    else:
        comp["AQI"] = Metric((1 - h_t.value) / (1 - h_p.value))

    # SGI = sales this year / sales last year   (>1 = growing; fast growers face more pressure)
    comp["SGI"] = safe_div(rev_t, rev_p, "revenue", "revenue (prior yr)")

    # DEPI = (last year's depreciation rate) / (this year's depreciation rate)
    #        depreciation rate = depreciation / (depreciation + net PP&E). >1 = depreciating more slowly
    def dep_rate(yr):
        d, ppe = g(yr, "depreciation"), g(yr, "ppe")
        if d is None or ppe is None:
            return Metric(None, "Missing input: depreciation or net PP&E.")
        return safe_div(d, d + ppe, "depreciation", "depreciation + PP&E")
    d_t, d_p = dep_rate(y), dep_rate(p)
    if not d_t.ok or not d_p.ok:
        comp["DEPI"] = d_t if not d_t.ok else d_p
    elif d_t.value == 0:
        comp["DEPI"] = Metric(None, "Depreciation rate is zero this year.")
    else:
        comp["DEPI"] = Metric(d_p.value / d_t.value)

    # SGAI = (SG&A/sales this year) / (SG&A/sales last year)   (>1 = overheads growing faster than sales)
    comp["SGAI"] = _ratio_of_ratios(g(y, "sga"), rev_t, g(p, "sga"), rev_p,
                                    ("SG&A expense", "revenue", "SG&A expense (prior yr)", "revenue (prior yr)"))

    # LVGI = ((current liabilities + long-term debt)/total assets) this year / same last year (>1 = more leveraged)
    def lev(yr):
        cl, ltd = g(yr, "current_liab"), g(yr, "lt_debt")
        if cl is None or ltd is None:
            return Metric(None, "Missing input: current liabilities or long-term debt.")
        return safe_div(cl + ltd, g(yr, "total_assets"), "liabilities", "total assets")
    l_t, l_p = lev(y), lev(p)
    if not l_t.ok or not l_p.ok:
        comp["LVGI"] = l_t if not l_t.ok else l_p
    elif l_p.value == 0:
        comp["LVGI"] = Metric(None, "Prior-year leverage is zero.")
    else:
        comp["LVGI"] = Metric(l_t.value / l_p.value)

    # TATA = (net income - operating cash flow) / total assets   (profit not backed by cash, scaled by size)
    ni, cfo = g(y, "net_income"), g(y, "op_cash_flow")
    if ni is None or cfo is None:
        comp["TATA"] = Metric(None, "Missing input: " + " and ".join(
            n for v, n in ((ni, "net income"), (cfo, "operating cash flow")) if v is None) + ".")
    else:
        comp["TATA"] = safe_div(ni - cfo, g(y, "total_assets"), "profit-minus-cash", "total assets")
    return comp


@dataclass
class BeneishResult:
    year: Optional[int] = None
    components: dict = field(default_factory=dict)   # raw Metric per component
    used: dict = field(default_factory=dict)         # numbers actually fed into the formula
    neutral: list = field(default_factory=list)      # components replaced by a neutral value
    score: Optional[float] = None
    note: str = ""                                   # why there is no score (if None)
    history: dict = field(default_factory=dict)      # {year: score}

    @property
    def status(self) -> str:
        """red = above the -1.78 line, amber = within 0.44 below it, green = comfortably below."""
        if self.score is None:
            return NA
        if self.score > BENEISH_THRESHOLD:
            return RED
        return AMBER if self.score > BENEISH_AMBER_FROM else GREEN


def beneish_for_year(fin, y) -> BeneishResult:
    comps = beneish_components(fin, y)
    res = BeneishResult(year=y, components=comps)
    used, neutral = {}, []
    for k in BENEISH_COMPONENTS:
        if comps[k].ok:
            used[k] = comps[k].value
        elif k in _OPTIONAL:
            used[k] = 0.0 if k == "TATA" else _NEUTRAL
            neutral.append(k)
        else:
            res.note = (f"Cannot compute {k}: {comps[k].note} "
                        "Without it the M-score is not reliable, so it is shown as N/A.")
            return res
    if len(neutral) > _MAX_NEUTRAL:
        res.note = ("Too many inputs are missing (" + ", ".join(neutral) + "), so a score would be mostly guesswork. "
                    "Beneish works best for companies with receivables, a gross profit line and SG&A.")
        return res
    res.used, res.neutral = used, neutral
    # M = -4.84 + 0.920*DSRI + 0.528*GMI + 0.404*AQI + 0.892*SGI + 0.115*DEPI - 0.172*SGAI + 4.679*TATA - 0.327*LVGI
    res.score = _INTERCEPT + sum(_COEF[k] * used[k] for k in BENEISH_COMPONENTS)
    return res


def beneish(fin) -> BeneishResult:
    """Latest-year result, plus the score for every earlier year that can be computed (for the trend)."""
    if len(fin) == 0:
        return BeneishResult(note="No data.")
    years = list(fin.index)
    history = {}
    for y in years[1:]:
        r = beneish_for_year(fin, y)
        if r.score is not None:
            history[y] = r.score
    latest = beneish_for_year(fin, years[-1])
    latest.history = history
    if len(years) < 2:
        latest.note = "Needs at least two years of data."
    return latest


# =========================================================================
# 4. Trust Snapshot ratings that come from this file
# =========================================================================
def earnings_quality_rating(cc: Metric, acc: Metric, checks: list, is_financial: bool = False):
    """
    Combine cash conversion, accruals and the 4 checks into one badge.
      2 or more reds            -> red
      1 red, or 2+ ambers       -> amber
      otherwise                 -> green   (needs at least 2 usable signals, else N/A)
    Returns (status, one-line reason).
    """
    if is_financial:
        return NA, "Cash-based tests do not suit banks and insurers (their operating cash flow includes loans and deposits), so no rating is given."
    statuses = [rate_cash_conversion(cc.value) if cc.ok else NA,
                rate_accruals(acc.value) if acc.ok else NA] + [c.status for c in checks]
    usable = [s for s in statuses if s != NA]
    if len(usable) < 2:
        return NA, "Not enough data to judge whether profit is backed by cash."
    reds, ambers = usable.count(RED), usable.count(AMBER)
    if reds >= 2:
        return RED, f"{reds} of {len(usable)} earnings-quality tests show warning signs."
    if reds == 1 or ambers >= 2:
        return AMBER, f"{reds} red and {ambers} amber result(s) out of {len(usable)} tests: worth a closer look."
    return GREEN, f"Profit looks well supported by cash ({len(usable)} tests, no major flags)."


def manipulation_rating(b: BeneishResult, is_financial: bool):
    if is_financial:
        return NA, "Beneish M-score does not suit banks and insurers, so no rating is given."
    if b.score is None:
        return NA, "Could not be calculated from the available data."
    if b.status == RED:
        return RED, f"M-score {b.score:.2f} is above the {BENEISH_THRESHOLD} cut-off."
    if b.status == AMBER:
        return AMBER, f"M-score {b.score:.2f} is below the cut-off but close to it."
    return GREEN, f"M-score {b.score:.2f} is comfortably below the {BENEISH_THRESHOLD} cut-off."
