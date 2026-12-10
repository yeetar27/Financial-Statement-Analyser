"""
tests/test_offline.py - checks the calculations and the whole UI WITHOUT internet.

Run:   python tests/test_offline.py      (or: pytest tests)
For a test against REAL Yahoo data, run:  python tests/live_check.py AAPL D05.SI
"""
import os
import sys

sys.path.insert(0, os.path.join(os.path.dirname(__file__), ".."))
sys.path.insert(0, os.path.dirname(__file__))

import fixtures  # noqa: E402

fixtures.install()

from analysis import analyse, latest_numbers  # noqa: E402
from utils import AMBER, GREEN, NA, RED  # noqa: E402


def test_aapl_like():
    a = analyse("AAPL")
    assert a.error is None
    assert list(a.fin.index) == [2021, 2022, 2023, 2024]          # empty extra year dropped
    y = a.year
    assert abs(a.ratios["gross_margin"][y].value - 180683 / 391035) < 1e-9
    assert abs(a.cash_conv[y].value - 118254 / 93736) < 1e-9
    assert a.accruals[y].ok and a.accruals[y].value < 0           # cash > profit -> negative accruals
    assert a.beneish.score is not None and a.beneish.score < -1.78
    assert a.beneish.status in (GREEN, AMBER)
    assert a.piotroski.available == 9
    assert a.altman.score is not None
    assert set(a.snapshot) == {"Earnings quality", "Manipulation risk", "Financial health"}
    assert a.snapshot["Earnings quality"][0] in (GREEN, AMBER)   # fixture has receivables +13% vs sales +2% -> amber is correct
    assert latest_numbers(a)["Piotroski F-score"][0] is not None
    print("AAPL-like  : M-score %.2f | Piotroski %d/9 | Altman %.2f (%s) | badges %s" % (
        a.beneish.score, a.piotroski.score, a.altman.score, a.altman.zone,
        {k: v[0] for k, v in a.snapshot.items()}))


def test_bank_na_handling():
    a = analyse("D05.SI")
    assert a.error is None and a.is_financial
    y = a.year
    gm = a.ratios["gross_margin"][y]
    assert not gm.ok and "gross profit" in gm.note.lower()        # says WHICH input is missing
    assert not a.ratios["current_ratio"][y].ok
    assert a.beneish.score is None and a.beneish.note              # needs gross profit etc.
    assert a.snapshot["Manipulation risk"][0] == NA
    assert a.altman.score is None
    assert any("bank" in w[1].lower() for w in a.warnings)
    assert a.snapshot["Earnings quality"][0] == NA                 # cash tests do not suit banks
    from analysis import latest_numbers
    ln = latest_numbers(a)
    assert all(ln[k][2] == NA for k in ("Cash conversion", "Accruals ratio", "FCF margin", "FCF conversion"))
    print("DBS-like   : N/A handled | gross margin note: %s" % gm.note)
    print("             badges %s" % {k: v[0] for k, v in a.snapshot.items()})


def test_bank_with_full_data():
    a = analyse("FINFULL")
    assert a.is_financial and a.snapshot["Earnings quality"][0] == NA
    assert not any("cash conversion" in w[1].lower() or "free cash flow" in w[1].lower() for w in a.warnings + [(0, s) for s in []])


def test_weak_quality_company():
    a = analyse("WEAK")
    assert a.error is None
    assert a.beneish.score is not None and a.beneish.score > -1.78, a.beneish.score
    assert a.beneish.status == RED
    checks = {c.key: c.status for c in a.checks}
    assert checks["receivables_check"] == RED
    assert checks["inventory_check"] == RED
    assert checks["profit_cash_divergence"] == RED
    assert a.snapshot["Earnings quality"][0] == RED
    assert a.snapshot["Manipulation risk"][0] == RED
    assert any(s == RED for s, _ in a.warnings)
    print("WEAK       : M-score %.2f | badges %s" % (a.beneish.score, {k: v[0] for k, v in a.snapshot.items()}))


def test_invalid_and_network():
    bad = analyse("XXXXINVALID")
    assert bad.error and "No financial statements" in bad.error
    fmt = analyse("!!!")
    assert fmt.error and "doesn't look like a ticker" in fmt.error
    net = analyse("NETFAIL")
    assert net.error and "Could not reach" in net.error
    blank = analyse("")
    assert blank.error
    print("Invalid    : ->", bad.error[:60], "...")


def test_sparse_never_crashes():
    a = analyse("SPARSE")
    assert a.error is None
    assert a.beneish.score is None
    assert a.piotroski.available < 9
    assert not a.altman.score
    latest_numbers(a)
    print("Sparse     : no crash | Piotroski tests available %d/9" % a.piotroski.available)


def test_company_details_blocked():
    """Yahoo refuses company details (what happened on Streamlit Cloud): statements must still work."""
    a = analyse("NOINFO")
    assert a.error is None and a.data.info_missing
    assert a.data.name == "NOINFO" and a.data.sector == "N/A"
    assert a.piotroski.available == 9 and a.beneish.score is not None
    assert a.altman.score is None and "market cap" in a.altman.note.lower()   # skipped, with a reason
    assert not a.is_financial
    bank = analyse("D05.SI")
    import data as _d
    from analysis import Analysis, analyse_data
    from data import CompanyData
    nb = analyse_data(CompanyData("D05.SI", {}, _d._clean_statement(fixtures.DBS["income"]),
                                  _d._clean_statement(fixtures.DBS["balance"]), _d._clean_statement(fixtures.DBS["cashflow"])))
    assert nb.is_financial                                                   # bank guessed from the statements
    print("No details : statements still work; Altman skipped; bank detected without sector")


def test_dupont_fcf():
    a = analyse("AAPL")
    y = a.year
    d = a.dupont[y]
    assert abs(d["roe"].value - a.ratios["roe"][y].value) < 1e-9          # DuPont product == ROE
    assert abs(a.fcf["fcf"][y].value / 1e6 - (118254 - 9447)) < 1e-6       # FCF = CFO - capex
    assert a.fcf["fcf_margin"][y].ok and a.fcf["fcf_conversion"][y].ok
    from ratios import dupont_insight
    txt = dupont_insight(a.fin)
    assert "ROE went from" in txt
    w = analyse("WEAK")
    assert w.fcf["fcf"][w.year].value < 0                                  # negative FCF is flagged
    assert any("Free cash flow is negative" in t for _, t in w.warnings)
    bank = analyse("D05.SI")
    assert not bank.fcf["fcf"][bank.year].ok and "capital expenditure" in bank.fcf["fcf"][bank.year].note
    assert not bank.dupont[bank.year]["roe"].ok or bank.dupont[bank.year]["roe"].value > 0
    print("DuPont/FCF : ok | AAPL insight: " + txt[:110] + "...")


def test_quarterly_ttm():
    import quarterly
    from data import fetch_quarterly
    q = quarterly.analyse_quarterly(fetch_quarterly("AAPL"))
    assert not q.error and len(q.table) == 5
    ttm_rev = q.flows["revenue"].value / 1e6
    assert abs(ttm_rev - (90753 + 85777 + 94930 + 124300)) < 1e-6          # latest 4 quarters only
    assert abs(q.yoy["Revenue"].value - (124300 / 119575 - 1)) < 1e-9
    assert q.ttm["Cash conversion (TTM)"][0].ok
    w = quarterly.analyse_quarterly(fetch_quarterly("WEAK"))
    assert w.ttm["Cash conversion (TTM)"][0].ok and w.ttm["Cash conversion (TTM)"][0].value < 0
    for t in ("D05.SI", "SPARSE", "XXXXINVALID"):                          # no quarterly data -> friendly error
        r = quarterly.analyse_quarterly(fetch_quarterly(t))
        assert r.error
    print("Quarterly  : TTM revenue %.0f m | yoy revenue %.1f%% | no-data cases give friendly errors" % (
        ttm_rev, q.yoy["Revenue"].value * 100))


def test_peers():
    import peers
    a = analyse("AAPL")
    table, used, problems = peers.compare_to_peers(a, ["WEAK", "D05.SI", "NOPE", "AAPL"])
    assert set(used) == {"WEAK", "D05.SI"} and len(problems) == 1           # self excluded, bad ticker reported
    row = table[table.label == "Net margin"].iloc[0]
    wk, dbs = analyse("WEAK"), analyse("D05.SI")
    expect = sorted([wk.ratios["net_margin"][wk.year].value, dbs.ratios["net_margin"][dbs.year].value])
    assert abs(row["median"] - sum(expect) / 2) < 1e-9
    assert row["verdict"][0] == RED   # AAPL-like 24% net margin < median of (WEAK 9%, DBS-like 51%) = 30%
    assert peers.suggest_peers({"sector": "Technology"}, "AAPL")[:1] and "AAPL" not in peers.suggest_peers({"sector": "Technology"}, "AAPL")
    assert any(t.endswith(".SI") for t in peers.suggest_peers({"industry": "Banks - Diversified"}, "D05.SI"))
    assert peers.verdict("Debt-to-equity", 0.5, 1.0)[0] == GREEN             # lower is better
    print("Peers      : median/verdict ok | problems reported:", problems)


# ------------------------------------------------------------------ UI test
ROOT = os.path.abspath(os.path.join(os.path.dirname(__file__), ".."))
PAGE_FUNCS = ["home", "overview", "statements", "ratios", "dupont", "trust", "health", "redflags", "ai", "cashflow",
              "quarterly", "two", "peers", "side", "glossary", "method", "about"]


def _run_page(ticker, func):
    """Draw one page function on fake data, exactly as the navigation bar would."""
    from streamlit.testing.v1 import AppTest
    code = (f"import sys\nsys.path[:0] = [{ROOT!r}, {os.path.join(ROOT, 'tests')!r}]\n"
            "import fixtures\nfixtures.install()\nimport streamlit as st, components as ui, views\n"
            f"ui.inject_css()\nst.session_state['ticker'] = {ticker!r}\nviews.{func}()\n")
    at = AppTest.from_string(code, default_timeout=90)
    at.run()
    return at


def test_ui_all_pages():
    for t in ["AAPL", "D05.SI", "WEAK", "SPARSE", "NOINFO", "FINFULL"]:
        for fn in PAGE_FUNCS:
            at = _run_page(t, fn)
            assert not at.exception, (t, fn, [e.value for e in at.exception])
            errs = [e.value for e in at.error]
            assert not any("unexpected problem" in e for e in errs), (t, fn, errs)
        print(f"UI {t:8s}: {len(PAGE_FUNCS)} pages ok")
    at = _run_page("XXXXINVALID", "overview")
    assert not at.exception and any("No financial statements" in e.value for e in at.error)
    print("UI invalid ticker: friendly error ok")


def test_ai_page():
    import ai_summary
    old_post, old_key = ai_summary.requests.post, os.environ.get("OPENROUTER_API_KEY")
    try:
        os.environ.pop("OPENROUTER_API_KEY", None)
        at = _run_page("AAPL", "ai")
        assert not at.exception and any("not switched on" in i.value for i in at.info)   # no key: friendly, no setup notes
        os.environ["OPENROUTER_API_KEY"] = "test-key"

        class R:
            status_code = 200
            def json(self): return {"choices": [{"message": {"content": "Plain summary."}}]}
        ai_summary.requests.post = lambda *a, **k: R()
        at = _run_page("AAPL", "ai")
        next(b for b in at.button if "AI Summary" in b.label).click().run()
        assert not at.exception and any("Plain summary." in m.value for m in at.markdown)
    finally:
        ai_summary.requests.post = old_post
        os.environ.pop("OPENROUTER_API_KEY", None)
        if old_key: os.environ["OPENROUTER_API_KEY"] = old_key


def test_ai_failures_never_crash():
    import ai_summary
    from analysis import analyse
    a = analyse("AAPL")
    old_post, old_key = ai_summary.requests.post, os.environ.get("OPENROUTER_API_KEY")
    os.environ["OPENROUTER_API_KEY"] = "test-key"
    try:
        def fake(status, body):
            class R:
                status_code, text = status, "x"
                def json(self): return body
            return lambda *a_, **k: R()
        for status, body, word in [(200, {"choices": [{"message": {"content": None}}]}, "empty"),
                                   (200, {"nonsense": True}, "empty"), (429, {}, "busy"), (402, {}, "credit"),
                                   (401, {}, "rejected"), (404, {}, "model")]:
            ai_summary.requests.post = fake(status, body)
            ok, text = ai_summary.generate_summary(a)
            assert not ok and word in text.lower(), (status, text)
        ai_summary.requests.post = fake(200, {"choices": [{"message": {"content": [{"type": "text", "text": "Fine."}]}}]})
        assert ai_summary.generate_summary(a) == (True, "Fine.")
    finally:
        ai_summary.requests.post = old_post
        os.environ.pop("OPENROUTER_API_KEY", None)
        if old_key: os.environ["OPENROUTER_API_KEY"] = old_key


def test_app_router_starts():
    from streamlit.testing.v1 import AppTest
    at = AppTest.from_file(os.path.join(ROOT, "app.py"), default_timeout=60)
    at.run()
    assert not at.exception, [e.value for e in at.exception]
    print("UI router: app.py starts")


if __name__ == "__main__":
    for name, fn in list(globals().items()):
        if name.startswith("test_"):
            fn()
    print("\nALL OFFLINE TESTS PASSED")
