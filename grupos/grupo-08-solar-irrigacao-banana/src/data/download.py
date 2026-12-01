"""
Coleta auditavel de dados reais (NASA POWER + ONS Dados Abertos) para o projeto G08.
Salva o arquivo consolidado em data/raw/solar_vale_sf_raw.csv (ignorado pelo Git)
e registra metadados, URLs e hashes SHA-256 em data/raw/manifest.json.
"""

from __future__ import annotations

import hashlib
import io
import json
import time
import urllib.request
from datetime import datetime, timezone
from pathlib import Path

import numpy as np
import pandas as pd
import yaml

USER_AGENT = "Mozilla/5.0 (FACAPE-ML-G08; +https://github.com/mateusamorim96/ml_projeto_av2_facape)"


def sha256_arquivo(caminho: Path) -> str:
    h = hashlib.sha256()
    with caminho.open("rb") as f:
        for bloco in iter(lambda: f.read(65536), b""):
            h.update(bloco)
    return h.hexdigest()


def baixar_bytes(url: str, tentativas: int = 3, timeout: int = 90) -> bytes:
    ultimo_erro = None
    for tentativa in range(1, tentativas + 1):
        try:
            req = urllib.request.Request(url, headers={"User-Agent": USER_AGENT})
            with urllib.request.urlopen(req, timeout=timeout) as resp:
                return resp.read()
        except Exception as exc:
            ultimo_erro = exc
            print(f"  [aviso] tentativa {tentativa}/{tentativas} falhou para {url}: {exc}")
            time.sleep(2 * tentativa)
    raise RuntimeError(f"Falha ao baixar {url}: {ultimo_erro}")


def baixar_nasa_power(lat: float, lon: float, anos: list[int]) -> tuple[pd.DataFrame, str]:
    inicio = f"{min(anos)}0101"
    fim = f"{max(anos)}1231"
    parametros = ",".join(
        [
            "ALLSKY_SFC_SW_DWN",
            "CLRSKY_SFC_SW_DWN",
            "ALLSKY_KT",
            "T2M",
            "RH2M",
            "WS10M",
            "PRECTOTCORR",
            "PS",
        ]
    )
    url = (
        "https://power.larc.nasa.gov/api/temporal/hourly/point"
        f"?parameters={parametros}"
        "&community=RE"
        f"&longitude={lon}&latitude={lat}"
        f"&start={inicio}&end={fim}"
        "&time-standard=LST"
        "&format=CSV"
    )
    print(f"[1/3] Baixando NASA POWER ({inicio} a {fim})...")
    bruto = baixar_bytes(url).decode("utf-8", errors="replace")

    linhas = bruto.splitlines()
    idx_cabecalho = next(
        i for i, linha in enumerate(linhas) if linha.startswith("YEAR,MO,DY,HR")
    )
    csv_limpo = "\n".join(linhas[idx_cabecalho:])
    df = pd.read_csv(io.StringIO(csv_limpo))
    df = df.replace(-999.0, np.nan).replace(-999, np.nan)

    df["timestamp"] = pd.to_datetime(
        {
            "year": df["YEAR"],
            "month": df["MO"],
            "day": df["DY"],
            "hour": df["HR"],
        }
    )
    df = df.drop(columns=["YEAR", "MO", "DY", "HR"])
    return df, url


def consultar_recursos_ckan(dataset_id: str) -> list[dict]:
    api_url = f"https://dados.ons.org.br/api/3/action/package_show?id={dataset_id}"
    payload = json.loads(baixar_bytes(api_url).decode("utf-8"))
    if not payload.get("success"):
        raise RuntimeError(f"CKAN ONS retornou erro para {dataset_id}")
    return payload["result"]["resources"]


def obter_capacidade_solar_pe() -> tuple[str, dict[str, float], str]:
    print("[2/3] Consultando capacidade instalada fotovoltaica em PE (ONS)...")
    recursos = consultar_recursos_ckan("capacidade-geracao")
    csvs = [r for r in recursos if str(r.get("format", "")).upper() == "CSV"]
    url_cap = csvs[-1]["url"]
    bruto = baixar_bytes(url_cap)
    df_cap = pd.read_csv(io.BytesIO(bruto), sep=";", low_memory=False)

    chave = next(
        (col for col in ("id_ons", "ceg", "nom_usina") if col in df_cap.columns),
        None,
    )
    if chave is None:
        raise RuntimeError(f"Nenhuma coluna identificadora esperada em capacidade-geracao: {list(df_cap.columns)}")

    filtro = (df_cap["id_estado"] == "PE") & (
        df_cap["nom_tipousina"].astype(str).str.upper().str.contains("FOTOVOLT")
    )
    if "dat_desativacao" in df_cap.columns:
        filtro = filtro & df_cap["dat_desativacao"].isna()

    df_pe = df_cap.loc[filtro].copy()
    df_pe["val_potenciaefetiva"] = pd.to_numeric(
        df_pe["val_potenciaefetiva"].astype(str).str.replace(",", "."), errors="coerce"
    )
    df_pe = df_pe.dropna(subset=[chave, "val_potenciaefetiva"]).copy()
    df_pe[chave] = df_pe[chave].astype(str).str.strip()

    capacidade_por_usina = (
        df_pe.groupby(chave)["val_potenciaefetiva"].sum().to_dict()
    )
    print(f"  -> {len(capacidade_por_usina)} unidades/usinas fotovoltaicas mapeadas em PE via '{chave}'.")
    return chave, capacidade_por_usina, url_cap


def baixar_geracao_ons_pe(
    anos: list[int],
    chave_cap: str,
    capacidade_por_usina: dict[str, float],
    potencia_ref_kwp: float,
) -> tuple[pd.DataFrame, list[str]]:
    print(f"[3/3] Baixando geracao horaria solar de PE (ONS {anos})...")
    recursos = consultar_recursos_ckan("geracao-usina-2")
    urls_selecionadas = []
    for r in recursos:
        nome = str(r.get("name", "")) + " " + str(r.get("url", ""))
        if str(r.get("format", "")).upper() != "CSV":
            continue
        if any(f"_{ano}" in nome or f"-{ano}" in nome for ano in anos):
            urls_selecionadas.append(r["url"])

    urls_selecionadas = sorted(set(urls_selecionadas))
    if not urls_selecionadas:
        raise RuntimeError(f"Nenhum recurso CSV do ONS encontrado para os anos {anos}.")

    partes = []
    for idx, url in enumerate(urls_selecionadas, start=1):
        print(f"  ({idx}/{len(urls_selecionadas)}) Lendo {url.split('/')[-1]}...")
        bruto = baixar_bytes(url)
        for chunk in pd.read_csv(
            io.BytesIO(bruto), sep=";", chunksize=150_000, low_memory=False
        ):
            mask = (chunk["id_estado"] == "PE") & (
                chunk["nom_tipousina"].astype(str).str.upper().str.contains("FOTOVOLT")
            )
            cols_desejadas = [
                c
                for c in ["din_instante", "id_ons", "ceg", "nom_usina", "val_geracao"]
                if c in chunk.columns
            ]
            sub = chunk.loc[mask, cols_desejadas].copy()
            if not sub.empty:
                sub["val_geracao"] = pd.to_numeric(
                    sub["val_geracao"].astype(str).str.replace(",", "."),
                    errors="coerce",
                )
                partes.append(sub)

    df_ons = pd.concat(partes, ignore_index=True)
    df_ons["timestamp"] = pd.to_datetime(df_ons["din_instante"]).dt.floor("h")

    col_id_registro = "id_ons" if "id_ons" in df_ons.columns else chave_cap
    df_ons[col_id_registro] = df_ons[col_id_registro].astype(str).str.strip()

    p99 = df_ons.groupby(col_id_registro)["val_geracao"].quantile(0.999).to_dict()

    if chave_cap in df_ons.columns:
        df_ons["_chave_cap"] = df_ons[chave_cap].astype(str).str.strip()
        cap_cadastro = df_ons["_chave_cap"].map(capacidade_por_usina)
        cap_fallback = df_ons[col_id_registro].map(p99)
        df_ons["cap_mw"] = cap_cadastro.fillna(cap_fallback)
    else:
        df_ons["cap_mw"] = df_ons[col_id_registro].map(p99)

    df_ons = df_ons.dropna(subset=["val_geracao", "cap_mw"])
    df_ons = df_ons[df_ons["cap_mw"] > 0]

    agregado = (
        df_ons.groupby("timestamp", as_index=False)
        .agg(
            geracao_pe_mw=("val_geracao", "sum"),
            capacidade_pe_mw=("cap_mw", "sum"),
            usinas_ativas=(col_id_registro, "nunique"),
        )
        .sort_values("timestamp")
    )
    agregado["fator_capacidade"] = (
        agregado["geracao_pe_mw"] / agregado["capacidade_pe_mw"]
    ).clip(lower=0.0, upper=1.0)
    agregado["potencia_kw"] = (agregado["fator_capacidade"] * potencia_ref_kwp).round(4)

    return agregado, urls_selecionadas


def main() -> None:
    raiz_grupo = Path(__file__).resolve().parents[2]
    with (raiz_grupo / "configs" / "base.yaml").open("r", encoding="utf-8") as f:
        cfg = yaml.safe_load(f)

    dados_cfg = cfg["dados"]
    anos = list(dados_cfg["anos_coleta"])
    lat = float(dados_cfg["latitude"])
    lon = float(dados_cfg["longitude"])
    potencia_kwp = float(dados_cfg["potencia_sistema_kwp"])

    pasta_raw = raiz_grupo / dados_cfg["raw"]
    pasta_raw.mkdir(parents=True, exist_ok=True)
    caminho_saida = pasta_raw / dados_cfg["arquivo"]

    df_nasa, url_nasa = baixar_nasa_power(lat=lat, lon=lon, anos=anos)
    chave_cap, cap_pe, url_cap = obter_capacidade_solar_pe()
    df_ons, urls_ons = baixar_geracao_ons_pe(
        anos=anos,
        chave_cap=chave_cap,
        capacidade_por_usina=cap_pe,
        potencia_ref_kwp=potencia_kwp,
    )

    df_final = pd.merge(df_nasa, df_ons, on="timestamp", how="inner").sort_values(
        "timestamp"
    )
    df_final = df_final.drop_duplicates(subset=["timestamp"]).reset_index(drop=True)

    # Atributos temporais ciclicos/calendario derivados do timestamp
    df_final["hora"] = df_final["timestamp"].dt.hour
    df_final["mes"] = df_final["timestamp"].dt.month
    df_final["dia_ano"] = df_final["timestamp"].dt.dayofyear

    df_final.to_csv(caminho_saida, index=False, encoding="utf-8")
    digest = sha256_arquivo(caminho_saida)
    data_acesso = datetime.now(timezone.utc).strftime("%Y-%m-%d")

    manifesto = {
        "grupo": cfg["project"]["grupo"],
        "data_acesso_utc": data_acesso,
        "arquivo_saida": str(caminho_saida.relative_to(raiz_grupo)).replace("\\", "/"),
        "sha256": digest,
        "registros": int(len(df_final)),
        "atributos": int(df_final.shape[1]),
        "periodo": {
            "inicio": str(df_final["timestamp"].min()),
            "fim": str(df_final["timestamp"].max()),
        },
        "fontes": {
            "nasa_power": url_nasa,
            "ons_capacidade": url_cap,
            "ons_geracao_urls": urls_ons,
        },
    }
    with (pasta_raw / "manifest.json").open("w", encoding="utf-8") as f:
        json.dump(manifesto, f, indent=2, ensure_ascii=False)

    print("\n================ AUDITORIA DO DATASET (E2) ================")
    print(f"Arquivo salvo : {caminho_saida}")
    print(f"Data acesso   : {data_acesso}")
    print(f"SHA-256       : {digest}")
    print(f"Dimensoes     : {df_final.shape[0]} registros x {df_final.shape[1]} colunas")
    print(f"Periodo       : {df_final['timestamp'].min()} -> {df_final['timestamp'].max()}")
    print("\n--- Resumo por coluna ---")
    for col in df_final.columns:
        nulos_pct = df_final[col].isna().mean() * 100
        dtype = str(df_final[col].dtype)
        if pd.api.types.is_numeric_dtype(df_final[col]):
            vmin = df_final[col].min()
            vmax = df_final[col].max()
            print(f"{col:20s} | {dtype:10s} | min={vmin:10.4f} | max={vmax:10.4f} | nulos={nulos_pct:5.2f}%")
        else:
            print(f"{col:20s} | {dtype:10s} | {df_final[col].min()} .. {df_final[col].max()} | nulos={nulos_pct:5.2f}%")


if __name__ == "__main__":
    main()