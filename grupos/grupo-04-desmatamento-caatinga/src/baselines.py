"""Baselines triviais (RQ-FOR-03) — rodar antes de qualquer modelo.

1. Persistência: desmatou em t-1  ->  prevê desmatamento em t.
2. Classe majoritária: sempre prevê a classe mais frequente do treino.

Métrica primária: PR-AUC (average precision), classe positiva = desmatou (1).
Mesmo split temporal do pipeline (treino <= 2022, teste 2023-2025).
Cada baseline vira uma linha em experiments/runs.csv.

Uso:  python -m src.baselines [--config configs/base.yaml] [--fake]
"""
from __future__ import annotations

import argparse
import sys
from datetime import datetime, timezone
from pathlib import Path

import numpy as np
import pandas as pd
from sklearn.metrics import average_precision_score, f1_score, precision_score, recall_score

if __package__ in (None, ""):   # rodado direto (python src/baselines.py / Play do VS Code)
    sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from src.pipeline import DEFAULT_CONFIG, _resolve_path, load_config, temporal_split
from src.runlog import RUNS_COLUMNS, append_runs, git_commit

LAG_COL = "_alvo_t_menos_1"


# ---------------------------------------------------------------- dados
def make_fake_panel(cfg: dict) -> pd.DataFrame:
    """Painel célula x ano binário, com persistência (desmata hoje -> tende a desmatar amanhã)."""
    d, f = cfg["data"], cfg["fake_panel"]
    rng = np.random.default_rng(cfg["seed"])
    rows = []
    for m in range(f["n_municipios"]):
        base = rng.uniform(0.02, 0.25)
        for c in range(f["cells_per_municipio"]):
            prev = 0
            for ano in range(f["start_year"], f["end_year"] + 1):
                p = 0.6 if prev else base
                prev = int(rng.random() < p)
                rows.append((f"M{m:03d}", f"M{m:03d}_C{c:03d}", ano, prev))
    return pd.DataFrame(rows, columns=[d.get("group_col", "bloco"), d["cell_col"], d["time_col"], d["target"]])


def load_panel(cfg: dict, fake: bool = False) -> pd.DataFrame:
    d = cfg["data"]
    is_fake = fake or d.get("use_fake_data")
    if is_fake:
        df = make_fake_panel(cfg)
    else:
        path = _resolve_path(d["path"])
        if not path.exists():
            raise FileNotFoundError(f"Base não encontrada: {path}")
        df = pd.read_parquet(path) if path.suffix == ".parquet" else pd.read_csv(path)
    lag_col = None if is_fake else cfg["baseline"].get("lag_col")
    need = [d["time_col"], d["target"]] + ([d["cell_col"]] if d.get("cell_col") else []) \
        + ([lag_col] if lag_col else [])
    if not d.get("cell_col") and not lag_col:
        raise KeyError("Defina data.cell_col (para calcular t-1) ou baseline.lag_col (coluna t-1 pronta).")
    missing = [c for c in need if c not in df.columns]
    if missing:
        raise KeyError(f"Colunas do config ausentes na base: {missing}. Disponíveis: {list(df.columns)}")
    if d.get("cell_col") and df.duplicated([d["cell_col"], d["time_col"]]).any():
        raise ValueError("Há linhas duplicadas para (célula, ano); o lag t-1 ficaria ambíguo.")
    for c in [d["target"]] + ([lag_col] if lag_col else []):
        if not set(df[c].dropna().unique()) <= {0, 1}:
            raise ValueError(f"A coluna '{c}' precisa ser binária (0/1).")
    return df


def _lag_by_merge(df: pd.DataFrame, cfg: dict) -> pd.Series:
    d = cfg["data"]
    prev = df[[d["cell_col"], d["time_col"], d["target"]]].copy()
    prev[d["time_col"]] += 1
    prev = prev.rename(columns={d["target"]: LAG_COL})
    return df[[d["cell_col"], d["time_col"]]].merge(
        prev, on=[d["cell_col"], d["time_col"]], how="left")[LAG_COL]


def add_lag(df: pd.DataFrame, cfg: dict, use_existing: bool = True) -> pd.DataFrame:
    """Alvo da mesma célula em t-1.
    - baseline.lag_col (ex.: alvo_t1): usa a coluna pronta da base, a mesma que o modelo recebe.
    - senão, calcula por merge em (célula, ano+1): lacunas viram NaN, não pegam ano errado.
    Calculado ANTES do split: o valor de 2022 é legítimo para prever 2023."""
    d, lag_col = cfg["data"], cfg["baseline"].get("lag_col")
    df = df.copy()
    if lag_col and use_existing:
        df[LAG_COL] = df[lag_col]
        if d.get("cell_col"):   # confere a coluna pronta contra o cálculo por merge
            calc = _lag_by_merge(df, cfg)
            both = df[LAG_COL].notna() & calc.notna()
            n_diff = int((df.loc[both, LAG_COL] != calc[both]).sum())
            if n_diff:
                print(f"AVISO: {lag_col} difere do alvo de t-1 recalculado em {n_diff} linhas.")
        return df
    df[LAG_COL] = _lag_by_merge(df, cfg).to_numpy()
    return df


# ---------------------------------------------------------------- baselines
def persistence_scores(test: pd.DataFrame, cfg: dict) -> tuple[np.ndarray, int]:
    lag = test[LAG_COL]
    n_missing = int(lag.isna().sum())   # sem t-1 => prevê 0
    if cfg["baseline"]["missing_lag"] != "zero":
        raise ValueError("baseline.missing_lag: só 'zero' é suportado.")
    return lag.fillna(0).astype(int).to_numpy(), n_missing


def majority_scores(train: pd.DataFrame, test: pd.DataFrame, cfg: dict) -> np.ndarray:
    maj = int(train[cfg["data"]["target"]].value_counts().idxmax())
    return np.full(len(test), maj, dtype=int)


def metrics(y_true: np.ndarray, pred: np.ndarray) -> dict:
    return {
        "pr_auc": float(average_precision_score(y_true, pred)),
        "precision": float(precision_score(y_true, pred, zero_division=0)),
        "recall": float(recall_score(y_true, pred, zero_division=0)),
        "f1": float(f1_score(y_true, pred, zero_division=0)),
    }


# ---------------------------------------------------------------- registro
def run(config_path: str | Path = DEFAULT_CONFIG, fake: bool = False,
        runs_csv: str | Path | None = None) -> list[dict]:
    cfg = load_config(config_path)
    d, s = cfg["data"], cfg["split"]
    df = add_lag(load_panel(cfg, fake=fake), cfg, use_existing=not (fake or d.get('use_fake_data')))
    train, test = temporal_split(df, cfg)
    y = test[d["target"]].to_numpy().astype(int)

    pers, n_missing = persistence_scores(test, cfg)
    maj = majority_scores(train, test, cfg)

    ts = datetime.now(timezone.utc)
    stamp = ts.strftime("%Y%m%dT%H%M%SZ")
    common = {
        "timestamp_utc": ts.isoformat(timespec="seconds"), "task": "baseline",
        "split": f"train<={s['train_end_year']}|test {s['test_start_year']}-{s['test_end_year']}",
        "n_train": len(train), "n_test": len(test),
        "pos_rate_train": round(float(train[d["target"]].mean()), 4),
        "pos_rate_test": round(float(y.mean()), 4),
        "git_commit": git_commit(), "config": Path(config_path).name, "seed": cfg["seed"],
    }
    rows = []
    for name, pred, miss, note in [
        ("persistence_t-1", pers, n_missing, "desmatou em t-1 -> prevê t; sem t-1 => 0"),
        ("majority_class", maj, 0, f"classe do treino={int(maj[0])}; PR-AUC = prevalência do teste"),
    ]:
        m = {k: round(v, 4) for k, v in metrics(y, pred).items()}
        rows.append({**common, "run_id": f"{stamp}_{name}", "model": name,
                     "n_missing_lag": miss, **m, "notes": note})
        print(f"{name:16s} PR-AUC={m['pr_auc']:.4f}  P={m['precision']:.3f} "
              f"R={m['recall']:.3f} F1={m['f1']:.3f}")

    out = Path(runs_csv) if runs_csv else _resolve_path(cfg["baseline"]["runs_csv"])
    append_runs(rows, out)
    print(f"{len(rows)} linhas registradas em {out}")
    return rows


if __name__ == "__main__":
    ap = argparse.ArgumentParser()
    ap.add_argument("--config", default=str(DEFAULT_CONFIG))
    ap.add_argument("--fake", action="store_true", help="usa dados de mentira")
    a = ap.parse_args()
    run(a.config, fake=a.fake)