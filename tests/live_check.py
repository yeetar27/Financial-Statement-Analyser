"""
tests/live_check.py - run the analysis on REAL Yahoo Finance data from your own computer.

    python tests/live_check.py AAPL D05.SI NOTAREALTICKER

Prints the Trust Snapshot and key numbers for each ticker. Needs internet.
"""
import os
import sys

sys.path.insert(0, os.path.join(os.path.dirname(__file__), ".."))
from analysis import analyse, latest_numbers  # noqa: E402
from utils import fmt_value  # noqa: E402

for t in (sys.argv[1:] or ["AAPL", "D05.SI", "NOTAREALTICKER"]):
    a = analyse(t)
    print("=" * 70)
    if a.error:
        print(f"{t}: FRIENDLY ERROR -> {a.error}")
        continue
    print(f"{a.data.name} ({t})  FY{a.year}  {a.data.currency}  financial company: {a.is_financial}")
    for k, (status, why) in a.snapshot.items():
        print(f"  {k:18s} [{status.upper():5s}] {why}")
    for label, (v, unit, status) in latest_numbers(a).items():
        print(f"    {label:22s} {fmt_value(v, unit, 2):>10s}  {status}")
    print("  Beneish note:", a.beneish.note or "ok", "| Altman note:", a.altman.note or "ok")
