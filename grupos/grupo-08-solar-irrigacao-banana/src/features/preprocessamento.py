"""Engenharia de atributos temporais causais e pre-processamento sem vazamento."""

from __future__ import annotations

from pathlib import Path

import numpy as np
import pandas as pd
from sklearn.compose import ColumnTransformer
from sklearn.impute import SimpleImputer
from sklearn.pipeline import Pipeline
from sklearn.preprocessing import StandardScaler


def criar_atributos_causais(df: pd.DataFrame, alvo: str) -> pd.DataFrame:
    """Cria atributos ciclicos, razao de ceu limpo e defasagens estritamente passadas."""
    out = df.sort_values("timestamp").reset_index(drop=True).copy()

    # Codificacao ciclica de hora e mes
    out["hora_sin"] = np.sin(2.0 * np.pi * out["hora"] / 24.0)
    out["hora_cos"] = np.cos(2.0 * np.pi * out["hora"] / 24.0)
    out["mes_sin"] = np.sin(2.0 * np.pi * out["mes"] / 12.0)
    out["mes_cos"] = np.cos(2.0 * np.pi * out["mes"] / 12.0)

    # Indicadores fisicos de atenuacao atmosferica
    out["razao_ceu_limpo"] = out["ALLSKY_SFC_SW_DWN"] / (out["CLRSKY_SFC_SW_DWN"] + 1.0)
    out["periodo_diurno"] = (out["ALLSKY_SFC_SW_DWN"] > 0.0).astype(int)

    # Defasagens de 1 hora (estritamente passadas, t-1)
    out["potencia_kw_lag1"] = out[alvo].shift(1)
    out["irradiancia_lag1"] = out["ALLSKY_SFC_SW_DWN"].shift(1)
    out["temperatura_lag1"] = out["T2M"].shift(1)

    return out


def dividir_treino_teste_temporal(
    df: pd.DataFrame,
    alvo: str,
    coluna_tempo: str,
    proporcao_teste: float,
) -> tuple[pd.DataFrame, pd.Series, pd.Series, pd.DataFrame, pd.Series, pd.Series]:
    """Separa treino e teste respeitando a ordem cronologica ANTES de qualquer fit."""
    idx_corte = int(len(df) * (1.0 - proporcao_teste))
    df_treino = df.iloc[:idx_corte].copy()
    df_teste = df.iloc[idx_corte:].copy()

    colunas_ignorar = {alvo, coluna_tempo}
    colunas_features = [c for c in df.columns if c not in colunas_ignorar]

    X_treino = df_treino[colunas_features]
    y_treino = df_treino[alvo]
    t_treino = df_treino[coluna_tempo]

    X_teste = df_teste[colunas_features]
    y_teste = df_teste[alvo]
    t_teste = df_teste[coluna_tempo]

    return X_treino, y_treino, t_treino, X_teste, y_teste, t_teste


def construir_preprocessador(
    colunas_numericas: list[str],
    cfg: dict,
    escalonar: bool = True,
) -> ColumnTransformer:
    """Constroi ColumnTransformer nao ajustado (fit ocorre apenas dentro de cada fold)."""
    prep_cfg = cfg["preprocessamento"]
    estrategia_imp = "median" if prep_cfg["imputacao_numerica"] == "mediana" else "mean"

    passos = [("imputer", SimpleImputer(strategy=estrategia_imp, add_indicator=True))]
    if escalonar and prep_cfg.get("escalonamento") == "standard":
        passos.append(("scaler", StandardScaler()))

    return ColumnTransformer(
        transformers=[("num", Pipeline(steps=passos), colunas_numericas)],
        remainder="drop",
    )


def executar_etapa_features(cfg: dict, raiz: Path) -> dict:
    dados_cfg = cfg["dados"]
    caminho_proc = raiz / dados_cfg["processed"] / "solar_vale_sf_processed.csv"
    df = pd.read_csv(caminho_proc, parse_dates=[dados_cfg["coluna_tempo"]])

    df_feat = criar_atributos_causais(df, alvo=dados_cfg["alvo"])
    X_treino, y_treino, t_treino, X_teste, y_teste, t_teste = dividir_treino_teste_temporal(
        df=df_feat,
        alvo=dados_cfg["alvo"],
        coluna_tempo=dados_cfg["coluna_tempo"],
        proporcao_teste=float(dados_cfg["proporcao_teste"]),
    )

    colunas_numericas = list(X_treino.columns)
    preprocessador_padrao = construir_preprocessador(colunas_numericas, cfg, escalonar=True)
    preprocessador_arvore = construir_preprocessador(colunas_numericas, cfg, escalonar=False)

    pasta_tab = raiz / cfg["saidas"]["tabelas"]
    pasta_tab.mkdir(parents=True, exist_ok=True)
    resumo_split = pd.DataFrame(
        [
            {
                "particao": "treino",
                "registros": len(X_treino),
                "inicio": str(t_treino.min()),
                "fim": str(t_treino.max()),
                "atributos": len(colunas_numericas),
            },
            {
                "particao": "teste_holdout",
                "registros": len(X_teste),
                "inicio": str(t_teste.min()),
                "fim": str(t_teste.max()),
                "atributos": len(colunas_numericas),
            },
        ]
    )
    resumo_split.to_csv(pasta_tab / "e3_split_temporal.csv", index=False, encoding="utf-8")

    print(
        f"[features] Split temporal sem vazamento: treino={len(X_treino)} | "
        f"teste={len(X_teste)} | atributos={len(colunas_numericas)}"
    )
    return {
        "X_treino": X_treino,
        "y_treino": y_treino,
        "t_treino": t_treino,
        "X_teste": X_teste,
        "y_teste": y_teste,
        "t_teste": t_teste,
        "colunas_numericas": colunas_numericas,
        "preprocessador_padrao": preprocessador_padrao,
        "preprocessador_arvore": preprocessador_arvore,
    }