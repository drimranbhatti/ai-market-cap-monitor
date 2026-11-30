import numpy as np
import pandas as pd
import pytest

from models.core import (
    ARIMA,
    ETS,
    Drift,
    ElasticNetModel,
    Fold,
    GradientBoosting,
    QuantileForest,
    RandomWalk,
    SeasonalNaive,
)
from monitor.backtest import run_backtest
from monitor.evaluation import leaderboard
from monitor.filings import selection
from monitor.ledger import append_new
from monitor.panel import validate
from monitor.shares import normalize


def test_publication_lag_restatement_and_expiry():
    dates = pd.date_range("2024-03-29", periods=26, freq="W-FRI")
    rows = [
        dict(end="2024-03-31", filed="2024-04-20", form="10-Q", val=2),
        dict(end="2024-03-31", filed="2024-06-05", form="10-Q", val=9),
    ]
    first, known = selection(rows[:1], dates)
    with_revision, _ = selection(rows, dates)
    pd.testing.assert_series_equal(first.loc[:"2024-05-31"], with_revision.loc[:"2024-05-31"])
    assert first.loc["2024-05-10":"2024-05-17"].isna().tolist() == [True, False]
    assert (known.dropna().index >= known.dropna()).all()
    assert pd.isna(first.iloc[-1])


def test_split_basis_is_applied_once():
    splits = pd.Series([20], index=pd.to_datetime(["2022-07-18"]))
    facts = [
        dict(end="2022-03-31", filed="2022-04-28", val=600),
        dict(end="2022-06-30", filed="2022-07-28", val=12000),
    ]
    assert [r["val"] for r in normalize(facts, splits, 1)] == [12000, 12000]


def test_future_dated_panel_rejected():
    d = pd.DataFrame(
        {
            "date": [pd.Timestamp("2024-01-05")],
            "ticker": ["A"],
            "cap": [1],
            "available_at": [pd.Timestamp("2024-01-06")],
        }
    )
    with pytest.raises(ValueError):
        validate(d)


@pytest.mark.parametrize(
    "cls", [RandomWalk, Drift, SeasonalNaive, ETS, ARIMA, ElasticNetModel, GradientBoosting, QuantileForest]
)
def test_model_contract(cls):
    rng = np.random.default_rng(42)
    f = Fold(
        rng.normal(0, 0.01, 128).cumsum(), rng.normal(size=(80, 8)), rng.normal(0, 0.03, 80), np.zeros(8), 4
    )
    assert np.isfinite(cls().fit(f).predict())


def fixture():
    rng = np.random.default_rng(42)
    dates = pd.date_range("2014-01-03", periods=120, freq="W-FRI")
    b = pd.DataFrame({"cap": np.exp(rng.normal(0, 0.01, len(dates)).cumsum())}, index=dates)
    p = pd.DataFrame(
        {
            "date": dates,
            "ticker": "a",
            "A__momentum_13w": rng.normal(size=len(dates)),
            "B__price_sales": 1,
            "D__ccc_change": 2,
        }
    )
    return b, p


def test_future_perturbations_leave_issued_forecasts_identical():
    b, p = fixture()
    cutoff = b.index[-21]
    first = run_backtest(b, p, [RandomWalk, ElasticNetModel])
    b.loc[b.index > cutoff, "cap"] *= 20
    p.loc[p.date > cutoff, "A__momentum_13w"] += 1000
    second = run_backtest(b, p, [RandomWalk, ElasticNetModel])
    cols = ["origin", "horizon", "model", "point", "q10", "q50", "q90"]
    pd.testing.assert_frame_equal(
        first.loc[first.origin <= cutoff, cols], second.loc[second.origin <= cutoff, cols]
    )
    scores = leaderboard(first)
    assert np.allclose(scores[scores.model == "RandomWalk"].vs_rw, 1.0)


def test_ledger_retry_preserves_original_bytes(tmp_path):
    file = tmp_path / "issued.csv"
    frame = pd.DataFrame({"key": ["x"], "forecast": [1.0]})
    append_new(file, frame, ["key"])
    before = file.read_bytes()
    append_new(file, frame.assign(forecast=2.0), ["key"])
    assert file.read_bytes() == before
