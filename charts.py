"""
charts.py - all Plotly charts in one place.

Colour rules (so the dashboard stays consistent):
  * Violet / cyan  = neutral data series
  * Green / amber / red = ONLY used to mean good / caution / bad
"""
from __future__ import annotations


import plotly.graph_objects as go
from plotly.subplots import make_subplots

from utils import AMBER, GREEN, NA, RED, is_missing, title_case

NAVY, LIGHT_BLUE, GREY = "#0F766E", "#64748B", "#94A3B8"  # neutral series: violet / cyan (names kept for old code)
STATUS_COLOR = {GREEN: "#16A34A", AMBER: "#D97706", RED: "#DC2626", NA: GREY}


def _base(fig, height=300, title=None):
    fig.update_layout(template="plotly_white", height=height, paper_bgcolor="rgba(0,0,0,0)", plot_bgcolor="rgba(0,0,0,0)", margin=dict(l=10, r=30, t=80 if title else 70, b=10),
                      title=dict(text=title, font=dict(size=14), y=0.97, yanchor="top") if title else None,
                      legend=dict(orientation="h", y=1.0 if title else 1.14, yanchor="bottom", x=0), font=dict(family="Segoe UI, Arial, Helvetica, sans-serif", color="#0F172A", size=14))
    if not title and len(fig.data) <= 1 and not fig.layout.annotations:
        fig.update_layout(margin=dict(l=10, r=10, t=20, b=10), showlegend=False)
    fig.update_xaxes(gridcolor="#E2E8F0", showgrid=False, linecolor="#CBD5E1")
    fig.update_yaxes(gridcolor="#E2E8F0", hoverformat=",.6~g")
    # Readable hover boxes: white box, teal border, dark text
    fig.update_layout(hovermode="x unified", hoverlabel=dict(bgcolor="#FFFFFF", bordercolor="#0F766E", namelength=-1,
                                                              font=dict(color="#0F172A", size=15)))
    # Professional capitalisation for every chart title, legend entry, subplot title and axis title
    if fig.layout.title and fig.layout.title.text:
        fig.layout.title.text = title_case(fig.layout.title.text)
    for tr in fig.data:
        if tr.name:
            tr.name = title_case(tr.name)
    for an in fig.layout.annotations:  # subplot titles are annotations anchored to the paper
        if an.text and an.yref == "paper":
            an.text = title_case(an.text)
    for key in fig.layout:
        if key.startswith(("xaxis", "yaxis")) and fig.layout[key].title and fig.layout[key].title.text:
            fig.layout[key].title.text = title_case(fig.layout[key].title.text)
    return fig


def trend_line(years, values, unit="num", title=None, height=220):
    """Small line chart of one ratio across years. Returns None if there is nothing to plot."""
    pts = [(str(y), v) for y, v in zip(years, values) if not is_missing(v)]
    if not pts:
        return None
    x, v = zip(*pts)
    scale = 100 if unit == "pct" else 1
    suffix = "%" if unit == "pct" else "x" if unit == "x" else ""
    fig = go.Figure(go.Scatter(x=list(x), y=[i * scale for i in v], mode="lines+markers",
                               line=dict(color=NAVY, width=3), marker=dict(size=8),
                               hovertemplate="%{x}: %{y:,.2f}" + suffix + "<extra></extra>"))
    fig.update_xaxes(type="category")
    fig.update_yaxes(ticksuffix=suffix, zeroline=True, zerolinecolor="#475569")
    return _base(fig, height, title)


def ni_vs_cfo(years, net_income, op_cash_flow, currency=""):
    """
    Top: net income vs operating cash flow (bars, in millions).
    Bottom: the GAP (net income - cash flow). Red = profit is bigger than cash, green = cash >= profit.
    """
    x = [str(y) for y in years]
    ni = [None if is_missing(v) else v / 1e6 for v in net_income]
    cf = [None if is_missing(v) else v / 1e6 for v in op_cash_flow]
    gap = [None if a is None or b is None else a - b for a, b in zip(ni, cf)]
    fig = make_subplots(rows=2, cols=1, shared_xaxes=True, row_heights=[0.65, 0.35], vertical_spacing=0.08,
                        subplot_titles=("Net income vs operating cash flow", "The gap: profit minus cash"))
    fig.add_bar(x=x, y=ni, name="Net income", marker_color=NAVY, row=1, col=1)
    fig.add_bar(x=x, y=cf, name="Operating cash flow", marker_color=LIGHT_BLUE, row=1, col=1)
    colors = [STATUS_COLOR[NA] if g is None else STATUS_COLOR[RED] if g > 0 else STATUS_COLOR[GREEN] for g in gap]
    fig.add_bar(x=x, y=gap, name="Gap (profit − cash)", marker_color=colors, row=2, col=1,
                text=[("" if g is None else f"{g:,.0f}") for g in gap], textposition="outside")
    fig.update_yaxes(title_text=f"{currency} millions".strip(), row=1, col=1)
    fig.update_yaxes(title_text="Gap", row=2, col=1, zeroline=True, zerolinecolor="#475569")
    fig.update_xaxes(type="category")
    fig.update_layout(barmode="group")
    return _base(fig, 520)


def mscore_history(history: dict, threshold: float):
    """Bar chart of the Beneish M-score per year with the -1.78 line."""
    if not history:
        return None
    x = [str(y) for y in history]
    colors = [STATUS_COLOR[RED] if s > threshold else STATUS_COLOR[GREEN] for s in history.values()]
    fig = go.Figure(go.Bar(x=x, y=list(history.values()), marker_color=colors,
                           text=[f"{s:.2f}" for s in history.values()], textposition="outside"))
    fig.add_hline(y=threshold, line_dash="dash", line_color="#475569",
                  annotation_text=f"Cut-off {threshold}", annotation_position="top left")
    fig.update_xaxes(type="category")
    fig.update_yaxes(title_text="M-score")
    return _base(fig, 280, "M-score by year (above the dashed line = warning)")


def altman_gauge(score, safe=2.99, distress=1.81):
    """Horizontal strip showing the distress / grey / safe zones with the company's score marked."""
    top = max(4.0, (score or 0) + 0.8)
    low = min(0.0, (score or 0) - 0.5)
    fig = go.Figure()
    for x0, x1, color in ((low, distress, STATUS_COLOR[RED]), (distress, safe, STATUS_COLOR[AMBER]),
                          (safe, top, STATUS_COLOR[GREEN])):
        fig.add_shape(type="rect", x0=x0, x1=x1, y0=0, y1=1, fillcolor=color, opacity=0.35, line_width=0)
    fig.add_vline(x=score, line_width=4, line_color="#FFFFFF", annotation_text=f"Z = {score:.2f}",
                  annotation_position="top")
    for xm, label in (((low + distress) / 2, "Distress"), ((distress + safe) / 2, "Grey"), ((safe + top) / 2, "Safe")):
        fig.add_annotation(x=xm, y=0.5, text=label, showarrow=False, font=dict(size=13))
    fig.update_yaxes(visible=False, range=[0, 1])
    fig.update_xaxes(range=[low, top])
    return _base(fig, 130)


def compare_bar(tickers, values, statuses, texts, title):
    """One bar per ticker. Bar colour = status; label = formatted value."""
    ys = [0 if is_missing(v) else v for v in values]
    colors = [STATUS_COLOR.get(s, GREY) for s in statuses]
    fig = go.Figure(go.Bar(x=tickers, y=ys, marker_color=colors, text=texts, textposition="outside",
                           hovertemplate="%{x}: %{text}<extra></extra>"))
    fig.update_xaxes(type="category")
    return _base(fig, 340, title)


def fcf_chart(years, cfo, capex, fcf, currency=""):
    """Bars: operating cash flow, capex (shown positive = money spent) and free cash flow, in millions."""
    x = [str(y) for y in years]
    m = lambda vals: [None if is_missing(v) else v / 1e6 for v in vals]  # noqa: E731
    fig = go.Figure()
    fig.add_bar(x=x, y=m(cfo), name="Operating cash flow", marker_color=NAVY)
    fig.add_bar(x=x, y=[None if is_missing(v) else abs(v) / 1e6 for v in capex], name="Capex (spent)", marker_color=LIGHT_BLUE)
    colors = [STATUS_COLOR[NA] if is_missing(v) else STATUS_COLOR[GREEN] if v >= 0 else STATUS_COLOR[RED] for v in fcf]
    fig.add_bar(x=x, y=m(fcf), name="Free cash flow", marker_color=colors)
    fig.update_xaxes(type="category")
    fig.update_yaxes(title_text=f"{currency} millions".strip(), zeroline=True, zerolinecolor="#475569")
    fig.update_layout(barmode="group")
    return _base(fig, 380, "Where the cash goes: operating cash flow, capex and what is left")


def quarterly_bars(table, currency=""):
    """Two charts' worth of data in one: revenue bars, and net income vs operating cash flow bars."""
    x = [d.strftime("%Y-%m-%d") for d in table.index]
    mm = lambda col: [None if is_missing(v) else v / 1e6 for v in table[col]]  # noqa: E731
    fig = make_subplots(rows=2, cols=1, shared_xaxes=True, vertical_spacing=0.12,
                        subplot_titles=("Revenue by quarter", "Net income vs operating cash flow by quarter"))
    fig.add_bar(x=x, y=mm("revenue"), name="Revenue", marker_color=NAVY, row=1, col=1)
    fig.add_bar(x=x, y=mm("net_income"), name="Net income", marker_color=NAVY, row=2, col=1)
    fig.add_bar(x=x, y=mm("op_cash_flow"), name="Operating cash flow", marker_color=LIGHT_BLUE, row=2, col=1)
    fig.update_xaxes(type="category")
    fig.update_yaxes(title_text=f"{currency} m".strip())
    fig.update_layout(barmode="group")
    return _base(fig, 560)


def peer_bars(labels, company, median_vals, name):
    """Company vs peer median for several percentage-type metrics."""
    fig = go.Figure()
    fig.add_bar(x=labels, y=company, name=name, marker_color=NAVY)
    fig.add_bar(x=labels, y=median_vals, name="Peer median", marker_color=LIGHT_BLUE)
    fig.update_yaxes(ticksuffix="%", zeroline=True, zerolinecolor="#475569")
    fig.update_layout(barmode="group")
    return _base(fig, 360, "Company vs peer median (%)")


def head_to_head(labels, a_vals, b_vals, name_a, name_b, title="Head to head (%)"):
    """Two companies side by side on several percentage-type metrics."""
    fig = go.Figure()
    fig.add_bar(x=labels, y=a_vals, name=name_a, marker_color=NAVY)
    fig.add_bar(x=labels, y=b_vals, name=name_b, marker_color=LIGHT_BLUE)
    fig.update_yaxes(ticksuffix="%", zeroline=True, zerolinecolor="#475569")
    fig.update_layout(barmode="group")
    return _base(fig, 360, title)
