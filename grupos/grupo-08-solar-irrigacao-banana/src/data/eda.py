"""Validacao do dataset bruto, remocao de colunas de vazamento e geracao de EDA."""

from __future__ import annotations

from pathlib import Path

import matplotlib

matplotlib.use("Agg")
import matplotlib.pyplot as plt
import pandas as pd
import seaborn as sns

COLUNAS_OBRIGATORIAS = [
    "timestamp",
    "ALLSKY_SFC_SW_DWN",
    "CLRSKY_SFC_SW_DWN",
    "ALLSKY_KT",
    "T2M",
    "RH2M",
    "WS10M",
    "PRECTOTCORR",
    "PS",
    "hora",
    "mes",
    "dia_ano",
    "potencia_kw",
]

COLUNAS_DESCARTAR_VAZAMENTO = [
    "geracao_pe_mw",
    "capacidade_pe_mw",
    "fator_capacidade",
    "usinas_ativas",
]


def executar_etapa_dados(cfg: dict, raiz: Path) -> Path:
    dados_cfg = cfg["dados"]
    caminho_raw = raiz / dados_cfg["raw"] / dados_cfg["arquivo"]
    pasta_proc = raiz / dados_cfg["processed"]
    pasta_proc.mkdir(parents=True, exist_ok=True)
    caminho_proc = pasta_proc / "solar_vale_sf_processed.csv"

    if caminho_raw.is_file():
        df = pd.read_csv(caminho_raw, parse_dates=["timestamp"])
    elif caminho_proc.is_file():
        print("[dados] Arquivo bruto ausente; carregando base processada versionada em data/processed/...")
        df = pd.read_csv(caminho_proc, parse_dates=["timestamp"])
    else:
        print("[dados] Bases locais ausentes; acionando src.data.download...")
        from src.data.download import main as baixar_dados

        baixar_dados()
        df = pd.read_csv(caminho_raw, parse_dates=["timestamp"])

    faltantes = [c for c in COLUNAS_OBRIGATORIAS if c not in df.columns]
    if faltantes:
        raise ValueError(f"Colunas obrigatorias ausentes no dataset: {faltantes}")

    df = (
        df.sort_values("timestamp")
        .drop_duplicates(subset=["timestamp"])
        .reset_index(drop=True)
    )

    # Remove colunas que causariam vazamento de dados (conforme dicionario-de-dados.md)
    df_limpo = df.drop(columns=COLUNAS_DESCARTAR_VAZAMENTO, errors="ignore").copy()
    df_limpo.to_csv(caminho_proc, index=False, encoding="utf-8")

    gerar_artefatos_eda(df_limpo, cfg, raiz)
    print(
        f"[dados] Base validada ({len(df_limpo)} registros x {df_limpo.shape[1]} colunas) "
        f"salva em {caminho_proc.relative_to(raiz)}"
    )
    return caminho_proc


def gerar_artefatos_eda(df: pd.DataFrame, cfg: dict, raiz: Path) -> None:
    pasta_tab = raiz / cfg["saidas"]["tabelas"]
    pasta_fig = raiz / cfg["saidas"]["figuras"]
    pasta_tab.mkdir(parents=True, exist_ok=True)
    pasta_fig.mkdir(parents=True, exist_ok=True)

    # 1. Tabela de resumo estatistico e percentual de nulos
    num_cols = df.select_dtypes(include="number").columns
    resumo = df[num_cols].describe().T
    resumo["pct_nulos"] = (df[num_cols].isna().mean() * 100).round(2)
    resumo.index.name = "variavel"
    resumo.round(4).to_csv(pasta_tab / "eda_resumo_estatistico.csv", encoding="utf-8")

    # 2. Tabela de perfil horario (apoio a regra de decisao da motobomba de 2 cv ~ 1,47 kW)
    perfil = (
        df.groupby("hora", as_index=False)
        .agg(
            potencia_media_kw=("potencia_kw", "mean"),
            potencia_mediana_kw=("potencia_kw", "median"),
            potencia_std_kw=("potencia_kw", "std"),
            irradiancia_media_wm2=("ALLSKY_SFC_SW_DWN", "mean"),
            temperatura_media_c=("T2M", "mean"),
        )
        .round(4)
    )
    perfil["supera_limiar_1_47kw"] = perfil["potencia_media_kw"] >= 1.47
    perfil.to_csv(pasta_tab / "eda_perfil_horario.csv", index=False, encoding="utf-8")

    sns.set_theme(style="whitegrid")

    # Figura 1: Perfil horario medio e faixa interquartil de potencia solar
    q25 = df.groupby("hora")["potencia_kw"].quantile(0.25)
    q75 = df.groupby("hora")["potencia_kw"].quantile(0.75)
    fig, ax = plt.subplots(figsize=(9, 4.5))
    ax.plot(
        perfil["hora"],
        perfil["potencia_media_kw"],
        marker="o",
        color="#d97706",
        linewidth=2,
        label="Potência média horária (kW)",
    )
    ax.fill_between(
        perfil["hora"],
        q25.values,
        q75.values,
        color="#fbbf24",
        alpha=0.25,
        label="Faixa interquartil (P25–P75)",
    )
    ax.axhline(
        1.47,
        color="#dc2626",
        linestyle="--",
        linewidth=1.5,
        label="Potência mecânica nominal motobomba 2 cv (1,47 kW)",
    )
    ax.set_title("Perfil Horário de Geração Solar (Arranjo 4,4 kWp — Vale do São Francisco)")
    ax.set_xlabel("Hora do dia (horário local)")
    ax.set_ylabel("Potência gerada (kW)")
    ax.set_xticks(range(0, 24))
    ax.legend(loc="upper right")
    fig.tight_layout()
    fig.savefig(pasta_fig / "eda_perfil_horario_geracao.png", dpi=150)
    plt.close(fig)

    # Figura 2: Irradiancia vs Potencia colorida por temperatura (efeito termico)
    amostra = df[df["ALLSKY_SFC_SW_DWN"] > 0].sample(
        n=min(3000, int((df["ALLSKY_SFC_SW_DWN"] > 0).sum())),
        random_state=int(cfg["project"]["seed"]),
    )
    fig, ax = plt.subplots(figsize=(8.5, 4.8))
    sc = ax.scatter(
        amostra["ALLSKY_SFC_SW_DWN"],
        amostra["potencia_kw"],
        c=amostra["T2M"],
        cmap="plasma",
        alpha=0.55,
        s=14,
    )
    cbar = fig.colorbar(sc, ax=ax)
    cbar.set_label("Temperatura do ar a 2 m (°C)")
    ax.set_title("Relação entre Irradiância Global e Potência Gerada (com Efeito Térmico)")
    ax.set_xlabel("Irradiância global horizontal — ALLSKY_SFC_SW_DWN (W/m²)")
    ax.set_ylabel("Potência gerada (kW)")
    fig.tight_layout()
    fig.savefig(pasta_fig / "eda_irradiancia_vs_potencia.png", dpi=150)
    plt.close(fig)

    # Figura 3: Matriz de correlacao dos atributos numericos
    corr = df[num_cols].corr()
    fig, ax = plt.subplots(figsize=(10, 8))
    sns.heatmap(corr, cmap="coolwarm", center=0, annot=True, fmt=".2f", annot_kws={"size": 7}, ax=ax)
    ax.set_title("Matriz de Correlação de Pearson — Atributos Meteorológicos e Alvo")
    fig.tight_layout()
    fig.savefig(pasta_fig / "eda_correlacao_atributos.png", dpi=150)
    plt.close(fig)