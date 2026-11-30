"""Leitura dos microdados (largura fixa) e construção da base de modelagem.

Os arquivos do IBGE são texto de largura fixa (~230 MB zipados por ano). As
posições das colunas são lidas do layout oficial (input SAS) em tempo de
execução, então o código não depende de posições digitadas à mão.

O arquivo é lido em streaming de dentro do zip, linha a linha, e só as pessoas
do universo do estudo são guardadas (filtro aplicado no próprio laço).

Universo (o mesmo das tabelas de abandono escolar do IBGE):
  * 14 <= idade (V2009) <= 29;
  * não frequenta escola (V3002 = 2);
  * nível de instrução abaixo do médio completo (VD3004 em 1..4);
  * motivo informado (V3034B não vazio).
"""
from __future__ import annotations

import hashlib
import re
import zipfile
from pathlib import Path

import numpy as np
import pandas as pd

from src.utils import log

# variáveis lidas do microdado (nome IBGE -> uso)
VARIAVEIS = [
    "Ano", "UF", "UPA", "V1008", "V1014",   # identificação (só para agrupar domicílio)
    "V1022",                                  # situação do domicílio (urbana/rural)
    "V1028",                                  # peso amostral com calibração
    "V2007", "V2009", "V2010",                # sexo, idade, cor ou raça
    "V3002", "VD3004",                        # frequenta escola, nível de instrução
    "V3034B",                                 # principal motivo de ter deixado/nunca ter frequentado
]

REGIOES = {"1": "Norte", "2": "Nordeste", "3": "Sudeste", "4": "Sul", "5": "Centro-Oeste"}
SEXO = {"1": "Homem", "2": "Mulher"}
COR = {"1": "Branca", "2": "Preta", "3": "Amarela", "4": "Parda", "5": "Indigena"}
ZONA = {"1": "Urbana", "2": "Rural"}
RENDA_IGNORADA = 99_999_999  # código de "ignorado" nas variáveis de rendimento da PNADC

RE_LAYOUT = re.compile(r"@(\d+)\s+(\w+)\s+(\$?)(\d+)\.?\s*(?:/\*\s*(.*?)\s*\*/)?")


def ler_layout(arquivo: Path) -> dict[str, tuple[int, int, str]]:
    """Retorna {variavel: (inicio_0based, fim_exclusivo, descricao)}."""
    texto = arquivo.read_text(encoding="latin-1")
    layout = {}
    for m in RE_LAYOUT.finditer(texto):
        inicio, nome, _, largura, desc = m.groups()
        i = int(inicio) - 1
        layout[nome] = (i, i + int(largura), (desc or "").strip())
    if not layout:
        raise ValueError(f"layout vazio ou em formato inesperado: {arquivo}")
    return layout


def _membro_txt(z: zipfile.ZipFile) -> str:
    nomes = [n for n in z.namelist() if n.lower().endswith(".txt")]
    if len(nomes) != 1:
        raise ValueError(f"esperado 1 .txt dentro do zip, achei {nomes}")
    return nomes[0]


def extrair_ano(zip_path: Path, layout: dict, cfg: dict, var_renda: str) -> pd.DataFrame:
    d = cfg["dados"]
    faltam = [v for v in VARIAVEIS + [var_renda] if v not in layout]
    if faltam:
        raise KeyError(f"variaveis ausentes no layout: {faltam}")
    pos = {v: layout[v][:2] for v in VARIAVEIS + [var_renda]}
    ia, fa = pos["V2009"]
    ie, fe = pos["V3002"]
    ii, fi = pos["VD3004"]
    im, fm = pos["V3034B"]
    idade_min, idade_max = d["idade_min"], d["idade_max"]
    niveis = {str(n).encode() for n in d["niveis_instrucao"]}

    registros = []
    total = 0
    with zipfile.ZipFile(zip_path) as z, z.open(_membro_txt(z)) as f:
        for linha in f:
            total += 1
            idade_txt = linha[ia:fa].strip()
            if not idade_txt.isdigit():
                continue
            idade = int(idade_txt)
            if idade < idade_min or idade > idade_max:
                continue
            if linha[ie:fe].strip() != b"2":
                continue
            if linha[ii:fi].strip() not in niveis:
                continue
            if not linha[im:fm].strip():
                continue
            registros.append(
                {v: linha[a:b].decode("latin-1").strip() for v, (a, b) in pos.items()}
            )
    log(f"  {zip_path.name}: {total:,} pessoas lidas, {len(registros):,} no universo")
    return pd.DataFrame.from_records(registros)


def _hash_domicilio(df: pd.DataFrame) -> pd.Series:
    """Código opaco do domicílio (UPA+seleção+painel), sem ano: um domicílio
    entrevistado em dois anos cai no mesmo grupo. O código original é descartado."""
    chave = df["UPA"] + "-" + df["V1008"] + "-" + df["V1014"]
    return chave.map(lambda s: int(hashlib.sha1(s.encode()).hexdigest()[:12], 16))


def construir_base(brutos: pd.DataFrame, cfg: dict, var_renda: str) -> pd.DataFrame:
    """Transforma códigos IBGE em atributos legíveis e cria o alvo agrupado.

    Só há recodificação determinística (rótulos de códigos e conversão de renda
    para salários mínimos do próprio ano); nenhuma estatística dos dados é
    estimada aqui, então não há risco de vazamento antes do split.
    """
    df = pd.DataFrame()
    df["ano"] = brutos["Ano"].astype(int)
    df["grupo_domicilio"] = _hash_domicilio(brutos)
    df["peso"] = pd.to_numeric(brutos["V1028"], errors="coerce")
    df["idade"] = brutos["V2009"].astype(int)
    df["sexo"] = brutos["V2007"].map(SEXO)
    df["cor_raca"] = brutos["V2010"].map(COR)  # 9 = ignorado -> ausente
    df["regiao"] = brutos["UF"].str[0].map(REGIOES)
    df["uf"] = brutos["UF"].astype(int)
    df["zona"] = brutos["V1022"].map(ZONA)
    renda = pd.to_numeric(brutos[var_renda].replace("", np.nan), errors="coerce")
    # 99999999 é o código do IBGE para rendimento ignorado: vira ausente
    renda = renda.mask(renda >= RENDA_IGNORADA)
    sm = df["ano"].map({int(k): v for k, v in cfg["dados"]["salario_minimo"].items()})
    if sm.isna().any():
        raise KeyError("salario_minimo sem valor para algum ano em configs/base.yaml")
    df["renda_pc_sm"] = (renda / sm).round(4)
    df["codigo_motivo"] = pd.to_numeric(brutos["V3034B"], errors="coerce").astype("Int64")

    mapa = {c: nome for nome, cods in cfg["alvo"]["classes"].items() for c in cods}
    df[cfg["alvo"]["coluna"]] = df["codigo_motivo"].map(mapa)
    sem_classe = df[cfg["alvo"]["coluna"]].isna().sum()
    if sem_classe:
        log(f"  aviso: {sem_classe} registros com codigo de motivo fora do mapa (removidos)")
        df = df[df[cfg["alvo"]["coluna"]].notna()]
    return df.reset_index(drop=True)


def marcar_particao(df: pd.DataFrame, cfg: dict, seed: int) -> pd.DataFrame:
    """Separa treino/teste ANTES de qualquer análise ou ajuste (evita vazamento).

    StratifiedGroupKFold com k = 1/proporcao_teste: o primeiro fold vira teste.
    Estratifica pelo motivo e mantém cada domicílio inteiro de um só lado.
    """
    from sklearn.model_selection import StratifiedGroupKFold

    k = int(round(1 / cfg["dados"]["proporcao_teste"]))
    sgkf = StratifiedGroupKFold(n_splits=k, shuffle=True, random_state=seed)
    _, idx_teste = next(sgkf.split(df, df[cfg["alvo"]["coluna"]], df["grupo_domicilio"]))
    df = df.copy()
    df["particao"] = "treino"
    df.loc[idx_teste, "particao"] = "teste"
    return df
