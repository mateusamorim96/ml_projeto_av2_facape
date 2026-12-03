"""Utilidades compartilhadas: configuração, sementes, caminhos, git e log."""
from __future__ import annotations

import os
import random
import subprocess
import time
from pathlib import Path

RAIZ = Path(__file__).resolve().parent.parent

ROTULOS_MODELOS = {
    "baseline_majoritaria": "Baseline (classe majoritária)",
    "baseline_estratificada": "Baseline (sorteio estratificado)",
    "regressao_logistica": "Regressão logística",
    "knn": "k-NN",
    "random_forest": "Random Forest",
    "hist_gradient_boosting": "Hist. Gradient Boosting",
}

ROTULOS_CLASSES = {
    "trabalho": "Precisava trabalhar",
    "desinteresse": "Sem interesse",
    "gravidez": "Gravidez",
    "afazeres_cuidado": "Afazeres/cuidado",
    "acesso_financeiro": "Acesso/financeiro",
    "outros": "Outros",
}

# paleta categórica de referência (ordem fixa, validada para daltonismo em barras)
PALETA = ["#257de0", "#f47230", "#00b894", "#f2a600", "#ee7fac", "#008a17", "#6a4ce2", "#ec4647"]
CINZA = "#8c8c8c"


def carregar_config(caminho: str | Path) -> dict:
    import yaml

    caminho = Path(caminho)
    if not caminho.is_absolute():
        caminho = RAIZ / caminho
    if not caminho.is_file():
        raise SystemExit(f"Config nao encontrada: {caminho}")
    with caminho.open(encoding="utf-8") as arquivo:
        return yaml.safe_load(arquivo)


def semente(cfg: dict) -> int:
    """SEED do ambiente tem prioridade sobre o YAML (Docker define SEED=42)."""
    return int(os.environ.get("SEED", cfg.get("project", {}).get("seed", 42)))


def fixar_sementes(seed: int) -> None:
    os.environ["PYTHONHASHSEED"] = str(seed)
    random.seed(seed)
    import numpy as np

    np.random.seed(seed)


def caminho(cfg: dict, secao: str, chave: str) -> Path:
    p = RAIZ / cfg[secao][chave]
    if p.suffix == "":
        p.mkdir(parents=True, exist_ok=True)
    else:
        p.parent.mkdir(parents=True, exist_ok=True)
    return p


def versao_git() -> str:
    try:
        saida = subprocess.run(
            ["git", "rev-parse", "--short", "HEAD"],
            capture_output=True, text=True, cwd=RAIZ, timeout=10,
        ).stdout.strip()
        return saida or os.environ.get("GIT_COMMIT", "sem-git")
    except (OSError, subprocess.SubprocessError):
        return os.environ.get("GIT_COMMIT", "sem-git")


_T0 = time.time()


def log(msg: str) -> None:
    print(f"[{time.time() - _T0:7.1f}s] {msg}", flush=True)


def rel(p: Path) -> str:
    """Caminho relativo à raiz do grupo quando possível (para logs)."""
    try:
        return str(Path(p).relative_to(RAIZ))
    except ValueError:
        return str(p)
