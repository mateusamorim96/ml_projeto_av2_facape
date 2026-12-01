#!/usr/bin/env python3
"""Pipeline ponta a ponta do grupo G08 — Previsao de Geracao Solar para Irrigacao de Banana.

Uso:
    python -m src.pipeline --config configs/base.yaml
    python -m src.pipeline --config configs/base.yaml --etapa dados
"""
from __future__ import annotations

import argparse
import json
import os
import platform
import random
import subprocess
import sys
from datetime import datetime, timezone
from pathlib import Path

from src.data.eda import executar_etapa_dados
from src.evaluation.analise_erros import executar_analise_erros_e5
from src.evaluation.avaliacao import avaliar_comparacao_modelos
from src.evaluation.exportar_latex import exportar_tabelas_latex_e7
from src.features.preprocessamento import executar_etapa_features
from src.models.modelos import (
    ajustar_familia_com_busca,
    build_baseline,
    build_hist_gradient_boosting,
    build_random_forest,
    build_ridge,
)

RAIZ = Path(__file__).resolve().parent.parent
_ESTADO_PIPELINE: dict = {}


# ----------------------------------------------------------------- utilidades


def carregar_config(caminho: Path) -> dict:
    """Le o YAML de configuracao (dependencia: pyyaml)."""
    try:
        import yaml
    except ModuleNotFoundError as exc:  # pragma: no cover
        raise SystemExit("Falta pyyaml. Rode: pip install -r requirements.txt") from exc
    if not caminho.is_file():
        raise SystemExit(f"Config nao encontrada: {caminho}")
    with caminho.open(encoding="utf-8") as arquivo:
        return yaml.safe_load(arquivo)


def fixar_sementes(seed: int) -> None:
    """Fixa sementes de random/numpy para reprodutibilidade."""
    os.environ["PYTHONHASHSEED"] = str(seed)
    random.seed(seed)
    try:
        import numpy as np

        np.random.seed(seed)
    except ModuleNotFoundError:
        pass


def versao_git() -> str:
    try:
        return subprocess.run(
            ["git", "rev-parse", "--short", "HEAD"],
            capture_output=True,
            text=True,
            cwd=RAIZ,
            timeout=10,
        ).stdout.strip() or "sem-git"
    except (OSError, subprocess.SubprocessError):
        return "sem-git"


def registrar_ambiente(cfg: dict, destino: Path) -> None:
    """Grava reports/environment.json (exigido na E6)."""
    import importlib.metadata as md

    pacotes = sorted(
        {d.split("==")[0].strip().lower() for d in _requirements() if d.strip()}
    )
    versoes = {}
    for pacote in pacotes:
        try:
            versoes[pacote] = md.version(pacote)
        except md.PackageNotFoundError:
            versoes[pacote] = "nao instalado"
    destino.parent.mkdir(parents=True, exist_ok=True)
    destino.write_text(
        json.dumps(
            {
                "gerado_em": datetime.now(timezone.utc).isoformat(timespec="seconds"),
                "commit": versao_git(),
                "python": platform.python_version(),
                "plataforma": platform.platform(),
                "seed": cfg.get("project", {}).get("seed"),
                "grupo": cfg.get("project", {}).get("grupo"),
                "pacotes": versoes,
            },
            indent=2,
            ensure_ascii=False,
        ),
        encoding="utf-8",
    )


def _requirements() -> list[str]:
    arquivo = RAIZ / "requirements.txt"
    if not arquivo.is_file():
        return []
    linhas = arquivo.read_text(encoding="utf-8").splitlines()
    return [
        ln.split("#")[0].strip()
        for ln in linhas
        if ln.strip() and not ln.strip().startswith("-")
    ]


# -------------------------------------------------------------------- etapas


def etapa_dados(cfg: dict) -> None:
    """Carrega o dado bruto, valida colunas, remove vazamento e gera EDA."""
    caminho_proc = executar_etapa_dados(cfg, RAIZ)
    _ESTADO_PIPELINE["caminho_processed"] = caminho_proc


def etapa_features(cfg: dict) -> None:
    """Constroi o ColumnTransformer e o split temporal sem vazamento."""
    if not (RAIZ / cfg["dados"]["processed"] / "solar_vale_sf_processed.csv").is_file():
        etapa_dados(cfg)
    contexto = executar_etapa_features(cfg, RAIZ)
    _ESTADO_PIPELINE["contexto"] = contexto


def etapa_modelos(cfg: dict) -> None:
    """Treina baseline + tres familias com busca de hiperparametros na CV interna."""
    if "contexto" not in _ESTADO_PIPELINE:
        etapa_features(cfg)
    contexto = _ESTADO_PIPELINE["contexto"]
    cols = contexto["colunas_numericas"]
    X_treino = contexto["X_treino"]
    y_treino = contexto["y_treino"]

    construtores = {
        "persistence_baseline": build_baseline,
        "ridge": build_ridge,
        "random_forest": build_random_forest,
        "hist_gradient_boosting": build_hist_gradient_boosting,
    }

    modelos_ajustados = {}
    for nome, fn_build in construtores.items():
        pipe_base, grid = fn_build(cols, cfg)
        pipe_final, melhores_params, mae_cv_int = ajustar_familia_com_busca(
            nome=nome,
            pipe_base=pipe_base,
            param_grid=grid,
            X_treino=X_treino,
            y_treino=y_treino,
            cfg=cfg,
        )
        modelos_ajustados[nome] = {
            "pipeline": pipe_final,
            "params": melhores_params,
            "mae_cv_interna": mae_cv_int,
        }

    _ESTADO_PIPELINE["modelos"] = modelos_ajustados


def etapa_avaliacao(cfg: dict) -> None:
    """Valida todos os modelos, roda Friedman-Nemenyi, erros E5 e tabelas LaTeX E7."""
    if "modelos" not in _ESTADO_PIPELINE:
        etapa_modelos(cfg)
    contexto = _ESTADO_PIPELINE["contexto"]
    df_resumo = avaliar_comparacao_modelos(
        modelos_ajustados=_ESTADO_PIPELINE["modelos"],
        contexto=contexto,
        cfg=cfg,
        raiz=RAIZ,
    )
    _ESTADO_PIPELINE["resultados"] = df_resumo

    melhor_modelo = str(df_resumo.sort_values("cv_mae_media_kw").iloc[0]["modelo"])
    executar_analise_erros_e5(
        pipe_vencedor=_ESTADO_PIPELINE["modelos"][melhor_modelo]["pipeline"],
        nome_modelo=melhor_modelo,
        contexto=contexto,
        cfg=cfg,
        raiz=RAIZ,
    )
    exportar_tabelas_latex_e7(cfg, RAIZ)


ETAPAS = {
    "dados": etapa_dados,
    "features": etapa_features,
    "modelos": etapa_modelos,
    "avaliacao": etapa_avaliacao,
}


# ---------------------------------------------------------------------- main


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="Pipeline do projeto AV2 (G08).")
    parser.add_argument("--config", default="configs/base.yaml")
    parser.add_argument(
        "--etapa",
        choices=sorted(ETAPAS),
        help="executa apenas uma etapa (default: todas, em ordem)",
    )
    parser.add_argument(
        "--somente-ambiente",
        action="store_true",
        help="apenas valida config e grava reports/environment.json",
    )
    args = parser.parse_args(argv)

    cfg = carregar_config(RAIZ / args.config)
    seed = int(cfg.get("project", {}).get("seed", 42))
    fixar_sementes(seed)

    for chave in ("tabelas", "figuras"):
        (RAIZ / cfg["saidas"][chave]).mkdir(parents=True, exist_ok=True)
    registrar_ambiente(cfg, RAIZ / cfg["saidas"]["ambiente"])
    print(f"[pipeline] grupo={cfg['project'].get('grupo')} seed={seed} commit={versao_git()}")

    if args.somente_ambiente:
        print("[pipeline] ambiente registrado; etapas nao executadas")
        return 0

    ordem = [args.etapa] if args.etapa else ["dados", "features", "modelos", "avaliacao"]
    for nome in ordem:
        print(f"[pipeline] etapa: {nome}")
        ETAPAS[nome](cfg)
    print("[pipeline] concluido")
    return 0


if __name__ == "__main__":
    try:
        sys.exit(main())
    except NotImplementedError as exc:
        print(f"[pipeline] etapa pendente: {exc}", file=sys.stderr)
        sys.exit(2)