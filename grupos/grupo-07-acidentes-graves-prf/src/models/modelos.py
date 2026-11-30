"""Uma função build_*() por família. Hiperparâmetros vêm de configs/base.yaml."""
from __future__ import annotations

import itertools
import json
import time
from datetime import datetime, timezone
from pathlib import Path

import numpy as np
import pandas as pd
from sklearn.base import clone
from sklearn.dummy import DummyClassifier
from sklearn.ensemble import HistGradientBoostingClassifier, RandomForestClassifier
from sklearn.linear_model import LogisticRegression
from sklearn.model_selection import GridSearchCV, ParameterGrid, RandomizedSearchCV, StratifiedKFold
from sklearn.pipeline import Pipeline
from sklearn.tree import DecisionTreeClassifier

from src.features.atributos import construir_preprocessador

NOMES = {
    "referencia": "Dummy (prevalência)",
    "baseline": "Árvore rasa (baseline)",
    "familia_1": "Regressão logística",
    "familia_2": "Random Forest",
    "familia_3": "Gradient Boosting",
}
FAMILIAS = {
    "referencia": "referência",
    "baseline": "árvore de decisão",
    "familia_1": "linear",
    "familia_2": "ensemble bagging",
    "familia_3": "ensemble boosting",
}


def build_dummy(params: dict, seed: int):
    return DummyClassifier(random_state=seed, **params)


def build_arvore(params: dict, seed: int):
    return DecisionTreeClassifier(random_state=seed, **params)


def build_logistica(params: dict, seed: int):
    return LogisticRegression(max_iter=2000, class_weight="balanced", random_state=seed, **params)


def build_random_forest(params: dict, seed: int):
    return RandomForestClassifier(class_weight="balanced_subsample", n_jobs=-1, random_state=seed, **params)


def build_gradient_boosting(params: dict, seed: int):
    return HistGradientBoostingClassifier(class_weight="balanced", random_state=seed, **params)


CONSTRUTORES = {
    "dummy": build_dummy,
    "decision-tree": build_arvore,
    "logistic": build_logistica,
    "random-forest": build_random_forest,
    "hist-gradient-boosting": build_gradient_boosting,
}


def montar_pipeline(cfg: dict, chave: str, params: dict | None = None) -> Pipeline:
    seed = int(cfg["project"]["seed"])
    spec = cfg["modelos"][chave]
    params_fixos = {} if params is None else params
    if params is None:
        # parâmetros escalares do YAML (baseline/referência) entram direto
        params_fixos = {k: v for k, v in spec.get("parametros", {}).items() if not isinstance(v, list)}
    modelo = CONSTRUTORES[spec["tipo"]](params_fixos, seed)
    return Pipeline([("prep", construir_preprocessador(cfg)), ("modelo", modelo)])


def grade(cfg: dict, chave: str) -> dict:
    """Grade de busca do YAML no formato do sklearn (prefixo modelo__)."""
    parametros = cfg["modelos"][chave].get("parametros", {})
    return {f"modelo__{k}": (v if isinstance(v, list) else [v]) for k, v in parametros.items()}


def ajustar_hiperparametros(cfg: dict, chave: str, X: pd.DataFrame, y: pd.Series) -> tuple[dict, pd.DataFrame]:
    """Busca em CV interna usando SÓ o conjunto de treino (o ano de teste nunca entra)."""
    seed = int(cfg["project"]["seed"])
    busca = cfg["busca"]
    cv = StratifiedKFold(n_splits=busca["cv_interna"], shuffle=True, random_state=seed)
    base = montar_pipeline(cfg, chave, params={})
    g = grade(cfg, chave)
    total = len(ParameterGrid(g))
    if busca["metodo"] == "random" and total > busca["n_iter"]:
        procura = RandomizedSearchCV(base, g, n_iter=busca["n_iter"], scoring=busca["scoring"], cv=cv,
                                     random_state=seed, n_jobs=1, return_train_score=True)
    else:
        procura = GridSearchCV(base, g, scoring=busca["scoring"], cv=cv, n_jobs=1, return_train_score=True)
    procura.fit(X, y)
    resultados = pd.DataFrame(procura.cv_results_)
    melhores = {k.replace("modelo__", ""): v for k, v in procura.best_params_.items()}
    return melhores, resultados


def registrar_runs(destino: Path, linhas: list[dict]) -> None:
    """Log append-only: nunca reescreve linhas antigas."""
    colunas = ["timestamp", "modelo", "familia", "hiperparametros", "seed", "metrica",
               "valor_treino", "valor_validacao", "desvio", "commit", "observacao"]
    novo = pd.DataFrame(linhas)[colunas]
    existe = destino.is_file() and destino.stat().st_size > 0
    novo.to_csv(destino, mode="a", header=not existe, index=False)


def linhas_da_busca(chave: str, resultados: pd.DataFrame, seed: int, commit: str, metrica: str) -> list[dict]:
    agora = datetime.now(timezone.utc).isoformat(timespec="seconds")
    linhas = []
    for _, r in resultados.iterrows():
        params = {k.replace("modelo__", ""): v for k, v in r["params"].items()}
        linhas.append({
            "timestamp": agora,
            "modelo": NOMES[chave],
            "familia": FAMILIAS[chave],
            "hiperparametros": json.dumps(params, ensure_ascii=False, default=str),
            "seed": seed,
            "metrica": metrica,
            "valor_treino": round(float(r["mean_train_score"]), 4),
            "valor_validacao": round(float(r["mean_test_score"]), 4),
            "desvio": round(float(r["std_test_score"]), 4),
            "commit": commit,
            "observacao": f"busca em CV interna ({chave}); rank {int(r['rank_test_score'])}",
        })
    return linhas
