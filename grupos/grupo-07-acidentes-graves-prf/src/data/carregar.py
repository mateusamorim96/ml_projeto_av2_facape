"""Leitura, padronização e recorte dos arquivos datatran da PRF.

Saída: uma linha por acidente em Pernambuco, com a variável-alvo
`acidente_grave` e só as colunas de contexto (conhecidas antes do acidente).
As colunas de vítimas são usadas APENAS para construir o alvo e depois
descartadas (ver docs/dicionario-de-dados.md).
"""
from __future__ import annotations

import io
import unicodedata
import zipfile
from pathlib import Path

import numpy as np
import pandas as pd

# colunas de contexto mantidas na base processada
CONTEXTO = [
    "id", "ano", "data_inversa", "dia_semana", "horario", "br", "km", "municipio",
    "fase_dia", "sentido_via", "condicao_metereologica", "tipo_pista",
    "tracado_via", "uso_solo", "latitude", "longitude",
]
VITIMAS = ["mortos", "feridos_graves", "feridos_leves", "ilesos", "ignorados", "feridos", "pessoas", "veiculos"]
TEXTO = ["dia_semana", "municipio", "fase_dia", "sentido_via", "condicao_metereologica",
         "tipo_pista", "tracado_via", "uso_solo"]


def sem_acento(texto: str) -> str:
    return unicodedata.normalize("NFKD", texto).encode("ascii", "ignore").decode()


def padronizar_texto(serie: pd.Series) -> pd.Series:
    """Minúsculo, sem acento e sem espaços extras (as grafias mudam entre anos)."""
    s = serie.astype("string").str.strip().str.lower()
    s = s.map(lambda v: sem_acento(v) if isinstance(v, str) else v).astype("string")
    s = s.str.replace(r"\s+", " ", regex=True)
    return s.replace({"": pd.NA, "(null)": pd.NA, "null": pd.NA, "nan": pd.NA, "nao informado": pd.NA})


def para_numero(serie: pd.Series) -> pd.Series:
    """Converte '123,4' -> 123.4 (os CSVs usam vírgula decimal em alguns anos)."""
    s = serie.astype("string").str.strip().str.replace(",", ".", regex=False)
    return pd.to_numeric(s, errors="coerce")


def ler_zip(caminho: Path) -> pd.DataFrame:
    """Lê o CSV que está dentro do zip anual (separador ';', latin-1)."""
    with zipfile.ZipFile(caminho) as z:
        nomes = [n for n in z.namelist() if n.lower().endswith(".csv")]
        if len(nomes) != 1:
            raise SystemExit(f"{caminho.name}: esperava 1 CSV dentro do zip, achei {nomes}")
        bruto = z.read(nomes[0])
    for codificacao in ("utf-8", "latin-1"):
        try:
            texto = bruto.decode(codificacao)
            break
        except UnicodeDecodeError:
            continue
    return pd.read_csv(io.StringIO(texto), sep=";", dtype=str, keep_default_na=False)


def padronizar_ano(df: pd.DataFrame, ano: int) -> pd.DataFrame:
    df = df.copy()
    df.columns = [sem_acento(c).strip().lower() for c in df.columns]
    faltando = [c for c in CONTEXTO + ["uf", "mortos", "feridos_graves"] if c not in df.columns and c != "ano"]
    if faltando:
        raise SystemExit(f"ano {ano}: colunas ausentes {faltando}")
    df["ano"] = ano
    for c in TEXTO:
        df[c] = padronizar_texto(df[c])
    df["uf"] = df["uf"].str.strip().str.upper()
    for c in ["km", "latitude", "longitude"]:
        df[c] = para_numero(df[c])
    for c in VITIMAS:
        if c in df.columns:
            df[c] = pd.to_numeric(df[c], errors="coerce")
    df["br"] = pd.to_numeric(df["br"], errors="coerce").astype("Int64")
    return df


def harmonizar(df: pd.DataFrame) -> pd.DataFrame:
    """Unifica categorias que mudaram de nome ao longo dos anos."""
    df = df.copy()
    # uso_solo: até 2020 "sim/nao" (= área urbana?); depois "urbano/rural"
    df["uso_solo"] = df["uso_solo"].replace({"sim": "urbano", "nao": "rural"})
    df["condicao_metereologica"] = df["condicao_metereologica"].replace(
        {"ignorado": pd.NA, "ignorada": pd.NA, "ceu claro": "ceu claro"}
    )
    df["sentido_via"] = df["sentido_via"].replace({"nao informado": pd.NA})
    df["fase_dia"] = df["fase_dia"].replace({"ignorado": pd.NA, "ignorada": pd.NA})
    df["dia_semana"] = df["dia_semana"].str.replace("-feira", "", regex=False)
    # horário -> hora inteira; data -> mês
    hora = pd.to_datetime(df["horario"], format="%H:%M:%S", errors="coerce").dt.hour
    df["hora"] = hora
    data = pd.to_datetime(df["data_inversa"], errors="coerce", dayfirst=False, format="mixed")
    df["mes"] = data.dt.month
    df["fim_de_semana"] = df["dia_semana"].isin(["sabado", "domingo"]).astype(int)
    # coordenadas fora de Pernambuco (erro de digitação) viram nulo
    fora = ~df["latitude"].between(-10.0, -6.5) | ~df["longitude"].between(-41.5, -34.5)
    df.loc[fora, ["latitude", "longitude"]] = np.nan
    df["br"] = df["br"].astype("string")
    return df


def construir_alvo(df: pd.DataFrame) -> pd.Series:
    """1 se houve ao menos um morto ou ferido grave na ocorrência."""
    return ((df["mortos"].fillna(0) > 0) | (df["feridos_graves"].fillna(0) > 0)).astype(int)


def carregar_base(arquivos: dict[int, Path], uf: str) -> tuple[pd.DataFrame, pd.DataFrame]:
    """Retorna (base processada, resumo por ano)."""
    partes, resumo = [], []
    for ano, caminho in sorted(arquivos.items()):
        bruto = ler_zip(caminho)
        df = padronizar_ano(bruto, ano)
        total = len(df)
        df = df[df["uf"] == uf]
        resumo.append({"ano": ano, "registros_brasil": total, "registros_uf": len(df),
                       "colunas_originais": bruto.shape[1]})
        partes.append(df)
    base = pd.concat(partes, ignore_index=True)
    antes = len(base)
    base = base.drop_duplicates(subset="id", keep="first")
    duplicados = antes - len(base)
    base = harmonizar(base)
    base["acidente_grave"] = construir_alvo(base)
    colunas = CONTEXTO + ["hora", "mes", "fim_de_semana", "acidente_grave"]
    base = base[colunas].reset_index(drop=True)
    resumo_df = pd.DataFrame(resumo)
    resumo_df.attrs["duplicados_removidos"] = duplicados
    return base, resumo_df
