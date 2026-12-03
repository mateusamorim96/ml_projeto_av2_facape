"""Teste externo temporal e folds internos compartilhados por grupo."""
import hashlib
import json
import numpy as np
import pandas as pd
from sklearn.model_selection import StratifiedKFold


def temporal_split(frame, cfg):
    cut = pd.Timestamp(cfg["particao"]["teste_inicio"])
    before = frame["DT_NOTIFIC"] < cut
    if cfg["particao"]["exigir_desfecho_encerrado_antes_teste"]:
        known = frame["DT_ENCERRA"] < cut
    else:
        raise ValueError("A E3 exige disponibilidade do desfecho antes do teste")
    dev = frame.loc[before & known].copy().reset_index(drop=True)
    test = frame.loc[~before].copy().reset_index(drop=True)
    purged = frame.loc[before & ~known].copy().reset_index(drop=True)
    if not len(dev) or not len(test) or dev["y"].nunique() != 2 or test["y"].nunique() != 2:
        raise ValueError("Particao temporal sem volume ou ambas as classes")
    if set(dev["grupo_registro"]) & set(test["grupo_registro"]):
        raise ValueError("Registros identicos entre desenvolvimento e teste")
    if dev["DT_NOTIFIC"].max() >= cut or dev["DT_ENCERRA"].max() >= cut:
        raise ValueError("Desenvolvimento contem futuro")
    return dev, test, purged


def shared_folds(dev, cfg):
    settings = cfg["validacao"]
    if settings["esquema"] != "repeated-stratified-group-k-fold":
        raise ValueError("Esquema de CV nao suportado")
    folds = []
    y = dev["y"].to_numpy()
    groups = dev["grupo_registro"].to_numpy()
    codes, unique_groups = pd.factorize(groups, sort=True)
    grouped = dev.groupby("grupo_registro")["y"]
    if (grouped.nunique() != 1).any():
        raise ValueError("Grupo com rotulos conflitantes")
    group_labels = grouped.first().reindex(unique_groups).to_numpy()
    for repetition in range(int(settings["n_repeats"])):
        cv = StratifiedKFold(
            n_splits=int(settings["n_splits"]), shuffle=True,
            random_state=int(cfg["project"]["seed"]) + repetition,
        )
        for fold, (gtrain, gvalidation) in enumerate(
            cv.split(unique_groups, group_labels)
        ):
            train = np.flatnonzero(np.isin(codes, gtrain))
            validation = np.flatnonzero(np.isin(codes, gvalidation))
            if np.unique(y[train]).size != 2 or np.unique(y[validation]).size != 2:
                raise ValueError("Fold sem ambas as classes")
            if set(groups[train]) & set(groups[validation]):
                raise ValueError("Grupo repetido entre treino e validacao")
            folds.append((repetition, fold, train, validation))
    return folds


def frame_summary(name, frame):
    return {
        "particao": name, "registros": len(frame),
        "positivos": int(frame["y"].sum()), "negativos": int((frame["y"] == 0).sum()),
        "prevalencia": float(frame["y"].mean()) if len(frame) else None,
        "grupos": int(frame["grupo_registro"].nunique()),
        "notificacao_min": str(frame["DT_NOTIFIC"].min().date()) if len(frame) else None,
        "notificacao_max": str(frame["DT_NOTIFIC"].max().date()) if len(frame) else None,
        "encerramento_max": str(frame["DT_ENCERRA"].max().date()) if len(frame) else None,
    }


def freeze_partitions(dev, test, purged, folds, processed_dir, cfg, data_signature):
    specs = []
    indices = {}
    for repetition, fold, train, val in folds:
        name = f"r{repetition:02d}-f{fold:02d}"
        indices[name + "-train"] = train.astype(np.int32)
        indices[name + "-val"] = val.astype(np.int32)
        specs.append({
            "repeticao": repetition, "fold": fold,
            "treino_n": len(train), "validacao_n": len(val),
            "treino_positivos": int(dev.iloc[train]["y"].sum()),
            "validacao_positivos": int(dev.iloc[val]["y"].sum()),
        })
    array_digest = hashlib.sha256()
    for name, values in indices.items():
        array_digest.update(name.encode())
        array_digest.update(values.tobytes())
    assignment_digest = hashlib.sha256()
    for name, frame in [("desenvolvimento", dev), ("teste", test), ("purgados", purged)]:
        assignment_digest.update(name.encode())
        assignment_digest.update(
            "\n".join(frame["grupo_registro"].astype(str)).encode()
        )
    manifest = {
        "data_signature": data_signature,
        "cutoff": cfg["particao"]["teste_inicio"],
        "seed": int(cfg["project"]["seed"]),
        "partition_hash": assignment_digest.hexdigest(),
        "folds_hash": array_digest.hexdigest(),
        "partitions": [frame_summary(n, f) for n, f in [
            ("desenvolvimento", dev), ("teste_reservado", test), ("purgados", purged)]],
        "folds": specs,
        "test_model_evaluated": False,
        "cv_purpose": "interpolacao interna no desenvolvimento; nao rolling forecast",
    }
    frozen = processed_dir / "particoes.json"
    if frozen.exists():
        previous = json.loads(frozen.read_text("utf-8"))
        if previous != manifest:
            raise ValueError(
                "Particoes congeladas divergentes. Investigar; usar outro diretorio "
                "para um experimento com nova configuracao."
            )
    frozen.write_text(json.dumps(manifest, ensure_ascii=False, indent=2), "utf-8")
    np.savez_compressed(processed_dir / "folds.npz", **indices)
    return manifest
