"""Definicao do baseline de persistencia, familias de modelos e busca em grade temporal."""

from __future__ import annotations

import numpy as np
import pandas as pd
from sklearn.base import BaseEstimator, RegressorMixin
from sklearn.ensemble import HistGradientBoostingRegressor, RandomForestRegressor
from sklearn.impute import SimpleImputer
from sklearn.linear_model import Ridge
from sklearn.model_selection import GridSearchCV, TimeSeriesSplit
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


def build_baseline(colunas_numericas: list[str], cfg: dict) -> tuple[Pipeline, dict]:
    idx_lag = colunas_numericas.index("potencia_kw_lag1")
    pipe = Pipeline(
        steps=[
            ("imputer", SimpleImputer(strategy="median")),
            ("model", PersistenceRegressor(idx_lag=idx_lag)),
        ]
    )
    return pipe, {}


def build_ridge(colunas_numericas: list[str], cfg: dict) -> tuple[Pipeline, dict]:
    seed = int(cfg["project"]["seed"])
    prep = construir_preprocessador(colunas_numericas, cfg, escalonar=True)
    params_cfg = cfg["modelos"]["familia_1"]["parametros"]
    grid = {f"model__{k}": v for k, v in params_cfg.items()}
    pipe = Pipeline(
        steps=[
            ("prep", prep),
            ("model", Ridge(random_state=seed)),
        ]
    )
    return pipe, grid


def build_random_forest(colunas_numericas: list[str], cfg: dict) -> tuple[Pipeline, dict]:
    seed = int(cfg["project"]["seed"])
    prep = construir_preprocessador(colunas_numericas, cfg, escalonar=False)
    params_cfg = cfg["modelos"]["familia_2"]["parametros"]
    grid = {f"model__{k}": v for k, v in params_cfg.items()}
    pipe = Pipeline(
        steps=[
            ("prep", prep),
            ("model", RandomForestRegressor(random_state=seed, n_jobs=-1)),
        ]
    )
    return pipe, grid


def build_hist_gradient_boosting(colunas_numericas: list[str], cfg: dict) -> tuple[Pipeline, dict]:
    seed = int(cfg["project"]["seed"])
    prep = construir_preprocessador(colunas_numericas, cfg, escalonar=False)
    params_cfg = cfg["modelos"]["familia_3"]["parametros"]
    grid = {f"model__{k}": v for k, v in params_cfg.items()}
    pipe = Pipeline(
        steps=[
            ("prep", prep),
            ("model", HistGradientBoostingRegressor(random_state=seed)),
        ]
    )
    return pipe, grid


def ajustar_familia_com_busca(
    nome: str,
    pipe_base: Pipeline,
    param_grid: dict,
    X_treino: pd.DataFrame,
    y_treino: pd.Series,
    cfg: dict,
) -> tuple[Pipeline, dict, float]:
    """Executa busca de hiperparametros exclusivamente dentro do conjunto de treino."""
    if not param_grid:
        return pipe_base, {}, float("nan")

    busca_cfg = cfg["busca"]
    cv_interna = TimeSeriesSplit(n_splits=int(busca_cfg["cv_interna"]))
    search = GridSearchCV(
        estimator=pipe_base,
        param_grid=param_grid,
        cv=cv_interna,
        scoring=busca_cfg["scoring"],
        n_jobs=-1,
        refit=True,
    )
    search.fit(X_treino, y_treino)
    melhores_params = {k.replace("model__", ""): v for k, v in search.best_params_.items()}
    melhor_mae_cv_interna = float(-search.best_score_)
    print(
        f"[modelos] {nome} -> melhores_params={melhores_params} | "
        f"MAE CV interna={melhor_mae_cv_interna:.4f} kW"
    )
    return search.best_estimator_, melhores_params, melhor_mae_cv_interna