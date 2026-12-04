"""Comparacao estatistica da E5 - G02.

Protocolo (justificativas em `docs/decisoes-tecnicas.md`, secoes 1 e 3):

  1. Usa SO o conjunto de treino (1.166 municipios). O holdout de teste nao e
     carregado: ele fica reservado para uma unica confirmacao final.
  2. `RepeatedKFold` 5 x 10 com a seed do projeto -> 50 folds externos, os
     MESMOS para todos os modelos (comparacao pareada).
  3. Busca aninhada: em cada fold externo, um `GridSearchCV` de 3 folds
     escolhe os hiperparametros usando apenas a parte de treino daquele fold.
     A parte de validacao do fold externo so e usada para medir o erro.
  4. Selecao de preditores por ausentes, recorte, imputacao e padronizacao
     ficam DENTRO do Pipeline: sao reajustados em cada fold.
  5. Friedman (>= 3 modelos) + Wilcoxon pareado com Holm (post-hoc do curso) e,
     como teste conservador, o t pareado corrigido de Nadeau-Bengio com Holm.
     IC 95 % pela variancia corrigida; efeito = diferenca de MAE em p.p.

Saidas: tabelas `reports/tables/cv-repetida-*.csv`, `teste-*.csv`,
`erro-subgrupos.csv`, `alerta-limites.csv`, `importancia-atributos.csv`,
figuras `reports/figures/figura-e5-*.png` e linhas em `experiments/runs.csv`.
"""
from __future__ import annotations

import itertools
import json
from collections import Counter
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

import numpy as np
import pandas as pd
from joblib import Parallel, delayed
from sklearn.base import clone
from sklearn.inspection import permutation_importance
from sklearn.metrics import mean_absolute_error, mean_squared_error
from sklearn.model_selection import GridSearchCV, KFold, LeaveOneGroupOut, RepeatedKFold
from sklearn.pipeline import Pipeline

from src.data.carregar import ALVO_T, ALVO_T1, colunas_indicadores
from src.evaluation import estatistica as est
from src.features.preparacao import SeletorAusencia, construir_preprocessador
from src.models.modelagem import BUILDERS, _registrar_runs

BASELINE = "persistencia"


# ------------------------------------------------------------------ modelos


def _pipeline_modelo(cfg: dict, familia: str, seed: int) -> Pipeline:
    limite = float(cfg["dados"]["max_ausentes_preditor"])
    return Pipeline(
        [
            ("selecao", SeletorAusencia(limite=limite)),
            ("preparacao", construir_preprocessador(cfg)),
            ("modelo", BUILDERS[familia](seed)),
        ]
    )


def _metricas(y, pred) -> tuple[float, float]:
    return (
        float(mean_absolute_error(y, pred)),
        float(np.sqrt(mean_squared_error(y, pred))),
    )


def _avaliar_fold(
    modelo: Pipeline,
    grade: dict[str, list],
    cv_interna: KFold,
    X: pd.DataFrame,
    y: pd.Series,
    idx_treino: np.ndarray,
    idx_validacao: np.ndarray,
    calcular_importancia: bool,
    n_rep_importancia: int,
    seed: int,
) -> dict[str, Any]:
    """Busca interna no treino do fold externo; mede so na validacao externa."""
    X_tr, y_tr = X.iloc[idx_treino], y.iloc[idx_treino]
    X_va, y_va = X.iloc[idx_validacao], y.iloc[idx_validacao]
    busca = GridSearchCV(
        clone(modelo),
        param_grid=grade,
        scoring="neg_mean_absolute_error",
        cv=cv_interna,
        refit=True,
        n_jobs=1,
    )
    busca.fit(X_tr, y_tr)
    melhor = busca.best_estimator_
    pred_va = melhor.predict(X_va)
    mae_va, rmse_va = _metricas(y_va, pred_va)
    mae_tr, _ = _metricas(y_tr, melhor.predict(X_tr))
    importancia = None
    if calcular_importancia:
        resultado = permutation_importance(
            melhor,
            X_va,
            y_va,
            scoring="neg_mean_absolute_error",
            n_repeats=n_rep_importancia,
            random_state=seed,
            n_jobs=1,
        )
        importancia = resultado.importances_mean
    return {
        "mae": mae_va,
        "rmse": rmse_va,
        "mae_treino": mae_tr,
        "parametros": {k.removeprefix("modelo__"): v for k, v in busca.best_params_.items()},
        "pred": pred_va,
        "importancia": importancia,
        "excluidas": list(melhor.named_steps["selecao"].excluidas_),
    }


# ------------------------------------------------------------------ execucao


def executar_avaliacao(cfg: dict, raiz: Path, commit: str) -> dict[str, pd.DataFrame]:
    dados = cfg["dados"]
    validacao = cfg["validacao"]
    teste_cfg = cfg["teste_estatistico"]
    seed = int(cfg["project"]["seed"])
    processados = raiz / dados["processed"]
    tabelas = raiz / cfg["saidas"]["tabelas"]
    figuras = raiz / cfg["saidas"]["figuras"]

    caminho_treino = processados / "treino.csv"
    if not caminho_treino.is_file():
        raise SystemExit("treino.csv ausente; execute antes as etapas 'dados' e 'features'")
    treino = pd.read_csv(caminho_treino)  # o holdout (teste.csv) NAO e lido na E5

    candidatos = [ALVO_T] + colunas_indicadores(treino)
    X, y = treino[candidatos], treino[ALVO_T1]
    n = len(treino)

    n_splits, n_repeats = int(validacao["n_splits"]), int(validacao["n_repeats"])
    externa = RepeatedKFold(n_splits=n_splits, n_repeats=n_repeats, random_state=seed)
    folds = list(externa.split(X))
    interna = KFold(n_splits=int(cfg["busca"]["cv_interna"]), shuffle=True, random_state=seed)
    n_treino_medio = float(np.mean([len(tr) for tr, _ in folds]))
    n_teste_medio = float(np.mean([len(va) for _, va in folds]))
    n_jobs = int(validacao.get("n_jobs", -1))
    n_rep_imp = int(cfg.get("importancia", {}).get("n_repeticoes", 5))

    modelos = [BASELINE] + [m for m in cfg["modelos"] if m != "baseline"]
    familias = {BASELINE: "baseline"}
    linhas_folds: list[dict[str, Any]] = []
    oof = {m: np.full((n_repeats, n), np.nan) for m in modelos}
    parametros: dict[str, list[dict]] = {}
    importancias: dict[str, np.ndarray] = {}
    excluidas: Counter = Counter()

    # baseline de persistencia: preve 2024 = perda de 2023 (nao ajusta nada)
    for i, (tr, va) in enumerate(folds):
        mae, rmse = _metricas(y.iloc[va], X[ALVO_T].iloc[va])
        mae_tr, _ = _metricas(y.iloc[tr], X[ALVO_T].iloc[tr])
        oof[BASELINE][i // n_splits, va] = X[ALVO_T].iloc[va].to_numpy()
        linhas_folds.append(
            {"repeticao": i // n_splits + 1, "fold": i % n_splits + 1, "modelo": BASELINE,
             "mae_validacao": mae, "rmse_validacao": rmse, "mae_treino": mae_tr,
             "n_treino": len(tr), "n_validacao": len(va), "hiperparametros": "{}"}
        )

    for nome in modelos[1:]:
        espec = cfg["modelos"][nome]
        familias[nome] = espec["familia"]
        grade = {f"modelo__{k}": v for k, v in espec["parametros"].items()}
        base = _pipeline_modelo(cfg, espec["familia"], seed)
        print(f"[avaliacao] {nome}: busca aninhada em {len(folds)} folds externos")
        resultados = Parallel(n_jobs=n_jobs)(
            delayed(_avaliar_fold)(base, grade, interna, X, y, tr, va,
                                   i < n_splits, n_rep_imp, seed)
            for i, (tr, va) in enumerate(folds)
        )
        parametros[nome] = [r["parametros"] for r in resultados]
        imps = [r["importancia"] for r in resultados if r["importancia"] is not None]
        importancias[nome] = np.vstack(imps)
        for i, ((tr, va), r) in enumerate(zip(folds, resultados)):
            excluidas.update(r["excluidas"])
            oof[nome][i // n_splits, va] = r["pred"]
            linhas_folds.append(
                {"repeticao": i // n_splits + 1, "fold": i % n_splits + 1, "modelo": nome,
                 "mae_validacao": r["mae"], "rmse_validacao": r["rmse"],
                 "mae_treino": r["mae_treino"], "n_treino": len(tr), "n_validacao": len(va),
                 "hiperparametros": json.dumps(r["parametros"], sort_keys=True)}
            )

    folds_df = pd.DataFrame(linhas_folds)
    matriz = folds_df.pivot_table(
        index=["repeticao", "fold"], columns="modelo", values="mae_validacao"
    )[modelos]
    matriz_rmse = folds_df.pivot_table(
        index=["repeticao", "fold"], columns="modelo", values="rmse_validacao"
    )[modelos]

    # ---------------------------------------------------------- resumo por modelo
    confianca = 1 - float(teste_cfg["alpha"])
    linhas_resumo = []
    for nome in modelos:
        media, desvio, lo, hi = est.media_ic_corrigido(
            matriz[nome].to_numpy(), n_treino_medio, n_teste_medio, confianca
        )
        r_media, r_desvio, r_lo, r_hi = est.media_ic_corrigido(
            matriz_rmse[nome].to_numpy(), n_treino_medio, n_teste_medio, confianca
        )
        treino_mae = folds_df.loc[folds_df["modelo"] == nome, "mae_treino"].mean()
        if nome == BASELINE:
            moda, freq = "{}", len(folds)
        else:
            contagem = Counter(json.dumps(p, sort_keys=True) for p in parametros[nome])
            moda, freq = contagem.most_common(1)[0]
        linhas_resumo.append(
            {"modelo": nome, "familia": familias[nome],
             "mae_media_pp": media, "mae_desvio_pp": desvio,
             "mae_ic95_inferior_pp": lo, "mae_ic95_superior_pp": hi,
             "rmse_media_pp": r_media, "rmse_desvio_pp": r_desvio,
             "rmse_ic95_inferior_pp": r_lo, "rmse_ic95_superior_pp": r_hi,
             "mae_treino_media_pp": treino_mae,
             "hiperparametros_mais_frequentes": moda,
             "folds_com_esses_hiperparametros": f"{freq}/{len(folds)}"}
        )
    resumo = pd.DataFrame(linhas_resumo).sort_values("mae_media_pp", ignore_index=True)
    resumo.insert(0, "posicao", range(1, len(resumo) + 1))
    postos = est.postos_medios(matriz.to_numpy())
    resumo["posto_medio_friedman"] = resumo["modelo"].map(dict(zip(modelos, postos)))
    campeao, segundo = resumo["modelo"].iloc[0], resumo["modelo"].iloc[1]

    # ---------------------------------------------------------- testes
    fr = est.friedman(matriz.to_numpy())
    friedman_df = pd.DataFrame([{**fr, "alpha": teste_cfg["alpha"],
                                 "modelos": ", ".join(modelos)}])

    dmin = float(teste_cfg["diferenca_minima_pp"])
    alpha = float(teste_cfg["alpha"])
    ordem = resumo["modelo"].tolist()
    pares = list(itertools.combinations(ordem, 2))  # (melhor, pior) pela media
    linhas_pares = []
    for melhor, pior in pares:
        # ganho = MAE(pior) - MAE(melhor) > 0  =>  `melhor` erra menos
        t = est.t_corrigido(matriz[pior], matriz[melhor], n_treino_medio, n_teste_medio, confianca)
        w = est.wilcoxon_pareado(matriz[pior], matriz[melhor])
        linhas_pares.append(
            {"modelo_a": melhor, "modelo_b": pior,
             "ganho_mae_pp": t["delta_media"], "ganho_desvio_pp": t["delta_desvio"],
             "ganho_ic95_inferior_pp": t["ic_inferior"], "ganho_ic95_superior_pp": t["ic_superior"],
             "ganho_relativo_pct": 100 * t["delta_media"] / matriz[pior].mean(),
             "dz_cohen": t["dz"],
             "t_corrigido": t["t"], "p_nadeau_bengio": t["p"],
             "W_wilcoxon": w["W"], "p_wilcoxon": w["p"],
             "r_rank_bisserial": w["r_rank_bisserial"],
             "folds_a_vence": int((matriz[melhor] < matriz[pior]).sum()),
             "envolve_campeao": melhor == campeao or pior == campeao,
             "envolve_baseline": BASELINE in (melhor, pior)}
        )
    pares_df = pd.DataFrame(linhas_pares)
    pares_df["p_holm_wilcoxon"] = est.holm(pares_df["p_wilcoxon"].tolist())
    pares_df["p_holm_nadeau_bengio"] = est.holm(pares_df["p_nadeau_bengio"].tolist())
    pares_df["conclusao"] = [_conclusao(r, alpha, dmin, fr["p"]) for r in pares_df.to_dict("records")]

    # ---------------------------------------------------------- erros fora do fold
    pred_media = {m: np.nanmean(oof[m], axis=0) for m in modelos}
    rng = np.random.default_rng(seed)
    n_boot = int(teste_cfg["n_bootstrap"])
    subgrupos = _subgrupos(treino)
    linhas_sub = []
    for rotulo, mascara in subgrupos:
        yy = y[mascara].to_numpy()
        for nome in modelos:
            b = est.bootstrap_mae(yy, pred_media[nome][mascara],
                                  None if nome == BASELINE else pred_media[BASELINE][mascara],
                                  n_boot, rng, confianca)
            linhas_sub.append(
                {"subgrupo": rotulo, "n_municipios": int(mascara.sum()), "modelo": nome,
                 "mae_pp": b["mae"], "mae_ic95_inferior_pp": b["mae_ic_inferior"],
                 "mae_ic95_superior_pp": b["mae_ic_superior"],
                 "delta_vs_persistencia_pp": b.get("delta"),
                 "delta_ic95_inferior_pp": b.get("delta_ic_inferior"),
                 "delta_ic95_superior_pp": b.get("delta_ic_superior"),
                 "amostra_pequena": bool(mascara.sum() < 30)}
            )
    subgrupos_df = pd.DataFrame(linhas_sub)

    limites = [float(v) for v in cfg.get("diagnostico", {}).get("limites_alerta_pct", [])]
    alerta_df = _tabela_alerta(y.to_numpy(), pred_media, modelos, limites)

    # ---------------------------------------------------------- importancia
    nomes_indicadores = _nomes_indicadores(raiz)
    imp = importancias[campeao]
    importancia_df = pd.DataFrame(
        {"preditor": candidatos,
         "descricao": [nomes_indicadores.get(c, "IAG2013 de 2023 (perda do ano anterior)"
                                             if c == ALVO_T else c) for c in candidatos],
         "aumento_mae_media_pp": imp.mean(axis=0),
         "aumento_mae_desvio_pp": imp.std(axis=0, ddof=1),
         "folds": imp.shape[0]}
    ).sort_values("aumento_mae_media_pp", ascending=False, ignore_index=True)
    importancia_df.insert(0, "modelo", campeao)

    # ---------------------------------------------------------- sensibilidade
    sensibilidade_df = None
    coluna_grupo = validacao.get("sensibilidade_agrupada")
    if coluna_grupo:
        sensibilidade_df = _sensibilidade_agrupada(
            cfg, treino, X, y, modelos, familias, interna, coluna_grupo, seed, n_jobs,
            n_boot, confianca, rng,
        )

    # ---------------------------------------------------------- gravacao
    def csv(df: pd.DataFrame, nome: str) -> None:
        df.to_csv(tabelas / nome, index=False, lineterminator="\n", float_format="%.4f")

    csv(folds_df, "cv-repetida-folds.csv")
    csv(resumo, "cv-repetida-resumo.csv")
    csv(friedman_df, "teste-friedman.csv")
    csv(pares_df, "teste-comparacoes-pareadas.csv")
    csv(subgrupos_df, "erro-subgrupos.csv")
    csv(alerta_df, "alerta-limites.csv")
    csv(importancia_df, "importancia-atributos.csv")
    if sensibilidade_df is not None:
        csv(sensibilidade_df, "sensibilidade-cv-por-uf.csv")
        geral = sensibilidade_df[sensibilidade_df["uf_fora"] == "todas"]
        print("[avaliacao] sensibilidade (deixa uma UF de fora):")
        print(geral[["modelo", "mae_pp", "delta_vs_persistencia_pp",
                     "delta_ic95_inferior_pp", "delta_ic95_superior_pp"]].to_string(index=False))

    from src.evaluation import figuras as fig

    fig.gerar_figuras(
        figuras, matriz=matriz, resumo=resumo, pares=pares_df, dmin=dmin,
        y=y.to_numpy(), pred_media=pred_media, campeao=campeao,
        importancia=importancia_df, subgrupos=subgrupos_df,
    )

    _registrar_runs_e5(cfg, raiz, commit, resumo, n_splits, n_repeats)

    print(f"[avaliacao] colunas excluidas pela regra de ausentes (em quantos fits): {dict(excluidas)}")
    print(f"[avaliacao] Friedman: chi2={fr['qui_quadrado']:.2f} p={fr['p']:.2g} W={fr['w_kendall']:.3f}")
    print(resumo[["posicao", "modelo", "mae_media_pp", "mae_ic95_inferior_pp",
                  "mae_ic95_superior_pp", "posto_medio_friedman"]].to_string(index=False))
    print(pares_df[["modelo_a", "modelo_b", "ganho_mae_pp", "ganho_ic95_inferior_pp",
                    "ganho_ic95_superior_pp", "p_holm_wilcoxon", "p_holm_nadeau_bengio",
                    "conclusao"]].to_string(index=False))
    print(f"[avaliacao] campeao={campeao} segundo={segundo}")
    return {"resumo": resumo, "pares": pares_df, "friedman": friedman_df}


# ------------------------------------------------------------------ auxiliares


def _conclusao(linha: dict, alpha: float, dmin: float, p_friedman: float) -> str:
    """Regra de decisao declarada ANTES de ver os resultados (decisoes-tecnicas, 3)."""
    if p_friedman >= alpha:
        return "sem diferenca global (Friedman nao significativo)"
    sig_w = linha["p_holm_wilcoxon"] < alpha
    sig_nb = linha["p_holm_nadeau_bengio"] < alpha
    lo, hi = linha["ganho_ic95_inferior_pp"], linha["ganho_ic95_superior_pp"]
    if not sig_w:
        return "sem evidencia de diferenca"
    if not sig_nb:
        return "so o Wilcoxon detecta; o teste corrigido nao confirma"
    if lo >= dmin:
        return "diferenca confirmada e relevante (IC inteiro acima do minimo relevante)"
    if hi < dmin:
        return "diferenca confirmada, mas menor que o minimo relevante"
    return "diferenca confirmada; relevancia pratica incerta (IC cruza o minimo relevante)"


def _sensibilidade_agrupada(
    cfg, treino, X, y, modelos, familias, interna, coluna, seed, n_jobs, n_boot, confianca, rng
) -> pd.DataFrame:
    """CV que deixa um grupo inteiro (UF) de fora: o modelo preve uma UF sem ter
    visto nenhum municipio dela nem do seu prestador estadual.

    Na CV por municipio, municipios do mesmo prestador estadual caem em treino e
    validacao do mesmo fold e compartilham indicadores financeiros quase iguais;
    o modelo pode aprender o padrao do prestador. Esta analise mede quanto do
    ganho sobrevive quando isso nao e possivel. Sao so 9 grupos de tamanhos muito
    diferentes, por isso nao ha teste de hipotese: so MAE e IC por bootstrap.
    """
    grupos = treino[coluna].to_numpy()
    folds = list(LeaveOneGroupOut().split(X, y, groups=grupos))
    pred = {BASELINE: X[ALVO_T].to_numpy(dtype=float)}
    for nome in modelos[1:]:
        espec = cfg["modelos"][nome]
        grade = {f"modelo__{k}": v for k, v in espec["parametros"].items()}
        base = _pipeline_modelo(cfg, familias[nome], seed)
        print(f"[avaliacao] sensibilidade {nome}: {len(folds)} folds (uma {coluna} fora)")
        resultados = Parallel(n_jobs=n_jobs)(
            delayed(_avaliar_fold)(base, grade, interna, X, y, tr, va, False, 0, seed)
            for tr, va in folds
        )
        p = np.full(len(y), np.nan)
        for (_, va), r in zip(folds, resultados):
            p[va] = r["pred"]
        pred[nome] = p

    linhas = []
    recortes = [("todas", np.ones(len(y), dtype=bool))] + [
        (g, grupos == g) for g in sorted(np.unique(grupos))
    ]
    for rotulo, mascara in recortes:
        yy = y.to_numpy()[mascara]
        for nome in modelos:
            b = est.bootstrap_mae(yy, pred[nome][mascara],
                                  None if nome == BASELINE else pred[BASELINE][mascara],
                                  n_boot, rng, confianca)
            linhas.append(
                {"esquema": f"deixa uma {coluna} de fora", "uf_fora": rotulo,
                 "n_municipios": int(mascara.sum()), "modelo": nome, "mae_pp": b["mae"],
                 "mae_ic95_inferior_pp": b["mae_ic_inferior"],
                 "mae_ic95_superior_pp": b["mae_ic_superior"],
                 "delta_vs_persistencia_pp": b.get("delta"),
                 "delta_ic95_inferior_pp": b.get("delta_ic_inferior"),
                 "delta_ic95_superior_pp": b.get("delta_ic_superior")}
            )
    return pd.DataFrame(linhas)


def _subgrupos(treino: pd.DataFrame) -> list[tuple[str, np.ndarray]]:
    grupos = [("Nordeste (treino)", np.ones(len(treino), dtype=bool))]
    grupos.append(("PE+BA", treino["subgrupo_pe_ba"].astype(bool).to_numpy()))
    grupos.append(("RIDE Petrolina-Juazeiro", treino["subgrupo_ride"].astype(bool).to_numpy()))
    for uf in sorted(treino["UF"].unique()):
        grupos.append((f"UF {uf}", (treino["UF"] == uf).to_numpy()))
    return [(r, m) for r, m in grupos if m.sum() > 0]


def _tabela_alerta(y, pred_media, modelos, limites) -> pd.DataFrame:
    linhas = []
    for lim in limites:
        real = y > lim
        for nome in modelos:
            prev = pred_media[nome] > lim
            vp = int((real & prev).sum())
            fn = int((real & ~prev).sum())
            fp = int((~real & prev).sum())
            linhas.append(
                {"limite_pct": lim, "modelo": nome, "municipios_acima": int(real.sum()),
                 "alertas_emitidos": int(prev.sum()), "verdadeiros_positivos": vp,
                 "falsos_negativos": fn, "falsos_positivos": fp,
                 "sensibilidade": vp / (vp + fn) if vp + fn else np.nan,
                 "precisao": vp / (vp + fp) if vp + fp else np.nan}
            )
    return pd.DataFrame(linhas)


def _nomes_indicadores(raiz: Path) -> dict[str, str]:
    perfil = raiz / "reports" / "tables" / "perfil-preditores-nordeste-ref2023.csv"
    if not perfil.is_file():
        return {}
    df = pd.read_csv(perfil)
    return dict(zip(df["codigo"], df["variavel"]))


def _registrar_runs_e5(cfg, raiz, commit, resumo, n_splits, n_repeats) -> None:
    agora = datetime.now(timezone.utc).isoformat(timespec="seconds")
    observacao_base = (
        f"E5: CV repetida {n_splits}x{n_repeats} aninhada (busca interna "
        f"{cfg['busca']['cv_interna']}-fold em cada fold externo); MAE medio dos "
        f"{n_splits * n_repeats} folds externos; holdout de teste intocado"
    )
    linhas = []
    for r in resumo.to_dict("records"):
        linhas.append(
            {"timestamp": agora, "modelo": r["modelo"], "familia": r["familia"],
             "hiperparametros": r["hiperparametros_mais_frequentes"],
             "seed": int(cfg["project"]["seed"]), "metrica": "MAE (p.p.)",
             "valor_treino": r["mae_treino_media_pp"], "valor_validacao": r["mae_media_pp"],
             "desvio": r["mae_desvio_pp"], "commit": commit,
             "observacao": f"{observacao_base}; hiperparametros escolhidos em "
                           f"{r['folds_com_esses_hiperparametros']} folds"}
        )
    _registrar_runs(raiz / cfg["saidas"]["runs"], linhas)
