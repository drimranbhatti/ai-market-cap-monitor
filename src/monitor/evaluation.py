import numpy as np
import pandas as pd
from scipy.stats import norm


def leaderboard(scored):
    rows = []
    for (target, h), group in scored.groupby(["target", "horizon"]):
        baseline = group[group.model == "RandomWalk"].set_index("origin")
        for model, block in group.groupby("model"):
            b = (
                block.set_index("origin")
                .join(baseline.point.rename("rw"), how="inner")
                .dropna(subset=["actual", "point", "rw"])
            )
            if b.empty:
                continue
            error = b.actual - b.point
            walk = b.actual - b.rw
            delta = error.abs() - walk.abs()
            # HAC on calendar weeks. Missing origins do not shorten the forecast horizon.
            d = delta - delta.mean()
            d.index = pd.to_datetime(d.index)
            d = d.asfreq("W-FRI")
            variance = (d * d).sum() + 2 * sum((1 - k / h) * (d * d.shift(k)).sum() for k in range(1, h))
            se = np.sqrt(max(0, variance)) / len(delta)
            losses = [
                np.maximum(q * (b.actual - b[c]), (q - 1) * (b.actual - b[c])).mean()
                for q, c in [(0.1, "q10"), (0.5, "q50"), (0.9, "q90")]
            ]
            rows.append(
                dict(
                    target=target,
                    horizon=h,
                    model=model,
                    n=len(b),
                    mae=error.abs().mean(),
                    rmse=np.sqrt((error**2).mean()),
                    mase=(error.abs() / b.scale.replace(0, np.nan)).mean(),
                    vs_rw=error.abs().sum() / walk.abs().sum() if walk.abs().sum() else np.nan,
                    direction=(np.sign(b.point - b.base) == np.sign(b.actual - b.base)).mean(),
                    pinball=np.mean(losses),
                    coverage=b.actual.between(b.q10, b.q90).mean(),
                    dm_p=2 * norm.sf(abs(delta.mean() / se)) if se > 0 else np.nan,
                )
            )
    return pd.DataFrame(rows)
