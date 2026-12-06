"""E4: sensibilidade aninhada por coincidencias canonicas, sem abrir holdout."""
from pathlib import Path
from datetime import datetime, timezone
import argparse
import hashlib
import json
import time
import numpy as np
import pandas as pd
from src.data.prepare import text_sha256
from src.evaluation.sensitivity import load_sensitivity
from src.evaluation.modeling import (
    load_development, inner_folds, prepare_fold_bundle, evaluate_one,
    checkpoint, load_checkpoint, append_run, revision, source_hashes,
)
from src.models.build import BUILDERS

ROOT = Path(__file__).resolve().parents[2]


def run_dedup_modeling(cfg, processed, group=ROOT):
    processed = Path(processed)
    # Mesma receita congelada E4; a unica intervencao e retirar coincidencias.
    _, _, official, dev_sha = load_development(group, processed, cfg)
    dev, keep, folds, manifest = load_sensitivity(group, processed)
    if official != manifest:
        raise ValueError('Manifestos divergentes')
    original = pd.read_csv(group/'reports/tables/metricas-folds-e4.csv')
    evidence = json.loads((group/'reports/modelagem-e4.json').read_text('utf-8'))
    if set(original.experiment_id) != {evidence['experiment_id']}:
        raise ValueError('Tabela principal nao corresponde a rodada E4')
    sources = source_hashes(group)
    sources['dedup_modeling'] = text_sha256(Path(__file__))
    sources['sensitivity'] = text_sha256(group/'src/evaluation/sensitivity.py')
    payload = dict(sources=sources, development_sha256=dev_sha,
                   folds_hash=manifest['folds_hash'], modeling=cfg['modelagem'],
                   preprocessing=cfg['preprocessamento'], seed=cfg['project']['seed'])
    signature = hashlib.sha256(json.dumps(payload, sort_keys=True).encode()).hexdigest()
    experiment = 'deduplicacao-'+signature[:20]
    cache = processed/'sensibilidade-deduplicacao'/signature
    cache.mkdir(parents=True, exist_ok=True)
    rows = []
    resumed = 0
    start = time.monotonic()
    for outer_index, (rep, fold, _, _, tr, va) in enumerate(folds):
        train, val = dev.iloc[tr].reset_index(drop=True), dev.iloc[va].reset_index(drop=True)
        internal = inner_folds(train, cfg, outer_index)
        pending = any(not (cache/f'r{rep:02d}-f{fold:02d}-{m}.npz').exists() for m in BUILDERS)
        bundle = prepare_fold_bundle(cfg, train, val, internal) if pending else None
        for name in BUILDERS:
            task = f'r{rep:02d}-f{fold:02d}-{name}'
            path = cache/(task+'.npz')
            if path.exists():
                record, scores = load_checkpoint(path, signature, experiment, va, val.y.to_numpy())
                resumed += 1
            else:
                record, scores = evaluate_one(name, cfg, train, val, internal, bundle)
                record.update(modelo=name, repeticao=rep, fold=fold,
                              timestamp=datetime.now(timezone.utc).isoformat(),
                              source_commit=revision(group), experiment_id=experiment, signature=signature)
                checkpoint(path, record, scores, va)
            append_run(group/'experiments/runs-deduplicacao.csv', record, experiment, task, cfg)
            row = {k: v for k, v in record.items() if k not in ['candidates', 'signature']}
            for key in ['best_params', 'effective_model_params', 'inner_training_medians']:
                row[key] = json.dumps(row[key], sort_keys=True)
            rows.append(row)
        print(f'[deduplicacao] {len(rows)}/200; grupos originais preservados; teste fechado', flush=True)
    frame = pd.DataFrame(rows)
    frame.to_csv(group/'reports/tables/metricas-deduplicacao-e4.csv', index=False, lineterminator='\n')
    summary = frame.groupby('modelo').ap_validacao.agg(['mean', 'std']).rename(columns={'mean': 'ap_media_deduplicada', 'std': 'ap_desvio_deduplicado'})
    summary['ap_media_original'] = original.groupby('modelo').ap_validacao.mean()
    summary['delta_ap_deduplicacao_menos_original'] = summary.ap_media_deduplicada-summary.ap_media_original
    summary.to_csv(group/'reports/tables/comparacao-deduplicacao-e4.csv', lineterminator='\n')
    result = dict(experiment_id=experiment, primary_experiment_id=evidence['experiment_id'],
                  signature=signature, source_hashes=sources, source_commit=revision(group),
                  original_n=len(dev), unique_n=int(keep.sum()), removed_n=int((~keep).sum()),
                  original_positive=int(dev.y.sum()), unique_positive=int(dev.loc[keep].y.sum()),
                  folds=50, evaluations=len(rows), checkpoint_reused=resumed,
                  wall_seconds=time.monotonic()-start, fold_groups_preserved=True,
                  inner_search_refitted=True, reserved_test_opened=False,
                  model_selected=False, original_experiment_replaced=False,
                  limitation='coincidencias nao sao pessoas; comparar mudanca de ponderacao, sem provar ausencia de repeticoes individuais',
                  summary=summary.reset_index().to_dict(orient='records'))
    (group/'reports/deduplicacao-e4.json').write_text(json.dumps(result, ensure_ascii=False, indent=2), encoding='utf-8')
    print('[deduplicacao] concluida; 200 avaliacoes separadas do experimento principal', flush=True)
    return result


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--processed-dir', type=Path, required=True)
    args = parser.parse_args()
    from src.pipeline import carregar_config
    run_dedup_modeling(carregar_config(ROOT/'configs/base.yaml'), args.processed_dir)
