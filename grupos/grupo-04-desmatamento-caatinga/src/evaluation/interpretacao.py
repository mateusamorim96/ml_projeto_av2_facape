"""Interpretação do modelo campeão (T16).

Usa o campeão escolhido na T14 (reports/tables/limiar_c.json) e reproduz o mesmo ajuste
(mesma config, mesmos hiperparâmetros, mesmo split temporal). O teste é usado apenas para
DESCREVER o modelo já escolhido; nada aqui volta para a escolha de modelo ou de limiar.

Gera em reports/tables/ e reports/figures/:
- predicoes_teste.parquet ........ cell_id, ano, município, alvo, score do campeão, decisão no limiar c
- importancia_permutacao.csv/.md . permutation importance (queda de PR-AUC no teste, 10 repetições)
- coeficientes_logistica.csv/.md . coeficientes padronizados da regressão logística (sinal e peso)
- subgrupos.csv/.md .............. desempenho por município e por ano
- erros_analisados.csv/.md ....... 1 falso positivo, 1 falso negativo e 1 caso limítrofe
- fig06_importancia.png, fig07_subgrupos.png, fig08_mapa_erros.png

Uso:  python -m src.evaluation.interpretacao [--config configs/base.yaml]
"""
from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path

import numpy as np
import pandas as pd
from sklearn.inspection import permutation_importance
from sklearn.metrics import average_precision_score, precision_score, recall_score

if __package__ in (None, ""):
    sys.path.insert(0, str(Path(__file__).resolve().parents[2]))

from src.pipeline import DEFAULT_CONFIG, _resolve_path, load_config, load_data, temporal_split
from src.train import _ex, feats_of, make_pipeline, md_table

NOMES = {
    "pct_veg_nativa_t2": "Vegetação nativa (% , t−2)",
    "focos_t1": "Focos na célula (t−1)",
    "focos_5km_t1": "Focos a 5 km (t−1)",
    "chuva_t1_mm": "Chuva (mm, t−1)",
    "dist_via_principal_km": "Distância à via principal (km)",
    "desmat_acum_t1": "Desmatamento acumulado (t−1)",
    "alvo_t1": "Desmatou no ano anterior (alvo_t1)",
}


def _num(x, n=3):
    return "—" if pd.isna(x) else f"{x:.{n}f}".replace(".", ",")


def _pct(x, n=1):
    return "—" if pd.isna(x) else f"{100 * x:.{n}f}%".replace(".", ",")


def _metricas(y, s, c):
    pred = (s >= c).astype(int)
    return {
        "n": len(y), "positivos": int(y.sum()), "prevalência": float(y.mean()),
        "PR-AUC": float(average_precision_score(y, s)) if y.sum() > 0 else np.nan,
        "precision@c": float(precision_score(y, pred, zero_division=0)),
        "recall@c": float(recall_score(y, pred, zero_division=0)),
        "células sinalizadas": int(pred.sum()),
    }


def _xy(cell_id: pd.Series) -> tuple[np.ndarray, np.ndarray]:
    """cell_id = E{km leste}_N{km norte} (canto inferior esquerdo, EPSG:31984) -> centro em km."""
    p = cell_id.str.extract(r"E(\d+)_N(\d+)").astype(float)
    return p[0].to_numpy() + 0.5, p[1].to_numpy() + 0.5


def run(config=DEFAULT_CONFIG) -> dict:
    cfg = load_config(config)
    d, seed = cfg["data"], cfg["seed"]
    tab_dir = _resolve_path(_ex(cfg)["report_dir"])
    fig_dir = _resolve_path("reports/figures")
    tab_dir.mkdir(parents=True, exist_ok=True)
    fig_dir.mkdir(parents=True, exist_ok=True)

    camp = json.loads((tab_dir / "limiar_c.json").read_text(encoding="utf-8"))
    nome, params, c = camp["campeao"]["modelo"], camp["campeao"]["hiperparametros"], camp["limiar_c"]
    if camp["campeao"]["atributos"] != "completo":
        raise ValueError("Este script supõe o campeão com o conjunto de atributos completo.")

    df = load_data(cfg)
    train, test = temporal_split(df, cfg)
    feats = feats_of(cfg)
    y_tr = train[d["target"]].to_numpy().astype(int)
    y_te = test[d["target"]].to_numpy().astype(int)

    # 1) campeão reajustado exatamente como na T14 + conferência com o resultado registrado
    pipe = make_pipeline(nome, params, cfg).fit(train[feats], y_tr)
    score = pipe.predict_proba(test[feats])[:, 1]
    ap = average_precision_score(y_te, score)
    ap_t14 = camp["teste_no_limiar_c"]["pr_auc"]
    if abs(ap - ap_t14) > 1e-6:
        raise RuntimeError(f"PR-AUC reproduzida ({ap:.6f}) difere da T14 ({ap_t14:.6f}).")
    print(f"Campeão {nome} {params} | PR-AUC teste {ap:.4f} (igual à T14) | limiar c = {c:.4f}")

    pred = test[["cell_id", "ano", "code_muni", "municipio", "uf", "bloco_espacial", d["target"]] + feats].copy()
    pred["score"] = score
    pred["sinalizada"] = (score >= c).astype(int)
    pred.to_parquet(tab_dir / "predicoes_teste.parquet", index=False)

    # 2) permutation importance (queda de PR-AUC ao embaralhar cada atributo no teste)
    pi = permutation_importance(pipe, test[feats], y_te, scoring="average_precision",
                                n_repeats=10, random_state=seed, n_jobs=-1)
    imp = (pd.DataFrame({"atributo": feats, "queda_pr_auc_media": pi.importances_mean,
                         "desvio": pi.importances_std})
           .sort_values("queda_pr_auc_media", ascending=False).reset_index(drop=True))
    imp["queda_relativa"] = imp["queda_pr_auc_media"] / ap
    imp.to_csv(tab_dir / "importancia_permutacao.csv", index=False)
    imp_md = pd.DataFrame({
        "atributo": imp["atributo"].map(NOMES),
        "queda de PR-AUC (média ± desvio)": [f"{_num(m)} ± {_num(s)}" for m, s in zip(imp.queda_pr_auc_media, imp.desvio)],
        "queda relativa": imp["queda_relativa"].map(_pct),
    })

    # 3) regressão logística: coeficientes padronizados (mesma grade escolhida na T14: C=0,01)
    logit = make_pipeline("logistic", {"C": 0.01}, cfg).fit(train[feats], y_tr)
    coef = pd.DataFrame({"atributo": feats, "coef_padronizado": logit.named_steps["model"].coef_[0]})
    coef["razao_de_chances_1dp"] = np.exp(coef["coef_padronizado"])
    coef = coef.reindex(coef["coef_padronizado"].abs().sort_values(ascending=False).index).reset_index(drop=True)
    coef.to_csv(tab_dir / "coeficientes_logistica.csv", index=False)
    coef_md = pd.DataFrame({
        "atributo": coef["atributo"].map(NOMES),
        "coeficiente (padronizado)": coef["coef_padronizado"].map(_num),
        "efeito de +1 desvio-padrão": [("↑ " if v > 0 else "↓ ") + f"chance × {_num(o, 2)}"
                                        for v, o in zip(coef.coef_padronizado, coef.razao_de_chances_1dp)],
    })

    # 4) subgrupos: município e ano
    linhas = [{"subgrupo": "Total (teste 2023–2025)", **_metricas(y_te, score, c)}]
    for m in sorted(pred["municipio"].unique()):
        k = (pred["municipio"] == m).to_numpy()
        linhas.append({"subgrupo": f"Município: {m}", **_metricas(y_te[k], score[k], c)})
    for a in sorted(pred["ano"].unique()):
        k = (pred["ano"] == a).to_numpy()
        linhas.append({"subgrupo": f"Ano: {a}", **_metricas(y_te[k], score[k], c)})
    sub = pd.DataFrame(linhas)
    sub["PR-AUC / prevalência"] = sub["PR-AUC"] / sub["prevalência"]
    sub.to_csv(tab_dir / "subgrupos.csv", index=False)
    sub_md = sub.assign(**{
        "prevalência": sub["prevalência"].map(_pct), "PR-AUC": sub["PR-AUC"].map(_num),
        "precision@c": sub["precision@c"].map(_num), "recall@c": sub["recall@c"].map(_num),
        "PR-AUC / prevalência": sub["PR-AUC / prevalência"].map(lambda v: _num(v, 1) + "×"),
    })

    # 5) três erros: FP de maior score, FN de menor score e o caso mais próximo do limiar
    fp = pred[(pred[d["target"]] == 0) & (pred.sinalizada == 1)].nlargest(1, "score")
    fn = pred[(pred[d["target"]] == 1) & (pred.sinalizada == 0)].nsmallest(1, "score")
    lim = pred.iloc[[int(np.argmin(np.abs(pred["score"].to_numpy() - c)))]]
    casos = pd.concat([fp.assign(caso="Falso positivo (maior score sem desmatamento)"),
                       fn.assign(caso="Falso negativo (menor score com desmatamento)"),
                       lim.assign(caso="Limítrofe (score mais próximo de c)")], ignore_index=True)
    ref_pos = train.loc[y_tr == 1, feats].median()
    ref_neg = train.loc[y_tr == 0, feats].median()
    casos.to_csv(tab_dir / "erros_analisados.csv", index=False)
    cols = ["caso", "cell_id", "ano", "municipio", d["target"], "score"] + feats
    erros_md = casos[cols].copy()
    erros_md["score"] = erros_md["score"].map(_num)
    for col in ("ano", d["target"]):
        erros_md[col] = erros_md[col].astype(int).astype(str)
    for f in feats:
        erros_md[f] = erros_md[f].map(lambda v: _num(v, 2))
    ref = pd.DataFrame([
        {"caso": "Mediana no treino: células que desmataram", **{f: _num(ref_pos[f], 2) for f in feats}},
        {"caso": "Mediana no treino: células que não desmataram", **{f: _num(ref_neg[f], 2) for f in feats}},
    ])
    erros_md = pd.concat([erros_md, ref], ignore_index=True).fillna("")

    # tabelas .md
    blocos = {
        "importancia_permutacao": ("Importância por permutação (campeão, teste 2023–2025; métrica: PR-AUC)", imp_md),
        "coeficientes_logistica": ("Coeficientes padronizados da regressão logística (C=0,01)", coef_md),
        "subgrupos": ("Desempenho por subgrupo (campeão, limiar c = " + _num(c) + ")", sub_md),
        "erros_analisados": ("Três casos analisados (score do campeão; limiar c = " + _num(c) + ")", erros_md),
    }
    for arq, (titulo, t) in blocos.items():
        (tab_dir / f"{arq}.md").write_text(f"# {titulo}\n\n{md_table(t)}\n", encoding="utf-8")

    _figuras(imp, sub, pred, casos, c, d["target"], fig_dir)
    print("Tabelas em", tab_dir, "| figuras em", fig_dir)
    return {"ap": ap, "c": c, "importancia": imp, "coef": coef, "subgrupos": sub, "casos": casos}


def _figuras(imp, sub, pred, casos, c, target, fig_dir: Path) -> None:
    import matplotlib
    matplotlib.use("Agg")
    import matplotlib.pyplot as plt

    vermelho, cinza = "#c0392b", "#8a9aa8"

    # fig06: importância
    fig, ax = plt.subplots(figsize=(8, 4.2))
    t = imp.iloc[::-1]
    ax.barh(t["atributo"].map(NOMES), t["queda_pr_auc_media"], xerr=t["desvio"], color=vermelho, alpha=.85)
    ax.set_xlabel("Queda de PR-AUC ao embaralhar o atributo (teste)")
    ax.set_title("O que o modelo campeão usa para ranquear o risco", fontsize=11)
    ax.grid(axis="x", alpha=.3)
    fig.tight_layout(); fig.savefig(fig_dir / "fig06_importancia.png", dpi=150); plt.close(fig)

    # fig07: subgrupos (PR-AUC vs prevalência)
    s = sub[sub["subgrupo"] != "Total (teste 2023–2025)"]
    x = np.arange(len(s))
    fig, ax = plt.subplots(figsize=(8, 4.2))
    ax.bar(x - .2, s["PR-AUC"], .4, color=vermelho, label="PR-AUC do modelo")
    ax.bar(x + .2, s["prevalência"], .4, color=cinza, label="Prevalência (acaso)")
    ax.set_xticks(x, s["subgrupo"].str.replace("Município: ", "").str.replace("Ano: ", ""))
    for i, (a, p) in enumerate(zip(s["PR-AUC"], s["prevalência"])):
        ax.text(i - .2, a + .005, _num(a, 2), ha="center", fontsize=8)
    ax.set_ylabel("PR-AUC"); ax.legend(fontsize=8); ax.grid(axis="y", alpha=.3)
    ax.set_title("Desempenho por município e por ano (teste)", fontsize=11)
    fig.tight_layout(); fig.savefig(fig_dir / "fig07_subgrupos.png", dpi=150); plt.close(fig)

    # fig08: mapa do score médio no teste + casos analisados
    m = pred.groupby("cell_id").agg(score=("score", "mean"), desm=(target, "max")).reset_index()
    xs, ys = _xy(m["cell_id"])
    fig, ax = plt.subplots(figsize=(7.5, 7))
    sc = ax.scatter(xs, ys, c=m["score"], cmap="YlOrRd", s=4, marker="s", linewidths=0)
    k = m["desm"] == 1
    ax.scatter(xs[k], ys[k], s=3, facecolors="none", edgecolors="black", linewidths=.3,
               label="desmatou em 2023–2025")
    cx, cy = _xy(casos["cell_id"])
    for (xx, yy, rot) in zip(cx, cy, ["FP", "FN", "limítrofe"]):
        ax.scatter([xx], [yy], s=120, facecolors="none", edgecolors="#1f4e79", linewidths=2)
        ax.annotate(rot, (xx, yy), xytext=(6, 6), textcoords="offset points", color="#1f4e79", fontsize=9,
                    fontweight="bold")
    fig.colorbar(sc, ax=ax, shrink=.7, label="score médio de risco (teste)")
    ax.set_aspect("equal"); ax.set_xlabel("km (leste, UTM 24S)"); ax.set_ylabel("km (norte)")
    ax.set_title("Risco previsto × desmatamento observado (Petrolina e Juazeiro)", fontsize=11)
    ax.legend(loc="lower left", fontsize=8)
    fig.tight_layout(); fig.savefig(fig_dir / "fig08_mapa_erros.png", dpi=150); plt.close(fig)


if __name__ == "__main__":
    ap = argparse.ArgumentParser()
    ap.add_argument("--config", default=str(DEFAULT_CONFIG))
    run(ap.parse_args().config)
