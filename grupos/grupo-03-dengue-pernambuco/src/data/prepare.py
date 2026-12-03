"""Recorte e elegibilidade reutilizando as regras auditadas na E2."""
from pathlib import Path
from collections import Counter
import csv
import hashlib
import importlib.util
import io
import json
import zipfile
import pandas as pd
from src.data.adquirir import acquire, sha256

RULES_PATH = Path(__file__).with_name("auditar-dados.py")
_spec = importlib.util.spec_from_file_location("regras_e2", RULES_PATH)
rules = importlib.util.module_from_spec(_spec)
_spec.loader.exec_module(rules)
RETAIN = [
    "DT_NOTIFIC", "DT_SIN_PRI", "DT_ENCERRA", "NU_IDADE_N", "CS_SEXO",
    "CS_GESTANT", "CS_RACA", "CS_ESCOL_N", "ID_MN_RESI", "ID_RG_RESI",
]
DATES = ["DT_NOTIFIC", "DT_SIN_PRI", "DT_ENCERRA"]


def text_sha256(path):
    """Hash canonico de fonte UTF-8; dados brutos continuam com hash binario."""
    return hashlib.sha256(Path(path).read_text(encoding="utf-8").encode("utf-8")).hexdigest()


def cohort_signature(config, audit):
    payload = {
        "sources": [(r["name"], r["sha256"]) for r in config["resources"]],
        "rules": text_sha256(RULES_PATH),
        "reader": text_sha256(Path(__file__)),
        "common_columns": audit["common_columns"],
    }
    return hashlib.sha256(json.dumps(payload, sort_keys=True).encode()).hexdigest()


def load_cohort(group, raw_dir, processed_dir, cfg, refresh=False):
    source = json.loads((group / cfg["dados"]["fontes"]).read_text("utf-8"))
    audit = json.loads((group / cfg["dados"]["auditoria_e2"]).read_text("utf-8"))
    if text_sha256(RULES_PATH) != audit["script_sha256"]:
        raise ValueError("Regras E2 alteradas: atualizar a auditoria antes de continuar")
    raw_dir.mkdir(parents=True, exist_ok=True)
    for resource in source["resources"]:
        acquire(resource, raw_dir)
    signature = cohort_signature(source, audit)
    processed_dir.mkdir(parents=True, exist_ok=True)
    cache = processed_dir / "coorte.csv"
    metadata = processed_dir / "coorte-metadata.json"
    if not refresh and cache.exists() and metadata.exists():
        meta = json.loads(metadata.read_text("utf-8"))
        if meta.get("signature") == signature and meta.get("csv_sha256") == sha256(cache):
            frame = pd.read_csv(cache, dtype=str, keep_default_na=False)
            frame["y"] = frame["y"].astype(int)
            for c in DATES:
                frame[c] = pd.to_datetime(frame[c], format="%Y-%m-%d")
            return frame, meta

    records = []
    common = sorted(audit["common_columns"])
    observed = []
    for resource in source["resources"]:
        if not resource["name"].endswith(".csv.zip"):
            continue
        expected = next(r for r in audit["results"] if r["file"] == resource["name"])
        reasons = Counter()
        pe = 0
        with zipfile.ZipFile(raw_dir / resource["name"]) as z:
            member = expected["csv_member"]
            with z.open(member) as b:
                reader = csv.reader(
                    io.TextIOWrapper(b, encoding=expected["encoding"], newline=""),
                    delimiter=expected["delimiter"],
                )
                header = [c.strip().upper() for c in next(reader)]
                if header != expected["columns"]:
                    raise ValueError("Esquema divergente da E2")
                residence = header.index("SG_UF")
                for row in reader:
                    if len(row) != len(header):
                        raise ValueError("Linha com tamanho irregular")
                    if rules.code(row[residence]) != "26":
                        continue
                    pe += 1
                    r = {c: rules.code(v) for c, v in zip(header, row)}
                    reason = rules.cohort_reason(r)
                    reasons[reason] += 1
                    if not reason.startswith("elegivel_"):
                        continue
                    fingerprint = hashlib.sha256(
                        json.dumps([r[c] for c in common], separators=(",", ":")).encode()
                    ).hexdigest()
                    item = {c: r[c] for c in RETAIN}
                    item.update(
                        y=int(r["HOSPITALIZ"] == "1"),
                        grupo_registro=fingerprint,
                        recurso=resource["name"],
                    )
                    records.append(item)
        if pe != expected["residence_pe_rows"] or dict(reasons) != expected["cohort_flow"]:
            raise ValueError("Fluxo de elegibilidade nao reproduziu a E2")
        observed.append({"file": resource["name"], "pe": pe, "flow_matches_e2": True})
        print(f"[dados] {resource['name']}: recorte e fluxo E2 conferidos", flush=True)
    frame = pd.DataFrame.from_records(records)
    for c in DATES:
        frame[c] = pd.to_datetime(frame[c], format="%Y-%m-%d")
    frame = frame.sort_values(
        ["DT_NOTIFIC", "grupo_registro", "recurso"], kind="stable"
    ).reset_index(drop=True)
    if len(frame) != sum(r["eligible"]["n"] for r in audit["results"]):
        raise ValueError("Contagem de elegiveis divergente")
    if int(frame["y"].sum()) != sum(r["eligible"]["positive"] for r in audit["results"]):
        raise ValueError("Contagem de positivos divergente")
    frame.to_csv(cache, index=False, date_format="%Y-%m-%d", lineterminator="\n")
    meta = {
        "signature": signature, "csv_sha256": sha256(cache),
        "rows": len(frame), "positive": int(frame["y"].sum()),
        "source_checks": observed,
        "canonical_duplicate_excess": int(frame.duplicated("grupo_registro").sum()),
        "fingerprint_columns": common,
    }
    metadata.write_text(json.dumps(meta, indent=2), "utf-8")
    return frame, meta
