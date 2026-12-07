"""Registro único de experimentos em experiments/runs.csv (baselines e modelos).

Formato longo: 1 linha por (execução, fold, métrica). Colunas principais:
data (timestamp_utc), commit (git_commit), modelo (model), parâmetros (params), fold, métrica (metric/value).
"""
from __future__ import annotations

import csv
import os
import subprocess
from pathlib import Path

RUNS_COLUMNS = [
    "run_id", "timestamp_utc", "git_commit", "task", "model", "family", "feature_set",
    "params", "fold", "split", "metric", "value", "n_train", "n_test",
    "pos_rate_train", "pos_rate_test", "n_missing_lag", "pr_auc", "precision",
    "recall", "f1", "config", "seed", "notes",
]
ROOT = Path(__file__).resolve().parents[1]


GIT_META = Path("/tmp/gitmeta")  # HEAD e refs do .git copiados pelo Dockerfile


def commit_dos_metadados(pasta: Path = GIT_META) -> str:
    """Hash completo do commit lido de HEAD/refs (sem precisar do git instalado).
    Funciona com branch (HEAD aponta para refs/heads/...) e com tag ou commit
    em HEAD destacado (HEAD contém o próprio hash). Retorna '' se não encontrar."""
    try:
        head = (pasta / "HEAD").read_text(encoding="utf-8").strip()
    except OSError:
        return ""
    if not head.startswith("ref:"):
        return head if len(head) == 40 else ""
    ref = head.split(":", 1)[1].strip()
    try:
        return (pasta / ref).read_text(encoding="utf-8").strip()
    except OSError:
        pass
    try:
        for linha in (pasta / "packed-refs").read_text(encoding="utf-8").splitlines():
            partes = linha.split()
            if len(partes) == 2 and partes[1] == ref:
                return partes[0]
    except OSError:
        pass
    return ""


def commit_da_imagem() -> str:
    """Commit do código dentro do contêiner: GIT_COMMIT (--build-arg), se informado;
    senão, os metadados do .git copiados no build."""
    env_commit = os.environ.get("GIT_COMMIT", "").strip()
    if env_commit and env_commit != "desconhecido":
        return env_commit
    return commit_dos_metadados()


def git_commit() -> str:
    """Hash curto do commit; '-dirty' se há alterações em arquivos rastreados
    (ignora o próprio runs.csv e reports/, que mudam a cada execução).
    Fora de um repositório Git (ex.: contêiner), usa GIT_COMMIT ou os metadados do .git."""
    env_commit = commit_da_imagem()
    try:
        h = subprocess.run(["git", "rev-parse", "--short", "HEAD"], capture_output=True,
                           text=True, cwd=ROOT, timeout=5)
        if h.returncode != 0:
            return env_commit[:7] if env_commit else ""
        s = subprocess.run(["git", "status", "--porcelain", "-uno", "--", ".",
                            ":(exclude)experiments/runs.csv", ":(exclude)reports"],
                           capture_output=True, text=True, cwd=ROOT, timeout=5)
        return h.stdout.strip() + ("-dirty" if s.stdout.strip() else "")
    except Exception:
        return env_commit[:7] if env_commit else ""


def append_runs(rows: list[dict], csv_path: Path) -> None:
    """Acrescenta linhas. Se o arquivo existe com cabeçalho antigo (subconjunto das colunas
    atuais), ele é migrado preservando as linhas; colunas desconhecidas geram erro."""
    csv_path = Path(csv_path)
    csv_path.parent.mkdir(parents=True, exist_ok=True)
    existing, rewrite = [], True
    if csv_path.exists() and csv_path.stat().st_size > 0:
        with open(csv_path, newline="", encoding="utf-8") as f:
            reader = csv.DictReader(f)
            header = reader.fieldnames or []
            unknown = [c for c in header if c not in RUNS_COLUMNS]
            if unknown:
                raise ValueError(f"{csv_path} tem colunas desconhecidas: {unknown}")
            if header == RUNS_COLUMNS:
                rewrite = False
            else:
                existing = list(reader)
    with open(csv_path, "w" if rewrite else "a", newline="", encoding="utf-8") as f:
        w = csv.DictWriter(f, fieldnames=RUNS_COLUMNS, lineterminator="\n", restval="")
        if rewrite:
            w.writeheader()
            w.writerows(existing)
        w.writerows(rows)
