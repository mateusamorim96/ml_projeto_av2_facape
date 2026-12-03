"""Testes estatísticos para comparação de classificadores.

* Friedman (global, k modelos x N folds pareados) + pós-teste de Nemenyi
  (Demšar, 2006);
* Wilcoxon signed-rank por par, com correção de Holm;
* Cliff's delta (tamanho de efeito ordinal) e interpretação de Romano et al.;
* t pareado corrigido de Nadeau & Bengio (2003): IC da média e da diferença
  com variância inflada por (1/J + n_val/n_treino), porque os folds se sobrepõem;
* McNemar no conjunto de teste; bootstrap do F1-macro no teste.
"""
from __future__ import annotations

from itertools import combinations

import numpy as np
import pandas as pd
from scipy import stats


# ------------------------------------------------------------- CV (pareado)


def ic_nadeau_bengio(x: np.ndarray, razao_teste_treino: float, alpha: float = 0.05):
    x = np.asarray(x, float)
    j = len(x)
    var = np.var(x, ddof=1) * (1 / j + razao_teste_treino)
    t = stats.t.ppf(1 - alpha / 2, j - 1)
    m = x.mean()
    return m - t * np.sqrt(var), m + t * np.sqrt(var)


def t_corrigido(a, b, razao_teste_treino: float):
    d = np.asarray(a, float) - np.asarray(b, float)
    j = len(d)
    var = np.var(d, ddof=1) * (1 / j + razao_teste_treino)
    if var == 0:
        return 0.0, 1.0
    t = d.mean() / np.sqrt(var)
    return t, 2 * stats.t.sf(abs(t), j - 1)


def cliffs_delta(a, b) -> float:
    a, b = np.asarray(a, float), np.asarray(b, float)
    maior = (a[:, None] > b[None, :]).sum()
    menor = (a[:, None] < b[None, :]).sum()
    return (maior - menor) / (len(a) * len(b))


def magnitude_cliff(d: float) -> str:
    d = abs(d)
    if d < 0.147:
        return "desprezível"
    if d < 0.33:
        return "pequeno"
    if d < 0.474:
        return "médio"
    return "grande"


def holm(pvals: list[float]) -> list[float]:
    p = np.asarray(pvals, float)
    ordem = np.argsort(p)
    m = len(p)
    ajust = np.empty(m)
    acumulado = 0.0
    for rank, i in enumerate(ordem):
        acumulado = max(acumulado, (m - rank) * p[i])
        ajust[i] = min(1.0, acumulado)
    return ajust.tolist()


def friedman_nemenyi(matriz: pd.DataFrame, alpha: float = 0.05) -> dict:
    """matriz: linhas = folds, colunas = modelos (maior = melhor)."""
    k = matriz.shape[1]
    n = matriz.shape[0]
    chi2, p = stats.friedmanchisquare(*[matriz[c].to_numpy() for c in matriz.columns])
    ranks = matriz.rank(axis=1, ascending=False, method="average")
    medios = ranks.mean().sort_values()
    se = np.sqrt(k * (k + 1) / (6 * n))
    q_alpha = stats.studentized_range.ppf(1 - alpha, k, np.inf) / np.sqrt(2)
    cd = q_alpha * se
    pares = []
    for a, b in combinations(matriz.columns, 2):
        z = abs(medios[a] - medios[b]) / se
        p_nem = float(stats.studentized_range.sf(z * np.sqrt(2), k, np.inf))
        pares.append({"modelo_a": a, "modelo_b": b, "dif_rank": medios[a] - medios[b], "p_nemenyi": p_nem})
    return {"chi2": float(chi2), "p": float(p), "k": k, "n": n,
            "ranks_medios": medios, "cd": float(cd), "pares": pd.DataFrame(pares)}


def comparar_pares(matriz: pd.DataFrame, razao: float, alpha: float = 0.05) -> pd.DataFrame:
    linhas = []
    for a, b in combinations(matriz.columns, 2):
        xa, xb = matriz[a].to_numpy(), matriz[b].to_numpy()
        if np.allclose(xa, xb):
            w, p_w = 0.0, 1.0
        else:
            w, p_w = stats.wilcoxon(xa, xb, zero_method="zsplit")
        t, p_t = t_corrigido(xa, xb, razao)
        d = xa - xb
        lo, hi = ic_nadeau_bengio(d, razao, alpha)
        delta = cliffs_delta(xa, xb)
        linhas.append({
            "modelo_a": a, "modelo_b": b, "dif_media": d.mean(), "ic_lo": lo, "ic_hi": hi,
            "wilcoxon_W": float(w), "p_wilcoxon": float(p_w), "t_nb": float(t), "p_nb": float(p_t),
            "cliff_delta": delta, "magnitude": magnitude_cliff(delta),
        })
    df = pd.DataFrame(linhas)
    df["p_wilcoxon_holm"] = holm(df["p_wilcoxon"].tolist())
    df["p_nb_holm"] = holm(df["p_nb"].tolist())
    # conservador: exige Wilcoxon-Holm E t corrigido de Nadeau-Bengio (Holm) significativos,
    # porque folds de CV repetida se sobrepõem e o Wilcoxon sozinho tende a ser otimista
    df["significativo"] = (df["p_wilcoxon_holm"] < alpha) & (df["p_nb_holm"] < alpha)
    return df


# ------------------------------------------------------------ teste (holdout)


def mcnemar(y, pred_a, pred_b) -> dict:
    acerto_a, acerto_b = pred_a == y, pred_b == y
    b = int((acerto_a & ~acerto_b).sum())
    c = int((~acerto_a & acerto_b).sum())
    if b + c == 0:
        return {"b": b, "c": c, "estatistica": 0.0, "p": 1.0}
    if b + c < 25:
        p = float(stats.binomtest(b, b + c, 0.5).pvalue)
        return {"b": b, "c": c, "estatistica": float(min(b, c)), "p": p}
    chi2 = (abs(b - c) - 1) ** 2 / (b + c)
    return {"b": b, "c": c, "estatistica": float(chi2), "p": float(stats.chi2.sf(chi2, 1))}


def f1_macro_codigos(yt: np.ndarray, yp: np.ndarray, k: int) -> float:
    cm = np.bincount(yt * k + yp, minlength=k * k).reshape(k, k)
    tp = np.diag(cm)
    fp = cm.sum(0) - tp
    fn = cm.sum(1) - tp
    den = 2 * tp + fp + fn
    f1 = np.where(den > 0, 2 * tp / np.maximum(den, 1), 0.0)
    return float(f1.mean())


def bootstrap_f1_macro(yt: np.ndarray, yp: np.ndarray, k: int, n_boot: int, seed: int,
                       alpha: float = 0.05, bloco: int = 250) -> tuple[float, float, np.ndarray]:
    """IC percentil do F1-macro (labels fixos 0..k-1). yt/yp já codificados como inteiros."""
    rng = np.random.default_rng(seed)
    n = len(yt)
    valores = []
    for inicio in range(0, n_boot, bloco):
        c = min(bloco, n_boot - inicio)
        idx = rng.integers(0, n, size=(c, n))
        codigos = yt[idx] * k + yp[idx] + (np.arange(c)[:, None] * k * k)
        cm = np.bincount(codigos.ravel(), minlength=c * k * k).reshape(c, k, k)
        tp = np.diagonal(cm, axis1=1, axis2=2)
        fp = cm.sum(1) - tp
        fn = cm.sum(2) - tp
        den = 2 * tp + fp + fn
        f1 = np.where(den > 0, 2 * tp / np.maximum(den, 1), 0.0)
        valores.append(f1.mean(1))
    v = np.concatenate(valores)
    return float(np.quantile(v, alpha / 2)), float(np.quantile(v, 1 - alpha / 2)), v
