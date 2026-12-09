"""
peers.py - compare a company with the MEDIAN of its industry peers.

Because "good" depends on the industry (a 3% net margin is fine for a supermarket, poor for software),
the fairest question is: how does this company compare with similar companies?

Peers come from a small hand-written list below (edit it freely!) or from tickers you type in.
"""
from __future__ import annotations

from statistics import median

import pandas as pd

from analysis import analyse, latest_numbers
from utils import GREEN, NA, RED, fmt_value

# --------------------------------------------------------------------------
# Hand-picked peer lists. Keys are Yahoo "sector" names. "SG" lists are used for .SI tickers.
# --------------------------------------------------------------------------
BANKS = {"US": ["JPM", "BAC", "WFC", "C", "USB"], "SG": ["D05.SI", "O39.SI", "U11.SI"]}
SECTOR_PEERS = {
    "Technology": {"US": ["AAPL", "MSFT", "ORCL", "CSCO", "ADBE", "IBM"], "SG": ["U96.SI", "BN4.SI"]},
    "Communication Services": {"US": ["GOOGL", "META", "NFLX", "DIS", "VZ", "T"], "SG": ["Z74.SI", "S63.SI"]},
    "Healthcare": {"US": ["JNJ", "PFE", "MRK", "ABT", "LLY", "TMO"], "SG": ["Q0F.SI"]},
    "Consumer Cyclical": {"US": ["AMZN", "TSLA", "HD", "NKE", "MCD", "SBUX"], "SG": ["C6L.SI", "F34.SI"]},
    "Consumer Defensive": {"US": ["PG", "KO", "PEP", "WMT", "COST", "MDLZ"], "SG": ["OV8.SI", "E5H.SI"]},
    "Industrials": {"US": ["CAT", "HON", "UPS", "GE", "DE", "LMT"], "SG": ["S58.SI", "BS6.SI", "C07.SI"]},
    "Energy": {"US": ["XOM", "CVX", "COP", "SLB", "EOG"], "SG": ["Y92.SI"]},
    "Utilities": {"US": ["NEE", "DUK", "SO", "D", "AEP"], "SG": ["S51.SI"]},
    "Real Estate": {"US": ["PLD", "AMT", "EQIX", "SPG", "O"], "SG": ["A17U.SI", "C38U.SI", "ME8U.SI", "N2IU.SI"]},
    "Basic Materials": {"US": ["LIN", "SHW", "FCX", "NEM", "DOW"], "SG": ["F99.SI"]},
    "Financial Services": {"US": ["BRK-B", "V", "MA", "GS", "MS"], "SG": ["S68.SI", "G13.SI"]},
}

MAX_PEERS = 5

# Which direction is "better"? (everything not listed here = higher is better)
LOWER_IS_BETTER = {"Debt-to-equity", "Accruals ratio", "Beneish M-score"}


def suggest_peers(info: dict, ticker: str) -> list:
    """Up to MAX_PEERS peer tickers for this company (never the company itself)."""
    industry = str(info.get("industry", "")).lower()
    sector = info.get("sector", "")
    market = "SG" if ticker.upper().endswith(".SI") else "US"
    group = BANKS if "bank" in industry else SECTOR_PEERS.get(sector)
    if not group:
        return []
    pool = [t for t in group.get(market, []) + group["US" if market == "SG" else "SG"] if t != ticker.upper()]
    # prefer same-market peers first (they were listed first), then fill from the other market
    return pool[:MAX_PEERS]


def compare_to_peers(a, peer_tickers: list):
    """
    Returns (table, peers_used, problems)
      table: DataFrame with one row per metric: company value, peer median, number of peers, verdict
      peers_used: {ticker: Analysis}
      problems: list of messages for peers that could not be loaded
    """
    used, problems = {}, []
    for t in peer_tickers[:MAX_PEERS]:
        r = analyse(t)
        if r.error:
            problems.append(f"{t}: {r.error}")
        elif t.upper() != a.data.ticker:
            used[t.upper()] = r
    mine = latest_numbers(a)
    peer_nums = {t: latest_numbers(r) for t, r in used.items()}
    rows = []
    for label, (value, unit, _) in mine.items():
        vals = [d[label][0] for d in peer_nums.values() if label in d and d[label][0] is not None]
        med = median(vals) if vals else None
        rows.append({"label": label, "unit": unit, "company": value, "median": med, "n": len(vals),
                     "verdict": verdict(label, value, med)})
    return pd.DataFrame(rows), used, problems


def verdict(label: str, company, peer_median):
    """Returns (status, text): green = better than peers, red = worse, na = in line / unknown."""
    if company is None or peer_median is None:
        return NA, "Not enough data"
    diff = company - peer_median
    if abs(diff) <= 0.10 * abs(peer_median) or abs(diff) < 1e-9:
        return NA, "In line with peers"
    better = diff < 0 if label in LOWER_IS_BETTER else diff > 0
    return (GREEN, "Better than peers") if better else (RED, "Worse than peers")
