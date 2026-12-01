"""Analise de erros estratificada, auditoria de falsos positivos e interpretabilidade (E5)."""

from __future__ import annotations

from pathlib import Path

import matplotlib

matplotlib.use("Agg")
import matplotlib.pyplot as plt
import numpy as np
import pandas as pd
import seaborn as sns
from sklearn.base import clone
from sklearn.inspection import permutation_importance
from sklearn.metrics import mean_absolute_error, root_mean_squared_error
from sklearn.model_selection import TimeSeriesSplit
from sklearn.pipeline import Pipeline


def executar_analise_erros_e5(
    pipe_vencedor: Pipeline,
    nome_modelo: str,
    contexto: dict,
    cfg: dict,
    raiz: Path,
) -> dict[str, pd.DataFrame]:
    """Gera tabelas e figuras de analise de erros e interpretabilidade do modelo vencedor."""
    X_treino: pd.DataFrame = contexto["X_treino"]
    y_treino: pd.Series = contexto["y_treino"]
    X_teste: pd.DataFrame = contexto["X_teste"]
    y_teste: pd.Series = contexto["y_teste"]
    t_teste: pd.Series = contexto["t_teste"]

    seed = int(cfg["project"]["seed"])
    n_splits = int(cfg["validacao"]["n_splits"])
    limiar_bomba_kw = 1.47

    # Recalcula residuos fora da amostra (OOF) na CV temporal para o limite inferior de 95%
    tscv = TimeSeriesSplit(n_splits=n_splits)
    residuos_oof = []
    for idx_tr, idx_va in tscv.split(X_treino):
        m_fold = clone(pipe_vencedor)
        m_fold.fit(X_treino.iloc[idx_tr], y_treino.iloc[idx_tr])
        pred_va = np.clip(m_fold.predict(X_treino.iloc[idx_va]), 0.0, None)
        residuos_oof.append(y_treino.iloc[idx_va].to_numpy() - pred_va)

    margem_inf_95 = float(np.quantile(np.concatenate(residuos_oof), 0.05))

    # Treina modelo vencedor no treino completo e avalia no hold-out de teste
    m_final = clone(pipe_vencedor)
    m_final.fit(X_treino, y_treino)
    y_real = y_teste.to_numpy()
    y_pred = np.clip(m_final.predict(X_teste), 0.0, None)
    pred_inf_95 = y_pred + margem_inf_95
    residuo = y_real - y_pred
    erro_abs = np.abs(residuo)

    ts_dt = pd.to_datetime(t_teste)
    horas = ts_dt.dt.hour.to_numpy()
    diurno = X_teste["periodo_diurno"].to_numpy() == 1
    janela_irrig = (horas >= 7) & (horas <= 17)
    razao_ceu = X_teste["razao_ceu_limpo"].to_numpy()

    regimes = [
        ("Global (24h)", np.ones(len(y_real), dtype=bool)),
        ("Período Noturno (geração nula)", ~diurno),
        ("Janela Diurna de Irrigação (07h–17h)", janela_irrig),
        ("Diurno Céu Limpo (07h–17h, kt_ratio >= 0,70)", janela_irrig & (razao_ceu >= 0.70)),
        ("Diurno Nublado/Transição (07h–17h, kt_ratio < 0,70)", janela_irrig & (razao_ceu < 0.70)),
    ]

    linhas_regime = []
    for nome_reg, mask in regimes:
        yr = y_real[mask]
        yp = y_pred[mask]
        res = residuo[mask]
        ea = erro_abs[mask]
        linhas_regime.append(
            {
                "regime": nome_reg,
                "n_horas": int(np.sum(mask)),
                "pct_amostra": round(float(np.mean(mask) * 100.0), 2),
                "potencia_real_media_kw": round(float(np.mean(yr)), 4),
                "mae_kw": round(float(mean_absolute_error(yr, yp)), 4),
                "rmse_kw": round(float(root_mean_squared_error(yr, yp)), 4),
                "vies_medio_kw": round(float(np.mean(res)), 4),
                "erro_p95_abs_kw": round(float(np.quantile(ea, 0.95)), 4),
            }
        )
    df_regimes = pd.DataFrame(linhas_regime)

    # Auditoria detalhada dos falsos positivos operacionais (risco de desarme < 1,47 kW)
    mask_fp = (pred_inf_95 >= limiar_bomba_kw) & (y_real < limiar_bomba_kw)
    df_fp = pd.DataFrame(
        {
            "timestamp": t_teste.to_numpy()[mask_fp],
            "hora": horas[mask_fp],
            "potencia_real_kw": np.round(y_real[mask_fp], 4),
            "potencia_prevista_kw": np.round(y_pred[mask_fp], 4),
            "limite_inf_95_kw": np.round(pred_inf_95[mask_fp], 4),
            "deficit_abaixo_147_kw": np.round(limiar_bomba_kw - y_real[mask_fp], 4),
            "ALLSKY_SFC_SW_DWN": np.round(X_teste["ALLSKY_SFC_SW_DWN"].to_numpy()[mask_fp], 2),
            "ALLSKY_KT": np.round(X_teste["ALLSKY_KT"].to_numpy()[mask_fp], 4),
            "razao_ceu_limpo": np.round(razao_ceu[mask_fp], 4),
            "T2M": np.round(X_teste["T2M"].to_numpy()[mask_fp], 2),
            "potencia_kw_lag1": np.round(X_teste["potencia_kw_lag1"].to_numpy()[mask_fp], 4),
        }
    ).sort_values("deficit_abaixo_147_kw", ascending=False)

    # Interpretabilidade: Permutation Importance (no teste) + Impurity Importance (MDI)
    atributos_entrada = list(X_teste.columns)
    perm = permutation_importance(
        m_final,
        X_teste,
        y_teste,
        n_repeats=10,
        random_state=seed,
        scoring="neg_mean_absolute_error",
        n_jobs=-1,
    )
    estimador = m_final.named_steps["model"]
    prep = m_final.named_steps["prep"]
    mdi_map: dict[str, float] = {}
    if hasattr(estimador, "feature_importances_"):
        try:
            nomes_prep = [n.split("__", 1)[-1] for n in prep.get_feature_names_out()]
            if len(nomes_prep) == len(estimador.feature_importances_):
                mdi_map = dict(zip(nomes_prep, estimador.feature_importances_))
        except Exception:
            pass
    mdi = np.array([mdi_map.get(col, np.nan) for col in atributos_entrada], dtype=float)

    df_imp = (
        pd.DataFrame(
            {
                "atributo": atributos_entrada,
                "importancia_permutacao_delta_mae_kw": np.round(perm.importances_mean, 5),
                "importancia_permutacao_std_kw": np.round(perm.importances_std, 5),
                "importancia_impureza_mdi": np.round(mdi, 5),
            }
        )
        .sort_values("importancia_permutacao_delta_mae_kw", ascending=False)
        .reset_index(drop=True)
    )

    pasta_tab = raiz / cfg["saidas"]["tabelas"]
    pasta_fig = raiz / cfg["saidas"]["figuras"]
    pasta_tab.mkdir(parents=True, exist_ok=True)
    pasta_fig.mkdir(parents=True, exist_ok=True)

    df_regimes.to_csv(pasta_tab / "e5_erros_estratificados_regime.csv", index=False, encoding="utf-8")
    df_fp.to_csv(pasta_tab / "e5_analise_falsos_positivos_desarme.csv", index=False, encoding="utf-8")
    df_imp.to_csv(pasta_tab / "e5_importancia_atributos.csv", index=False, encoding="utf-8")

    gerar_figuras_e5(
        nome_modelo=nome_modelo,
        df_regimes=df_regimes,
        horas=horas,
        erro_abs=erro_abs,
        y_real=y_real,
        pred_inf_95=pred_inf_95,
        residuo=residuo,
        razao_ceu=razao_ceu,
        diurno=diurno,
        df_imp=df_imp,
        pasta_fig=pasta_fig,
    )

    mae_diurno = float(df_regimes.loc[df_regimes["regime"].str.startswith("Janela Diurna"), "mae_kw"].iloc[0])
    mae_nublado = float(df_regimes.loc[df_regimes["regime"].str.startswith("Diurno Nublado"), "mae_kw"].iloc[0])
    top_feat = df_imp.iloc[0]["atributo"]
    print(
        f"[erros-e5] {nome_modelo} | MAE Janela Diurna (07h-17h) = {mae_diurno:.4f} kW | "
        f"MAE Nublado/Transicao = {mae_nublado:.4f} kW | Falsos Positivos = {len(df_fp)} h | "
        f"Top atributo = {top_feat}"
    )

    return {
        "regimes": df_regimes,
        "falsos_positivos": df_fp,
        "importancia": df_imp,
    }


def gerar_figuras_e5(
    nome_modelo: str,
    df_regimes: pd.DataFrame,
    horas: np.ndarray,
    erro_abs: np.ndarray,
    y_real: np.ndarray,
    pred_inf_95: np.ndarray,
    residuo: np.ndarray,
    razao_ceu: np.ndarray,
    diurno: np.ndarray,
    df_imp: pd.DataFrame,
    pasta_fig: Path,
) -> None:
    sns.set_theme(style="whitegrid")

    # Figura 1: MAE por regime operacional e distribuicao horaria do erro absoluto
    fig, axes = plt.subplots(1, 2, figsize=(13.0, 4.8))

    rotulos_curtos = [
        "Global\n(24h)",
        "Noturno\n(geração 0)",
        "Janela Irrig.\n(07h–17h)",
        "Diurno\nCéu Limpo",
        "Diurno\nNublado",
    ]
    cores = ["#64748b", "#94a3b8", "#2563eb", "#16a34a", "#d97706"]
    bars = axes[0].bar(rotulos_curtos, df_regimes["mae_kw"], color=cores, width=0.55)
    for b, val in zip(bars, df_regimes["mae_kw"]):
        axes[0].text(
            b.get_x() + b.get_width() / 2.0,
            val + 0.006,
            f"{val:.4f}",
            ha="center",
            va="bottom",
            fontsize=8.5,
            fontweight="bold",
        )
    axes[0].set_ylim(0, max(df_regimes["mae_kw"]) * 1.18)
    axes[0].set_ylabel("MAE no Conjunto de Teste (kW)")
    axes[0].set_title(f"Erro Estratificado por Regime ({nome_modelo})")

    df_hora = pd.DataFrame({"hora": horas, "erro_abs_kw": erro_abs})
    resumo_h = df_hora.groupby("hora")["erro_abs_kw"].agg(
        mediana="median",
        q25=lambda s: np.quantile(s, 0.25),
        q75=lambda s: np.quantile(s, 0.75),
        media="mean",
    )
    axes[1].axvspan(7, 17, color="#fef3c7", alpha=0.65, label="Janela de irrigação (07h–17h)")
    axes[1].fill_between(
        resumo_h.index,
        resumo_h["q25"],
        resumo_h["q75"],
        color="#93c5fd",
        alpha=0.5,
        label="Intervalo interquartil (P25–P75)",
    )
    axes[1].plot(resumo_h.index, resumo_h["media"], color="#1d4ed8", marker="o", markersize=4, label="MAE horário")
    axes[1].set_xticks(range(0, 24, 2))
    axes[1].set_xlabel("Hora do dia")
    axes[1].set_ylabel("Erro Absoluto (kW)")
    axes[1].set_title("Perfil Horário do Erro no Teste Hold-Out")
    axes[1].legend(loc="upper right", fontsize=8.5)

    fig.tight_layout()
    fig.savefig(pasta_fig / "e5_erros_por_regime_horario.png", dpi=150)
    plt.close(fig)

    # Figura 2: Quadrantes da decisao operacional (1,47 kW) e residuos vs nebulosidade
    fig, axes = plt.subplots(1, 2, figsize=(13.0, 4.8))

    vp = (pred_inf_95 >= 1.47) & (y_real >= 1.47)
    fp = (pred_inf_95 >= 1.47) & (y_real < 1.47)
    fn = (pred_inf_95 < 1.47) & (y_real >= 1.47)
    vn = (pred_inf_95 < 1.47) & (y_real < 1.47)

    axes[0].scatter(y_real[vn], pred_inf_95[vn], s=8, alpha=0.35, color="#94a3b8", label=f"VN: Não ligar ({np.sum(vn)} h)")
    axes[0].scatter(y_real[fn], pred_inf_95[fn], s=12, alpha=0.6, color="#3b82f6", label=f"FN: Janela perdida ({np.sum(fn)} h)")
    axes[0].scatter(y_real[vp], pred_inf_95[vp], s=12, alpha=0.6, color="#16a34a", label=f"VP: Acionamento seguro ({np.sum(vp)} h)")
    axes[0].scatter(y_real[fp], pred_inf_95[fp], s=28, alpha=0.95, color="#dc2626", marker="x", label=f"FP: Risco desarme ({np.sum(fp)} h)")
    axes[0].axvline(1.47, color="#0f172a", linestyle="--", linewidth=1.1)
    axes[0].axhline(1.47, color="#0f172a", linestyle="--", linewidth=1.1)
    axes[0].set_xlabel("Potência Real (kW)")
    axes[0].set_ylabel("Limite Inferior IC 95% Previsto (kW)")
    axes[0].set_title("Quadrantes da Regra Operacional (Limiar = 1,47 kW)")
    axes[0].legend(loc="upper left", fontsize=8)

    axes[1].scatter(
        razao_ceu[diurno],
        residuo[diurno],
        s=10,
        alpha=0.45,
        color="#0284c7",
        label="Horas diurnas (teste)",
    )
    axes[1].axhline(0.0, color="#0f172a", linestyle="--", linewidth=1.1)
    axes[1].axvline(0.70, color="#d97706", linestyle=":", linewidth=1.3, label="Corte céu limpo (0,70)")
    axes[1].set_xlabel("Razão de Céu Limpo (ALLSKY / CLRSKY)")
    axes[1].set_ylabel("Resíduo: Real - Previsto (kW)")
    axes[1].set_title("Dispersão dos Resíduos vs. Atenuação por Nuvens")
    axes[1].legend(loc="lower left", fontsize=8.5)

    fig.tight_layout()
    fig.savefig(pasta_fig / "e5_diagnostico_residuos_decisao.png", dpi=150)
    plt.close(fig)

    # Figura 3: Top 12 atributos por Permutation Importance
    top12 = df_imp.head(12).iloc[::-1]
    fig, ax = plt.subplots(figsize=(9.2, 5.0))
    ax.barh(
        top12["atributo"],
        top12["importancia_permutacao_delta_mae_kw"],
        xerr=top12["importancia_permutacao_std_kw"],
        color="#2563eb",
        ecolor="#0f172a",
        capsize=3,
        height=0.62,
    )
    ax.set_xlabel("Aumento no MAE ao Permutar o Atributo (kW)")
    ax.set_title(f"Importância por Permutação — Top 12 Atributos ({nome_modelo})")
    fig.tight_layout()
    fig.savefig(pasta_fig / "e5_importancia_atributos_rf.png", dpi=150)
    plt.close(fig)