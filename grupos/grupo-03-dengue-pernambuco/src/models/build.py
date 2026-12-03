"""Baseline e tres familias, sempre com pre-processador novo e nao ajustado."""
from sklearn.dummy import DummyClassifier
from sklearn.linear_model import LogisticRegression
from sklearn.naive_bayes import GaussianNB
from sklearn.pipeline import Pipeline
from sklearn.tree import DecisionTreeClassifier
from src.features.build import build_preprocessor


def wrap(cfg, estimator):
    return Pipeline([("features", build_preprocessor(cfg)), ("model", estimator)])


def build_baseline(cfg):
    return wrap(cfg, DummyClassifier(random_state=int(cfg["project"]["seed"]), **cfg["modelagem"]["modelos"]["baseline"]["parametros"]))


def build_linear(cfg):
    params = cfg["modelagem"]["modelos"]["logistica"]["parametros"]
    return wrap(cfg, LogisticRegression(random_state=int(cfg["project"]["seed"]), **params))


def build_tree(cfg):
    params = cfg["modelagem"]["modelos"]["arvore"]["parametros"]
    return wrap(cfg, DecisionTreeClassifier(random_state=int(cfg["project"]["seed"]), **params))


def build_probabilistic(cfg):
    return wrap(cfg, GaussianNB(**cfg["modelagem"]["modelos"]["naive_bayes"]["parametros"]))


BUILDERS = {
    "baseline": build_baseline,
    "logistica": build_linear,
    "arvore": build_tree,
    "naive_bayes": build_probabilistic,
}


def build_model(name, cfg):
    if set(cfg["modelagem"]["modelos"]) != set(BUILDERS):
        raise ValueError("E4 requer baseline e as tres familias predefinidas")
    families = {v["familia"] for k, v in cfg["modelagem"]["modelos"].items() if k != "baseline"}
    if len(families) != 3:
        raise ValueError("Familias devem ser distintas")
    return BUILDERS[name](cfg)
