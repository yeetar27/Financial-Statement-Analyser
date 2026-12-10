"""
summary.py - turns the calculated numbers into plain-English strengths and warning signs.

This is the "no AI needed" summary: simple if-statements on the results.
build_summary(analysis) -> (strengths, warnings)
  strengths: list of sentences
  warnings : list of (status, sentence)   status is 'red' or 'amber'
"""
from __future__ import annotations

import cashflow as cf
import quality
import ratios as rt
from utils import AMBER, GREEN, NA, RED, fmt_value, get

# ratio key -> (sentence if GREEN, sentence if RED). {v} is replaced by the value.
PHRASES = {
    "gross_margin":      ("Strong gross margin of {v}: the company keeps a good share of each sale after direct costs.",
                          "Thin gross margin of {v}: little is left after direct costs."),
    "net_margin":        ("Healthy net margin of {v}: a good slice of sales becomes profit.",
                          "Very thin net margin of {v}: the company keeps little profit from each sale."),
    "roe":               ("High return on equity ({v}): shareholders' money is earning well.",
                          "Low return on equity ({v}): shareholders' money is earning little."),
    "roa":               ("Good return on assets ({v}): the company uses what it owns productively.",
                          "Low return on assets ({v}): the company earns little from what it owns."),
    "current_ratio":     ("Comfortable liquidity: current ratio of {v} means short-term bills are well covered.",
                          "Tight liquidity: current ratio of {v} means short-term bills exceed short-term assets."),
    "debt_to_equity":    ("Conservative borrowing: debt-to-equity of {v}.",
                          "Heavy borrowing: debt-to-equity of {v}, so repayments could strain the company in a downturn."),
    "revenue_growth":    ("Sales are growing ({v} vs last year).",
                          "Sales are shrinking ({v} vs last year)."),
    "net_income_growth": ("Profit is growing ({v} vs last year).",
                          "Profit is falling ({v} vs last year)."),
}


def build_summary(a):
    strengths, warns = [], []
    fin, y = a.fin, a.year

    # --- basic red flags: losses and negative cash ---
    ni, cfo = get(fin, y, "net_income"), get(fin, y, "op_cash_flow")
    if ni is not None and ni < 0:
        warns.append((RED, "The company made a net loss in the latest year."))
    if cfo is not None and cfo < 0:
        warns.append((RED, "The core business burned cash (negative operating cash flow) in the latest year."))

    # --- the 8 ratios ---
    for key, spec in rt.RATIOS.items():
        m = a.ratios[key][y]
        if not m.ok:
            continue
        status = rt.rate_ratio(key, m.value)
        good, bad = PHRASES[key]
        text = lambda s: s.format(v=fmt_value(m.value, spec["unit"], 1))  # noqa: E731
        if status == GREEN:
            strengths.append(text(good))
        elif status == RED:
            warns.append((RED, text(bad)))

    # --- earnings quality ---
    cc, acc = a.cash_conv[y], a.accruals[y]
    if cc.ok and not a.is_financial:
        s = quality.rate_cash_conversion(cc.value)
        line = f"Cash conversion is {cc.value:.2f}x: for every $1 of reported profit, ${cc.value:.2f} of operating cash came in."
        if s == GREEN:
            strengths.append(line)
        elif s in (AMBER, RED):
            warns.append((s, line + " Profit is not fully turning into cash."))
    if acc.ok and not a.is_financial:
        s = quality.rate_accruals(acc.value)
        line = f"Accruals ratio is {acc.value * 100:.1f}% of average assets."
        if s == GREEN:
            strengths.append(line + " Very little of the profit is 'paper' profit.")
        elif s in (AMBER, RED):
            warns.append((s, line + " A larger share of profit comes from accounting entries than from cash."))
    for c in ([] if a.is_financial else a.checks):
        if c.status in (AMBER, RED):
            warns.append((c.status, f"{c.name} {c.detail}"))
        elif c.status == GREEN and c.key == "profit_cash_divergence":
            strengths.append("Profit and cash flow are moving in the same direction.")

    # --- free cash flow ---
    fcf_m, fm, fcv = a.fcf["fcf"][y], a.fcf["fcf_margin"][y], a.fcf["fcf_conversion"][y]
    if a.is_financial:
        pass  # cash-flow rules of thumb do not apply to banks and insurers
    elif fcf_m.ok and fcf_m.value < 0:
        warns.append((RED, "Free cash flow is negative: after capital spending the business used more cash than it made."))
    elif fm.ok and cf.rate_fcf_margin(fm.value) == GREEN:
        strengths.append(f"Strong free cash flow: {fmt_value(fm.value, 'pct')} of sales is left as spare cash after capex.")
    if not a.is_financial and fcv.ok and cf.rate_fcf_conversion(fcv.value) == RED and fcf_m.ok and fcf_m.value >= 0:
        warns.append((AMBER, f"Only {fmt_value(fcv.value, 'pct')} of profit turns into free cash flow after capex."))

    # --- model scores ---
    b = a.beneish
    if a.is_financial:
        warns.append((AMBER, "This looks like a bank/financial company: the Beneish and Altman models are NOT designed "
                             "for it, so ignore those two scores."))
    elif b.score is not None:
        if b.status == RED:
            warns.append((RED, f"Beneish M-score of {b.score:.2f} is above {quality.BENEISH_THRESHOLD}: the pattern "
                               "resembles past earnings manipulators (a statistical hint, not proof)."))
        elif b.status == AMBER:
            warns.append((AMBER, f"Beneish M-score of {b.score:.2f} is close to the {quality.BENEISH_THRESHOLD} cut-off."))
        else:
            strengths.append(f"Beneish M-score of {b.score:.2f} is comfortably below the manipulation cut-off.")
    p = a.piotroski
    if p.status == GREEN:
        strengths.append(f"Piotroski F-score of {p.score}/{p.available}: financial strength is solid and improving.")
    elif p.status == RED:
        warns.append((RED, f"Piotroski F-score of only {p.score}/{p.available}: most strength signals are going the wrong way."))
    z = a.altman
    if z.score is not None and not a.is_financial:
        if z.status == GREEN:
            strengths.append(f"Altman Z-score of {z.score:.2f} is in the 'safe' zone: low bankruptcy risk by this model.")
        elif z.status == AMBER:
            warns.append((AMBER, f"Altman Z-score of {z.score:.2f} is in the grey zone: not clearly safe."))
        else:
            warns.append((RED, f"Altman Z-score of {z.score:.2f} is in the distress zone: high bankruptcy risk by this model."))

    # red flags first
    warns.sort(key=lambda w: 0 if w[0] == RED else 1)
    return strengths, warns
