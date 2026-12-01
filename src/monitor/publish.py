import html
import json

import matplotlib

matplotlib.use("Agg")
import matplotlib.pyplot as plt
import numpy as np
import pandas as pd
import plotly.graph_objects as go
from plotly.io import to_html

from monitor.bubble import DESCRIPTIONS
from monitor.ledger import record
from monitor.sources import ROOT, TODAY

URL = "https://drimranbhatti.github.io/ai-market-cap-monitor/"
END = "Research only, not investment advice."
SITE = ROOT / "site"
STYLE = """*{box-sizing:border-box}body{margin:0;background:#f6f5f0;color:#172e36;font:16px/1.5 system-ui,sans-serif}main{max-width:1140px;margin:auto;padding:36px 5vw 70px}header{border-top:6px solid #155d60;padding-top:22px}h1,h2{font-family:Georgia,serif;font-weight:500;letter-spacing:-.03em}h1{font-size:clamp(38px,6vw,72px);line-height:1;margin:18px 0}h2{font-size:32px;margin:36px 0 12px}a{color:#0b6564}nav{display:flex;gap:20px;flex-wrap:wrap}.cards{display:grid;grid-template-columns:repeat(auto-fit,minmax(220px,1fr));gap:12px;margin:24px 0}.card,section{background:#fff;border:1px solid #d1dad6;padding:16px;border-radius:4px}.card strong{font-size:30px;display:block}.scroll{overflow:auto}table{border-collapse:collapse;width:100%;font-variant-numeric:tabular-nums}th,td{text-align:left;border-bottom:1px solid #dce1dd;padding:8px;white-space:nowrap}th{color:#335b5a}small{color:#566968}footer{margin-top:48px;border-top:1px solid #b3c3bc;padding-top:12px}.notice{border-left:4px solid #b66d2b;padding-left:12px}"""


def page(title, body):
    return f'<!doctype html><html lang="en"><head><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1"><title>{title}</title><style>{STYLE}</style></head><body><main><header><nav><a href="./">Market monitor</a><a href="methodology.html">Methodology</a><a href="report.html">Weekly report</a><a href="https://github.com/drimranbhatti/ai-market-cap-monitor">Source &amp; data</a></nav><h1>{title}</h1></header>{body}<footer>Dr. Muhammad Imran Bhatti, PhD (FCMA, FCPA) · {END}</footer></main></body></html>'


def table(d):
    return (
        '<div class="scroll">'
        + d.to_html(index=False, border=0, na_rep="—", float_format=lambda x: f"{x:,.3g}")
        + "</div>"
    )


def chart(fig):
    fig.update_layout(
        template="plotly_white",
        margin=dict(l=45, r=15, t=15, b=45),
        height=350,
        font=dict(family="Arial", color="#243942"),
    )
    return to_html(
        fig, include_plotlyjs=False, full_html=False, config={"displayModeBar": False, "responsive": True}
    )


def export():
    b = pd.read_parquet(ROOT / "data/factors/basket_weekly.parquet")
    preds = pd.read_parquet(ROOT / "data/forecasts/backtest.parquet")
    record(preds, b)
    board = pd.read_csv(ROOT / "data/forecasts/leaderboard.csv")
    risk = pd.read_csv(ROOT / "data/bubble_history.csv", index_col="date", parse_dates=True)
    status = json.loads((ROOT / "data/sources.json").read_text())
    last = b.iloc[-1]
    week = b.index[-1]
    ds = str(week.date())
    score = risk.iloc[-1]
    part = score.partial_score
    components = int(score.available_components)
    part_label = f"{part:.0f}/100" if np.isfinite(part) else "Unavailable"
    caps = board[board.target == "capitalization"].sort_values(["horizon", "vs_rw"])
    winners = caps.groupby("horizon", as_index=False).first()
    cap = last.cap / 1e12
    change = last.cap / b.cap.iloc[-2] - 1
    freshness = [k for k, v in status.items() if v["status"] != "ok"]
    summary = f"For the week ending {ds}, the filing-based capitalization estimate was ${cap:.2f} trillion across {int(last.observed)} eligible companies, a {change:+.1%} weekly change."
    if not np.isfinite(cap):
        summary = f"Basket capitalization is unavailable for {ds}. Current share and price coverage is {int(last.observed)} of {int(last.eligible)} eligible companies."
    drivers = score[list(DESCRIPTIONS)].dropna().nlargest(2)
    driver = ", ".join(f"{name.lower()} ({v:.0f}/100)" for name, v in drivers.items())
    risk_text = f"The partial bubble indicator was {part_label}, with {components} of seven components available. The highest readings were {driver}."
    lead = " ".join(
        f"At {r.horizon} weeks, {r.model} had {r.vs_rw:.3f} times the random walk’s mean absolute error over {r.n} matched forecasts. The 80% interval covered {r.coverage:.0%} of outcomes."
        for r in winners.itertuples()
    )
    compared = winners[winners.vs_rw < 1 - 1e-8]
    if compared.empty:
        lead += " No model beat the random walk on mean absolute error."
    caution = "The basket follows today’s selected companies back through time. Missing share counts remove entire forecast origins or outcomes. Historical scores are retrospective and the live track record begins with the first logged issue."
    stale = (
        f"Unavailable, cached or flagged feeds ({len(freshness)}): " + ", ".join(freshness) + "."
        if freshness
        else "All requested feeds in this run refreshed successfully."
    )
    cols = [k for k in b if "__" in k and not k.endswith("_iqr")]
    hist = b[cols].astype(float)
    mu = hist.shift(1).rolling(104, min_periods=26).mean()
    sigma = hist.shift(1).rolling(104, min_periods=26).std()
    z = (hist - mu) / sigma.where(sigma > 1e-7 * (1 + mu.abs()))
    moves = z.diff().iloc[-1].replace([np.inf, -np.inf], np.nan).dropna()
    names = moves.abs().nlargest(3).index
    movers = ", ".join(
        f"{k.split('__', 1)[-1].replace('_', ' ')} ({moves[k]:+.2f} standard deviations)" for k in names
    )
    first = preds[preds.target == "capitalization"].origin.min().date()
    report = f"# AI market-cap monitor · {ds}\n\n{summary}\n\n{risk_text}\n\n{lead}\n\nLargest standardized factor movements: {movers}.\n\n{caution} First eligible backtest origin: {first}.\n\n{stale}\n\n{END}\n"
    (ROOT / "reports" / (TODAY + ".md")).write_text(report)
    short = f"AI basket, {ds}: ${cap:.2f}T. Partial risk {part_label} ({components}/7 inputs). {len(freshness)} feeds flagged. {URL} {END}"
    linked = f"{summary}\n\n{lead}\n\n{risk_text} The indicator summarizes the inputs we could measure this week. It is a descriptive measure of conditions, and the score itself does not estimate the probability of a crash.\n\n{caution} Each week, the forecast log records the forecasts before their outcomes are known. This provides a separate record for evaluating future performance.\n\nThis run flagged {len(freshness)} source checks. Data availability and the component readings are shown on the dashboard. {URL}\n\n#MarketCapitalization #QuantitativeResearch #AI\n\n{END}"
    (ROOT / "posts" / (TODAY + ".json")).write_text(
        json.dumps(
            {
                "linkedin": linked,
                "chart": "site/weekly.png",
                "x": short,
                "bluesky": short,
                "threads": short,
                "instagram_facebook": f"{summary}\nPartial score {part_label} ({components}/7). {len(freshness)} feeds flagged.\n{END}",
            },
            indent=2,
        )
    )
    current = preds[
        (preds.origin == week) & (preds.target == "capitalization") & (preds.model == "Ensemble")
    ].sort_values("horizon")
    fig = go.Figure()
    fig.add_scatter(x=b.index[-104:], y=b.cap.tail(104) / 1e12, name="Observed", line=dict(color="#12655f"))
    for col, label, fill in [
        ("q90", "90th percentile", None),
        ("q10", "10th percentile", "tonexty"),
        ("q50", "Ensemble median", None),
    ]:
        fig.add_scatter(
            x=[week, *current.due], y=[cap, *(current[col] / 1e12)], name=label, fill=fill, line=dict(width=2)
        )
    fig.update_yaxes(title="USD trillions")
    plot, ax = plt.subplots(figsize=(9, 4.5))
    ax.plot(b.index[-104:], b.cap.tail(104) / 1e12, color="#166860")
    if len(current):
        ax.fill_between(
            current.due,
            (current.q10 / 1e12).to_numpy(),
            (current.q90 / 1e12).to_numpy(),
            color="#97bfb8",
            alpha=0.5,
        )
        ax.plot(current.due, current.q50 / 1e12, color="#335a74", label="Ensemble median")
        ax.legend()
    ax.set(title="AI basket capitalization · " + ds, ylabel="USD trillions")
    plot.tight_layout()
    plot.savefig(SITE / "weekly.png", dpi=150)
    plt.close(plot)
    gauge = go.Figure(
        go.Indicator(
            mode="gauge+number",
            value=part if np.isfinite(part) else None,
            gauge={"axis": {"range": [0, 100]}, "bar": {"color": "#29675e"}},
        )
    )
    histfig = go.Figure(go.Scatter(x=risk.index, y=risk.partial_score, name="Available-input score"))
    fam = z.iloc[-1].groupby(lambda k: k.split("__")[0]).median().dropna()
    heat = go.Figure(go.Heatmap(z=[fam.values], x=fam.index, y=["Family"], colorscale="RdBu", zmid=0))
    contribution_file = ROOT / "data/forecasts/contributions.csv"
    if contribution_file.exists():
        impacts = pd.read_csv(contribution_file)
        impacts = (
            impacts[impacts.model.eq("XGBoost TreeSHAP")].groupby("family").log_return_contribution.sum()
        )
        if not impacts.empty:
            heat = go.Figure(
                go.Bar(
                    x=impacts.index,
                    y=impacts.values,
                    marker_color=["#a04437" if value < 0 else "#236e60" for value in impacts],
                )
            )
            heat.update_layout(yaxis_title="Contribution to forecast log return")
    denom = last.get("K__BOGZ1LM883164115Q", np.nan) * 1e6
    share = f"{last.cap / denom:.1%}" if np.isfinite(denom) else "Unavailable"
    rendered = (
        '<script src="plotly.min.js"></script>'
        + f'<p>Week ending {ds} · Retrieved {TODAY}</p><div class="cards"><div class="card">Basket capitalization<strong>${cap:.2f}T</strong></div><div class="card">Share of US equity value<strong>{share}</strong></div><div class="card">Partial bubble score<strong>{part_label}</strong></div></div><p class="notice">{components} of 7 risk components available. {len(freshness)} feed checks flagged. See source status below.</p>'
    )
    rendered += (
        "<h2>Capitalization outlook</h2>"
        + chart(fig)
        + "<h2>Forecast leaderboard</h2><p>Errors are compared on matched origins. A ratio below one beats the random walk.</p>"
        + table(caps[["horizon", "model", "n", "vs_rw", "coverage", "dm_p"]])
    )
    rendered += (
        "<h2>Bubble indicators</h2>"
        + chart(gauge)
        + table(
            pd.DataFrame([{"Component": k, "Score": score[k], "Meaning": v} for k, v in DESCRIPTIONS.items()])
        )
        + chart(histfig)
    )
    rendered += (
        "<h2>Factor heatmap</h2><p>Median trailing standardized reading within each available family.</p>"
        + chart(heat)
    )
    rendered += "<h2>Source status</h2>" + table(
        pd.DataFrame.from_dict(status, orient="index").rename_axis("source").reset_index()
    )
    (SITE / "index.html").write_text(page("AI market-cap monitor", rendered))
    (SITE / "report.html").write_text(
        page("Weekly report", "".join("<p>" + html.escape(p) + "</p>" for p in report.split("\n\n")[1:]))
    )
    method = "The Friday close is multiplied by the most recently reported share count available by the forecast origin. ADR ratios and splits are reconciled. A missing eligible constituent makes the basket target unavailable. The US denominator is the latest released quarterly domestic public-equity liability from Federal Reserve Financial Accounts, in millions of dollars. Foreign issuers in the basket also contribute to the numerator."
    (SITE / "methodology.html").write_text(
        page(
            "Methodology",
            f"<p>{method}</p><p>{caution}</p><p>Horizons are calendar weeks. Direct log-return regressions train only on matured outcomes. The ensemble weights recent outperformers by inverse matched USD error. Quantiles use past residuals or the forest leaf distribution. Coverage and overlapping-horizon HAC test results accompany the error ratio.</p><p>{risk_text}</p>",
        )
    )
    from plotly.offline import get_plotlyjs

    (SITE / "plotly.min.js").write_text(get_plotlyjs())
    for key, value in [("bubble", part_label + " partial"), ("best", str(winners.iloc[0].model) + " (4w)")]:
        (SITE / (key + ".json")).write_text(
            json.dumps({"schemaVersion": 1, "label": key, "message": value, "color": "17665f"})
        )
