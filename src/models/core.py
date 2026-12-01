"""All point methods predict cumulative log return from an origin."""

from dataclasses import dataclass

import numpy as np
from scipy.optimize import minimize_scalar
from sklearn.ensemble import HistGradientBoostingRegressor, RandomForestRegressor
from sklearn.linear_model import ElasticNet


@dataclass
class Fold:
    levels: np.ndarray
    x: np.ndarray
    y: np.ndarray
    now: np.ndarray
    horizon: int
    macro: np.ndarray | None = None


class RandomWalk:
    def fit(self, fold):
        self.fold = fold
        return self

    def predict(self):
        return 0.0


class Drift(RandomWalk):
    def predict(self):
        return float(np.nanmean(np.diff(self.fold.levels)) * self.fold.horizon)


class SeasonalNaive(RandomWalk):
    def predict(self):
        f = self.fold
        if len(f.levels) < 53:
            return np.nan
        return f.levels[-53 + f.horizon] - f.levels[-1]


class ARIMA(RandomWalk):
    """Conditional least-squares ARIMA(1,1,0) on regularly spaced weekly innovations."""

    def predict(self):
        r = np.diff(self.fold.levels)
        mask = np.isfinite(r[1:]) & np.isfinite(r[:-1])
        if not mask.any() or not np.isfinite(r[-1]):
            return np.nan
        intercept, phi = np.linalg.lstsq(
            np.column_stack([np.ones(mask.sum()), r[:-1][mask]]), r[1:][mask], rcond=None
        )[0]
        pred = 0.0
        step = r[-1]
        for _ in range(self.fold.horizon):
            step = intercept + np.clip(phi, -0.99, 0.99) * step
            pred += step
        return pred


class ETS(RandomWalk):
    def predict(self):
        y = self.fold.levels[np.isfinite(self.fold.levels)]

        def evaluate(alpha):
            level = y[0]
            sse = 0.0
            for value in y[1:]:
                delta = value - level
                sse += delta * delta
                level += alpha * delta
            return sse, level

        alpha = minimize_scalar(lambda a: evaluate(a)[0], bounds=(0.01, 1), method="bounded").x
        return evaluate(alpha)[1] - y[-1]


class Regression(RandomWalk):
    def fit(self, fold):
        super().fit(fold)
        self.est = self.estimator().fit(fold.x, fold.y)
        return self

    def predict(self):
        return float(self.est.predict(self.fold.now[None, :])[0])


class ElasticNetModel(Regression):
    def estimator(self):
        return ElasticNet(alpha=0.015, l1_ratio=0.65, max_iter=2000)


class GradientBoosting(Regression):
    def estimator(self):
        return HistGradientBoostingRegressor(
            max_iter=30, max_leaf_nodes=7, min_samples_leaf=12, l2_regularization=2, random_state=42
        )


class QuantileForest(Regression):
    def estimator(self):
        return RandomForestRegressor(
            n_estimators=24, min_samples_leaf=6, max_features=0.7, random_state=42, n_jobs=1
        )

    def quantiles(self):
        # Each tree votes with the empirical response distribution in its terminal leaf.
        weights = np.zeros(len(self.fold.y))
        for tree in self.est.estimators_:
            membership = tree.apply(self.fold.x) == tree.apply(self.fold.now[None, :])[0]
            weights += membership / membership.sum()
        order = np.argsort(self.fold.y)
        return np.interp([0.1, 0.5, 0.9], np.cumsum(weights[order]) / weights.sum(), self.fold.y[order])

    def predict(self):
        return self.quantiles()[1]


class XGBoost(Regression):
    def estimator(self):
        from xgboost import XGBRegressor

        return XGBRegressor(
            n_estimators=28, max_depth=2, learning_rate=0.07, reg_lambda=3, n_jobs=1, random_state=42
        )


class MacroVAR(RandomWalk):
    """Conditional VAR(1) for weekly capitalization growth and macro changes."""

    def predict(self):
        f = self.fold
        if f.macro is None:
            return np.nan
        data = np.column_stack([np.diff(f.levels, prepend=np.nan), f.macro])
        x, y = data[:-1], data[1:]
        good = np.isfinite(x).all(1) & np.isfinite(y).all(1)
        if good.sum() < 32 or not np.isfinite(data[-1]).all():
            return np.nan
        coef = np.linalg.lstsq(np.column_stack([np.ones(good.sum()), x[good]]), y[good], rcond=None)[0]
        value = data[-1]
        total = 0.0
        for _ in range(f.horizon):
            value = np.r_[1.0, value] @ coef
            total += value[0]
        return total


class ARIMAX(RandomWalk):
    """ARIMA(1,1,0) with a lagged macro change and a constant future macro path."""

    def predict(self):
        f = self.fold
        if f.macro is None:
            return np.nan
        r = np.diff(f.levels, prepend=np.nan)
        x = np.column_stack([np.ones(len(r) - 1), r[:-1], f.macro[:-1]])
        good = np.isfinite(x).all(1) & np.isfinite(r[1:])
        if good.sum() < 32 or not np.isfinite(r[-1]) or not np.isfinite(f.macro[-1]).all():
            return np.nan
        coef = np.linalg.lstsq(x[good], r[1:][good], rcond=None)[0]
        value = r[-1]
        total = 0.0
        for h in range(f.horizon):
            value = coef[0] + coef[1] * value + (coef[2:] @ f.macro[-1] if h == 0 else 0)
            total += value
        return total
