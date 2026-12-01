"""Testes estatisticos e intervalos de confianca da E5 - G02.

Todas as funcoes recebem medidas PAREADAS por fold: a posicao `j` de cada vetor
e o mesmo fold (mesma repeticao, mesmos municipios) para todos os modelos.

Referencias usadas na justificativa (`docs/decisoes-tecnicas.md`, secao 3):
  * Demsar (2006): Friedman + post-hoc para >= 3 modelos em blocos pareados;
  * Nadeau & Bengio (2003) e Bouckaert & Frank (2004): correcao da variancia
    do t pareado quando os folds de uma CV repetida compartilham observacoes;
  * Holm (1979): controle do erro familiar em comparacoes multiplas.
"""
from __future__ import annotations

import numpy as np
from scipy import stats


def fator_correcao(n_medidas: int, n_treino: float, n_teste: float) -> float:
    """Fator de Nadeau-Bengio: 1/J + n_teste/n_treino.

    Na CV, os conjuntos de treino de folds diferentes se sobrepoem; a variancia
    ingenua (s^2 / J) subestima a incerteza. O termo n_teste/n_treino corrige
    essa dependencia (Bouckaert & Frank, 2004, para k-fold repetido).
    """
    return 1.0 / n_medidas + n_teste / n_treino


def media_ic_corrigido(
    valores: np.ndarray, n_treino: float, n_teste: float, confianca: float = 0.95
) -> tuple[float, float, float, float]:
    """Media, desvio (ddof=1) e IC t corrigido para a media de J medidas por fold."""
    valores = np.asarray(valores, dtype=float)
    j = len(valores)
    media = float(valores.mean())
    desvio = float(valores.std(ddof=1))
    erro = np.sqrt(fator_correcao(j, n_treino, n_teste)) * desvio
    t = stats.t.ppf(0.5 + confianca / 2, df=j - 1)
    return media, desvio, media - t * erro, media + t * erro


def t_corrigido(
    a: np.ndarray, b: np.ndarray, n_treino: float, n_teste: float, confianca: float = 0.95
) -> dict[str, float]:
    """t pareado corrigido (Nadeau-Bengio) para d = a - b, bilateral."""
    d = np.asarray(a, dtype=float) - np.asarray(b, dtype=float)
    j = len(d)
    media = float(d.mean())
    desvio = float(d.std(ddof=1))
    erro = np.sqrt(fator_correcao(j, n_treino, n_teste)) * desvio
    if erro == 0:
        estatistica, p = (0.0, 1.0) if media == 0 else (np.inf, 0.0)
    else:
        estatistica = media / erro
        p = float(2 * stats.t.sf(abs(estatistica), df=j - 1))
    t = stats.t.ppf(0.5 + confianca / 2, df=j - 1)
    return {
        "delta_media": media,
        "delta_desvio": desvio,
        "ic_inferior": media - t * erro,
        "ic_superior": media + t * erro,
        "t": float(estatistica),
        "p": float(p),
        # d de Cohen pareado (dz): diferenca media em unidades do desvio entre folds
        "dz": media / desvio if desvio > 0 else 0.0,
    }


def wilcoxon_pareado(a: np.ndarray, b: np.ndarray) -> dict[str, float]:
    """Wilcoxon signed-rank bilateral + correlacao rank-bisserial (efeito)."""
    d = np.asarray(a, dtype=float) - np.asarray(b, dtype=float)
    nz = d[d != 0]
    if len(nz) == 0:
        return {"W": 0.0, "p": 1.0, "r_rank_bisserial": 0.0}
    resultado = stats.wilcoxon(nz, alternative="two-sided")
    postos = stats.rankdata(np.abs(nz))
    positivos, negativos = postos[nz > 0].sum(), postos[nz < 0].sum()
    r = (positivos - negativos) / (positivos + negativos)
    return {"W": float(resultado.statistic), "p": float(resultado.pvalue), "r_rank_bisserial": float(r)}


def friedman(matriz: np.ndarray) -> dict[str, float]:
    """Friedman para J blocos (folds) x k modelos, com W de Kendall como efeito."""
    matriz = np.asarray(matriz, dtype=float)
    j, k = matriz.shape
    resultado = stats.friedmanchisquare(*[matriz[:, i] for i in range(k)])
    w = float(resultado.statistic) / (j * (k - 1))
    return {
        "qui_quadrado": float(resultado.statistic),
        "gl": k - 1,
        "p": float(resultado.pvalue),
        "w_kendall": w,
        "n_blocos": j,
        "k_modelos": k,
    }


def postos_medios(matriz: np.ndarray) -> np.ndarray:
    """Posto medio de cada modelo (1 = menor erro) entre os blocos."""
    return np.apply_along_axis(stats.rankdata, 1, np.asarray(matriz, dtype=float)).mean(axis=0)


def holm(pvalores: list[float]) -> list[float]:
    """p-valores ajustados de Holm-Bonferroni (mesma ordem da entrada)."""
    p = np.asarray(pvalores, dtype=float)
    m = len(p)
    ordem = np.argsort(p)
    ajustados = np.empty(m)
    acumulado = 0.0
    for posicao, indice in enumerate(ordem):
        acumulado = max(acumulado, (m - posicao) * p[indice])
        ajustados[indice] = min(1.0, acumulado)
    return ajustados.tolist()


def bootstrap_mae(
    y: np.ndarray,
    pred_a: np.ndarray,
    pred_b: np.ndarray | None,
    n_boot: int,
    rng: np.random.Generator,
    confianca: float = 0.95,
) -> dict[str, float]:
    """IC percentil do MAE de `pred_a` e, se dado, de MAE(a) - MAE(b), por municipio."""
    y = np.asarray(y, dtype=float)
    erro_a = np.abs(y - np.asarray(pred_a, dtype=float))
    n = len(y)
    indices = rng.integers(0, n, size=(n_boot, n))
    alfa = (1 - confianca) / 2
    saida = {
        "mae": float(erro_a.mean()),
        "mae_ic_inferior": float(np.quantile(erro_a[indices].mean(axis=1), alfa)),
        "mae_ic_superior": float(np.quantile(erro_a[indices].mean(axis=1), 1 - alfa)),
    }
    if pred_b is not None:
        erro_b = np.abs(y - np.asarray(pred_b, dtype=float))
        delta = (erro_a - erro_b)[indices].mean(axis=1)
        saida.update(
            {
                "delta": float((erro_a - erro_b).mean()),
                "delta_ic_inferior": float(np.quantile(delta, alfa)),
                "delta_ic_superior": float(np.quantile(delta, 1 - alfa)),
            }
        )
    return saida
