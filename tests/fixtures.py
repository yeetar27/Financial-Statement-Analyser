"""
tests/fixtures.py - OFFLINE fake company data shaped exactly like yfinance output
(rows = line items, columns = fiscal-year-end dates, newest first, values in plain dollars).

Why: lets us test the whole app without internet. The numbers are ROUGH, ILLUSTRATIVE figures
(not exact filings). "WEAK" is a made-up company built to have poor earnings quality.

Usage:  import fixtures; fixtures.install()   # replaces data._download with the fake one
"""
from __future__ import annotations

import pandas as pd

M = 1e6  # all fixture numbers below are written in millions
DATES = ["2021-09-30", "2022-09-30", "2023-09-30", "2024-09-30"]  # oldest -> newest


def frame(rows: dict, dates=DATES, extra_empty_year=False, scale=M) -> pd.DataFrame:
    """rows: {line item: [oldest ... newest]}. Returns yfinance-style frame (newest column first)."""
    df = pd.DataFrame({pd.Timestamp(d): [v * scale if v is not None else float("nan") for v in vals]
                       for d, vals in zip(dates, zip(*rows.values()))}, index=list(rows.keys()))
    df = df[sorted(df.columns, reverse=True)]
    if extra_empty_year:  # yfinance often adds an extra, completely empty oldest column
        df[pd.Timestamp("2020-09-30")] = float("nan")
    return df


# ------------------------------------------------------------------ AAPL-like
AAPL = dict(
    info=dict(longName="Apple Inc. (offline fixture)", sector="Technology", industry="Consumer Electronics",
              currency="USD", financialCurrency="USD", marketCap=3.4e12,
              longBusinessSummary="Offline fixture shaped like a large US technology hardware company."),
    income=frame({
        "Total Revenue": [365817, 394328, 383285, 391035],
        "Cost Of Revenue": [212981, 223546, 214137, 210352],
        "Gross Profit": [152836, 170782, 169148, 180683],
        "Selling General And Administration": [21973, 25094, 24932, 26097],
        "Operating Income": [108949, 119437, 114301, 123216],
        "EBIT": [109207, 119103, 114301, 123216],
        "Net Income": [94680, 99803, 96995, 93736],
        "Reconciled Depreciation": [11284, 11104, 11519, 11445],
        "Diluted EPS": [5.61, 6.11, 6.13, 6.08],
    }, extra_empty_year=True),
    balance=frame({
        "Total Assets": [351002, 352755, 352583, 364980],
        "Current Assets": [134836, 135405, 143566, 152987],
        "Current Liabilities": [125481, 153982, 145308, 176392],
        "Total Liabilities Net Minority Interest": [287912, 302083, 290437, 308030],
        "Accounts Receivable": [26278, 28184, 29508, 33410],
        "Inventory": [6580, 4946, 6331, 7286],
        "Net PPE": [39440, 42117, 43715, 45680],
        "Long Term Debt": [109106, 98959, 95281, 85750],
        "Total Debt": [124719, 132480, 111088, 106629],
        "Stockholders Equity": [63090, 50672, 62146, 56950],
        "Retained Earnings": [5562, -3068, -214, -19154],
        "Ordinary Shares Number": [16406, 15943, 15550, 15116],
    }, extra_empty_year=True),
    cashflow=frame({
        "Operating Cash Flow": [104038, 122151, 110543, 118254],
        "Capital Expenditure": [-11085, -10708, -10959, -9447],
        "Depreciation And Amortization": [11284, 11104, 11519, 11445],
    }, extra_empty_year=True),
)

# ---------------------------------------------------- DBS-like bank (Singapore)
DBS = dict(
    info=dict(longName="DBS Group Holdings (offline fixture)", sector="Financial Services",
              industry="Banks - Diversified", currency="SGD", financialCurrency="SGD", marketCap=1.1e11,
              longBusinessSummary="Offline fixture shaped like a Singapore bank: no gross profit, inventory or current assets."),
    income=frame({
        "Total Revenue": [13000, 14500, 20100, 22300],
        "Net Income": [6800, 8200, 10300, 11400],
        "Pretax Income": [8200, 9900, 12600, 13800],
    }),
    balance=frame({
        "Total Assets": [550000, 560000, 570000, 600000],
        "Total Liabilities Net Minority Interest": [500000, 512000, 520000, 548000],
        "Stockholders Equity": [48000, 46500, 49000, 51000],
        "Total Debt": [30000, 33000, 38000, 41000],
        "Retained Earnings": [20000, 22000, 25000, 28000],
        "Ordinary Shares Number": [2560, 2570, 2580, 2840],
    }),
    cashflow=frame({"Operating Cash Flow": [9000, 7000, 12000, 15000]}),
)

# ------------------------------------- made-up company with WEAK earnings quality
WEAK = dict(
    info=dict(longName="Shiny Growth Corp (offline fixture, made up)", sector="Industrials", industry="Machinery",
              currency="USD", financialCurrency="USD", marketCap=2.5e9,
              longBusinessSummary="Made-up company: sales and profit soar, but receivables and inventory balloon "
                                  "while operating cash flow turns negative."),
    income=frame({
        "Total Revenue": [100, 130, 190, 280],
        "Cost Of Revenue": [60, 80, 130, 200],
        "Gross Profit": [40, 50, 60, 80],
        "Selling General And Administration": [15, 17, 22, 26],
        "Operating Income": [14, 20, 27, 35],
        "EBIT": [14, 20, 27, 35],
        "Net Income": [8, 12, 18, 25],
        "Reconciled Depreciation": [5, 5.5, 5.8, 6.0],
    }),
    balance=frame({
        "Total Assets": [100, 140, 210, 330],
        "Current Assets": [45, 75, 140, 235],
        "Current Liabilities": [30, 45, 80, 140],
        "Total Liabilities Net Minority Interest": [55, 85, 145, 240],
        "Accounts Receivable": [10, 18, 40, 95],
        "Inventory": [8, 12, 25, 60],
        "Net PPE": [40, 50, 55, 65],
        "Long Term Debt": [15, 25, 45, 80],
        "Total Debt": [25, 40, 70, 125],
        "Stockholders Equity": [45, 55, 65, 90],
        "Retained Earnings": [20, 32, 50, 75],
        "Ordinary Shares Number": [10, 10, 11, 12.5],
    }),
    cashflow=frame({"Operating Cash Flow": [9, 6, 0, -12], "Capital Expenditure": [-10, -14, -22, -35]}),
)

# -------------------------------------------- only a few lines available (messy)
SPARSE = dict(
    info=dict(longName="Sparse Data Ltd (offline fixture)", sector="Consumer Cyclical", currency="USD"),
    income=frame({"Total Revenue": [50, 55, 60], "Net Income": [5, 6, None]}, dates=DATES[1:]),
    balance=frame({"Total Assets": [80, 85, 90]}, dates=DATES[1:]),
    cashflow=pd.DataFrame(),
)

# ------------------------------------------------ QUARTERLY fixtures (5 quarters)
QDATES = ["2023-12-31", "2024-03-31", "2024-06-30", "2024-09-30", "2024-12-31"]
QUARTERLY = {
    "AAPL": (
        frame({"Total Revenue": [119575, 90753, 85777, 94930, 124300], "Gross Profit": [54855, 42271, 39678, 43881, 58275],
               "Net Income": [33916, 23636, 21448, 14736, 36330]}, QDATES),
        frame({"Total Assets": [353514, 337411, 331612, 364980, 344085], "Current Assets": [143566, 120000, 125000, 152987, 133000],
               "Current Liabilities": [145308, 131624, 131638, 176392, 147000], "Stockholders Equity": [74194, 74100, 66708, 56950, 66758],
               "Total Debt": [108000, 104000, 101000, 106629, 98000]}, QDATES),
        frame({"Operating Cash Flow": [39895, 22690, 28858, 26811, 29935], "Capital Expenditure": [-2392, -2163, -2151, -2908, -2373]}, QDATES),
    ),
    "WEAK": (
        frame({"Total Revenue": [60, 65, 70, 75, 80], "Gross Profit": [18, 19, 20, 21, 22], "Net Income": [5, 6, 6, 7, 7]}, QDATES),
        frame({"Total Assets": [260, 280, 300, 320, 330], "Current Assets": [180, 195, 210, 225, 235],
               "Current Liabilities": [100, 110, 120, 130, 140], "Stockholders Equity": [70, 75, 80, 85, 90],
               "Total Debt": [90, 100, 110, 118, 125]}, QDATES),
        frame({"Operating Cash Flow": [1, 0, -2, -4, -6], "Capital Expenditure": [-15, -18, -20, -25, -27]}, QDATES),
    ),
}

EMPTY = pd.DataFrame()
FIXTURES = {"AAPL": AAPL, "D05.SI": DBS, "WEAK": WEAK, "SPARSE": SPARSE}
FIXTURES["FINFULL"] = dict(AAPL, info=dict(AAPL["info"], sector="Financial Services", industry="Banks - Diversified"))  # full data, but a bank
FIXTURES["NOINFO"] = dict(AAPL, info={})  # statements fine, company details blocked


def fake_download_statements(ticker: str):
    """Same return shape as data._download_statements: (income, balance, cashflow, errors)."""
    if ticker == "NETFAIL":  # simulate no internet
        return EMPTY, EMPTY, EMPTY, [ConnectionError("offline")]
    f = FIXTURES.get(ticker)
    if f is None:  # unknown / invalid ticker: Yahoo returns empty tables
        return EMPTY, EMPTY, EMPTY, []
    return f["income"].copy(), f["balance"].copy(), f["cashflow"].copy(), []


def fake_download_info(ticker: str) -> dict:
    """Same as data._download_info. 'NOINFO' simulates Yahoo refusing company details (statements still work)."""
    if ticker == "NOINFO":
        return {}
    f = FIXTURES.get(ticker)
    return dict(f["info"]) if f else {}


def fake_download_quarterly(ticker: str):
    """Same return shape as data._download_quarterly: (income, balance, cashflow, errors)."""
    q = QUARTERLY.get(ticker)
    if q is None:
        return EMPTY, EMPTY, EMPTY, []
    return q[0].copy(), q[1].copy(), q[2].copy(), []


def install():
    """Replace the real Yahoo downloads with the fake ones (call before importing the app)."""
    import data
    data._download_statements = fake_download_statements
    data._download_info = fake_download_info
    data._download_quarterly = fake_download_quarterly
