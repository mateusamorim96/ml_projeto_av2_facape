"""Pré-processamento dentro do Pipeline (fit só no treino de cada fold).

Dois ColumnTransformers:
  * linear  — para regressão logística e k-NN: escala, one-hot e spline na idade;
  * arvore  — para Random Forest e Gradient Boosting: one-hot sem escala nem spline.
"""
from __future__ import annotations

import numpy as np
from sklearn.compose import ColumnTransformer
from sklearn.impute import SimpleImputer
from sklearn.pipeline import Pipeline
from sklearn.preprocessing import FunctionTransformer, OneHotEncoder, SplineTransformer, StandardScaler


def _log1p(x):
    return np.log1p(np.clip(x, 0, None))


def colunas(cfg: dict) -> tuple[list[str], list[str]]:
    return list(cfg["atributos"]["numericos"]), list(cfg["atributos"]["categoricos"])


def _onehot(cfg: dict) -> OneHotEncoder:
    return OneHotEncoder(
        handle_unknown="infrequent_if_exist",
        min_frequency=cfg["preprocessamento"]["one_hot_min_frequency"],
        sparse_output=False,
    )


def construir_preprocessador(cfg: dict, tipo: str) -> ColumnTransformer:
    p = cfg["preprocessamento"]
    _, categoricos = colunas(cfg)
    estrategia = {"mediana": "median", "media": "mean"}[p["imputacao_numerica"]]

    renda = [("imputa", SimpleImputer(strategy=estrategia, add_indicator=p["indicador_ausencia"]))]
    if p["log_renda"]:
        renda.append(("log", FunctionTransformer(_log1p, feature_names_out="one-to-one")))
    if tipo == "linear":
        renda.append(("escala", StandardScaler()))

    if tipo == "linear" and p["spline_idade_linear"]:
        idade = Pipeline([("spline", SplineTransformer(n_knots=5, degree=3)), ("escala", StandardScaler())])
    elif tipo == "linear":
        idade = StandardScaler()
    else:
        idade = "passthrough"

    cat = Pipeline([("imputa", SimpleImputer(strategy="most_frequent")), ("onehot", _onehot(cfg))])

    return ColumnTransformer(
        [
            ("idade", idade, ["idade"]),
            ("renda", Pipeline(renda), ["renda_pc_sm"]),
            ("cat", cat, categoricos),
        ],
        verbose_feature_names_out=False,
    )
