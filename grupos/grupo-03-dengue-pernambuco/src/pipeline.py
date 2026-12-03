"""Pipeline G03: preparacao/EDA e modelagem aninhada, sem abrir o teste."""
from pathlib import Path
from datetime import datetime, timezone
import argparse
import copy
import hashlib
import importlib.metadata
import json
import os
import platform
import random
import subprocess
import sys
import numpy as np
import pandas as pd
import yaml
from src.data.prepare import load_cohort, text_sha256
from src.features.build import build_preprocessor, source_features, NUMERIC
from src.evaluation.splits import temporal_split, shared_folds, freeze_partitions
from src.evaluation.eda import save_eda
from src.provenance import provenance

RAIZ = Path(__file__).resolve().parent.parent


def carregar_config(path):
    cfg = yaml.safe_load(Path(path).read_text("utf-8"))
    if cfg["project"]["grupo"] != "G03" or cfg["escopo"]["entrega"] not in ["E3", "E4", "E5", "E6"]:
        raise ValueError("Configuracao nao corresponde ao G03 (E3/E4/E5/E6)")
    if cfg["escopo"]["avaliacao_teste"]:
        raise ValueError("Teste reservado nao pode ser avaliado nas etapas E3/E4/E5/E6")
    if cfg["escopo"]["entrega"] == "E3" and cfg["escopo"]["treinamento_modelos"]:
        raise ValueError("E3 nao habilita modelagem")
    return cfg


def code_revision(group):
    try:
        result = subprocess.run(
            ["git", "rev-parse", "HEAD"], cwd=group, capture_output=True, text=True
        )
        if result.returncode == 0 and result.stdout.strip():
            return result.stdout.strip()
    except OSError:
        pass
    return os.environ.get("GIT_COMMIT", "").strip() or "sem-git-no-ambiente"


def code_hashes(group):
    files = list((group / "src").rglob("*.py")) + [group/"configs/base.yaml", group/"requirements.txt"]
    return {
        str(p.relative_to(group)).replace("\\", "/"): text_sha256(p)
        for p in sorted(files)
    }


def run_preparation(cfg, group=RAIZ, raw_dir=None, processed_dir=None,
                    output_root=None, refresh=False, config_path=None):
    seed = int(cfg["project"]["seed"])
    random.seed(seed)
    np.random.seed(seed)
    raw = Path(raw_dir or os.environ.get("G03_RAW_DIR", group/cfg["dados"]["raw"])).resolve()
    processed = Path(processed_dir or os.environ.get("G03_PROCESSED_DIR", group/cfg["dados"]["processed"])).resolve()
    output = Path(output_root or group).resolve()
    table_dir = output/cfg["saidas"]["tabelas"]
    figure_dir = output/cfg["saidas"]["figuras"]
    table_dir.mkdir(parents=True, exist_ok=True)
    print("[pipeline] E3: carga e reproducao do recorte E2", flush=True)
    frame, data_meta = load_cohort(group, raw, processed, cfg, refresh)
    dev, test, purged = temporal_split(frame, cfg)
    folds = shared_folds(dev, cfg)
    manifest = freeze_partitions(
        dev, test, purged, folds, processed, cfg, data_meta["signature"]
    )
    for name, selected in [("desenvolvimento", dev), ("teste-reservado", test), ("purgados", purged)]:
        selected.to_csv(processed/f"{name}.csv", index=False, date_format="%Y-%m-%d", lineterminator="\n")
    # Apenas demonstracao de preparacao no desenvolvimento. Na E4, recriar este
    # objeto dentro de cada treino de CV; nao reutilizar o ajuste global abaixo.
    transformer = build_preprocessor(cfg)
    transformed = transformer.fit_transform(source_features(dev))
    if not np.isfinite(transformed).all():
        raise ValueError("Preparacao gerou valores nao finitos")
    np.save(processed/"desenvolvimento-transformado.npy", transformed)
    names = transformer.get_feature_names_out().tolist()
    numeric_stats = transformer.named_steps["columns"].named_transformers_["numeric"].named_steps["imputer"].statistics_
    pd.DataFrame(manifest["partitions"]).to_csv(table_dir/"particoes-e3.csv", index=False, lineterminator="\n")
    pd.DataFrame(manifest["folds"]).to_csv(table_dir/"folds-e3.csv", index=False, lineterminator="\n")
    conclusions = save_eda(dev, cfg, figure_dir, table_dir)
    versions = {}
    for package in [
        "numpy", "pandas", "scipy", "scikit-learn", "matplotlib", "seaborn",
        "pyyaml", "joblib", "nbformat", "nbclient", "ipykernel", "threadpoolctl",
    ]:
        versions[package] = importlib.metadata.version(package)
    evidence = {
        "generated_at": datetime.now(timezone.utc).isoformat(),
        "source_commit": code_revision(group),
        "source_hashes": code_hashes(group),
        "source_hash_convention": "SHA-256 de fonte UTF-8 com finais de linha LF; brutos usam hash binario",
        "python": platform.python_version(), "packages": versions,
        "config_sha256": text_sha256(Path(config_path or group/"configs/base.yaml")),
        "config_values": cfg,
        "seed": seed, "data_signature": data_meta["signature"],
        "cohort_n": len(frame), "cohort_positive": int(frame.y.sum()),
        "processed_files": {name: hashlib.sha256((processed/name).read_bytes()).hexdigest()
                            for name in ["desenvolvimento.csv", "teste-reservado.csv", "purgados.csv"]},
        "canonical_duplicate_excess": data_meta["canonical_duplicate_excess"],
        "partition_manifest": manifest,
        "preprocessing_demo": {
            "fit_scope": "desenvolvimento, apos split externo",
            "must_refit_inside_each_cv_training": True,
            "shape": list(transformed.shape),
            "numeric_columns": NUMERIC,
            "training_medians": numeric_stats.tolist(),
            "output_features": names,
            "test_transformed": False,
        },
        "eda_scope": "apenas desenvolvimento com desfechos conhecidos antes do corte",
        "eda_conclusions": conclusions,
        "models_trained": False, "test_performance_evaluated": False,
    }
    destination = output/cfg["saidas"]["preparacao"]
    destination.parent.mkdir(parents=True, exist_ok=True)
    destination.write_text(json.dumps(evidence, ensure_ascii=False, indent=2), "utf-8")
    environment = output/cfg["saidas"]["ambiente"]
    environment.parent.mkdir(parents=True, exist_ok=True)
    environment.write_text(json.dumps({
        "generated_at": evidence["generated_at"],
        "entrega": cfg["escopo"]["entrega"],
        "commit": evidence["source_commit"],
        "provenance": provenance(group),
        "python": evidence["python"],
        "platform": platform.platform(),
        "machine": platform.machine(),
        "packages": versions,
        "seed": seed,
    }, ensure_ascii=False, indent=2) + "\n", "utf-8")
    print(f"[pipeline] desenvolvimento={len(dev)} teste_reservado={len(test)} purgados={len(purged)}", flush=True)
    print(f"[pipeline] {len(folds)} folds congelados; cinco figuras geradas; nenhum modelo treinado", flush=True)
    return evidence


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--config", default="configs/base.yaml")
    parser.add_argument("--etapa", choices=["preparacao", "modelagem", "estatistica"], default=None)
    parser.add_argument("--raw-dir", type=Path)
    parser.add_argument("--processed-dir", type=Path)
    parser.add_argument("--output-root", type=Path)
    parser.add_argument("--refresh-cache", action="store_true")
    parser.add_argument("--novo-experimento", action="store_true", help="refaz os ajustes em nova rodada; preserva o log anterior")
    args = parser.parse_args(argv)
    config_path = Path(args.config)
    if not config_path.is_absolute():
        config_path = RAIZ/config_path
    cfg = carregar_config(config_path)
    seed = int(cfg["project"]["seed"])
    random.seed(seed)
    np.random.seed(seed)
    if args.etapa in [None, "preparacao"]:
        run_preparation(cfg, raw_dir=args.raw_dir, processed_dir=args.processed_dir,
                        output_root=args.output_root, refresh=args.refresh_cache,
                        config_path=config_path)
    if args.etapa == "modelagem" or (args.etapa is None and cfg["escopo"]["treinamento_modelos"]):
        from src.evaluation.modeling import run_modeling
        # E5/E6 reutilizam o contrato cientifico E4 sem alterar hiperparametros ou folds.
        modeling_cfg = copy.deepcopy(cfg)
        if modeling_cfg["escopo"]["entrega"] in ["E5", "E6"]:
            modeling_cfg["escopo"]["entrega"] = "E4"
        run_modeling(modeling_cfg, RAIZ, processed_dir=args.processed_dir,
                     output_root=args.output_root, new_experiment=args.novo_experimento)
    if args.etapa == "estatistica" or (args.etapa is None and cfg["escopo"]["entrega"] in ["E5", "E6"]):
        from src.evaluation.statistics import run_statistics
        run_statistics(Path(args.output_root or RAIZ))
    return 0


if __name__ == "__main__":
    sys.exit(main())
