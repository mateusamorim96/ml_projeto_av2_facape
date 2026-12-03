"""Build rastreavel e execucao com resultados persistentes; Python sem dependencias."""
from pathlib import Path
from datetime import datetime, timezone
import argparse
import os
import subprocess
import uuid

ROOT = Path(__file__).resolve().parents[1]


def git_metadata():
    commit = subprocess.check_output(["git", "rev-parse", "HEAD"], cwd=ROOT, text=True).strip()
    dirty = subprocess.check_output(
        ["git", "status", "--porcelain", "--", "."], cwd=ROOT, text=True
    ).strip()
    return commit, "true" if dirty else "false"


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("action", choices=["build", "run", "compose"], nargs="?", default="run")
    parser.add_argument("--image", default="grupo-03")
    parser.add_argument("--verify", action="store_true", help="executa pipeline, suites e comparacao das 200 APs")
    args = parser.parse_args()
    commit, dirty = git_metadata()
    env = dict(os.environ, GIT_COMMIT=commit, GIT_DIRTY=dirty)
    if args.action == "compose":
        subprocess.run(["docker", "compose", "build"], cwd=ROOT, env=env, check=True)
    else:
        subprocess.run(["docker", "build", "--build-arg", f"GIT_COMMIT={commit}",
                        "--build-arg", f"GIT_DIRTY={dirty}", "-t", args.image, "."],
                       cwd=ROOT, env=env, check=True)
    if args.action == "build":
        return
    run = datetime.now(timezone.utc).strftime("%Y%m%dT%H%M%SZ") + "-" + uuid.uuid4().hex[:8]
    output = ROOT / "outputs" / run
    output.mkdir(parents=True)
    env["G03_OUTPUT_DIR"] = str(output)
    if args.action == "compose":
        command = ["docker", "compose", "run", "--rm", "--no-deps", "pipeline"]
    else:
        command = ["docker", "run", "--rm", "--mount", f"type=bind,source={output},target=/outputs",
                   args.image]
    if args.verify:
        command += ["python", "-B", "scripts/verificar-docker-e6.py"]
    print(f"Resultados e log: {output}", flush=True)
    with (output / "pipeline.txt").open("w", encoding="utf-8") as log:
        process = subprocess.Popen(command, cwd=ROOT, env=env, stdout=subprocess.PIPE,
                                   stderr=subprocess.STDOUT, text=True, encoding="utf-8", errors="replace")
        for line in process.stdout:
            print(line, end="", flush=True)
            log.write(line)
        code = process.wait()
    print(f"Exit: {code}. Resultados preservados em {output}", flush=True)
    raise SystemExit(code)


if __name__ == "__main__":
    main()
