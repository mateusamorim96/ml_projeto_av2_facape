#!/usr/bin/env python3
"""Pipeline ponta a ponta do grupo G06 — motivo do abandono escolar (PNADC).

Uso:
    python -m src.pipeline --config configs/base.yaml            # tudo
    python -m src.pipeline --config configs/base.yaml --etapa dados
    python -m src.pipeline --config configs/base.yaml --rapido   # ensaio curto (1 repetição)

Etapas (em ordem):
  dados     -> baixa (se preciso) os microdados do IBGE, extrai o universo,
               cria o alvo agrupado e separa treino/teste por domicílio;
  eda       -> 6 figuras e tabelas exploratórias, só com o treino;
  modelos   -> CV 5x3 aninhada (folds idênticos) + ajuste final + teste único;
  avaliacao -> Friedman/Nemenyi, Wilcoxon-Holm, Cliff, Nadeau-Bengio, McNemar,
               bootstrap, importância, erros, subgrupos, tabelas e macros LaTeX.
"""
from __future__ import annotations

import argparse
import json
import platform
import sys
from datetime import datetime, timezone

import pandas as pd

from src.utils import RAIZ, caminho, carregar_config, fixar_sementes, log, rel, semente, versao_git


def registrar_ambiente(cfg: dict, seed: int) -> None:
    import importlib.metadata as md

    pacotes = {}
    for ln in (RAIZ / "requirements.txt").read_text(encoding="utf-8").splitlines():
        ln = ln.split("#")[0].strip()
        if ln and not ln.startswith("-"):
            nome = ln.split("==")[0].strip()
            try:
                pacotes[nome] = md.version(nome)
            except md.PackageNotFoundError:
                pacotes[nome] = "nao instalado"
    destino = caminho(cfg, "saidas", "ambiente")
    destino.write_text(json.dumps({
        "gerado_em": datetime.now(timezone.utc).isoformat(timespec="seconds"),
        "commit": versao_git(), "python": platform.python_version(), "plataforma": platform.platform(),
        "seed": seed, "grupo": cfg["project"]["grupo"], "anos": cfg["dados"]["anos"], "pacotes": pacotes,
    }, indent=2, ensure_ascii=False), encoding="utf-8")


def _base(cfg) -> "pd.io.common.Path":
    return caminho(cfg, "dados", "processed") / cfg["dados"]["arquivo_base"]


def etapa_dados(cfg: dict, seed: int, ctx: dict) -> None:
    from src.data.download import obter_arquivos
    from src.data.extract import construir_base, extrair_ano, ler_layout, marcar_particao

    arquivos = obter_arquivos(cfg)
    layout = ler_layout(arquivos["layout"])
    var_renda = cfg["dados"]["variavel_renda"]
    log(f"layout: {len(layout)} variáveis; renda = {var_renda} ({layout[var_renda][2]})")
    partes = [extrair_ano(arquivos["zips"][ano], layout, cfg, var_renda) for ano in cfg["dados"]["anos"]]
    df = construir_base(pd.concat(partes, ignore_index=True), cfg, var_renda)
    df = marcar_particao(df, cfg, seed)
    if ctx.get("rapido"):
        df = df.groupby(cfg["alvo"]["coluna"], group_keys=False).apply(
            lambda g: g.sample(frac=0.3, random_state=seed)).reset_index(drop=True)
        log("modo rápido: amostra estratificada de 30%")
    df.to_csv(_base(cfg), index=False)
    log(f"base de modelagem: {len(df):,} jovens x {df.shape[1]} colunas -> {rel(_base(cfg))}")


def _carregar(cfg) -> pd.DataFrame:
    if not _base(cfg).is_file():
        raise SystemExit("Base processada ausente: rode a etapa 'dados' antes.")
    return pd.read_csv(_base(cfg))


def etapa_eda(cfg: dict, seed: int, ctx: dict) -> None:
    from src.evaluation.eda import executar

    resumo = executar(_carregar(cfg), cfg)
    (caminho(cfg, "dados", "processed") / "eda-resumo.json").write_text(
        json.dumps(resumo, ensure_ascii=False, indent=2, default=float), encoding="utf-8")


def etapa_modelos(cfg: dict, seed: int, ctx: dict) -> None:
    import joblib

    from src.models.train import treinar

    res = treinar(_carregar(cfg), cfg, seed)
    joblib.dump(res, caminho(cfg, "dados", "processed") / "resultados-modelos.joblib")


def etapa_avaliacao(cfg: dict, seed: int, ctx: dict) -> None:
    import joblib

    from src.evaluation.avaliacao import executar

    proc = caminho(cfg, "dados", "processed")
    res = joblib.load(proc / "resultados-modelos.joblib")
    eda = json.loads((proc / "eda-resumo.json").read_text(encoding="utf-8"))
    executar(res, eda, cfg, seed)


ETAPAS = {"dados": etapa_dados, "eda": etapa_eda, "modelos": etapa_modelos, "avaliacao": etapa_avaliacao}


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="Pipeline do projeto AV2 (G06).")
    parser.add_argument("--config", default="configs/base.yaml")
    parser.add_argument("--etapa", choices=list(ETAPAS), help="executa só uma etapa")
    parser.add_argument("--rapido", action="store_true",
                        help="ensaio curto: 30%% dos dados, 1 repetição de CV (não usar no artigo)")
    args = parser.parse_args(argv)

    cfg = carregar_config(args.config)
    if args.rapido:
        cfg["validacao"]["n_repeats"] = 1
        cfg["validacao"]["cv_interna"] = 2
    seed = semente(cfg)
    fixar_sementes(seed)
    registrar_ambiente(cfg, seed)
    log(f"grupo={cfg['project']['grupo']} seed={seed} commit={versao_git()} anos={cfg['dados']['anos']}")

    ctx = {"rapido": args.rapido}
    for nome in [args.etapa] if args.etapa else list(ETAPAS):
        log(f"=== etapa: {nome}")
        ETAPAS[nome](cfg, seed, ctx)
    log("pipeline concluído — saídas em reports/")
    return 0


if __name__ == "__main__":
    sys.exit(main())
