"""
data.py - everything that touches Yahoo Finance (via the yfinance library).

What it does:
  1. fetch_company(ticker)   -> downloads the 3 statements + company info (cached 1 hour)
  2. standardise(...)        -> turns Yahoo's long, inconsistent row names into ONE tidy table
                                `fin` with fixed column names (revenue, net_income, ...).
                                Every other file reads from `fin`, so if Yahoo renames a row
                                you only need to fix the ALIASES list below.
  3. statement_for_display() -> prepares a statement for the "Financial Statements" tab.

Missing data never crashes the app: a missing line item simply becomes NaN, and the
metric that needs it shows "N/A" with the name of the missing input.
"""
from __future__ import annotations

import re
from dataclasses import dataclass, field
from typing import Optional

import pandas as pd
import streamlit as st
import yfinance as yf

from utils import is_missing

MAX_YEARS = 4  # how many fiscal years to keep (yfinance usually gives 4)
TICKER_PATTERN = re.compile(r"^[A-Z0-9][A-Z0-9.\-]{0,14}$")  # e.g. AAPL, D05.SI, BRK-B


@dataclass
class CompanyData:
    """Raw downloaded data for one company."""

    ticker: str
    info: dict = field(default_factory=dict)
    income: pd.DataFrame = field(default_factory=pd.DataFrame)
    balance: pd.DataFrame = field(default_factory=pd.DataFrame)
    cashflow: pd.DataFrame = field(default_factory=pd.DataFrame)
    error: Optional[str] = None  # friendly message if something went wrong

    # Convenience read-outs used by the Overview tab ------------------------
    @property
    def info_missing(self) -> bool:
        """True when Yahoo would not give company details (name/sector/currency)."""
        return not (self.info.get("longName") or self.info.get("shortName") or self.info.get("sector"))

    @property
    def name(self) -> str:
        return self.info.get("longName") or self.info.get("shortName") or self.ticker

    @property
    def sector(self) -> str:
        return self.info.get("sector") or "N/A"

    @property
    def industry(self) -> str:
        return self.info.get("industry") or "N/A"

    @property
    def currency(self) -> str:
        # Statements can be in a different currency from the share price (e.g. ADRs)
        return self.info.get("financialCurrency") or self.info.get("currency") or "N/A"

    @property
    def market_cap(self) -> Optional[float]:
        v = self.info.get("marketCap")
        return None if is_missing(v) else float(v)

    @property
    def description(self) -> str:
        return self.info.get("longBusinessSummary") or ""

    @property
    def is_financial(self) -> bool:
        """Banks / insurers etc. Several models are NOT suitable for them."""
        sector = str(self.info.get("sector", "")).lower()
        industry = str(self.info.get("industry", "")).lower()
        return "financial" in sector or "bank" in industry or "insurance" in industry


# --------------------------------------------------------------------------
# Downloading
# --------------------------------------------------------------------------
class _NotReady(Exception):
    """Raised inside a cached function so that a FAILED download is never cached (Streamlit only caches successes)."""


def _download_statements(ticker: str):
    """Annual statements. The ONLY function that fetches them. (Tests replace it with fake data.)"""
    errors, frames = [], []
    t = yf.Ticker(ticker)
    for attr in ("income_stmt", "balance_sheet", "cashflow"):
        try:
            frames.append(getattr(t, attr))
        except Exception as exc:  # network error, rate limit, bad ticker ...
            errors.append(exc)
            frames.append(pd.DataFrame())
    return frames[0], frames[1], frames[2], errors


def _download_info(ticker: str) -> dict:
    """
    Company details (name, sector, currency, market cap). Yahoo often refuses the main `info` request from
    shared cloud servers, so we try other, lighter Yahoo endpoints and merge whatever works.
    """
    t = yf.Ticker(ticker)
    info = {}
    try:  # 1) the full info request (best data, most often blocked on cloud servers)
        info = dict(t.info or {})
    except Exception:
        info = {}
    if not (info.get("longName") or info.get("shortName")) or not info.get("sector"):
        try:  # 2) Yahoo's search endpoint: name, sector, industry
            for q in yf.Search(ticker, max_results=8, news_count=0).quotes:
                if str(q.get("symbol", "")).upper() == ticker:
                    info.setdefault("longName", q.get("longname") or q.get("shortname"))
                    info.setdefault("shortName", q.get("shortname"))
                    info.setdefault("sector", q.get("sector") or q.get("sectorDisp"))
                    info.setdefault("industry", q.get("industry") or q.get("industryDisp"))
                    break
        except Exception:
            pass
    for key, fast_keys in (("marketCap", ("marketCap", "market_cap")), ("currency", ("currency",))):
        if is_missing(info.get(key)):  # 3) fast_info: market cap and trading currency
            try:
                fi = t.fast_info
                for fk in fast_keys:
                    try:
                        val = fi[fk]
                    except Exception:
                        continue
                    if not is_missing(val):
                        info[key] = val
                        break
            except Exception:
                pass
    return {k: v for k, v in info.items() if not is_missing(v)}


def _clean_statement(df, max_cols: int = MAX_YEARS) -> pd.DataFrame:
    """Drop empty rows/columns, newest period first, keep at most `max_cols` periods."""
    if not isinstance(df, pd.DataFrame) or df.empty:
        return pd.DataFrame()
    df = df.copy()
    df.columns = pd.to_datetime(df.columns)
    df = df.dropna(how="all", axis=0).dropna(how="all", axis=1)
    df = df.sort_index(axis=1, ascending=False)
    return df.iloc[:, :max_cols]


def _clean_ticker(ticker) -> str:
    return (ticker or "").strip().upper().replace(" ", "")


@st.cache_data(ttl=3600, show_spinner=False)  # kept for 1 hour: faster + kinder to Yahoo. Failures are NOT kept.
def _cached_statements(ticker: str):
    inc, bal, cf, errors = _download_statements(ticker)
    frames = (_clean_statement(inc), _clean_statement(bal), _clean_statement(cf))
    if all(f.empty for f in frames):
        raise _NotReady(bool(errors))  # raising = not cached, so the next click retries
    return frames


@st.cache_data(ttl=3600, show_spinner=False)
def _cached_info(ticker: str) -> dict:
    info = _download_info(ticker)
    if not (info.get("longName") or info.get("shortName") or info.get("sector")):
        raise _NotReady(False)  # nothing useful: don't cache the failure
    return info


def fetch_company(ticker: str) -> CompanyData:
    """Download and clean everything for one ticker. Never raises."""
    ticker = _clean_ticker(ticker)
    if not TICKER_PATTERN.match(ticker):
        return CompanyData(ticker, error=(
            f"'{ticker}' doesn't look like a ticker symbol. Try something like AAPL (US) or D05.SI (Singapore)."))
    try:
        income, balance, cashflow = _cached_statements(ticker)
    except _NotReady as exc:
        if exc.args and exc.args[0]:
            msg = ("Could not reach Yahoo Finance (network problem or too many requests). "
                   "Please check your internet connection and try again in a minute.")
        else:
            msg = (f"No financial statements found for '{ticker}'. Check the spelling. "
                   "Singapore stocks need the '.SI' ending (e.g. D05.SI), and some very new or "
                   "small companies have no data on Yahoo Finance.")
        return CompanyData(ticker, error=msg)
    except Exception as exc:  # absolute last safety net
        return CompanyData(ticker, error=f"Something went wrong while fetching data: {exc}")
    try:
        info = _cached_info(ticker)
    except Exception:  # details unavailable right now: carry on with statements only
        info = {}
    return CompanyData(ticker, info, income, balance, cashflow)


# --------------------------------------------------------------------------
# Standardising Yahoo's row names
# --------------------------------------------------------------------------
# standard name -> list of (statement, Yahoo row name), tried in order.
# If the first one is missing for some year, the next one fills the gap.
ALIASES = {
    # --- income statement ---
    "revenue":        [("income", "Total Revenue"), ("income", "Operating Revenue")],
    "cogs":           [("income", "Cost Of Revenue"), ("income", "Reconciled Cost Of Revenue")],
    "gross_profit":   [("income", "Gross Profit")],
    "sga":            [("income", "Selling General And Administration"),
                       ("income", "Selling General Administrative")],
    "op_income":      [("income", "Operating Income"), ("income", "Total Operating Income As Reported")],
    "ebit":           [("income", "EBIT")],
    "pretax_income":  [("income", "Pretax Income")],
    "interest_exp":   [("income", "Interest Expense")],
    "net_income":     [("income", "Net Income"), ("income", "Net Income Common Stockholders"),
                       ("income", "Net Income From Continuing Operation Net Minority Interest")],
    "depreciation":   [("cashflow", "Depreciation And Amortization"),
                       ("cashflow", "Depreciation Amortization Depletion"),
                       ("income", "Reconciled Depreciation")],
    # --- balance sheet ---
    "receivables":    [("balance", "Accounts Receivable"), ("balance", "Receivables"),
                       ("balance", "Net Receivables")],
    "inventory":      [("balance", "Inventory")],
    "current_assets": [("balance", "Current Assets")],
    "ppe":            [("balance", "Net PPE"), ("balance", "Property Plant Equipment Net")],
    "total_assets":   [("balance", "Total Assets")],
    "current_liab":   [("balance", "Current Liabilities")],
    "total_liab":     [("balance", "Total Liabilities Net Minority Interest")],
    "lt_debt":        [("balance", "Long Term Debt"),
                       ("balance", "Long Term Debt And Capital Lease Obligation")],
    "total_debt":     [("balance", "Total Debt")],
    "equity":         [("balance", "Stockholders Equity"), ("balance", "Common Stock Equity"),
                       ("balance", "Total Equity Gross Minority Interest")],
    "retained_earn":  [("balance", "Retained Earnings")],
    "shares":         [("balance", "Ordinary Shares Number"), ("balance", "Share Issued")],
    # --- cash flow statement ---
    "op_cash_flow":   [("cashflow", "Operating Cash Flow"),
                       ("cashflow", "Cash Flow From Continuing Operating Activities")],
    "capex":          [("cashflow", "Capital Expenditure"), ("cashflow", "Purchase Of PPE")],  # usually negative
    "free_cash_flow": [("cashflow", "Free Cash Flow")],
}


def _pick(frames: dict, candidates, by_year: bool = True) -> pd.Series:
    """Find one line item (by year). Later aliases fill gaps left by earlier ones."""
    result = pd.Series(dtype=float)
    for stmt, name in candidates:
        df = frames[stmt]
        if df.empty or name not in df.index:
            continue
        row = df.loc[name]
        if isinstance(row, pd.DataFrame):  # duplicate row names: take the first
            row = row.iloc[0]
        s = pd.to_numeric(row, errors="coerce")
        s.index = pd.to_datetime(s.index).year if by_year else pd.to_datetime(s.index)
        s = s[~s.index.duplicated()]
        result = s if result.empty else result.combine_first(s)
    return result


def _build_table(frames: dict, by_year: bool, keep: int) -> pd.DataFrame:
    """Shared by annual and quarterly: pick every standard line item and apply fall-backs."""
    cols = {key: _pick(frames, cands, by_year) for key, cands in ALIASES.items()}
    fin = pd.DataFrame(cols).sort_index()
    for key in ALIASES:  # make sure every column exists even if Yahoo had none
        if key not in fin.columns:
            fin[key] = float("nan")

    # Keep only periods with real data (Yahoo sometimes adds an empty extra column)
    fin = fin.dropna(subset=["revenue", "net_income", "total_assets"], how="all")
    fin = fin.iloc[-keep:]

    # ---- sensible fall-backs when a row is missing --------------------------
    # gross profit = revenue - cost of revenue
    fin["gross_profit"] = fin["gross_profit"].fillna(fin["revenue"] - fin["cogs"])
    # total liabilities = total assets - equity
    fin["total_liab"] = fin["total_liab"].fillna(fin["total_assets"] - fin["equity"])
    # EBIT: use operating income, or pre-tax income + interest paid
    fin["ebit"] = fin["ebit"].fillna(fin["op_income"]).fillna(fin["pretax_income"] + fin["interest_exp"].abs())
    # if there is no long-term debt row, approximate with non-current liabilities
    fin["lt_debt"] = fin["lt_debt"].fillna(fin["total_liab"] - fin["current_liab"])
    # free cash flow = operating cash flow - capital spending (capex is stored as a negative number by Yahoo)
    fin["free_cash_flow"] = fin["free_cash_flow"].fillna(fin["op_cash_flow"] - fin["capex"].abs())
    return fin


def standardise(data: CompanyData) -> pd.DataFrame:
    """
    Build the tidy table `fin`: one row per fiscal year (oldest -> newest),
    one column per standard line item (see ALIASES). Missing = NaN.
    """
    frames = {"income": data.income, "balance": data.balance, "cashflow": data.cashflow}
    return _build_table(frames, by_year=True, keep=MAX_YEARS)


# --------------------------------------------------------------------------
# Quarterly data (used by the Quarterly & TTM tab)
# --------------------------------------------------------------------------
MAX_QUARTERS = 8


@dataclass
class QuarterlyData:
    ticker: str
    income: pd.DataFrame = field(default_factory=pd.DataFrame)
    balance: pd.DataFrame = field(default_factory=pd.DataFrame)
    cashflow: pd.DataFrame = field(default_factory=pd.DataFrame)
    error: Optional[str] = None


def _download_quarterly(ticker: str):
    """The ONLY function that fetches quarterly statements. (Tests replace it.)"""
    errors, frames = [], []
    t = yf.Ticker(ticker)
    for attr in ("quarterly_income_stmt", "quarterly_balance_sheet", "quarterly_cashflow"):
        try:
            frames.append(getattr(t, attr))
        except Exception as exc:
            errors.append(exc)
            frames.append(pd.DataFrame())
    return frames[0], frames[1], frames[2], errors


@st.cache_data(ttl=3600, show_spinner=False)
def _cached_quarterly(ticker: str):
    inc, bal, cf, errors = _download_quarterly(ticker)
    frames = (_clean_statement(inc, MAX_QUARTERS), _clean_statement(bal, MAX_QUARTERS),
              _clean_statement(cf, MAX_QUARTERS))
    if frames[0].empty and frames[2].empty:
        raise _NotReady(bool(errors))  # failures are not cached
    return frames


def fetch_quarterly(ticker: str) -> QuarterlyData:
    """Download quarterly statements. Never raises; sets .error with a friendly message instead."""
    ticker = _clean_ticker(ticker)
    try:
        inc, bal, cf = _cached_quarterly(ticker)
    except _NotReady as exc:
        return QuarterlyData(ticker, error=(
            "Could not reach Yahoo Finance for quarterly data. Try again in a minute." if exc.args and exc.args[0]
            else "Yahoo Finance has no quarterly statements for this company."))
    except Exception as exc:
        return QuarterlyData(ticker, error=f"Could not fetch quarterly data: {exc}")
    return QuarterlyData(ticker, inc, bal, cf)


def standardise_quarterly(q: QuarterlyData) -> pd.DataFrame:
    """Same idea as `standardise`, but rows are quarter-end DATES instead of years."""
    frames = {"income": q.income, "balance": q.balance, "cashflow": q.cashflow}
    return _build_table(frames, by_year=False, keep=MAX_QUARTERS)


# --------------------------------------------------------------------------
# Display helper for the Financial Statements tab
# --------------------------------------------------------------------------
_NOT_MONEY = ("per share", "eps", "shares", "share issued", "tax rate", "number", "ratio")  # matched as whole words


def statement_for_display(df: pd.DataFrame) -> pd.DataFrame:
    """Statement in millions, latest year first. Per-share / count rows are left as they are."""
    if df is None or df.empty:
        return pd.DataFrame()
    rows = {}
    for name, row in df.iterrows():
        label = str(name)
        low = label.lower()
        if any(re.search(r"\b" + re.escape(k) + r"\b", low) for k in _NOT_MONEY):
            rows[label + " (not in millions)"] = row
        else:
            rows[label] = row / 1e6
    table = pd.DataFrame(rows).T
    table.columns = [c.strftime("%Y-%m-%d") for c in df.columns]
    return table
