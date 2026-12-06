"""Identifica as fontes reais, inclusive em builds sem Git (somente stdlib)."""
from pathlib import Path
import argparse
import hashlib
import json
import os


def source_snapshot(group):
    group = Path(group)
    paths = []
    for directory in ("src", "configs", "tests", "scripts"):
        paths.extend(p for p in (group / directory).rglob("*")
                     if p.is_file() and p.suffix in (".py", ".yaml", ".json"))
    paths.extend(group / name for name in
                 ("Dockerfile", "docker-compose.yml", "Makefile", "requirements.txt", ".dockerignore"))
    hashes = {p.relative_to(group).as_posix(): hashlib.sha256(
        p.read_text("utf-8").replace("\r\n", "\n").encode("utf-8")
    ).hexdigest() for p in sorted(paths)}
    digest = hashlib.sha256(json.dumps(hashes, sort_keys=True).encode()).hexdigest()
    return {"source_sha256": digest, "source_hashes": hashes,
            "hash_convention": "UTF-8 LF; fontes, configuracoes, testes e arquivos de build"}


def provenance(group):
    snapshot = source_snapshot(group)
    built = Path(group) / "source-provenance.json"
    if built.exists():
        recorded = json.loads(built.read_text("utf-8"))
        if recorded["source_sha256"] != snapshot["source_sha256"]:
            raise ValueError("Fontes diferem do snapshot da imagem; refaca o build")
        snapshot.update({k: recorded[k] for k in ("git_commit", "git_dirty")})
    else:
        snapshot.update(git_commit=os.environ.get("GIT_COMMIT") or None,
                        git_dirty=os.environ.get("GIT_DIRTY", "unknown"))
    return snapshot


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--write", type=Path, required=True)
    args = parser.parse_args()
    args.write.write_text(json.dumps(provenance(Path(__file__).resolve().parents[1]),
                                    ensure_ascii=False, indent=2) + "\n", "utf-8")
