"""Definicao do baseline de persistencia e construtores das familias de modelos."""

from __future__ import annotations

import numpy as np
from sklearn.base import BaseEstimator, RegressorMixin
from sklearn.ensemble import HistGradientBoostingRegressor, RandomForestRegressor
from sklearn.impute import SimpleImputer
from sklearn.linear_model import Ridge
from sklearn.pipeline import Pipeline

from src.features.preprocessamento import construir_preprocessador


class PersistenceRegressor(BaseEstimator, RegressorMixin):
    """Baseline de persistencia horaria: preve y_hat(t) = y(t - 1)."""

    def __init__(self, idx_lag: int = 0) -> None:
        self.idx_lag = idx_lag

    def fit(self, X: np.ndarray, y: np.ndarray) -> PersistenceRegressor:
        arr = np.asarray(X, dtype=float)
        self.n_features_in_ = arr.shape[1]
        self.fallback_ = float(np.nanmedian(y))
        return self

    def predict(self, X: np.ndarray) -> np.ndarray:
        arr = np.asarray(X, dtype=float)
        pred = arr[:, self.idx_lag].copy()
        pred = np.where(np.isnan(pred), self.fallback_, pred)
        return np.clip(pred, 0.0, None)


def build_baseline(colunas_numericas: list[str], cfg: dict) -> Pipeline:
    idx_lag = colunas_numericas.index("potencia_kw_lag1")
    return Pipeline(
        steps=[
            ("imputer", SimpleImputer(strategy="median")),
            ("model", PersistenceRegressor(idx_lag=idx_lag)),
        ]
    )


def build_ridge(colunas_numericas: list[str], cfg: dict) -> Pipeline:
    seed = int(cfg["project"]["seed"])
    prep = construir_preprocessador(colunas_numericas, cfg, escalonar=True)
    return Pipeline(
        steps=[
            ("prep", prep),
            ("model", Ridge(alpha=1.0, random_state=seed)),
        ]
    )


def build_random_forest(colunas_numericas: list[str], cfg: dict) -> Pipeline:
    seed = int(cfg["project"]["seed"])
    prep = construir_preprocessador(colunas_numericas, cfg, escalonar=False)
    return Pipeline(
        steps=[
            ("prep", prep),
            ("model", RandomForestRegressor(n_estimators=100, random_state=seed, n_jobs=-1)),
        ]
    )


def build_hist_gradient_boosting(colunas_numericas: list[str], cfg: dict) -> Pipeline:
    seed = int(cfg["project"]["seed"])
    prep = construir_preprocessador(colunas_numericas, cfg, escalonar=False)
    return Pipeline(
        steps=[
            ("prep", prep),
            ("model", HistGradientBoostingRegressor(random_state=seed)),
        ]
    )