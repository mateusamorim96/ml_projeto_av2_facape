"""Pipeline de ML (classificação): pré-processamento + modelo, split temporal e GroupKFold.

Requisitos: RQ-PRE-02, RQ-PRE-03
- Pipeline + ColumnTransformer (imputação e padronização ajustadas só no treino)
- Split temporal: treino até 2022, teste 2023-2024
- Validação cruzada GroupKFold por bloco espacial (10 km), repetida
- Alvo binário (desmatou >= 1 ha) -> classificadores e PR-AUC
- Parâmetros lidos de configs/base.yaml; a semente vem da variável de ambiente SEED,
  quando definida (RQ-REP-02), e do campo seed do YAML caso contrário

Uso:  python -m src.pipeline [--config configs/base.yaml]
"""
from __future__ import annotations

import argparse
import os
import random
from pathlib import Path

import numpy as np
import pandas as pd
import yaml
from sklearn.compose import ColumnTransformer
from sklearn.ensemble import RandomForestClassifier
from sklearn.impute import SimpleImputer
from sklearn.linear_model import LogisticRegression
from sklearn.metrics import average_precision_score, roc_auc_score
from sklearn.model_selection import GroupKFold, cross_val_score
from sklearn.pipeline import Pipeline
from sklearn.preprocessing import OneHotEncoder, StandardScaler

DEFAULT_CONFIG = Path(__file__).resolve().parents[1] / "configs" / "base.yaml"


# ---------------------------------------------------------------- config
def load_config(path: str | Path = DEFAULT_CONFIG) -> dict:
    """Lê a configuração. A variável de ambiente SEED (definida no Dockerfile e no Makefile)
    tem prioridade sobre o campo seed do YAML e é propagada para random e numpy; o mesmo
    cfg["seed"] alimenta todos os random_state (RQ-REP-02)."""
    with open(path, encoding="utf-8") as f:
        cfg = yaml.safe_load(f)
    semente = os.environ.get("SEED", "").strip()
    if semente:
        cfg["seed"] = int(semente)
    random.seed(cfg["seed"])
    np.random.seed(cfg["seed"])
    return cfg


# ---------------------------------------------------------------- dados
def make_fake_data(cfg: dict) -> pd.DataFrame:
    """Gera painel município x ano de mentira, com NaN, para testar o pipeline."""
    fk, d = cfg["fake_data"], cfg["data"]
    rng = np.random.default_rng(cfg["seed"])
    munis = [f"M{i:03d}" for i in range(fk["n_municipios"])]
    anos = range(fk["start_year"], fk["end_year"] + 1)
    df = pd.DataFrame([(m, a) for m in munis for a in anos],
                      columns=[d["group_col"], d["time_col"]])
    n = len(df)
    for c in d["numeric_features"]:
        df[c] = rng.normal(size=n)
    for c in d["categorical_features"]:
        df[c] = rng.choice(["A", "B", "C"], size=n)
    efeito_muni = df[d["group_col"]].map({m: rng.normal() for m in munis})
    logito = (2 * df[d["numeric_features"][0]] - df[d["numeric_features"][1]]
              + efeito_muni - 3)
    df[d["target"]] = (rng.random(n) < 1 / (1 + np.exp(-logito))).astype(int)
    cols = d["numeric_features"] + d["categorical_features"]
    mask = rng.random((n, len(cols))) < fk["missing_rate"]
    df[cols] = df[cols].mask(mask)
    return df


def _resolve_path(p: str | Path) -> Path:
    """Aceita \\ ou /; caminhos relativos são relativos à raiz do repositório."""
    path = Path(str(p).replace("\\", "/"))
    return path if path.is_absolute() else DEFAULT_CONFIG.parents[1] / path


def validate_columns(df: pd.DataFrame, cfg: dict) -> None:
    d = cfg["data"]
    need = ([d["group_col"], d["time_col"], d["target"]]
            + d["numeric_features"] + d["categorical_features"])
    missing = [c for c in need if c not in df.columns]
    if missing:
        raise KeyError(f"Colunas do config ausentes na base: {missing}. "
                       f"Colunas disponíveis: {list(df.columns)}")


def load_data(cfg: dict) -> pd.DataFrame:
    if cfg["data"].get("use_fake_data"):
        return make_fake_data(cfg)
    path = _resolve_path(cfg["data"]["path"])
    if not path.exists():
        raise FileNotFoundError(f"Base não encontrada: {path}")
    if path.suffix == ".parquet":
        df = pd.read_parquet(path)   # requer pyarrow
    elif path.suffix in (".csv", ".txt"):
        df = pd.read_csv(path)
    else:
        raise ValueError(f"Formato não suportado: {path.suffix}")
    validate_columns(df, cfg)
    return df


def temporal_split(df: pd.DataFrame, cfg: dict) -> tuple[pd.DataFrame, pd.DataFrame]:
    """Treino: ano <= train_end_year. Teste: test_start_year..test_end_year."""
    s, t = cfg["split"], cfg["data"]["time_col"]
    train = df[df[t] <= s["train_end_year"]]
    test = df[(df[t] >= s["test_start_year"]) & (df[t] <= s["test_end_year"])]
    if train.empty or test.empty:
        raise ValueError("Split temporal gerou treino ou teste vazio; confira os anos no config.")
    return train, test


# ---------------------------------------------------------------- pipeline
def build_preprocessor(cfg: dict) -> ColumnTransformer:
    p, d = cfg["preprocessing"], cfg["data"]
    num_steps = [("imputer", SimpleImputer(strategy=p["numeric_impute_strategy"]))]
    if p.get("scale_numeric", True):
        num_steps.append(("scaler", StandardScaler()))
    cat_steps = [
        ("imputer", SimpleImputer(strategy=p["categorical_impute_strategy"])),
        ("onehot", OneHotEncoder(handle_unknown="ignore")),
    ]
    blocos = [("num", Pipeline(num_steps), d["numeric_features"])]
    if d["categorical_features"]:
        blocos.append(("cat", Pipeline(cat_steps), d["categorical_features"]))
    return ColumnTransformer(blocos)


def build_model(cfg: dict):
    name = cfg["model"]["name"]
    if name == "random_forest":
        return RandomForestClassifier(random_state=cfg["seed"], **cfg["model"]["random_forest"])
    if name == "logistic":
        return LogisticRegression(random_state=cfg["seed"], **cfg["model"]["logistic"])
    raise ValueError(f"Modelo desconhecido: {name}")


def build_pipeline(cfg: dict) -> Pipeline:
    return Pipeline([("prep", build_preprocessor(cfg)), ("model", build_model(cfg))])


# ---------------------------------------------------------------- avaliação
def cross_validate_grouped(pipe: Pipeline, train: pd.DataFrame, cfg: dict) -> np.ndarray:
    """GroupKFold por bloco espacial, só no treino, repetido n_repeats vezes
    (a cada repetição os blocos são embaralhados com outra semente). O pipeline
    é reajustado em cada fold, então imputação/padronização nunca veem o fold
    de validação."""
    d, c = cfg["data"], cfg["cv"]
    feats = d["numeric_features"] + d["categorical_features"]
    scores = []
    for r in range(c.get("n_repeats", 1)):
        cv = GroupKFold(n_splits=c["n_splits"], shuffle=True,
                        random_state=cfg["seed"] + r)
        scores.append(cross_val_score(pipe, train[feats], train[d["target"]],
                                      groups=train[d["group_col"]], cv=cv,
                                      scoring=c["scoring"]))
    return np.concatenate(scores)


def evaluate(pipe: Pipeline, test: pd.DataFrame, cfg: dict) -> dict:
    d = cfg["data"]
    feats = d["numeric_features"] + d["categorical_features"]
    proba = pipe.predict_proba(test[feats])[:, 1]
    y = test[d["target"]]
    return {"pr_auc": float(average_precision_score(y, proba)),
            "roc_auc": float(roc_auc_score(y, proba)),
            "prevalencia": float(y.mean())}


def run(config_path: str | Path = DEFAULT_CONFIG) -> dict:
    cfg = load_config(config_path)
    d = cfg["data"]
    df = load_data(cfg)
    train, test = temporal_split(df, cfg)
    print(f"Treino: {len(train)} linhas | Teste: {len(test)} linhas")

    pipe = build_pipeline(cfg)
    scores = cross_validate_grouped(pipe, train, cfg)
    print(f"GroupKFold({cfg['cv']['n_splits']}x{cfg['cv'].get('n_repeats', 1)}) {cfg['cv']['scoring']}: "
          f"{scores.mean():.3f} ± {scores.std():.3f}")

    feats = d["numeric_features"] + d["categorical_features"]
    pipe.fit(train[feats], train[d["target"]])  # ajuste final só no treino
    metrics = evaluate(pipe, test, cfg)
    s = cfg["split"]
    print(f"Teste {s['test_start_year']}-{s['test_end_year']}:", {k: round(v, 3) for k, v in metrics.items()})
    return {"cv_scores": scores, "test_metrics": metrics, "pipeline": pipe}


if __name__ == "__main__":
    ap = argparse.ArgumentParser()
    ap.add_argument("--config", default=str(DEFAULT_CONFIG))
    run(ap.parse_args().config)