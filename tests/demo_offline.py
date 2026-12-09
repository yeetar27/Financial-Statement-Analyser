"""Run the real app with FAKE data (no internet):  streamlit run tests/demo_offline.py
Tickers that work: AAPL, D05.SI, WEAK, SPARSE."""
import os, sys
HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.join(HERE, ".."))
sys.path.insert(0, HERE)
import fixtures
fixtures.install()
exec(compile(open(os.path.join(HERE, "..", "app.py"), encoding="utf-8").read(), "app.py", "exec"))
