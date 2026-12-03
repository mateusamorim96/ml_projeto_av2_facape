"""Reproduz o pipeline, compara APs publicadas e executa todas as suites no container."""
from pathlib import Path
from datetime import datetime, timezone
import csv
import json
import os
import subprocess
import sys
import time

ROOT = Path(__file__).resolve().parents[1]
OUTPUT = Path("/outputs")


def main():
    OUTPUT.mkdir(parents=True, exist_ok=True)
    report = {"started_at": datetime.now(timezone.utc).isoformat(), "stages": []}
    env = dict(os.environ, G03_ENVIRONMENT_REPORT=str(OUTPUT / "reports/environment.json"))
    commands = [("pipeline", ["-m", "src.pipeline", "--output-root", str(OUTPUT)])]
    for suite in ("preparacao", "modelagem", "estatistica", "sensibilidade", "reprodutibilidade"):
        args = [f"tests/test-{suite}.py"]
        if suite in ("preparacao", "modelagem", "sensibilidade"):
            args += ["--processed-dir", "/app/data/processed"]
        commands.append((suite, args))
    for name, args in commands:
        started = time.monotonic()
        with (OUTPUT / f"verificacao-{name}.txt").open("w", encoding="utf-8") as log:
            process = subprocess.Popen([sys.executable, "-B", *args], cwd=ROOT, env=env,
                                       stdout=subprocess.PIPE, stderr=subprocess.STDOUT, text=True)
            for line in process.stdout:
                print(line, end="", flush=True)
                log.write(line)
            code = process.wait()
        report["stages"].append({"name": name, "exit_code": code, "seconds": time.monotonic() - started})
        if code:
            break
    if not code:
        def values(path):
            with path.open(encoding="utf-8", newline="") as stream:
                return {(row["modelo"], row["repeticao"], row["fold"]): float(row["ap_validacao"])
                        for row in csv.DictReader(stream)}
        published = values(ROOT / "reports/tables/metricas-folds-e4.csv")
        reproduced = values(OUTPUT / "reports/tables/metricas-folds-e4.csv")
        if published.keys() != reproduced.keys() or len(reproduced) != 200:
            raise ValueError("As 200 tarefas publicadas nao foram reproduzidas")
        difference = max(abs(round(published[k], 6) - round(reproduced[k], 6)) for k in published)
        report["comparison"] = {"tasks": len(reproduced), "max_ap_difference_6_decimals": difference}
        code = int(difference != 0)
    report.update(exit_code=code, finished_at=datetime.now(timezone.utc).isoformat())
    (OUTPUT / "verificacao-e6.json").write_text(json.dumps(report, indent=2) + "\n", "utf-8")
    print(json.dumps(report, indent=2), flush=True)
    return code


if __name__ == "__main__":
    raise SystemExit(main())
