"""Figuras da E5 (geradas por script; nada desenhado a mao) - G02.

Cores fixas por modelo (a cor segue o modelo, nunca a posicao no ranking);
paleta categorica validada para daltonismo. A persistencia (baseline) usa cinza
neutro para nao competir com as tres familias.
"""
from __future__ import annotations

import textwrap
from pathlib import Path

import matplotlib

matplotlib.use("Agg")
import matplotlib.pyplot as plt  # noqa: E402
import numpy as np  # noqa: E402
import pandas as pd  # noqa: E402

CORES = {
    "persistencia": "#8a8984",
    "ridge": "#2a78d6",
    "random_forest": "#eb6834",
    "knn": "#1baf7a",
}
ROTULOS = {
    "persistencia": "Persistência (baseline)",
    "ridge": "Ridge (linear)",
    "random_forest": "Random Forest",
    "knn": "KNN (distância)",
}
TINTA = "#0b0b0b"
TINTA_2 = "#52514e"
GRADE = "#e4e3df"


def _estilo() -> None:
    plt.rcParams.update(
        {
            "figure.facecolor": "#fcfcfb",
            "axes.facecolor": "#fcfcfb",
            "axes.edgecolor": GRADE,
            "axes.labelcolor": TINTA_2,
            "axes.titlecolor": TINTA,
            "axes.titlesize": 12,
            "axes.titleweight": "bold",
            "axes.spines.top": False,
            "axes.spines.right": False,
            "xtick.color": TINTA_2,
            "ytick.color": TINTA,
            "font.size": 10,
            "grid.color": GRADE,
            "grid.linewidth": 0.8,
        }
    )


def _salvar(fig, caminho: Path, nota: str) -> None:
    # nota abaixo da area do grafico (bbox_inches="tight" amplia a figura para cabe-la)
    fig.text(0.01, -0.03, nota, fontsize=8, color=TINTA_2, ha="left", va="top", wrap=True)
    fig.savefig(caminho, dpi=150, bbox_inches="tight")
    plt.close(fig)


def _cor(modelo: str) -> str:
    return CORES.get(modelo, TINTA_2)


def _rot(modelo: str) -> str:
    return ROTULOS.get(modelo, modelo)


# ------------------------------------------------------------------ figura 1


def fig_mae_cv(matriz: pd.DataFrame, resumo: pd.DataFrame, destino: Path) -> None:
    fig, ax = plt.subplots(figsize=(8, 4.2))
    ordem = resumo["modelo"].tolist()[::-1]  # campeao no topo
    rng = np.random.default_rng(0)
    for i, m in enumerate(ordem):
        valores = matriz[m].to_numpy()
        jitter = rng.uniform(-0.18, 0.18, len(valores))
        ax.scatter(valores, i + jitter, s=12, color=_cor(m), alpha=0.35, linewidths=0)
        r = resumo.set_index("modelo").loc[m]
        ax.errorbar(
            r["mae_media_pp"], i,
            xerr=[[r["mae_media_pp"] - r["mae_ic95_inferior_pp"]],
                  [r["mae_ic95_superior_pp"] - r["mae_media_pp"]]],
            fmt="o", color=_cor(m), ecolor=TINTA, elinewidth=2, capsize=4,
            markersize=9, markeredgecolor="#fcfcfb", markeredgewidth=2, zorder=3,
        )
        ax.text(r["mae_ic95_superior_pp"] + 0.08, i + 0.28,
                f"{r['mae_media_pp']:.2f} [{r['mae_ic95_inferior_pp']:.2f}; "
                f"{r['mae_ic95_superior_pp']:.2f}]",
                fontsize=9, color=TINTA, va="center")
    ax.set_yticks(range(len(ordem)), [_rot(m) for m in ordem])
    ax.set_xlabel("MAE no fold de validação externo (pontos percentuais; menor é melhor)")
    ax.set_title("Erro em CV repetida 5×10 aninhada: média e IC 95% corrigido")
    ax.grid(axis="x")
    ax.set_ylim(-0.6, len(ordem) - 0.4)
    _salvar(fig, destino,
            "Pontos claros: os 50 folds externos (mesmos para todos os modelos). "
            "Ponto cheio e barra: média e IC 95% com variância corrigida de Nadeau–Bengio.")


# ------------------------------------------------------------------ figura 2


def fig_diferencas(pares: pd.DataFrame, dmin: float, destino: Path) -> None:
    dados = pares.iloc[::-1].reset_index(drop=True)
    fig, ax = plt.subplots(figsize=(8.5, 0.55 * len(dados) + 1.8))
    ax.axvspan(-dmin, dmin, color=GRADE, alpha=0.7, zorder=0)
    ax.axvline(0, color=TINTA_2, linewidth=1)
    for i, r in dados.iterrows():
        ax.errorbar(
            r["ganho_mae_pp"], i,
            xerr=[[r["ganho_mae_pp"] - r["ganho_ic95_inferior_pp"]],
                  [r["ganho_ic95_superior_pp"] - r["ganho_mae_pp"]]],
            fmt="o", color=_cor(r["modelo_a"]), ecolor=TINTA, elinewidth=2,
            capsize=4, markersize=8, markeredgecolor="#fcfcfb", markeredgewidth=2, zorder=3,
        )
        ax.text(max(r["ganho_ic95_superior_pp"], dmin) + 0.1, i,
                f"p Holm: Wilcoxon {r['p_holm_wilcoxon']:.3g} · corrigido "
                f"{r['p_holm_nadeau_bengio']:.3g}",
                fontsize=8, color=TINTA_2, va="center")
    ax.set_yticks(range(len(dados)),
                  [f"{_rot(a)}  vs  {_rot(b)}" for a, b in zip(dados["modelo_a"], dados["modelo_b"])])
    ax.set_xlabel("Ganho de MAE do primeiro modelo sobre o segundo (p.p.; > 0 = primeiro erra menos)")
    ax.set_title("Comparações pareadas: ganho de MAE e IC 95% corrigido")
    ax.grid(axis="x")
    _salvar(fig, destino,
            f"Faixa cinza: |ganho| < {dmin:g} p.p., diferença mínima considerada relevante "
            "(definida antes dos resultados). Cor do ponto: modelo com menor MAE médio.")


# ------------------------------------------------------------------ figura 3


def fig_residuos(y: np.ndarray, pred_media: dict, campeao: str, destino: Path) -> None:
    fig, eixos = plt.subplots(1, 2, figsize=(10, 4.4))
    pred = pred_media[campeao]
    ax = eixos[0]
    ax.plot([0, 100], [0, 100], color=TINTA_2, linewidth=1, linestyle="--")
    ax.scatter(y, pred, s=10, color=_cor(campeao), alpha=0.45, linewidths=0)
    ax.set_xlim(0, 100)
    ax.set_ylim(0, 100)
    ax.set_xlabel("Perda observada em 2024 (%)")
    ax.set_ylabel("Perda prevista fora do fold (%)")
    ax.set_title(f"{_rot(campeao)}: previsto × observado")
    ax.grid()

    ax = eixos[1]
    for m in ("persistencia", campeao):
        residuo = y - pred_media[m]
        ax.scatter(y, residuo, s=10, color=_cor(m), alpha=0.4, linewidths=0, label=_rot(m))
    ax.axhline(0, color=TINTA_2, linewidth=1)
    ax.set_xlabel("Perda observada em 2024 (%)")
    ax.set_ylabel("Resíduo: observado − previsto (p.p.)")
    ax.set_title("Resíduos contra o valor observado")
    ax.legend(frameon=False, loc="upper left", fontsize=9)
    ax.grid()
    fig.tight_layout()
    _salvar(fig, destino,
            "Previsão fora do fold: média das 10 repetições para cada um dos 1.166 municípios "
            "do treino. Linha tracejada: previsão perfeita.")


# ------------------------------------------------------------------ figura 4


def fig_importancia(importancia: pd.DataFrame, destino: Path, top: int = 15) -> None:
    dados = importancia.head(top).iloc[::-1]
    fig, ax = plt.subplots(figsize=(9, 0.38 * len(dados) + 1.6))
    modelo = importancia["modelo"].iloc[0]
    ax.barh(range(len(dados)), dados["aumento_mae_media_pp"], height=0.6,
            color=_cor(modelo), xerr=dados["aumento_mae_desvio_pp"],
            error_kw={"ecolor": TINTA, "elinewidth": 1.5, "capsize": 3})
    rotulos = [
        f"{c} — {textwrap.shorten(str(d), 55, placeholder='…')}" if c != d else c
        for c, d in zip(dados["preditor"], dados["descricao"])
    ]
    ax.set_yticks(range(len(dados)), rotulos, fontsize=8.5)
    ax.axvline(0, color=TINTA_2, linewidth=1)
    ax.set_xlabel("Aumento do MAE ao embaralhar o preditor (p.p.)")
    ax.set_title(f"Importância por permutação — {_rot(modelo)} (top {len(dados)})")
    ax.grid(axis="x")
    _salvar(fig, destino,
            "Medida nos 5 folds de validação da 1ª repetição, com o modelo ajustado só no treino "
            "de cada fold. Barra de erro: desvio entre folds. Preditores correlacionados "
            "dividem a importância entre si.")


# ------------------------------------------------------------------ figura 5


def fig_subgrupos(subgrupos: pd.DataFrame, campeao: str, destino: Path) -> None:
    modelos = ["persistencia", campeao]
    dados = subgrupos[subgrupos["modelo"].isin(modelos)]
    grupos = list(dict.fromkeys(dados["subgrupo"]))[::-1]
    fig, ax = plt.subplots(figsize=(8.5, 0.45 * len(grupos) + 1.6))
    deslocamento = {"persistencia": -0.15, campeao: 0.15}
    for m in modelos:
        d = dados[dados["modelo"] == m].set_index("subgrupo").loc[grupos]
        pos = np.arange(len(grupos)) + deslocamento[m]
        ax.errorbar(
            d["mae_pp"], pos,
            xerr=[d["mae_pp"] - d["mae_ic95_inferior_pp"], d["mae_ic95_superior_pp"] - d["mae_pp"]],
            fmt="o", color=_cor(m), ecolor=_cor(m), elinewidth=2, capsize=3,
            markersize=7, markeredgecolor="#fcfcfb", markeredgewidth=1.5, label=_rot(m),
        )
    n = dados.drop_duplicates("subgrupo").set_index("subgrupo")["n_municipios"]
    ax.set_yticks(range(len(grupos)), [f"{g} (n={n[g]})" for g in grupos])
    ax.set_xlabel("MAE fora do fold (p.p.)")
    ax.set_title("Erro por subgrupo: IC 95% por bootstrap de municípios")
    ax.legend(frameon=False, loc="lower right", fontsize=9)
    ax.grid(axis="x")
    _salvar(fig, destino,
            "Subgrupos com n < 30 (ex.: PI e RIDE) têm IC largo e não sustentam conclusões. "
            "Só municípios do treino; o holdout não foi usado.")


def gerar_figuras(
    destino: Path, *, matriz, resumo, pares, dmin, y, pred_media, campeao, importancia, subgrupos
) -> None:
    destino.mkdir(parents=True, exist_ok=True)
    _estilo()
    fig_mae_cv(matriz, resumo, destino / "figura-e5-01-mae-cv-ic.png")
    fig_diferencas(pares, dmin, destino / "figura-e5-02-comparacoes-pareadas.png")
    fig_residuos(y, pred_media, campeao, destino / "figura-e5-03-residuos.png")
    fig_importancia(importancia, destino / "figura-e5-04-importancia-atributos.png")
    fig_subgrupos(subgrupos, campeao, destino / "figura-e5-05-erro-por-subgrupo.png")
