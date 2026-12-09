"""
utils.py - small helpers shared by every other file.

Nothing in here draws anything on screen. It holds:
  * the green / amber / red status names
  * the `Metric` box: a number PLUS a friendly reason if it could not be calculated
  * safe maths helpers (divide without crashing, year-on-year growth)
  * number formatting helpers
"""
from __future__ import annotations

from dataclasses import dataclass
from typing import Optional

import pandas as pd

# --------------------------------------------------------------------------
# Status names. Green / amber / red are ONLY used for good / caution / bad.
# --------------------------------------------------------------------------
GREEN, AMBER, RED, NA = "green", "amber", "red", "na"
STATUS_TEXT = {GREEN: "Good", AMBER: "Caution", RED: "Warning", NA: "N/A"}
STATUS_EMOJI = {GREEN: "🟢", AMBER: "🟠", RED: "🔴", NA: "⚪"}


def is_missing(value) -> bool:
    """True for None / NaN (a 'hole' in the data)."""
    if value is None:
        return True
    try:
        return bool(pd.isna(value))
    except (TypeError, ValueError):
        return False


@dataclass
class Metric:
    """A calculated number, or the reason it could not be calculated."""

    value: Optional[float] = None
    note: str = ""  # friendly explanation shown when value is None

    @property
    def ok(self) -> bool:
        return not is_missing(self.value)


def safe_div(num, den, num_name: str, den_name: str) -> Metric:
    """num / den, but never crashes. Says which input is missing if it can't."""
    missing = [name for x, name in ((num, num_name), (den, den_name)) if is_missing(x)]
    if missing:
        return Metric(None, "Missing input: " + " and ".join(missing) + ".")
    if den == 0:
        return Metric(None, f"{den_name} is zero, so the division is not possible.")
    return Metric(float(num) / float(den))


# --------------------------------------------------------------------------
# Reading numbers out of the standardised table `fin`
# (rows = fiscal years oldest -> newest, columns = standard line items)
# --------------------------------------------------------------------------
def get(fin: pd.DataFrame, year, col: str) -> Optional[float]:
    """Value of one line item in one year, or None if it isn't there."""
    try:
        v = fin.at[year, col]
    except KeyError:
        return None
    return None if is_missing(v) else float(v)


def prev_year(fin: pd.DataFrame, year):
    """The fiscal year before `year` in the table, or None for the oldest one."""
    years = list(fin.index)
    if year not in years:
        return None
    i = years.index(year)
    return years[i - 1] if i > 0 else None


def growth_metric(fin: pd.DataFrame, year, col: str, label: str) -> Metric:
    """Year-on-year growth = this year / last year - 1."""
    p = prev_year(fin, year)
    if p is None:
        return Metric(None, "Needs the previous year's figures, which are not available.")
    cur, old = get(fin, year, col), get(fin, p, col)
    if cur is None or old is None:
        which = year if cur is None else p
        return Metric(None, f"Missing input: {label} for {which}.")
    if old <= 0:
        return Metric(None, f"{label} in {p} was zero or negative, so a growth % is not meaningful.")
    return Metric(cur / old - 1)


def traffic_light(value, green_at: float, amber_at: float, higher_is_better: bool = True) -> str:
    """
    Turn a number into green / amber / red using two cut-offs.
      higher_is_better=True : >= green_at -> green, >= amber_at -> amber, else red
      higher_is_better=False: <= green_at -> green, <= amber_at -> amber, else red
    """
    if is_missing(value):
        return NA
    if higher_is_better:
        return GREEN if value >= green_at else AMBER if value >= amber_at else RED
    return GREEN if value <= green_at else AMBER if value <= amber_at else RED


# --------------------------------------------------------------------------
# Formatting
# --------------------------------------------------------------------------
def fmt_value(v, unit: str = "num", digits: int = 1) -> str:
    """unit: 'pct' (0.25 -> 25.0%), 'x' (1.5 -> 1.50x), 'int' or 'num'."""
    if is_missing(v):
        return "N/A"
    if unit == "pct":
        return f"{v * 100:.{digits}f}%"
    if unit == "x":
        return f"{v:.2f}x"
    if unit == "int":
        return f"{v:.0f}"
    return f"{v:,.{digits}f}"


def fmt_money(v, currency: str = "") -> str:
    """Big money amounts as 1.23T / 4.5B / 6.7M."""
    if is_missing(v):
        return "N/A"
    a = abs(v)
    for size, suffix in ((1e12, "T"), (1e9, "B"), (1e6, "M")):
        if a >= size:
            return f"{currency} {v / size:,.2f}{suffix}".strip()
    return f"{currency} {v:,.0f}".strip()


_SMALL = {"a", "an", "the", "and", "or", "of", "in", "on", "to", "for", "by", "at", "as", "vs", "vs.", "per", "than", "from", "with"}


def title_case(text: str) -> str:
    """Professional Title Case for headings: 'cash conversion (CFO ÷ net income)' -> 'Cash Conversion (CFO ÷ Net Income)'.
    Keeps acronyms (ROE, CFO), small words (of, to, vs) and anything with digits as they are."""
    if not text:
        return text

    def fix(word: str, first: bool) -> str:
        core = word.strip("()[]:,;'\"")
        if not core or any(c.isdigit() for c in core) or any(c.isupper() for c in core[1:]):
            return word
        if "-" in core:  # hyphen compounds: Debt-to-Equity, Cut-Off
            parts = core.split("-")
            new = "-".join(p if (p.lower() in _SMALL and i) else p[:1].upper() + p[1:] for i, p in enumerate(parts))
            return word.replace(core, new)
        if core.lower() in _SMALL and not first:
            return word
        return word.replace(core, core[:1].upper() + core[1:], 1)

    out = []
    for i, w in enumerate(text.split(" ")):
        out.append(fix(w, i == 0))
    return " ".join(out)
