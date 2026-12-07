"""Executa os baselines e registra informações do ambiente no contêiner."""
import argparse
import json
import os
import platform
import time
from datetime import datetime, timezone
from importlib.metadata import distributions
from pathlib import Path

from src.baselines import run
from src.runlog import commit_da_imagem, git_commit

ROOT = Path(__file__).resolve().parents[1]


def registrar_ambiente(reports: Path, duracao: float | None = None) -> None:
    reports.mkdir(parents=True, exist_ok=True)
    ambiente = {
        "timestamp_utc": datetime.now(timezone.utc).isoformat(),
        "git_commit_imagem": commit_da_imagem() or git_commit() or "desconhecido",
        "seed": os.environ.get("SEED", "não definida"),
        "python": platform.python_version(),
        "plataforma": platform.platform(),
        "dependencias": dict(sorted((d.metadata["Name"], d.version) for d in distributions())),
    }
    if duracao is not None:
        ambiente["duracao_segundos"] = round(duracao, 3)
    (reports / "environment.json").write_text(
        json.dumps(ambiente, ensure_ascii=False, indent=2) + "\n", encoding="utf-8"
    )


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--apenas-ambiente", action="store_true",
                    help="grava apenas reports/environment.json sem executar os baselines")
    ap.add_argument("--duracao", type=float, default=None,
                    help="duração total em segundos para registrar em environment.json")
    args = ap.parse_args()

    reports = ROOT / "reports"
    if args.apenas_ambiente:
        registrar_ambiente(reports, duracao=args.duracao)
        print(f"Ambiente registrado em {reports / 'environment.json'}")
        return

    reports.mkdir(parents=True, exist_ok=True)
    inicio = time.perf_counter()
    run(runs_csv=reports / "runs.csv")
    duracao = time.perf_counter() - inicio
    registrar_ambiente(reports, duracao=duracao)
    print(f"Tempo de execução: {duracao:.3f} segundos")


if __name__ == "__main__":
    main()
