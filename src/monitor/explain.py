import numpy as np
import pandas as pd

from models.core import Regression, XGBoost
from models.neural import LSTM
from monitor.sources import ROOT


def attribute(model, fold, names, point):
    groups = np.array([name.split("__")[0] if "__" in name else "Price history" for name in names])
    if isinstance(model, XGBoost):
        import xgboost as xgb

        values = model.est.get_booster().predict(xgb.DMatrix(fold.now[None, :]), pred_contribs=True)[0]
        result = {k: float(values[:-1][groups == k].sum()) for k in np.unique(groups)}
        result["Intercept"] = float(values[-1])
        return result
    if not isinstance(model, (Regression, LSTM)):
        return {"Time series": float(point)}
    original = fold.now.copy()
    result = {}
    families = np.unique(groups)
    for order in (families, families[::-1]):
        fold.now = np.zeros_like(original)
        previous = model.predict()
        result["Intercept"] = result.get("Intercept", 0) + previous / 2
        for family in order:
            fold.now[groups == family] = original[groups == family]
            value = model.predict()
            result[family] = result.get(family, 0) + (value - previous) / 2
            previous = value
    fold.now = original
    return result


def ablation(b, p, full):
    from monitor.backtest import run_backtest

    folder = ROOT / "data/forecasts"
    day = b.index.max()
    path = folder / f"ablation-{day:%Y-%m}.csv"
    if path.exists():
        return
    start = day - pd.Timedelta(weeks=104)
    ref = full[
        (full.target == "capitalization")
        & (full.model == "Ensemble")
        & (full.due > day - pd.Timedelta(weeks=26))
        & (full.due <= day)
    ].dropna(subset=["actual"])
    rows = []
    for family in "ABCDEFGHIJKLM":
        candidates = [k for k in b if k.startswith(family + "__")]
        if not candidates or not b[candidates].notna().any().any():
            for h in [4, 13, 26]:
                rows.append(dict(family=family, horizon=h, n=0, status="no eligible historical inputs"))
            continue
        reduced = run_backtest(b, p, exclude=family, start=start)
        red = reduced[reduced.model.eq("Ensemble")]
        pair = ref.merge(
            red[["horizon", "origin", "point"]], on=["horizon", "origin"], suffixes=("", "_without")
        )
        for h, g in pair.groupby("horizon"):
            with_mae = (g.actual - g.point).abs().mean()
            without_mae = (g.actual - g.point_without).abs().mean()
            rows.append(
                dict(
                    family=family,
                    horizon=h,
                    n=len(g),
                    mae_full=with_mae,
                    mae_without=without_mae,
                    increase_pct=100 * (without_mae / with_mae - 1),
                    status="matched refits",
                )
            )
    pd.DataFrame(rows).to_csv(path, index=False)
