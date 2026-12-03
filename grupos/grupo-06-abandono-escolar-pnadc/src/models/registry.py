"""Uma função build_*() por família; hiperparâmetros vêm de configs/base.yaml."""
from __future__ import annotations

from sklearn.dummy import DummyClassifier
from sklearn.ensemble import HistGradientBoostingClassifier, RandomForestClassifier
from sklearn.linear_model import LogisticRegression
from sklearn.neighbors import KNeighborsClassifier
from sklearn.pipeline import Pipeline

from src.features.build import construir_preprocessador


def _pipe(cfg: dict, tipo: str, modelo) -> Pipeline:
    return Pipeline([("prep", construir_preprocessador(cfg, tipo)), ("modelo", modelo)])


def build_baseline_majoritaria(cfg, seed):
    return _pipe(cfg, "arvore", DummyClassifier(strategy="most_frequent"))


def build_baseline_estratificada(cfg, seed):
    return _pipe(cfg, "arvore", DummyClassifier(strategy="stratified", random_state=seed))


def build_regressao_logistica(cfg, seed):
    return _pipe(cfg, "linear", LogisticRegression(max_iter=3000, class_weight="balanced", random_state=seed))


def build_knn(cfg, seed):
    return _pipe(cfg, "linear", KNeighborsClassifier())


def build_random_forest(cfg, seed):
    fixos = cfg["modelos"]["random_forest"].get("fixos", {})
    return _pipe(
        cfg, "arvore",
        RandomForestClassifier(class_weight="balanced_subsample", n_jobs=1, random_state=seed, **fixos),
    )


def build_hist_gradient_boosting(cfg, seed):
    fixos = cfg["modelos"]["hist_gradient_boosting"].get("fixos", {})
    return _pipe(
        cfg, "arvore",
        HistGradientBoostingClassifier(class_weight="balanced", early_stopping=False, random_state=seed, **fixos),
    )


CONSTRUTORES = {
    "baseline_majoritaria": build_baseline_majoritaria,
    "baseline_estratificada": build_baseline_estratificada,
    "regressao_logistica": build_regressao_logistica,
    "knn": build_knn,
    "random_forest": build_random_forest,
    "hist_gradient_boosting": build_hist_gradient_boosting,
}


def construir_modelos(cfg: dict, seed: int) -> dict:
    """{nome: {'familia', 'estimador', 'grade'}} — a grade usa o prefixo do Pipeline."""
    saida = {}
    for nome, spec in cfg["modelos"].items():
        grade = {f"modelo__{k}": v for k, v in (spec.get("parametros") or {}).items()}
        saida[nome] = {
            "familia": spec["familia"],
            "estimador": CONSTRUTORES[nome](cfg, seed),
            "grade": grade,
        }
    return saida
