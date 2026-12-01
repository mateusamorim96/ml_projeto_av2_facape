"""Avaliacao comparativa com CV temporal, teste Friedman-Nemenyi e figuras da E4."""

from __future__ import annotations

import json
from datetime import datetime, timezone
from pathlib import Path

import matplotlib

matplotlib.use("Agg")
import matplotlib.pyplot as plt
import numpy as np
import pandas as pd
import seaborn as sns
from scipy import stats
from sklearn.base import clone
from sklearn.metrics import mean_absolute_error, r2_score, root_mean_squared_error
from sklearn.model_selection import TimeSeriesSplit


def _nemenyi_pvalores_vs_referencia(
    matriz_erros: np.ndarray,
    idx_ref: int = 0,
) -> tuple[np.ndarray, float, list[float]]:
    """Calcula ranques medios de Friedman, Distancia Critica (CD) e p-valores de Nemenyi."""
    n_blocos, k_modelos = matriz_erros.shape
    ranques = np.apply_along_axis(stats.rankdata, 1, matriz_erros)
    ranques_medios = ranques.mean(axis=0)

    # Valor critico de Nemenyi: q_alpha = Q_{1-alpha}(k, inf) / sqrt(2)
    q_crit = float(stats.studentized_range.ppf(0.95, k_modelos, np.inf) / np.sqrt(2.0))
    se_rank = float(np.sqrt(k_modelos * (k_modelos + 1.0) / (6.0 * n_blocos)))
    cd = q_crit * se_rank

    pvalores = []
    for j in range(k_modelos):
        if j == idx_ref:
            pvalores.append(float("nan"))
        else:
            diff = abs(float(ranques_medios[j]) - float(ranques_medios[idx_ref]))
            q_stat = (diff / se_rank) * np.sqrt(2.0)
            pval = float(1.0 - stats.studentized_range.cdf(q_stat, k_modelos, np.inf))
            pvalores.append(min(max(pval, 0.0), 1.0))

    return ranques_medios, cd, pvalores


def avaliar_comparacao_modelos(
    modelos_ajustados: dict[str, dict],
    contexto: dict,
    cfg: dict,
    raiz: Path,
) -> pd.DataFrame:
    """Avalia baseline + 3 familias nos mesmos folds temporais e aplica Friedman-Nemenyi."""
    X_treino = contexto["X_treino"]
    y_treino = contexto["y_treino"]
    X_teste = contexto["X_teste"]
    y_teste = contexto["y_teste"]
    t_teste = contexto["t_teste"]

    n_splits = int(cfg["validacao"]["n_splits"])
    tscv = TimeSeriesSplit(n_splits=n_splits)
    folds_fixos = list(tscv.split(X_treino))

    todos_folds = []
    resumos = []
    regras_operacionais = []
    previsoes_teste = {}
    erros_abs_teste = {}

    for nome_modelo, info in modelos_ajustados.items():
        pipe = info["pipeline"]
        melhores_params = info["params"]

        registros_modelo = []
        residuos_oof = []

        for fold, (idx_tr, idx_va) in enumerate(folds_fixos, start=1):
            m_fold = clone(pipe)
            m_fold.fit(X_treino.iloc[idx_tr], y_treino.iloc[idx_tr])
            pred_va = np.clip(m_fold.predict(X_treino.iloc[idx_va]), 0.0, None)
            y_va = y_treino.iloc[idx_va].to_numpy()

            residuos_oof.append(y_va - pred_va)
            mae_f = float(mean_absolute_error(y_va, pred_va))
            rmse_f = float(root_mean_squared_error(y_va, pred_va))
            r2_f = float(r2_score(y_va, pred_va))

            reg = {
                "modelo": nome_modelo,
                "fold": fold,
                "n_treino": len(idx_tr),
                "n_validacao": len(idx_va),
                "mae_kw": round(mae_f, 4),
                "rmse_kw": round(rmse_f, 4),
                "r2": round(r2_f, 4),
            }
            registros_modelo.append(reg)
            todos_folds.append(reg)

        df_m = pd.DataFrame(registros_modelo)
        mae_media = float(df_m["mae_kw"].mean())
        mae_std = float(df_m["mae_kw"].std(ddof=1))
        rmse_media = float(df_m["rmse_kw"].mean())
        r2_media = float(df_m["r2"].mean())
        ic95 = float(1.96 * mae_std / np.sqrt(n_splits))

        # Ajuste final no treino completo e avaliacao unica no hold-out de teste
        m_final = clone(pipe)
        m_final.fit(X_treino, y_treino)
        pred_te = np.clip(m_final.predict(X_teste), 0.0, None)
        y_te_arr = y_teste.to_numpy()

        previsoes_teste[nome_modelo] = pred_te
        erros_abs_teste[nome_modelo] = np.abs(y_te_arr - pred_te)

        mae_te = float(mean_absolute_error(y_te_arr, pred_te))
        rmse_te = float(root_mean_squared_error(y_te_arr, pred_te))
        r2_te = float(r2_score(y_te_arr, pred_te))

        # Avaliacao da regra operacional da bomba de 2 cv (1,47 kW) com IC 95% empirico
        res_concat = np.concatenate(residuos_oof)
        margem_inf_95 = float(np.quantile(res_concat, 0.05))
        pred_inf_95 = pred_te + margem_inf_95
        acionar_bomba = pred_inf_95 >= 1.47
        real_suficiente = y_te_arr >= 1.47

        tp = int(np.sum(acionar_bomba & real_suficiente))
        fp = int(np.sum(acionar_bomba & (~real_suficiente)))
        fn = int(np.sum((~acionar_bomba) & real_suficiente))
        precisao_op = float(tp / (tp + fp)) if (tp + fp) > 0 else 0.0
        recall_op = float(tp / (tp + fn)) if (tp + fn) > 0 else 0.0

        regras_operacionais.append(
            {
                "modelo": nome_modelo,
                "ajuste_quantil_5pct_kw": round(margem_inf_95, 4),
                "horas_acionamento_seguro": int(np.sum(acionar_bomba)),
                "verdadeiros_positivos": tp,
                "falsos_positivos_risco_desarme": fp,
                "falsos_negativos_janela_perdida": fn,
                "precisao_operacional": round(precisao_op, 4),
                "cobertura_janelas_uteis": round(recall_op, 4),
            }
        )

        resumos.append(
            {
                "modelo": nome_modelo,
                "params": json.dumps(melhores_params, ensure_ascii=False, default=str),
                "cv_mae_media_kw": round(mae_media, 4),
                "cv_mae_std_kw": round(mae_std, 4),
                "cv_mae_ic95_kw": round(ic95, 4),
                "cv_rmse_media_kw": round(rmse_media, 4),
                "cv_r2_media": round(r2_media, 4),
                "teste_mae_kw": round(mae_te, 4),
                "teste_rmse_kw": round(rmse_te, 4),
                "teste_r2": round(r2_te, 4),
            }
        )

    df_folds_all = pd.DataFrame(todos_folds)
    df_resumo = pd.DataFrame(resumos)
    df_operacional = pd.DataFrame(regras_operacionais)

    # Teste estatistico de Friedman-Nemenyi sobre os 5 folds do TimeSeriesSplit
    nomes_modelos = list(modelos_ajustados.keys())
    pivot_mae = (
        df_folds_all.pivot(index="fold", columns="modelo", values="mae_kw")[nomes_modelos]
    )
    matriz_mae = pivot_mae.to_numpy()

    stat_friedman, pval_friedman = stats.friedmanchisquare(*[matriz_mae[:, j] for j in range(len(nomes_modelos))])
    ranques_medios, cd_nemenyi, pvals_nemenyi = _nemenyi_pvalores_vs_referencia(matriz_mae, idx_ref=0)

    mae_base_folds = matriz_mae[:, 0]
    err_base_teste = erros_abs_teste[nomes_modelos[0]]

    linhas_stat = []
    reducoes_pct = []
    cohen_ds = []
    wilcoxon_teste_p = []

    for j, nome in enumerate(nomes_modelos):
        mae_m_folds = matriz_mae[:, j]
        diff_folds = mae_base_folds - mae_m_folds
        sd_pooled = float(
            np.sqrt((np.var(mae_base_folds, ddof=1) + np.var(mae_m_folds, ddof=1)) / 2.0)
        )
        d_cohen = float(np.mean(diff_folds) / sd_pooled) if sd_pooled > 0 else 0.0
        red_pct = float((np.mean(mae_base_folds) - np.mean(mae_m_folds)) / np.mean(mae_base_folds) * 100.0)

        if j == 0:
            w_pval = float("nan")
        else:
            _, w_pval = stats.wilcoxon(err_base_teste, erros_abs_teste[nome])
            w_pval = float(w_pval)

        reducoes_pct.append(round(red_pct, 2))
        cohen_ds.append(round(d_cohen, 4))
        wilcoxon_teste_p.append(round(w_pval, 6) if not np.isnan(w_pval) else np.nan)

        linhas_stat.append(
            {
                "modelo": nome,
                "ranque_medio_friedman": round(float(ranques_medios[j]), 4),
                "friedman_chi2": round(float(stat_friedman), 4),
                "friedman_p_valor": round(float(pval_friedman), 6),
                "nemenyi_cd_alpha05": round(float(cd_nemenyi), 4),
                "nemenyi_p_valor_vs_baseline": round(float(pvals_nemenyi[j]), 6)
                if not np.isnan(pvals_nemenyi[j])
                else np.nan,
                "wilcoxon_p_valor_teste_vs_baseline": round(w_pval, 6)
                if not np.isnan(w_pval)
                else np.nan,
                "reducao_mae_cv_pct": round(red_pct, 2),
                "tamanho_efeito_cohen_d": round(d_cohen, 4),
            }
        )

    df_stat = pd.DataFrame(linhas_stat)
    df_resumo["ranque_friedman"] = df_stat["ranque_medio_friedman"]
    df_resumo["nemenyi_p_vs_baseline"] = df_stat["nemenyi_p_valor_vs_baseline"]
    df_resumo["wilcoxon_teste_p_vs_baseline"] = df_stat["wilcoxon_p_valor_teste_vs_baseline"]
    df_resumo["reducao_mae_cv_pct"] = reducoes_pct
    df_resumo["cohen_d_vs_baseline"] = cohen_ds

    pasta_tab = raiz / cfg["saidas"]["tabelas"]
    pasta_fig = raiz / cfg["saidas"]["figuras"]
    pasta_tab.mkdir(parents=True, exist_ok=True)
    pasta_fig.mkdir(parents=True, exist_ok=True)

    df_folds_all.to_csv(pasta_tab / "e4_cv_folds_detalhado.csv", index=False, encoding="utf-8")
    df_resumo.to_csv(pasta_tab / "e4_comparacao_modelos.csv", index=False, encoding="utf-8")
    df_stat.to_csv(pasta_tab / "e4_teste_estatistico_friedman_nemenyi.csv", index=False, encoding="utf-8")
    df_operacional.to_csv(pasta_tab / "e4_regra_decisao_operacional.csv", index=False, encoding="utf-8")

    # Registro append-only em experiments/runs.csv
    caminho_runs = raiz / cfg["saidas"]["runs"]
    caminho_runs.parent.mkdir(parents=True, exist_ok=True)
    ts_agora = datetime.now(timezone.utc).isoformat(timespec="seconds")
    novas_runs = pd.DataFrame(
        [
            {
                "timestamp_utc": ts_agora,
                "entrega": "E4",
                "modelo": r["modelo"],
                "params": r["params"],
                "seed": int(cfg["project"]["seed"]),
                "cv_mae": r["cv_mae_media_kw"],
                "cv_rmse": r["cv_rmse_media_kw"],
                "teste_mae": r["teste_mae_kw"],
                "teste_rmse": r["teste_rmse_kw"],
                "teste_r2": r["teste_r2"],
            }
            for _, r in df_resumo.iterrows()
        ]
    )
    if caminho_runs.is_file() and caminho_runs.stat().st_size > 0:
        novas_runs.to_csv(caminho_runs, mode="a", header=False, index=False, encoding="utf-8")
    else:
        novas_runs.to_csv(caminho_runs, index=False, encoding="utf-8")

    gerar_figuras_e4(
        df_folds_all=df_folds_all,
        df_resumo=df_resumo,
        df_stat=df_stat,
        t_teste=t_teste,
        y_teste=y_teste,
        previsoes_teste=previsoes_teste,
        pasta_fig=pasta_fig,
    )

    for _, r in df_resumo.iterrows():
        print(
            f"[avaliacao] {r['modelo']:26s} | CV MAE = {r['cv_mae_media_kw']:.4f} +- "
            f"{r['cv_mae_std_kw']:.4f} kW (IC95% +- {r['cv_mae_ic95_kw']:.4f}) | "
            f"Teste MAE = {r['teste_mae_kw']:.4f} kW | Teste R2 = {r['teste_r2']:.4f}"
        )
    print(
        f"[estatistica] Friedman chi2 = {stat_friedman:.4f} (p = {pval_friedman:.6f}) | "
        f"Nemenyi CD (alpha=0,05) = {cd_nemenyi:.4f}"
    )
    return df_resumo


def gerar_figuras_e4(
    df_folds_all: pd.DataFrame,
    df_resumo: pd.DataFrame,
    df_stat: pd.DataFrame,
    t_teste: pd.Series,
    y_teste: pd.Series,
    previsoes_teste: dict[str, np.ndarray],
    pasta_fig: Path,
) -> None:
    sns.set_theme(style="whitegrid")
    rotulos = {
        "persistence_baseline": "Persistência\n(Baseline)",
        "ridge": "Ridge\nRegression",
        "random_forest": "Random\nForest",
        "hist_gradient_boosting": "HistGradient\nBoosting",
    }

    # Figura 1: Distribuicao do MAE nos 5 folds temporais
    df_plot = df_folds_all.copy()
    df_plot["modelo_fmt"] = df_plot["modelo"].map(rotulos)
    ordem = [rotulos[m] for m in df_resumo["modelo"]]

    fig, ax = plt.subplots(figsize=(8.8, 4.6))
    sns.boxplot(
        data=df_plot,
        x="modelo_fmt",
        y="mae_kw",
        order=ordem,
        width=0.45,
        palette=["#94a3b8", "#38bdf8", "#34d399", "#f59e0b"],
        ax=ax,
    )
    sns.stripplot(
        data=df_plot,
        x="modelo_fmt",
        y="mae_kw",
        order=ordem,
        color="#0f172a",
        size=7,
        jitter=0.06,
        ax=ax,
    )
    ax.set_title("Comparação de MAE na Validação Cruzada Temporal (5 Folds)")
    ax.set_xlabel("Família de Modelo")
    ax.set_ylabel("MAE por fold (kW)")
    fig.tight_layout()
    fig.savefig(pasta_fig / "e4_comparacao_mae_folds.png", dpi=150)
    plt.close(fig)

    # Figura 2: Ranques medios de Friedman e Distancia Critica de Nemenyi
    df_rk = df_stat.sort_values("ranque_medio_friedman").copy()
    cd = float(df_rk["nemenyi_cd_alpha05"].iloc[0])
    melhor_rk = float(df_rk["ranque_medio_friedman"].iloc[0])

    fig, ax = plt.subplots(figsize=(8.8, 3.8))
    y_pos = np.arange(len(df_rk))
    ax.barh(y_pos, df_rk["ranque_medio_friedman"], color="#2563eb", height=0.5)
    ax.axvline(
        melhor_rk + cd,
        color="#dc2626",
        linestyle="--",
        linewidth=1.5,
        label=f"Limiar Diferença Crítica Nemenyi (Melhor + CD = {melhor_rk + cd:.2f})",
    )
    ax.set_yticks(y_pos)
    ax.set_yticklabels([rotulos[m].replace("\n", " ") for m in df_rk["modelo"]])
    ax.invert_yaxis()
    ax.set_xlim(0, 4.5)
    ax.set_xlabel("Ranque Médio de Friedman (1 = menor MAE)")
    ax.set_title(
        f"Teste de Friedman-Nemenyi (p = {df_rk['friedman_p_valor'].iloc[0]:.4f} | CD = {cd:.2f})"
    )
    ax.legend(loc="lower right")
    fig.tight_layout()
    fig.savefig(pasta_fig / "e4_nemenyi_ranks_cd.png", dpi=150)
    plt.close(fig)

    # Figura 3: Serie temporal no conjunto de teste (7 dias) - Real vs Baseline vs Melhor Modelo
    melhor_modelo = df_resumo.sort_values("cv_mae_media_kw").iloc[0]["modelo"]
    janela = min(168, len(y_teste))

    fig, ax = plt.subplots(figsize=(10.5, 4.4))
    ax.plot(
        t_teste.iloc[:janela],
        y_teste.iloc[:janela],
        label="Potência real (kW)",
        color="#0f172a",
        linewidth=1.8,
    )
    ax.plot(
        t_teste.iloc[:janela],
        previsoes_teste["persistence_baseline"][:janela],
        label="Baseline Persistência",
        color="#94a3b8",
        linestyle="--",
        linewidth=1.2,
    )
    ax.plot(
        t_teste.iloc[:janela],
        previsoes_teste[melhor_modelo][:janela],
        label=f"Melhor Modelo ({melhor_modelo})",
        color="#d97706",
        linewidth=1.6,
    )
    ax.axhline(
        1.47,
        color="#dc2626",
        linestyle=":",
        linewidth=1.4,
        label="Limiar motobomba 2 cv (1,47 kW)",
    )
    ax.set_title("Previsão vs. Potência Real (Janela de 7 Dias no Conjunto de Teste Hold-Out)")
    ax.set_xlabel("Data / Hora")
    ax.set_ylabel("Potência (kW)")
    ax.legend(loc="upper right")
    fig.autofmt_xdate()
    fig.tight_layout()
    fig.savefig(pasta_fig / "e4_previsao_vs_real_teste.png", dpi=150)
    plt.close(fig)