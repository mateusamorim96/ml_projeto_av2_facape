"""Modelos + ablação do OSM.

- 3 famílias: regressão logística (linear), Random Forest (bagging), Gradient Boosting (boosting).
- Ablação: cada modelo é treinado COM e SEM a variável derivada do OSM (experiments.ablation_feature).
- Busca de hiperparâmetros (grade) só dentro da validação cruzada: GroupKFold por bloco, 5x3, no treino.
  Os mesmos folds são usados em todos os modelos/conjuntos de atributos (comparação pareada).
- O conjunto de teste (2023-2025) é usado UMA única vez por (modelo, conjunto de atributos), depois
  de escolhidos os hiperparâmetros. Nada do teste entra na escolha.
- Limiar de decisão c ("limiar c" da proposta): escolhido pela curva Precision-Recall, maximizando F_beta nas
  predições fora-da-amostra (OOF) da validação cruzada do TREINO. Não usa 0,5 e não olha o teste.
- Todos os folds, o limiar c e os resultados de teste vão para experiments/runs.csv.
- Tabelas em reports/tables/: comparacao_modelos e ablacao_osm (.csv e .md), limiar_c.json e
  pr_limiar_campeao.png (curva PR do campeão com o limiar marcado).

Uso:  python -m src.train [--config configs/base.yaml] [--fake] [--models logistic random_forest gradient_boosting]
"""
from __future__ import annotations

import argparse
import copy
import itertools
import json
import sys
from datetime import datetime, timezone
from pathlib import Path

import numpy as np
import pandas as pd
from sklearn.ensemble import HistGradientBoostingClassifier, RandomForestClassifier
from sklearn.linear_model import LogisticRegression
from sklearn.metrics import (average_precision_score, f1_score, precision_recall_curve, precision_score,
                             recall_score, roc_auc_score)
from sklearn.model_selection import GroupKFold
from sklearn.pipeline import Pipeline

if __package__ in (None, ""):   # rodado direto (python src/train.py / Play do VS Code)
    sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from src.pipeline import DEFAULT_CONFIG, _resolve_path, build_preprocessor, load_config, load_data, temporal_split
from src.runlog import RUNS_COLUMNS, append_runs, git_commit

FAMILIAS = {"logistic": "Linear", "random_forest": "Árvores (bagging)", "gradient_boosting": "Boosting"}
BASE_PADRAO = {"gradient_boosting": {"class_weight": "balanced"}}
EXPERIMENTS_PADRAO = {
    "ablation_feature": "dist_via_principal_km",
    "bootstrap_reps": 500,
    "report_dir": "reports/tables",
    "threshold": {"criterion": "f_beta", "beta": 1.0},   # limiar c pela curva PR (F_beta nas predições OOF)
    "grids": {
        "logistic": {"C": [0.01, 0.1, 1.0, 10.0]},
        "random_forest": {"n_estimators": [200], "max_depth": [6, 10, None], "min_samples_leaf": [5, 20]},
        "gradient_boosting": {"learning_rate": [0.05, 0.1], "max_depth": [3, 6], "max_iter": [200]},
    },
}


def _ex(cfg: dict) -> dict:
    return {**EXPERIMENTS_PADRAO, **(cfg.get("experiments") or {})}


# ---------------------------------------------------------------- modelos
def make_estimator(name: str, params: dict, cfg: dict):
    p = {**BASE_PADRAO.get(name, {}), **(cfg["model"].get(name) or {}), **params}
    seed = cfg["seed"]
    if name == "logistic":
        return LogisticRegression(random_state=seed, **p)
    if name == "random_forest":
        return RandomForestClassifier(random_state=seed, **p)
    if name == "gradient_boosting":
        return HistGradientBoostingClassifier(random_state=seed, **p)
    raise ValueError(f"Modelo desconhecido: {name}")


def make_pipeline(name: str, params: dict, cfg_fs: dict) -> Pipeline:
    return Pipeline([("prep", build_preprocessor(cfg_fs)), ("model", make_estimator(name, params, cfg_fs))])


def feature_sets(cfg: dict) -> dict[str, dict]:
    """'completo' e 'sem_<variável do OSM>': mesma config, só muda a lista de atributos."""
    abl = _ex(cfg)["ablation_feature"]
    nums, cats = cfg["data"]["numeric_features"], cfg["data"]["categorical_features"]
    if abl not in nums + cats:
        raise ValueError(f"ablation_feature '{abl}' não está nas features do config.")
    sem = copy.deepcopy(cfg)
    sem["data"]["numeric_features"] = [c for c in nums if c != abl]
    sem["data"]["categorical_features"] = [c for c in cats if c != abl]
    return {"completo": cfg, f"sem_{abl}": sem}


def feats_of(cfg_fs: dict) -> list[str]:
    return cfg_fs["data"]["numeric_features"] + cfg_fs["data"]["categorical_features"]


# ---------------------------------------------------------------- validação cruzada
def make_splits(train: pd.DataFrame, cfg: dict) -> list[tuple[str, np.ndarray, np.ndarray]]:
    """GroupKFold por bloco, repetido (cada repetição embaralha os blocos com outra semente).
    Calculado uma vez: todos os modelos e conjuntos de atributos usam exatamente os mesmos folds."""
    c, groups = cfg["cv"], train[cfg["data"]["group_col"]].to_numpy()
    out = []
    for r in range(c.get("n_repeats", 1)):
        gkf = GroupKFold(n_splits=c["n_splits"], shuffle=True, random_state=cfg["seed"] + r)
        for k, (tr, va) in enumerate(gkf.split(np.zeros(len(train)), groups=groups)):
            out.append((f"r{r}f{k}", tr, va))
    return out


def tune(name: str, cfg_fs: dict, train: pd.DataFrame, splits: list, cfg: dict) -> list[dict]:
    """Avalia cada combinação da grade em todos os folds. Só enxerga o treino.
    Guarda também a predição fora-da-amostra (OOF) de cada linha do treino, média das repetições:
    é com ela que o limiar c é escolhido depois (nunca com o teste)."""
    X, y = train[feats_of(cfg_fs)], train[cfg["data"]["target"]].to_numpy()
    grid = _ex(cfg)["grids"][name]
    combos = [dict(zip(grid, v)) for v in itertools.product(*grid.values())]
    out = []
    for params in combos:
        scores, soma, cont = [], np.zeros(len(y)), np.zeros(len(y))
        for _, tr, va in splits:
            pipe = make_pipeline(name, params, cfg_fs).fit(X.iloc[tr], y[tr])
            p = pipe.predict_proba(X.iloc[va])[:, 1]
            soma[va] += p
            cont[va] += 1
            # fold sem positivos: PR-AUC indefinida (a predição ainda entra no OOF)
            scores.append(float(average_precision_score(y[va], p)) if y[va].sum() > 0 else np.nan)
        out.append({"params": params, "scores": np.array(scores), "oof": soma / np.maximum(cont, 1)})
    return out


def pick_best(results: list[dict]) -> int:
    """Maior PR-AUC média na validação; empate fica com a primeira da grade (a mais simples)."""
    return int(np.nanargmax([np.nanmean(r["scores"]) for r in results]))


class TesteUmaVez:
    """Garante que o teste é usado uma única vez por (modelo, conjunto de atributos)."""

    def __init__(self):
        self.usados: set = set()

    def predict_proba(self, chave, pipe: Pipeline, X: pd.DataFrame) -> np.ndarray:
        if chave in self.usados:
            raise RuntimeError(f"O conjunto de teste já foi usado para {chave}; não pode ser reutilizado.")
        self.usados.add(chave)
        return pipe.predict_proba(X)[:, 1]


def choose_threshold(y: np.ndarray, score: np.ndarray, beta: float = 1.0) -> dict:
    """Limiar c pela curva Precision-Recall: o ponto que maximiza F_beta (beta=1 => F1).
    Regra de decisão: classifica como risco se probabilidade >= c. Empate: o menor limiar (mais recall)."""
    prec, rec, thr = precision_recall_curve(y, score)
    p, r, b2 = prec[:-1], rec[:-1], beta ** 2
    f = (1 + b2) * p * r / np.maximum(b2 * p + r, 1e-12)
    i = int(np.argmax(f))
    return {"c": float(thr[i]), "precision": float(p[i]), "recall": float(r[i]), "f_beta": float(f[i])}


def plot_pr(y_tr, oof, lim, y_te, proba_te, titulo: str, path: Path) -> None:
    try:
        import matplotlib
        matplotlib.use("Agg", force=False)
        import matplotlib.pyplot as plt
    except ImportError:
        return
    fig, ax = plt.subplots(figsize=(6.5, 5))
    p, r, _ = precision_recall_curve(y_tr, oof)
    ax.plot(r, p, color="#c0392b", lw=2, label="Validação cruzada (OOF, treino) — usada para escolher c")
    p2, r2, _ = precision_recall_curve(y_te, proba_te)
    ax.plot(r2, p2, color="#8a9aa8", lw=1.5, label="Teste (só referência; não entrou na escolha)")
    ax.axhline(y_tr.mean(), color="gray", ls="--", lw=1, label=f"Prevalência no treino ({y_tr.mean():.1%})".replace(".", ","))
    ax.scatter([lim["recall"]], [lim["precision"]], color="black", zorder=5)
    ax.annotate(f"c = {lim['c']:.3f}\nprecision {lim['precision']:.2f} · recall {lim['recall']:.2f}".replace(".", ","),
                (lim["recall"], lim["precision"]), textcoords="offset points", xytext=(10, 10), fontsize=9)
    ax.set_xlabel("Recall"); ax.set_ylabel("Precision"); ax.set_xlim(0, 1.02); ax.set_ylim(0, 1.02)
    ax.set_title(titulo, fontsize=10); ax.legend(loc="lower left", fontsize=8); ax.grid(alpha=0.3)
    path.parent.mkdir(parents=True, exist_ok=True)
    fig.tight_layout(); fig.savefig(path, dpi=150); plt.close(fig)


def _baseline_rows(runs_csv: Path, cfg: dict, colunas: list[str]) -> pd.DataFrame:
    """Linhas dos baselines (persistência, classe majoritária) do runs.csv, só se forem do mesmo split.
    Entram só na tabela de comparação, como referência; não participam de nenhuma escolha."""
    vazio = pd.DataFrame(columns=colunas)
    try:
        d = pd.read_csv(runs_csv)
    except Exception:
        return vazio
    if not {"task", "split", "model", "timestamp_utc", "pr_auc"} <= set(d.columns):
        return vazio
    s = cfg["split"]
    split = f"train<={s['train_end_year']}|test {s['test_start_year']}-{s['test_end_year']}"
    d = d[(d["task"] == "baseline") & (d["split"] == split)].sort_values("timestamp_utc").groupby("model").tail(1)
    rows = []
    for r in d.itertuples():
        linha = {c: "—" for c in colunas}
        linha.update({"modelo": r.model, "família": "Baseline (sem treino)", "campeão": "",
                      "PR-AUC teste": _num(r.pr_auc)})
        for col, nome in (("precision", "precision@c teste"), ("recall", "recall@c teste"), ("f1", "F1@c teste")):
            if nome in linha and pd.notna(getattr(r, col, np.nan)):
                linha[nome] = _num(getattr(r, col))
        rows.append(linha)
    return pd.DataFrame(rows, columns=colunas)


# ---------------------------------------------------------------- log e tabelas
def _row(ctx: dict, **kw) -> dict:
    r = {c: "" for c in RUNS_COLUMNS}
    r.update({"timestamp_utc": ctx["ts"], "git_commit": ctx["commit"], "task": "experiment",
              "config": ctx["config"], "seed": ctx["seed"]})
    r.update(kw)
    if kw.get("metric") == "pr_auc":
        r["pr_auc"] = kw["value"]
    return r


def _json(p: dict) -> str:
    return json.dumps(p, sort_keys=True, default=str)


def _pm(m: float, s: float) -> str:
    return f"{m:.3f} ± {s:.3f}".replace(".", ",")


def _num(x: float, n: int = 3) -> str:
    return f"{x:.{n}f}".replace(".", ",")


def _grid_str(grid: dict) -> str:
    return "; ".join(f"{k} ∈ {{{', '.join(str(v) for v in vs)}}}" for k, vs in grid.items())


def _params_str(p: dict) -> str:
    return ", ".join(f"{k}={v}" for k, v in p.items())


def md_table(df: pd.DataFrame) -> str:
    linhas = ["| " + " | ".join(df.columns) + " |", "|" + "|".join("---" for _ in df.columns) + "|"]
    linhas += ["| " + " | ".join(str(v) for v in r) + " |" for r in df.itertuples(index=False)]
    return "\n".join(linhas)


def bootstrap_gain(y, p_full, p_sem, groups, reps: int, seed: int) -> tuple[float, float]:
    """IC95% do ganho de PR-AUC (completo − sem) reamostrando BLOCOS do teste. Usa as predições
    já feitas (não reavalia nem reajusta nada)."""
    rng = np.random.default_rng(seed)
    idx_blocos = list(pd.Series(np.arange(len(y))).groupby(np.asarray(groups)).indices.values())
    ganhos = []
    for _ in range(reps):
        pick = rng.integers(0, len(idx_blocos), len(idx_blocos))
        idx = np.concatenate([idx_blocos[i] for i in pick])
        if y[idx].sum() == 0:
            continue
        ganhos.append(average_precision_score(y[idx], p_full[idx]) - average_precision_score(y[idx], p_sem[idx]))
    return (float(np.percentile(ganhos, 2.5)), float(np.percentile(ganhos, 97.5))) if ganhos else (np.nan, np.nan)


# ---------------------------------------------------------------- execução
def run(config: str | Path | dict = DEFAULT_CONFIG, fake: bool = False, runs_csv=None, report_dir=None,
        models: list[str] | None = None, df: pd.DataFrame | None = None) -> dict:
    cfg = copy.deepcopy(config) if isinstance(config, dict) else load_config(config)
    if fake:
        cfg["data"]["use_fake_data"] = True
    ex, d = _ex(cfg), cfg["data"]
    models = models or list(ex["grids"])
    if ex["threshold"].get("criterion", "f_beta") != "f_beta":
        raise ValueError("experiments.threshold.criterion: só 'f_beta' é suportado.")
    if fake:   # dados fictícios nunca vão para o runs.csv real
        runs_csv = runs_csv or "experiments/runs_fake.csv"
        report_dir = report_dir or "reports/tables_fake"
    runs_csv = _resolve_path(runs_csv or (cfg.get("baseline") or {}).get("runs_csv", "experiments/runs.csv"))
    report_dir = _resolve_path(report_dir or ex["report_dir"])

    df = load_data(cfg) if df is None else df
    train, test = temporal_split(df, cfg)
    y_tr, y_te = train[d["target"]].to_numpy().astype(int), test[d["target"]].to_numpy().astype(int)
    splits = make_splits(train, cfg)
    print(f"Treino: {len(train)} | Teste: {len(test)} | folds: {len(splits)} "
          f"({cfg['cv']['n_splits']}x{cfg['cv'].get('n_repeats', 1)}) | prevalência teste: {y_te.mean():.3f}")

    ts = datetime.now(timezone.utc)
    stamp = ts.strftime("%Y%m%dT%H%M%SZ")
    ctx = {"ts": ts.isoformat(timespec="seconds"), "commit": git_commit(), "seed": cfg["seed"],
           "config": "inline" if isinstance(config, dict) else Path(config).name}
    teste = TesteUmaVez()
    resultados: dict = {}
    linhas_tabela = []

    for fs_name, cfg_fs in feature_sets(cfg).items():
        feats = feats_of(cfg_fs)
        for name in models:
            res = tune(name, cfg_fs, train, splits, cfg)
            ib = pick_best(res)
            melhor = res[ib]
            lim = choose_threshold(y_tr, melhor["oof"], _ex(cfg)["threshold"].get("beta", 1.0))

            rows = []
            for ci, r in enumerate(res):
                for (fold, tr, va), sc in zip(splits, r["scores"]):
                    rows.append(_row(ctx, run_id=f"{stamp}_{name}_{fs_name}_c{ci:02d}", model=name,
                                     family=FAMILIAS[name], feature_set=fs_name, params=_json(r["params"]),
                                     fold=fold, split="cv_treino", metric="pr_auc",
                                     value="" if np.isnan(sc) else round(float(sc), 6),
                                     n_train=len(tr), n_test=len(va),
                                     pos_rate_train=round(float(y_tr[tr].mean()), 4),
                                     pos_rate_test=round(float(y_tr[va].mean()), 4),
                                     notes="escolhido" if ci == ib else ""))

            rows.append(_row(ctx, run_id=f"{stamp}_{name}_{fs_name}_final", model=name, family=FAMILIAS[name],
                             feature_set=fs_name, params=_json(melhor["params"]), fold="oof", split="cv_oof",
                             metric="limiar_c", value=round(lim["c"], 6), n_train=len(train),
                             pos_rate_train=round(float(y_tr.mean()), 4), precision=round(lim["precision"], 4),
                             recall=round(lim["recall"], 4), f1=round(lim["f_beta"], 4),
                             notes="limiar c pela curva Precision-Recall (OOF do treino; maximiza F_beta); não é 0,5"))

            # ajuste final no treino inteiro e ÚNICA avaliação no teste
            pipe = make_pipeline(name, melhor["params"], cfg_fs).fit(train[feats], y_tr)
            proba = teste.predict_proba((name, fs_name), pipe, test[feats])
            ap, auc = float(average_precision_score(y_te, proba)), float(roc_auc_score(y_te, proba))
            pred = (proba >= lim["c"]).astype(int)       # mesmo c escolhido na validação
            p_te = float(precision_score(y_te, pred, zero_division=0))
            r_te = float(recall_score(y_te, pred, zero_division=0))
            f_te = float(f1_score(y_te, pred, zero_division=0))
            extras = {"precision": round(p_te, 4), "recall": round(r_te, 4), "f1": round(f_te, 4)}
            for metrica, valor in (("pr_auc", ap), ("roc_auc", auc)):
                rows.append(_row(ctx, run_id=f"{stamp}_{name}_{fs_name}_final", model=name, family=FAMILIAS[name],
                                 feature_set=fs_name, params=_json(melhor["params"]), fold="test",
                                 split="teste_unico", metric=metrica, value=round(valor, 6),
                                 n_train=len(train), n_test=len(test),
                                 pos_rate_train=round(float(y_tr.mean()), 4), pos_rate_test=round(float(y_te.mean()), 4),
                                 notes=f"escolhido pela validação; teste usado uma única vez; precision/recall/F1 no limiar c={lim['c']:.4f}",
                                 **(extras if metrica == "pr_auc" else {})))
            append_runs(rows, runs_csv)

            sc = melhor["scores"]
            resultados[(name, fs_name)] = {"params": melhor["params"], "val_scores": sc, "test_pr_auc": ap,
                                           "test_roc_auc": auc, "proba": proba, "limiar": lim, "oof": melhor["oof"],
                                           "test_precision": p_te, "test_recall": r_te, "test_f1": f_te}
            linhas_tabela.append({
                "modelo": name, "família": FAMILIAS[name], "atributos": fs_name,
                "hiperparâmetros testados": _grid_str(ex["grids"][name]),
                "hiperparâmetros escolhidos": _params_str(melhor["params"]),
                "PR-AUC validação (média ± desvio)": _pm(np.nanmean(sc), np.nanstd(sc, ddof=1)),
                "PR-AUC teste": _num(ap), "ROC-AUC teste": _num(auc),
                "limiar c (curva PR)": _num(lim["c"]), "precision@c teste": _num(p_te),
                "recall@c teste": _num(r_te), "F1@c teste": _num(f_te),
            })
            print(f"{name:18s} {fs_name:26s} val={_pm(np.nanmean(sc), np.nanstd(sc, ddof=1))}  "
                  f"teste={ap:.3f}  c={lim['c']:.3f}  escolhido: {_params_str(melhor['params'])}")

    # campeão = maior PR-AUC média de validação (escolha sem olhar o teste); é o c da frase de decisão
    chave_c = max(resultados, key=lambda k: np.nanmean(resultados[k]["val_scores"]))
    camp = resultados[chave_c]
    for lt in linhas_tabela:
        lt["campeão"] = "sim" if (lt["modelo"], lt["atributos"]) == chave_c else ""
    append_runs([_row(ctx, run_id=f"{stamp}_campeao", model=chave_c[0], family=FAMILIAS[chave_c[0]],
                      feature_set=chave_c[1], params=_json(camp["params"]), fold="campeao", split="selecao",
                      metric="limiar_c", value=round(camp["limiar"]["c"], 6),
                      notes="campeão = maior PR-AUC média de validação; este é o limiar c da proposta")], runs_csv)
    tabela = pd.DataFrame(linhas_tabela)
    abl_name = f"sem_{ex['ablation_feature']}"
    abl = []
    for name in models:
        full, sem = resultados[(name, "completo")], resultados[(name, abl_name)]
        dif = full["val_scores"] - sem["val_scores"]        # mesmos folds => comparação pareada
        lo, hi = bootstrap_gain(y_te, full["proba"], sem["proba"], test[d["group_col"]].to_numpy(),
                                ex["bootstrap_reps"], cfg["seed"])
        ganho_te = full["test_pr_auc"] - sem["test_pr_auc"]
        leitura = ("IC95% inclui 0: sem diferença detectável" if lo <= 0 <= hi else
                   "IC95% > 0: a variável ajuda" if lo > 0 else "IC95% < 0: a variável atrapalha")
        abl.append({
            "modelo": name,
            "PR-AUC val. completo": _pm(np.nanmean(full["val_scores"]), np.nanstd(full["val_scores"], ddof=1)),
            f"PR-AUC val. {abl_name}": _pm(np.nanmean(sem["val_scores"]), np.nanstd(sem["val_scores"], ddof=1)),
            "ganho val. (pareado, média ± desvio)": _pm(np.nanmean(dif), np.nanstd(dif, ddof=1)),
            "folds em que completo ≥ sem": f"{int(np.nansum(dif >= 0))}/{int(np.sum(~np.isnan(dif)))}",
            "PR-AUC teste completo": _num(full["test_pr_auc"]),
            f"PR-AUC teste {abl_name}": _num(sem["test_pr_auc"]),
            "ganho teste": _num(ganho_te), "IC95% ganho teste (blocos)": f"[{_num(lo)}; {_num(hi)}]",
            "leitura": leitura,
        })
    tab_abl = pd.DataFrame(abl)

    report_dir.mkdir(parents=True, exist_ok=True)
    (report_dir / "limiar_c.json").write_text(json.dumps({
        "campeao": {"modelo": chave_c[0], "atributos": chave_c[1], "hiperparametros": camp["params"]},
        "criterio": f"max F_beta na curva PR das predições OOF do treino (beta={_ex(cfg)['threshold'].get('beta', 1.0)})",
        "limiar_c": camp["limiar"]["c"],
        "validacao_oof": {k: camp["limiar"][k] for k in ("precision", "recall", "f_beta")},
        "teste_no_limiar_c": {"precision": camp["test_precision"], "recall": camp["test_recall"], "f1": camp["test_f1"],
                              "pr_auc": camp["test_pr_auc"]},
        "regra": "classificar a célula como risco se a probabilidade prevista >= limiar_c",
    }, ensure_ascii=False, indent=2), encoding="utf-8")
    plot_pr(y_tr, camp["oof"], camp["limiar"], y_te, camp["proba"],
            f"Curva Precision-Recall — {chave_c[0]} / {chave_c[1]}", report_dir / "pr_limiar_campeao.png")
    base_df = _baseline_rows(runs_csv, cfg, list(tabela.columns))     # referência: baselines do mesmo split
    tabela_md = pd.concat([tabela, base_df], ignore_index=True) if len(base_df) else tabela
    for nome, t, titulo in (("comparacao_modelos", tabela_md, "Comparação de modelos"),
                            ("ablacao_osm", tab_abl, f"Ablação do OSM ({ex['ablation_feature']}); ganho = completo − sem")):
        t.to_csv(report_dir / f"{nome}.csv", index=False, encoding="utf-8")
        nota = f"\n> {ex['ablation_note']}\n" if nome == "ablacao_osm" and ex.get("ablation_note") else ""
        (report_dir / f"{nome}.md").write_text(f"# {titulo}\n\n{md_table(t)}\n{nota}", encoding="utf-8")
    print(f"\nCampeão pela validação: {chave_c[0]} / {chave_c[1]} | limiar c = {camp['limiar']['c']:.3f} "
          f"(precision {camp['limiar']['precision']:.2f}, recall {camp['limiar']['recall']:.2f} na validação)")
    print(f"Linhas em {runs_csv} | tabelas em {report_dir}")
    return {"tabela": tabela, "ablacao": tab_abl, "resultados": resultados, "splits": splits,
            "campeao": chave_c, "limiar_c": camp["limiar"]["c"],
            "runs_csv": runs_csv, "report_dir": report_dir}


if __name__ == "__main__":
    ap = argparse.ArgumentParser()
    ap.add_argument("--config", default=str(DEFAULT_CONFIG))
    ap.add_argument("--fake", action="store_true", help="usa dados fictícios (grava em runs_fake.csv)")
    ap.add_argument("--models", nargs="+", choices=list(FAMILIAS), help="subconjunto de modelos")
    a = ap.parse_args()
    run(a.config, fake=a.fake, models=a.models)
