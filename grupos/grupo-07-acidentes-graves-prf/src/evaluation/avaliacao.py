"""Validação cruzada repetida, testes estatísticos, limiar de decisão,
avaliação no ano de teste, figuras e análise de erros."""
from __future__ import annotations

import time
from pathlib import Path

import matplotlib

matplotlib.use("Agg")
import matplotlib.pyplot as plt
import numpy as np
import pandas as pd
from scipy import stats
from sklearn.base import clone
from sklearn.inspection import permutation_importance
from sklearn.metrics import (
    average_precision_score, confusion_matrix, f1_score, precision_recall_curve,
    precision_score, recall_score, roc_auc_score,
)
from sklearn.model_selection import RepeatedStratifiedKFold

plt.rcParams.update({"figure.dpi": 110, "savefig.dpi": 150, "font.size": 10})

# ------------------------------------------------------------------ CV repetida


def cv_repetida(cfg: dict, pipelines: dict, X: pd.DataFrame, y: pd.Series):
    """Mesmos folds (mesma seed) para todos os modelos. Retorna:
    - notas: uma linha por (modelo, repetição, fold) com AUC-PR, ROC-AUC e treino
    - oof: probabilidades fora do fold da 1ª repetição (para escolher o limiar)
    """
    val = cfg["validacao"]
    seed = int(cfg["project"]["seed"])
    rskf = RepeatedStratifiedKFold(n_splits=val["n_splits"], n_repeats=val["n_repeats"], random_state=seed)
    folds = list(rskf.split(X, y))
    linhas = []
    oof = {nome: np.full(len(y), np.nan) for nome in pipelines}
    inicio = time.time()
    for i, (tr, te) in enumerate(folds):
        repeticao, fold = divmod(i, val["n_splits"])
        for nome, pipe in pipelines.items():
            modelo = clone(pipe).fit(X.iloc[tr], y.iloc[tr])
            p_te = modelo.predict_proba(X.iloc[te])[:, 1]
            p_tr = modelo.predict_proba(X.iloc[tr])[:, 1]
            linhas.append({
                "modelo": nome, "repeticao": repeticao, "fold": fold,
                "auc_pr": average_precision_score(y.iloc[te], p_te),
                "roc_auc": roc_auc_score(y.iloc[te], p_te),
                "auc_pr_treino": average_precision_score(y.iloc[tr], p_tr),
            })
            if repeticao == 0:
                oof[nome][te] = p_te
        if (i + 1) % val["n_splits"] == 0:
            print(f"[avaliacao] repetição {repeticao + 1}/{val['n_repeats']} ({time.time() - inicio:.0f}s)")
    return pd.DataFrame(linhas), oof


def ic_corrigido(valores: np.ndarray, n_treino: int, n_teste: int, alpha: float = 0.05):
    """IC da média com a correção de Nadeau & Bengio (2003) para CV repetida:
    os folds se sobrepõem, então a variância ingênua subestima a incerteza."""
    k = len(valores)
    media = float(np.mean(valores))
    var = float(np.var(valores, ddof=1))
    var_corr = (1.0 / k + n_teste / n_treino) * var
    t = stats.t.ppf(1 - alpha / 2, df=k - 1)
    meia = t * np.sqrt(var_corr)
    return media, media - meia, media + meia


def resumo_cv(notas: pd.DataFrame, n: int, cfg: dict) -> pd.DataFrame:
    k = cfg["validacao"]["n_splits"]
    n_teste = n // k
    n_treino = n - n_teste
    linhas = []
    for nome, g in notas.groupby("modelo", sort=False):
        media, lo, hi = ic_corrigido(g["auc_pr"].to_numpy(), n_treino, n_teste)
        linhas.append({
            "modelo": nome,
            "auc_pr_media": media, "auc_pr_desvio": g["auc_pr"].std(ddof=1),
            "auc_pr_ic95_inf": lo, "auc_pr_ic95_sup": hi,
            "roc_auc_media": g["roc_auc"].mean(), "roc_auc_desvio": g["roc_auc"].std(ddof=1),
            "auc_pr_treino_media": g["auc_pr_treino"].mean(),
        })
    return pd.DataFrame(linhas).sort_values("auc_pr_media", ascending=False).reset_index(drop=True)


def holm(pvalores: list[float]) -> list[float]:
    m = len(pvalores)
    ordem = np.argsort(pvalores)
    ajust = np.empty(m)
    acumulado = 0.0
    for posicao, idx in enumerate(ordem):
        valor = min(1.0, (m - posicao) * pvalores[idx])
        acumulado = max(acumulado, valor)
        ajust[idx] = acumulado
    return ajust.tolist()


def testes_estatisticos(notas: pd.DataFrame, resumo: pd.DataFrame, n: int, cfg: dict):
    """Friedman (todos os modelos, mesmos folds) + Wilcoxon pareado campeão × cada um,
    com correção de Holm, tamanho de efeito (correlação rank-bisserial) e IC da diferença."""
    alpha = cfg["teste_estatistico"]["alpha"]
    largo = notas.pivot_table(index=["repeticao", "fold"], columns="modelo", values="auc_pr")
    modelos = list(resumo["modelo"])
    friedman = stats.friedmanchisquare(*[largo[m].to_numpy() for m in modelos])
    campeao = modelos[0]
    k = cfg["validacao"]["n_splits"]
    n_teste = n // k
    n_treino = n - n_teste
    linhas = []
    for outro in modelos[1:]:
        dif = largo[campeao].to_numpy() - largo[outro].to_numpy()
        w = stats.wilcoxon(largo[campeao], largo[outro], zero_method="wilcox", alternative="two-sided")
        # correlação rank-bisserial pareada: (soma dos postos positivos - negativos) / soma total
        nz = dif[dif != 0]
        postos = stats.rankdata(np.abs(nz))
        r_rb = (postos[nz > 0].sum() - postos[nz < 0].sum()) / postos.sum() if len(nz) else 0.0
        media, lo, hi = ic_corrigido(dif, n_treino, n_teste)
        # t pareado corrigido (Nadeau & Bengio): mais conservador que o Wilcoxon,
        # que trata os 50 folds como independentes (eles compartilham dados)
        var_corr = (1 / len(dif) + n_teste / n_treino) * np.var(dif, ddof=1)
        t_corr = media / np.sqrt(var_corr) if var_corr > 0 else np.inf
        p_t = float(2 * stats.t.sf(abs(t_corr), df=len(dif) - 1))
        linhas.append({
            "comparacao": f"{campeao} × {outro}",
            "diferenca_media_auc_pr": media, "ic95_inf": lo, "ic95_sup": hi,
            "estatistica_w": float(w.statistic), "p_valor": float(w.pvalue),
            "efeito_rank_bisserial": float(r_rb),
            "p_valor_t_corrigido": p_t,
            "vitorias_campeao": int((dif > 0).sum()), "folds": len(dif),
        })
    tabela = pd.DataFrame(linhas)
    tabela["p_valor_holm"] = holm(tabela["p_valor"].tolist())
    tabela["p_t_corrigido_holm"] = holm(tabela["p_valor_t_corrigido"].tolist())
    # só chamamos de diferença real quando os dois testes concordam
    tabela["significativo"] = np.where((tabela["p_valor_holm"] < alpha) & (tabela["p_t_corrigido_holm"] < alpha), "sim", "não")
    return tabela, {"friedman_estatistica": float(friedman.statistic), "friedman_p": float(friedman.pvalue)}


# ------------------------------------------------------------- limiar e teste


def escolher_limiar(y: np.ndarray, p: np.ndarray, recall_alvo: float) -> float:
    """Maior limiar que ainda garante recall >= alvo nas previsões fora do fold."""
    precisao, recall, limiares = precision_recall_curve(y, p)
    ok = np.where(recall[:-1] >= recall_alvo)[0]
    return float(limiares[ok.max()]) if len(ok) else 0.5


def metricas_no_limiar(y, p, limiar) -> dict:
    pred = (p >= limiar).astype(int)
    tn, fp, fn, tp = confusion_matrix(y, pred, labels=[0, 1]).ravel()
    return {
        "limiar": limiar,
        "recall": recall_score(y, pred, zero_division=0),
        "precisao": precision_score(y, pred, zero_division=0),
        "f1": f1_score(y, pred, zero_division=0),
        "alertas_pct": float(pred.mean()),
        "vp": int(tp), "fp": int(fp), "fn": int(fn), "vn": int(tn),
    }


# -------------------------------------------------------------------- figuras


def salvar(fig, destino: Path) -> None:
    fig.tight_layout()
    fig.savefig(destino, bbox_inches="tight")
    plt.close(fig)


def figura_comparacao(resumo: pd.DataFrame, prevalencia: float, destino: Path) -> None:
    r = resumo.iloc[::-1]
    fig, ax = plt.subplots(figsize=(7, 3.6))
    erro = [r["auc_pr_media"] - r["auc_pr_ic95_inf"], r["auc_pr_ic95_sup"] - r["auc_pr_media"]]
    ax.barh(r["modelo"], r["auc_pr_media"], xerr=erro, color="#4c72b0", alpha=0.85, capsize=4)
    ax.axvline(prevalencia, color="#c44e52", ls="--", lw=1, label=f"prevalência = {prevalencia:.3f}")
    for i, v in enumerate(r["auc_pr_media"]):
        ax.text(v + 0.005, i, f"{v:.3f}", va="center", fontsize=9)
    ax.set_xlabel("AUC-PR (média em 5×10 folds, barra = IC 95% corrigido)")
    ax.set_title("Comparação dos modelos na validação cruzada repetida (2017–2024)")
    ax.legend(loc="lower right", fontsize=8)
    salvar(fig, destino)


def figura_curvas_pr(y_teste, probs: dict, prevalencia: float, destino: Path, ano: int) -> None:
    fig, ax = plt.subplots(figsize=(6, 4.6))
    for nome, p in probs.items():
        prec, rec, _ = precision_recall_curve(y_teste, p)
        ax.plot(rec, prec, lw=1.6, label=f"{nome} (AP={average_precision_score(y_teste, p):.3f})")
    ax.axhline(prevalencia, color="grey", ls="--", lw=1, label="acaso (prevalência)")
    ax.set_xlabel("Recall (proporção dos acidentes graves detectados)")
    ax.set_ylabel("Precisão")
    ax.set_title(f"Curvas precisão-recall no teste ({ano}, nunca visto)")
    ax.legend(fontsize=8)
    salvar(fig, destino)


def figura_matriz(m: dict, destino: Path, titulo: str) -> None:
    mat = np.array([[m["vn"], m["fp"]], [m["fn"], m["vp"]]])
    fig, ax = plt.subplots(figsize=(4.6, 3.9))
    ax.imshow(mat, cmap="Blues")
    for (i, j), v in np.ndenumerate(mat):
        ax.text(j, i, f"{v}", ha="center", va="center",
                color="white" if v > mat.max() / 2 else "black", fontsize=12)
    ax.set_xticks([0, 1], ["previsto não grave", "previsto grave"])
    ax.set_yticks([0, 1], ["real não grave", "real grave"])
    ax.set_title(titulo, fontsize=10)
    salvar(fig, destino)


def figura_importancia(imp: pd.DataFrame, destino: Path) -> None:
    top = imp.head(12).iloc[::-1]
    fig, ax = plt.subplots(figsize=(6.4, 4.2))
    ax.barh(top["atributo"], top["queda_auc_pr"], xerr=top["desvio"], color="#55a868", capsize=3)
    ax.set_xlabel("Queda média na AUC-PR ao embaralhar o atributo (teste)")
    ax.set_title("Importância por permutação — modelo campeão")
    salvar(fig, destino)


def figura_subgrupos(sub: pd.DataFrame, destino: Path) -> None:
    # para a rodovia, mostra só as 6 BRs com mais acidentes no teste (o resto fica na tabela)
    brs = sub[sub["grupo"] == "br"].nlargest(6, "n")
    sub = pd.concat([sub[sub["grupo"] != "br"], brs]).reset_index(drop=True)
    nomes = {"fase_dia": "fase", "uso_solo": "área", "tipo_pista": "pista", "br": "BR"}
    rotulos = [f"{nomes.get(g, g)}: {v} (n={n})" for g, v, n in zip(sub["grupo"], sub["valor"], sub["n"])]
    y = np.arange(len(sub))
    fig, ax = plt.subplots(figsize=(7.5, 0.33 * len(sub) + 1.6))
    ax.barh(y, sub["recall"], color="#8172b2", alpha=0.85, label="recall")
    ax.scatter(sub["precisao"], y, color="#dd8452", zorder=3, s=30, label="precisão")
    ax.set_yticks(y, rotulos, fontsize=9)
    ax.axvline(0.70, color="#c44e52", ls="--", lw=1, label="meta de recall 0,70")
    ax.set_xlim(0, 1.02)
    ax.set_xlabel("valor no limiar de decisão (teste)")
    ax.set_title("Desempenho por subgrupo no ano de teste")
    ax.legend(fontsize=8, loc="upper center", bbox_to_anchor=(0.5, -0.14), ncol=3, frameon=False)
    ax.invert_yaxis()
    salvar(fig, destino)


# ------------------------------------------------------- importância e erros


def importancia_permutacao(modelo, X, y, seed: int) -> pd.DataFrame:
    r = permutation_importance(modelo, X, y, scoring="average_precision", n_repeats=10,
                               random_state=seed, n_jobs=1)
    return (pd.DataFrame({"atributo": X.columns, "queda_auc_pr": r.importances_mean, "desvio": r.importances_std})
            .sort_values("queda_auc_pr", ascending=False).reset_index(drop=True))


def subgrupos(teste: pd.DataFrame, y, p, limiar, colunas: list[str], minimo: int = 80) -> pd.DataFrame:
    linhas = []
    for col in colunas:
        for valor, idx in teste.groupby(col, dropna=False).groups.items():
            idx = teste.index.get_indexer(idx)
            if len(idx) < minimo or y[idx].sum() < 10:
                continue
            m = metricas_no_limiar(y[idx], p[idx], limiar)
            linhas.append({"grupo": col, "valor": "ausente" if pd.isna(valor) else valor, "n": len(idx),
                           "graves": int(y[idx].sum()), "prevalencia": float(y[idx].mean()),
                           "recall": m["recall"], "precisao": m["precisao"],
                           "auc_pr": average_precision_score(y[idx], p[idx])})
    return pd.DataFrame(linhas)


def tres_erros(teste: pd.DataFrame, y, p, limiar) -> pd.DataFrame:
    """Os 2 falsos negativos com menor probabilidade e o falso positivo com maior."""
    df = teste.copy()
    df["real"] = y
    df["prob_grave"] = p
    fn = df[(df["real"] == 1) & (df["prob_grave"] < limiar)].nsmallest(2, "prob_grave").assign(tipo_erro="falso negativo")
    fp = df[(df["real"] == 0) & (df["prob_grave"] >= limiar)].nlargest(1, "prob_grave").assign(tipo_erro="falso positivo")
    colunas = ["tipo_erro", "data_inversa", "horario", "dia_semana", "br", "km", "municipio",
               "fase_dia", "condicao_metereologica", "tipo_pista", "tracado_via", "uso_solo", "prob_grave", "real"]
    return pd.concat([fn, fp])[colunas].reset_index(drop=True)
