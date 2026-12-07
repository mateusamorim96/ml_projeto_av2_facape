"""Avaliação estatística dos modelos por ano e bloco espacial."""

import json
import sys
from itertools import combinations
from pathlib import Path

import numpy as np
import pandas as pd
from joblib import Parallel, delayed, parallel_config
from matplotlib.backends.backend_agg import FigureCanvasAgg
from matplotlib.figure import Figure
from scipy.stats import friedmanchisquare, rankdata, studentized_range
from sklearn.base import clone
from sklearn.metrics import average_precision_score, precision_score, recall_score
from sklearn.model_selection import GroupKFold
from threadpoolctl import threadpool_limits

if __package__ in (None, ""):
    sys.path.insert(0, str(Path(__file__).resolve().parents[2]))

from src.pipeline import _resolve_path, load_config, validate_columns
from src.train import FAMILIAS, choose_threshold, feats_of, feature_sets, make_pipeline, pick_best, tune

NOMES = {
    "persistencia": "Persistência",
    "logistic": "Regressão logística",
    "random_forest": "Random Forest",
    "gradient_boosting": "Gradient Boosting",
}


def folds_espaciais(base, repeticoes=3, n_splits=5, seed=42, inicio=2021, fim=2025):
    """Valida em blocos não vistos e treina em anos anteriores."""
    grupos = base["bloco_espacial"]
    anos = base["ano"]
    anos_validacao = [ano for ano in sorted(anos.unique()) if inicio <= ano <= fim]
    if not anos_validacao or anos.min() >= min(anos_validacao):
        raise ValueError(f"São necessários anos de treino anteriores à validação ({inicio}–{fim}).")
    for repeticao in range(repeticoes):
        divisor = GroupKFold(n_splits=n_splits, shuffle=True, random_state=seed + repeticao)
        for fold, (treino, teste) in enumerate(divisor.split(base, base["alvo"], grupos)):
            for ano in anos_validacao:
                yield repeticao, fold, ano, treino[anos.iloc[treino] < ano], teste[anos.iloc[teste] == ano]


def avaliar(base, modelos, folds, features):
    linhas, predicoes = [], []
    X, y = base[features], base["alvo"]
    for repeticao, fold, ano, treino, teste in folds:
        validacao = base.iloc[teste]
        y_teste = validacao["alvo"]
        if y_teste.nunique() < 2:
            raise ValueError(f"Fold {repeticao}/{fold} não contém as duas classes.")
        for nome, modelo in modelos.items():
            if modelo is None:
                scores = validacao["alvo_t1"]
            else:
                ajustado = clone(modelo).fit(X.iloc[treino], y.iloc[treino])
                scores = ajustado.predict_proba(X.iloc[teste])[:, 1]
            linhas.append({"repeticao": repeticao, "fold": fold, "ano": ano, "modelo": nome,
                           "average_precision": average_precision_score(y_teste, scores)})
            predicoes.append(validacao[["bloco_espacial", "alvo"]].assign(
                repeticao=repeticao, modelo=nome, pontuacao=scores,
            ))
    return pd.DataFrame(linhas), pd.concat(predicoes, ignore_index=True)


def intervalo_blocos(predicoes, repeticoes_bootstrap=10000, seed=42):
    """Bootstrap de blocos nas previsões já obtidas, sem reajustar modelos."""
    rng = np.random.default_rng(seed)
    blocos = predicoes["bloco_espacial"].unique()
    amostras = rng.choice(blocos, size=(repeticoes_bootstrap, len(blocos)), replace=True)
    saida = []
    for nome, dados in predicoes.groupby("modelo", sort=False):
        ap_global = np.mean([
            average_precision_score(parte["alvo"], parte["pontuacao"])
            for _, parte in dados.groupby("repeticao", sort=False)
        ])
        estimativas = []
        for amostra in amostras:
            pesos = pd.Series(amostra).value_counts()
            valores = []
            for _, parte in dados.groupby("repeticao", sort=False):
                peso = parte["bloco_espacial"].map(pesos).fillna(0)
                if parte.loc[peso > 0, "alvo"].nunique() < 2:
                    continue
                valores.append(average_precision_score(parte["alvo"], parte["pontuacao"], sample_weight=peso))
            if valores:
                estimativas.append(np.mean(valores))
        if len(estimativas) < repeticoes_bootstrap * 0.9:
            raise ValueError("Amostras bootstrap insuficientes com ambas as classes.")
        inferior, superior = np.percentile(estimativas, [2.5, 97.5])
        saida.append({"modelo": nome, "ap_global_media": ap_global,
                      "ic95_inferior": inferior, "ic95_superior": superior})
    return pd.DataFrame(saida)


def comparar(resultados):
    matriz = resultados.pivot(index=["repeticao", "fold", "ano"], columns="modelo", values="average_precision")
    if matriz.isna().any().any():
        raise ValueError("Resultados incompletos para os folds compartilhados.")
    pares = []
    valores = matriz.to_numpy()
    ranks = np.apply_along_axis(rankdata, 1, -valores)
    n, k = valores.shape
    for i, j in combinations(range(k), 2):
        a, b = valores[:, i], valores[:, j]
        diferencas = a[:, None] - b[None, :]
        delta = (np.count_nonzero(diferencas > 0) - np.count_nonzero(diferencas < 0)) / diferencas.size
        q = abs(ranks[:, i].mean() - ranks[:, j].mean()) / np.sqrt(k * (k + 1) / (6 * n))
        pares.append({"modelo_a": matriz.columns[i], "modelo_b": matriz.columns[j],
                      "delta_cliff": delta,
                      "p_nemenyi": studentized_range.sf(q * np.sqrt(2), k, np.inf) if k >= 3 else np.nan})
    if k >= 3:
        teste = friedmanchisquare(*valores.T)
        omnibus = pd.DataFrame([{"estatistica": teste.statistic, "p_valor": teste.pvalue}])
    else:
        omnibus = pd.DataFrame(columns=["estatistica", "p_valor"])
    return omnibus, pd.DataFrame(pares, columns=["modelo_a", "modelo_b", "delta_cliff", "p_nemenyi"])


def avaliar_fold(base, cfg, externo):
    repeticao, fold, ano, treino, _ = externo
    limiares = []
    base_treino = base.iloc[treino]
    ano_interno = int(base_treino["ano"].max())
    internos = [
        (f"f{i}", tr, va)
        for _, i, _, tr, va in folds_espaciais(
            base_treino, repeticoes=1, n_splits=3, seed=cfg["seed"],
            inicio=ano_interno, fim=ano_interno,
        )
    ]
    # Apenas essas linhas têm predições fora da amostra no treino interno.
    oof = np.sort(np.concatenate([va for _, _, va in internos]))
    y_interno = base_treino["alvo"].iloc[oof]
    modelos = {"persistencia": None}
    escolhas = {}
    for nome in FAMILIAS:
        candidatos = tune(nome, cfg, base_treino, internos, cfg)
        melhor = candidatos[pick_best(candidatos)]
        modelos[nome] = make_pipeline(nome, melhor["params"], cfg)
        escolhas[nome] = (melhor["params"], choose_threshold(y_interno, melhor["oof"][oof]))

    scores, previsoes = avaliar(base, modelos, [externo], feats_of(cfg))
    for nome, (params, ponto) in escolhas.items():
        dados = previsoes.loc[previsoes["modelo"] == nome]
        sinal = dados["pontuacao"] >= ponto["c"]
        limiares.append({
            "repeticao": repeticao, "fold": fold, "ano": ano, "modelo": nome,
            "parametros": json.dumps(params, sort_keys=True), "limiar_c": ponto["c"],
            "precisao": precision_score(dados["alvo"], sinal, zero_division=0),
            "revocacao": recall_score(dados["alvo"], sinal, zero_division=0),
        })
    print(f"Concluído: repetição {repeticao + 1}, fold {fold + 1}, ano {ano}", flush=True)
    return scores, previsoes, pd.DataFrame(limiares)


def avaliar_modelos(base, cfg, jobs):
    anos = sorted(base["ano"].unique())
    if len(anos) < 4:
        raise ValueError("A validação aninhada requer ao menos quatro anos no período de treino.")
    inicio, fim = anos[-2:]
    cv = cfg["cv"]
    externos = folds_espaciais(
        base, cv["n_repeats"], cv["n_splits"], cfg["seed"], inicio=inicio, fim=fim,
    )
    with parallel_config(backend="loky", inner_max_num_threads=1):
        saidas = Parallel(n_jobs=jobs)(
            delayed(avaliar_fold)(base, cfg, externo) for externo in externos
        )
    resultados, predicoes, limiares = zip(*saidas)
    return (pd.concat(resultados, ignore_index=True), pd.concat(predicoes, ignore_index=True),
            pd.concat(limiares, ignore_index=True))


def grafico(resumo, destino):
    dados = resumo.sort_values("ap_global_media")
    fig = Figure(figsize=(7.5, 3.6), layout="constrained")
    FigureCanvasAgg(fig)
    ax = fig.subplots()
    linhas = np.arange(len(dados))
    ax.barh(linhas, dados["ap_global_media"], color="#42697a", height=0.6, zorder=2)
    ax.hlines(linhas, dados["ic95_inferior"], dados["ic95_superior"], color="#172f3a", linewidth=2, zorder=3)
    ax.plot(dados["ic95_inferior"], linhas, "|", color="#172f3a", markersize=10, zorder=3)
    ax.plot(dados["ic95_superior"], linhas, "|", color="#172f3a", markersize=10, zorder=3)
    ax.set_yticks(linhas, dados["modelo"].map(NOMES))
    ax.set_xlim(left=0)
    ax.set_xlabel("Average precision global média (IC 95% por blocos)")
    ax.grid(axis="x", alpha=0.25)
    ax.spines[["top", "right"]].set_visible(False)
    fig.savefig(destino, dpi=180)


def main():
    cfg = feature_sets(load_config())["sem_dist_via_principal_km"]
    avaliacao = cfg["evaluation"]
    bootstrap, jobs = avaliacao["bootstrap_reps"], avaliacao["jobs"]
    if type(bootstrap) is not int or bootstrap < 100:
        raise ValueError("evaluation.bootstrap_reps deve ser um inteiro de valor pelo menos 100.")
    if type(jobs) is not int or (jobs < 1 and jobs != -1):
        raise ValueError("evaluation.jobs deve ser um inteiro positivo ou -1.")

    # Evita sobrecarregar CPU durante a validação aninhada.
    cfg["model"]["random_forest"]["n_jobs"] = 1
    fim = min(cfg["split"]["train_end_year"], cfg["split"]["test_start_year"] - 1)
    base = pd.read_parquet(
        _resolve_path(cfg["data"]["path"]), filters=[("ano", "<=", fim)],
    ).reset_index(drop=True)

    validate_columns(base, cfg)
    if base[["alvo", "alvo_t1", "bloco_espacial", "ano"]].isna().any().any():
        raise ValueError("Alvo, alvo_t1, bloco espacial e ano não podem conter valores ausentes.")
    if set(base["alvo"].unique()) != {0, 1} or not set(base["alvo_t1"].unique()) <= {0, 1}:
        raise ValueError("Alvo e alvo_t1 devem ser binários, com ambas as classes no alvo.")

    with threadpool_limits(limits=1):
        resultados, predicoes, limiares = avaliar_modelos(base, cfg, jobs)
        resumo = resultados.groupby("modelo", as_index=False)["average_precision"].agg(
            media="mean", desvio_padrao="std",
        ).merge(intervalo_blocos(predicoes, bootstrap, cfg["seed"]), on="modelo")
        friedman, pares = comparar(resultados)

    saida = _resolve_path(avaliacao["report_dir"])
    tabelas = saida / "tables"
    figuras = saida / "figures"
    tabelas.mkdir(parents=True, exist_ok=True)
    figuras.mkdir(parents=True, exist_ok=True)
    for nome, tabela in {
        "resultados_folds": resultados, "resumo_modelos": resumo,
        "friedman": friedman, "comparacoes": pares, "limiares": limiares,
    }.items():
        tabela.to_csv(tabelas / f"t15_{nome}.csv", index=False)
    grafico(resumo, figuras / "fig09_ap_t15.png")
    print(resumo.to_string(index=False))
    print("Testes estatísticos são exploratórios: folds e anos não são independentes. "
          "Consulte docs/avaliacao-t15.md.")


if __name__ == "__main__":
    main()
