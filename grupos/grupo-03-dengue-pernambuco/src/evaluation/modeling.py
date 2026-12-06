"""CV aninhada apenas no desenvolvimento, com checkpoints e log append-only."""
from pathlib import Path
from datetime import datetime, timezone
import copy
import csv
import hashlib
import importlib.metadata
import json
import os
import platform
import subprocess
import time
import uuid
import warnings
import numpy as np
import pandas as pd
from joblib import Parallel, delayed
from sklearn.exceptions import ConvergenceWarning
from sklearn.metrics import average_precision_score, confusion_matrix, fbeta_score, precision_score, recall_score
from sklearn.base import clone
from sklearn.model_selection import ParameterGrid
from threadpoolctl import threadpool_limits
from src.data.adquirir import sha256
from src.data.prepare import text_sha256
from src.features.build import source_features, build_preprocessor
from src.evaluation.splits import shared_folds
from src.models.build import BUILDERS, build_model

LOG_FIELDS = [
    "timestamp", "modelo", "familia", "hiperparametros", "seed", "metrica",
    "valor_treino", "valor_validacao", "desvio", "commit", "observacao",
]


def source_hashes(group):
    files = list((group/"src/models").glob("*.py"))
    files += list((group/"src/features").glob("*.py"))
    files += [group/"src/evaluation/modeling.py", group/"src/evaluation/splits.py"]
    return {str(p.relative_to(group)).replace("\\", "/"): text_sha256(p) for p in sorted(files)}


def revision(group):
    try:
        result = subprocess.run(["git", "rev-parse", "HEAD"], cwd=group, capture_output=True, text=True)
        if result.returncode == 0 and result.stdout.strip():
            return result.stdout.strip()
    except OSError:
        pass
    return os.environ.get("GIT_COMMIT", "").strip() or "sem-git-no-ambiente"


def load_development(group, processed, cfg, output_root=None):
    """Nao le, transforma ou pontua o CSV do teste reservado."""
    prep_path = Path(output_root)/cfg["saidas"]["preparacao"] if output_root else group/cfg["saidas"]["preparacao"]
    if not prep_path.exists():
        prep_path = group/cfg["saidas"]["preparacao"]
    evidence = json.loads(prep_path.read_text("utf-8"))
    manifest = json.loads((processed/"particoes.json").read_text("utf-8"))
    for key in ["data_signature", "partition_hash", "folds_hash", "cutoff", "seed"]:
        if manifest[key] != evidence["partition_manifest"][key]:
            raise ValueError("Manifesto divergente da E3: " + key)
    if cfg["particao"]["teste_inicio"] != manifest["cutoff"] or int(cfg["project"]["seed"]) != manifest["seed"]:
        raise ValueError("Configuracao de particao difere da E3")
    for key in ["n_splits", "n_repeats", "esquema"]:
        if cfg["validacao"][key] != evidence["config_values"]["validacao"][key]:
            raise ValueError("CV externa difere da E3")
    if cfg["preprocessamento"] != evidence["config_values"]["preprocessamento"]:
        raise ValueError("Atributos/pre-processamento diferem da receita E3")
    path = processed/"desenvolvimento.csv"
    if sha256(path) != evidence["processed_files"]["desenvolvimento.csv"]:
        raise ValueError("CSV de desenvolvimento divergente")
    dev = pd.read_csv(path, dtype=str, keep_default_na=False)
    dev["y"] = dev.y.astype(int)
    for c in ["DT_NOTIFIC", "DT_SIN_PRI", "DT_ENCERRA"]:
        dev[c] = pd.to_datetime(dev[c])
    cut = pd.Timestamp(manifest["cutoff"])
    if (dev.DT_NOTIFIC >= cut).any() or (dev.DT_ENCERRA >= cut).any():
        raise ValueError("Desenvolvimento contem futuro")
    summary = next(p for p in manifest["partitions"] if p["particao"] == "desenvolvimento")
    if len(dev) != summary["registros"] or int(dev.y.sum()) != summary["positivos"]:
        raise ValueError("Populacao de desenvolvimento divergente")
    digest = hashlib.sha256()
    folds = []
    with np.load(processed/"folds.npz", allow_pickle=False) as saved:
        for spec in manifest["folds"]:
            rep, fold = spec["repeticao"], spec["fold"]
            name = f"r{rep:02d}-f{fold:02d}"
            train = saved[name+"-train"].astype(np.int32)
            val = saved[name+"-val"].astype(np.int32)
            for suffix, index in [("-train", train), ("-val", val)]:
                digest.update((name+suffix).encode()); digest.update(index.tobytes())
                if index.min() < 0 or index.max() >= len(dev) or len(np.unique(index)) != len(index):
                    raise ValueError("Indices de fold invalidos")
            if len(train) != spec["treino_n"] or len(val) != spec["validacao_n"]:
                raise ValueError("Tamanho de fold divergente")
            if len(train)+len(val) != len(dev) or np.intersect1d(train, val).size:
                raise ValueError("Fold nao particiona desenvolvimento")
            if set(dev.iloc[train].grupo_registro) & set(dev.iloc[val].grupo_registro):
                raise ValueError("Grupo compartilhado entre treino e validacao")
            if dev.iloc[train].y.nunique() != 2 or dev.iloc[val].y.nunique() != 2:
                raise ValueError("Fold sem ambas as classes")
            folds.append((rep, fold, train, val))
    if digest.hexdigest() != manifest["folds_hash"]:
        raise ValueError("Hash dos folds divergente")
    if len(folds) != int(cfg["validacao"]["n_splits"])*int(cfg["validacao"]["n_repeats"]):
        raise ValueError("Quantidade de folds divergente")
    return dev, folds, manifest, evidence["processed_files"]["desenvolvimento.csv"]


def inner_folds(outer_train, cfg, outer_index):
    internal = copy.deepcopy(cfg)
    internal["validacao"]["n_splits"] = int(cfg["validacao"]["cv_interna"])
    internal["validacao"]["n_repeats"] = 1
    internal["project"]["seed"] = int(cfg["project"]["seed"]) + int(cfg["modelagem"]["inner_seed_offset"]) + outer_index
    return [(tr, va) for _, _, tr, va in shared_folds(outer_train.reset_index(drop=True), internal)]


def positive_scores(estimator, X):
    probabilities = estimator.predict_proba(X)
    positive = np.flatnonzero(np.asarray(estimator.classes_) == 1)
    if positive.size != 1:
        raise ValueError("Estimador sem classe positiva")
    scores = probabilities[:, positive[0]]
    if not np.isfinite(scores).all() or np.any(scores < 0) or np.any(scores > 1):
        raise ValueError("Escores invalidos")
    return scores
def prepare_fold_bundle(cfg, train, validation, inner):
    """Um Pipeline exclusivo por treino; compartilhar so dentro do mesmo fold."""
    started = time.monotonic()
    Xtrain, Xval = source_features(train), source_features(validation)
    ytrain = train.y.to_numpy()
    outer = build_preprocessor(cfg)
    with threadpool_limits(limits=1):
        full_train = outer.fit_transform(Xtrain, ytrain)
        full_val = outer.transform(Xval)
        prepared = []
        for tr, va in inner:
            transformer = build_preprocessor(cfg)
            matrix_train = transformer.fit_transform(Xtrain.iloc[tr], ytrain[tr])
            matrix_val = transformer.transform(Xtrain.iloc[va])
            for matrix in [matrix_train, matrix_val]:
                if not np.isfinite(matrix).all():
                    raise ValueError("Pre-processamento interno nao finito")
                matrix.setflags(write=False)
            medians = transformer.named_steps["columns"].named_transformers_["numeric"].named_steps["imputer"].statistics_.tolist()
            prepared.append({
                "Xtrain": matrix_train, "Xval": matrix_val,
                "ytrain": ytrain[tr], "yval": ytrain[va],
                "train_index": tr, "validation_index": va, "training_medians": medians,
            })
    for matrix in [full_train, full_val]:
        if not np.isfinite(matrix).all():
            raise ValueError("Pre-processamento externo nao finito")
        matrix.setflags(write=False)
    return {
        "Xtrain": full_train, "Xval": full_val, "inner": prepared,
        "transformer": outer, "preparation_seconds": time.monotonic()-started,
    }


def score_candidate(base, params, prepared):
    # Nao se reaproveita o classificador ajustado entre folds.
    values = []
    actual = {k.split("__", 1)[1]: v for k, v in params.items()}
    for part in prepared:
        estimator = clone(base).set_params(**actual)
        estimator.fit(part["Xtrain"], part["ytrain"])
        values.append(float(average_precision_score(part["yval"], positive_scores(estimator, part["Xval"]))))
    return {
        "parametros": params, "inner_ap_mean": float(np.mean(values)),
        "inner_ap_std": float(np.std(values)), "scores": values,
    }


def evaluate_one(name, cfg, train, validation, inner, bundle=None):
    prototype = build_model(name, cfg)
    spec = cfg["modelagem"]["modelos"][name]
    grid = spec["grade"]
    if any(not k.startswith("model__") for k in grid):
        raise ValueError("A grade pode variar somente o classificador")
    if bundle is None:
        bundle = prepare_fold_bundle(cfg, train, validation, inner)
    base = prototype.named_steps["model"]
    ytrain, yval = train.y.to_numpy(), validation.y.to_numpy()
    started = time.monotonic()
    candidates = []
    with threadpool_limits(limits=1), warnings.catch_warnings():
        warnings.simplefilter("error", ConvergenceWarning)
        if name == "baseline":
            best_params = {}
            inner_score = None
        else:
            params = list(ParameterGrid(grid))
            candidates = Parallel(n_jobs=int(cfg["modelagem"]["n_jobs"]), prefer="threads")(
                delayed(score_candidate)(base, p, bundle["inner"]) for p in params
            )
            best_index = int(np.argmax([c["inner_ap_mean"] for c in candidates]))
            best_params = candidates[best_index]["parametros"]
            inner_score = candidates[best_index]["inner_ap_mean"]
            for i, result in enumerate(candidates):
                result["selected"] = i == best_index
        actual = {k.split("__", 1)[1]: v for k, v in best_params.items()}
        estimator = clone(base).set_params(**actual)
        estimator.fit(bundle["Xtrain"], ytrain)
        training_scores = positive_scores(estimator, bundle["Xtrain"])
        scores = positive_scores(estimator, bundle["Xval"])
    threshold = float(cfg["modelagem"]["limiar_diagnostico"])
    predicted = (scores >= threshold).astype(int)
    tn, fp, fn, tp = confusion_matrix(yval, predicted, labels=[0, 1]).ravel()
    metrics = {
        "ap_treino": float(average_precision_score(ytrain, training_scores)),
        "ap_validacao": float(average_precision_score(yval, scores)),
        "inner_ap": inner_score, "best_params": best_params,
        "effective_model_params": estimator.get_params(deep=False),
        "recall_diagnostico": float(recall_score(yval, predicted, zero_division=0)),
        "precision_diagnostico": float(precision_score(yval, predicted, zero_division=0)),
        "f2_diagnostico": float(fbeta_score(yval, predicted, beta=2, zero_division=0)),
        "alert_rate_diagnostico": float(predicted.mean()),
        "tn": int(tn), "fp": int(fp), "fn": int(fn), "tp": int(tp),
        "n_treino": len(train), "n_validacao": len(validation),
        "positivos_validacao": int(yval.sum()),
        "fit_seconds": time.monotonic()-started,
        "shared_preparation_seconds": bundle["preparation_seconds"],
        "inner_training_medians": [p["training_medians"] for p in bundle["inner"]],
        "candidates": candidates,
    }
    return metrics, scores


def experiment_signature(group, cfg, manifest, development_sha):
    # Recursos de CPU nao mudam a definicao cientifica do experimento.
    modeling = {k: v for k, v in cfg["modelagem"].items() if k != "n_jobs"}
    payload = {
        "development_sha256": development_sha,
        "data_signature": manifest["data_signature"],
        "partition_hash": manifest["partition_hash"],
        "folds_hash": manifest["folds_hash"],
        "preprocessamento": cfg["preprocessamento"], "modelagem": modeling,
        "validacao": cfg["validacao"], "seed": cfg["project"]["seed"],
        "sources": source_hashes(group),
    }
    return hashlib.sha256(json.dumps(payload, sort_keys=True, separators=(",", ":")).encode()).hexdigest()


def append_run(log, record, experiment, task, cfg):
    existing = {}
    if log.exists():
        with log.open(encoding="utf-8", newline="") as f:
            reader = csv.DictReader(f)
            if reader.fieldnames != LOG_FIELDS:
                raise ValueError("Cabecalho do log difere do contrato")
            for row in reader:
                info = json.loads(row["observacao"]) if row["observacao"].startswith("{") else {}
                key = (info.get("experiment_id"), info.get("task"))
                if key[0]:
                    if key in existing:
                        raise ValueError("Entrada duplicada no log append-only")
                    existing[key] = row
    key = (experiment, task)
    if key in existing:
        old = existing[key]
        if not np.isclose(float(old["valor_validacao"]), record["ap_validacao"], rtol=1e-12, atol=1e-15):
            raise ValueError("Log existente diverge do checkpoint")
        if json.loads(old["hiperparametros"]) != record["effective_model_params"]:
            raise ValueError("Parametros no log divergem do checkpoint")
        if not np.isclose(float(old["valor_treino"]), record["ap_treino"], rtol=1e-12, atol=1e-15):
            raise ValueError("Metrica de treino no log divergente")
        return False
    log.parent.mkdir(parents=True, exist_ok=True)
    new_file = not log.exists()
    with log.open("a", encoding="utf-8", newline="") as f:
        writer = csv.DictWriter(f, fieldnames=LOG_FIELDS, lineterminator="\n")
        if new_file:
            writer.writeheader()
        writer.writerow({
            "timestamp": record["timestamp"], "modelo": record["modelo"],
            "familia": cfg["modelagem"]["modelos"][record["modelo"]]["familia"],
            "hiperparametros": json.dumps(record["effective_model_params"], sort_keys=True),
            "seed": cfg["project"]["seed"], "metrica": "average_precision",
            "valor_treino": record["ap_treino"], "valor_validacao": record["ap_validacao"],
            "desvio": "", "commit": record["source_commit"],
            "observacao": json.dumps({
                "experiment_id": experiment, "task": task,
                "repeticao": record["repeticao"], "fold": record["fold"],
                "stage": "nested_outer_cv", "inner_ap": record["inner_ap"],
                "test_evaluated": False,
            }, sort_keys=True),
        })
    return True


def checkpoint(path, record, scores, validation):
    temporary = path.with_name(path.name+".part.npz")
    np.savez_compressed(temporary, scores=scores, validation_index=validation,
                        metadata=np.array(json.dumps(record, sort_keys=True)))
    temporary.replace(path)


def load_checkpoint(path, signature, experiment, validation, yval):
    with np.load(path, allow_pickle=False) as f:
        record = json.loads(str(f["metadata"].item()))
        scores = f["scores"]
        indices = f["validation_index"]
    if record["signature"] != signature or record["experiment_id"] != experiment:
        raise ValueError("Checkpoint de outro experimento")
    if not np.array_equal(indices, validation) or scores.shape != yval.shape:
        raise ValueError("Indices/escores divergentes no checkpoint")
    if not np.isfinite(scores).all() or ((scores < 0) | (scores > 1)).any():
        raise ValueError("Escores invalidos em checkpoint")
    if not np.isclose(average_precision_score(yval, scores), record["ap_validacao"], rtol=1e-12, atol=1e-15):
        raise ValueError("Metrica do checkpoint nao reproduz os escores")
    return record, scores


def export_tables(records, table_dir, cfg):
    table_dir.mkdir(parents=True, exist_ok=True)
    scalar = [{k: v for k, v in r.items() if k not in ["candidates","signature"]}
              for r in records]
    for row in scalar:
        row["best_params"] = json.dumps(row["best_params"], sort_keys=True)
        row["effective_model_params"] = json.dumps(row["effective_model_params"], sort_keys=True)
        row["inner_training_medians"] = json.dumps(row["inner_training_medians"])
    folds = pd.DataFrame(scalar)
    folds.to_csv(table_dir/"metricas-folds-e4.csv", index=False, lineterminator="\n")
    summary = folds.groupby("modelo").agg(
        folds=("ap_validacao", "size"),
        ap_treino_media=("ap_treino", "mean"),
        ap_validacao_media=("ap_validacao", "mean"),
        ap_validacao_desvio=("ap_validacao", "std"),
        recall_diagnostico_media=("recall_diagnostico", "mean"),
        precision_diagnostico_media=("precision_diagnostico", "mean"),
        alert_rate_diagnostico_media=("alert_rate_diagnostico", "mean"),
        tempo_ajuste_total_s=("fit_seconds", "sum"),
    ).reset_index()
    summary["familia"] = summary.modelo.map(
        {k: v["familia"] for k, v in cfg["modelagem"]["modelos"].items()}
    )
    baseline = float(summary.loc[summary.modelo == "baseline", "ap_validacao_media"].iloc[0])
    summary["diferenca_ap_vs_baseline"] = summary.ap_validacao_media-baseline
    summary["razao_ap_vs_baseline"] = summary.ap_validacao_media/baseline
    summary = summary.sort_values(["ap_validacao_media", "modelo"], ascending=[False, True])
    summary.to_csv(table_dir/"comparacao-modelos-e4.csv", index=False, lineterminator="\n")
    choices = folds.groupby(["modelo","best_params"]).size().reset_index(name="folds")
    choices.to_csv(table_dir/"hiperparametros-e4.csv", index=False, lineterminator="\n")
    candidates = []
    for r in records:
        for candidate in r["candidates"]:
            candidates.append({
                "modelo": r["modelo"], "repeticao": r["repeticao"], "fold": r["fold"],
                "parametros": json.dumps(candidate["parametros"], sort_keys=True),
                "inner_ap_mean": candidate["inner_ap_mean"],
                "inner_ap_std": candidate["inner_ap_std"],
                "selected": candidate["selected"],
            })
    pd.DataFrame(candidates).to_csv(table_dir/"busca-interna-e4.csv", index=False, lineterminator="\n")
    return summary
def run_modeling(cfg, group, processed_dir=None, output_root=None, new_experiment=False):
    if cfg["escopo"]["entrega"] != "E4" or not cfg["escopo"]["treinamento_modelos"]:
        raise ValueError("Modelagem requer configuracao E4 explicitamente habilitada")
    if cfg["escopo"]["avaliacao_teste"]:
        raise ValueError("E4 nao pode avaliar teste")
    if cfg["validacao"]["metrica_principal"] != "average_precision":
        raise ValueError("Metrica principal congelada: Average Precision")
    if not 0 < float(cfg["modelagem"]["limiar_diagnostico"]) < 1:
        raise ValueError("Limiar diagnostico invalido")
    processed = Path(processed_dir or os.environ.get("G03_PROCESSED_DIR", group/cfg["dados"]["processed"])).resolve()
    output = Path(output_root or group).resolve()
    dev, folds, manifest, dev_sha = load_development(group, processed, cfg, output_root=output)
    signature = experiment_signature(group, cfg, manifest, dev_sha)
    cache = processed/"modelagem"/signature[:16]
    if new_experiment:
        cache = cache.with_name(cache.name+"-"+uuid.uuid4().hex[:8])
    cache.mkdir(parents=True, exist_ok=True)
    state_path = cache/"experiment.json"
    if state_path.exists():
        state = json.loads(state_path.read_text("utf-8"))
        if state["signature"] != signature:
            raise ValueError("Assinatura divergente")
    else:
        state = {
            "signature": signature, "experiment_id": uuid.uuid4().hex,
            "created_at": datetime.now(timezone.utc).isoformat(),
        }
        state_path.write_text(json.dumps(state, indent=2), "utf-8")
    experiment = state["experiment_id"]
    log = output/cfg["saidas"]["runs"]
    prefix_bytes = log.read_bytes() if log.exists() else b""
    source_commit = revision(group)
    records = []
    resumed = 0
    wall_started = time.monotonic()
    for outer_index, (rep, fold, train_idx, val_idx) in enumerate(folds):
        train = dev.iloc[train_idx].reset_index(drop=True)
        val = dev.iloc[val_idx].reset_index(drop=True)
        internal = inner_folds(train, cfg, outer_index)
        pending = any(not (cache/(f"r{rep:02d}-f{fold:02d}-{name}.npz")).exists() for name in BUILDERS)
        bundle = prepare_fold_bundle(cfg, train, val, internal) if pending else None
        for name in BUILDERS:
            task = f"r{rep:02d}-f{fold:02d}-{name}"
            path = cache/(task+".npz")
            if path.exists():
                record, scores = load_checkpoint(path, signature, experiment, val_idx, val.y.to_numpy())
                if record["modelo"] != name or record["repeticao"] != rep or record["fold"] != fold:
                    raise ValueError("Checkpoint associado a outra tarefa")
                resumed += 1
            else:
                record, scores = evaluate_one(name, cfg, train, val, internal, bundle)
                record.update(
                    modelo=name, repeticao=rep, fold=fold,
                    timestamp=datetime.now(timezone.utc).isoformat(),
                    source_commit=source_commit, experiment_id=experiment, signature=signature,
                )
                checkpoint(path, record, scores, val_idx)
            append_run(log, record, experiment, task, cfg)
            records.append(record)
            progress = {
                "completed": len(records), "expected": len(folds)*len(BUILDERS),
                "experiment_id": experiment, "last_task": task,
                "elapsed_seconds": time.monotonic()-wall_started,
            }
            (cache/"progress.json").write_text(json.dumps(progress, indent=2), "utf-8")
            print(f"[modelagem] {len(records)}/{progress['expected']} {task} "
                  f"AP={record['ap_validacao']:.6f} ({record['fit_seconds']:.1f}s)", flush=True)
    if log.read_bytes()[:len(prefix_bytes)] != prefix_bytes:
        raise ValueError("Prefixo do log append-only alterado")
    expected = int(cfg["validacao"]["n_splits"])*int(cfg["validacao"]["n_repeats"])
    if len(records) != expected*4:
        raise ValueError("Experimento incompleto")
    summary = export_tables(records, output/cfg["saidas"]["tabelas"], cfg)
    if not (summary.folds == expected).all() or set(summary.modelo) != set(BUILDERS):
        raise ValueError("Comparacao nao cobre as quatro referencias/familias")
    evidence = {
        "experiment_id": experiment, "signature": signature,
        "report_commit": source_commit, "source_hashes": source_hashes(group),
        "source_hash_convention": "UTF-8 com finais de linha LF",
        "config_modelagem": cfg["modelagem"], "validacao": cfg["validacao"],
        "python": platform.python_version(),
        "packages": {p: importlib.metadata.version(p) for p in ["numpy","pandas","scikit-learn","joblib","threadpoolctl"]},
        "development_sha256": dev_sha, "development_n": len(dev),
        "development_positive": int(dev.y.sum()),
        "partition_hash": manifest["partition_hash"], "folds_hash": manifest["folds_hash"],
        "outer_folds": len(folds), "inner_folds": cfg["validacao"]["cv_interna"],
        "evaluations": len(records), "checkpoint_reused": resumed,
        "wall_seconds_this_invocation": time.monotonic()-wall_started,
        "champion_by_mean_cv_only": str(summary.iloc[0].modelo),
        "reserved_test_file_opened_by_modeling": False, "test_model_evaluated": False,
        "shared_preprocessing_scope": "exclusivo do treino de cada fold; nunca ajustado na validacao",
        "grid_search_implementation": "ParameterGrid, media de AP em tres folds internos, empate pela ordem da grade",
        "threshold_selected": False, "diagnostic_threshold": cfg["modelagem"]["limiar_diagnostico"],
        "independent_datasets": False, "statistical_superiority_claimed": False,
        "log_sha256_lf": text_sha256(log),
        "summary": json.loads(summary.to_json(orient="records")),
        "checkpoint_location": "diretorio processado externo/modelagem/assinatura",
        "final_model_refit": False,
    }
    (output/"reports/modelagem-e4.json").write_text(json.dumps(evidence, ensure_ascii=False, indent=2), "utf-8")
    print("[modelagem] concluida; teste reservado fechado; comparacao preliminar gerada", flush=True)
    return evidence
