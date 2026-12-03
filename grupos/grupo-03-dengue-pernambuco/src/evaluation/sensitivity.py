"""Sensibilidade E3: uma linha por coincidencia canonica, apenas desenvolvimento."""
from pathlib import Path
import argparse
import json
import numpy as np
import pandas as pd
from src.data.adquirir import sha256
from src.data.prepare import text_sha256
from src.features.build import build_preprocessor, source_features

ROOT = Path(__file__).resolve().parents[2]


def load_sensitivity(group, processed):
    evidence = json.loads((group/'reports/preparacao-e3.json').read_text('utf-8'))
    path = processed/'desenvolvimento.csv'
    if sha256(path) != evidence['processed_files']['desenvolvimento.csv']:
        raise ValueError('Desenvolvimento diverge da evidencia E3')
    manifest = json.loads((processed/'particoes.json').read_text('utf-8'))
    if manifest != evidence['partition_manifest']:
        raise ValueError('Particoes diferem da evidencia E3')
    dev = pd.read_csv(path, dtype=str, keep_default_na=False)
    dev['y'] = dev.y.astype(int)
    for name in ['DT_NOTIFIC', 'DT_SIN_PRI', 'DT_ENCERRA']:
        dev[name] = pd.to_datetime(dev[name])
    cut = pd.Timestamp(manifest['cutoff'])
    if (dev.DT_NOTIFIC >= cut).any() or (dev.DT_ENCERRA >= cut).any():
        raise ValueError('Sensibilidade recebeu futuro reservado')
    if (dev.groupby('grupo_registro').y.nunique() != 1).any():
        raise ValueError('Coincidencia com rotulos conflitantes')
    keep = ~dev.grupo_registro.duplicated(keep='first').to_numpy()
    # Retirar copias sem sortear novamente os grupos: mesmas tarefas originais.
    folds = []
    import hashlib
    digest = hashlib.sha256()
    with np.load(processed/'folds.npz', allow_pickle=False) as saved:
        for row in manifest['folds']:
            rep, fold = row['repeticao'], row['fold']
            name = f'r{rep:02d}-f{fold:02d}'
            tr, va = saved[name+'-train'], saved[name+'-val']
            for suffix, index in [('-train', tr), ('-val', va)]:
                digest.update((name+suffix).encode()); digest.update(index.astype(np.int32).tobytes())
            if np.intersect1d(tr, va).size or set(dev.iloc[tr].grupo_registro) & set(dev.iloc[va].grupo_registro):
                raise ValueError('Contaminacao entre treino e validacao')
            unique_tr, unique_va = tr[keep[tr]], va[keep[va]]
            if dev.iloc[unique_tr].y.nunique() != 2 or dev.iloc[unique_va].y.nunique() != 2:
                raise ValueError('Deduplicacao retirou classe do fold')
            if set(dev.iloc[unique_tr].grupo_registro) != set(dev.iloc[tr].grupo_registro) or set(dev.iloc[unique_va].grupo_registro) != set(dev.iloc[va].grupo_registro):
                raise ValueError('Deduplicacao alterou grupos da particao')
            folds.append((rep, fold, tr, va, unique_tr, unique_va))
    if digest.hexdigest() != manifest['folds_hash']:
        raise ValueError('Hash dos folds divergente')
    return dev, keep, folds, manifest


def run_preparation_sensitivity(cfg, processed, group=ROOT):
    dev, keep, folds, manifest = load_sensitivity(group, Path(processed))
    rows = []
    for rep, fold, tr, va, utr, uva in folds:
        full = build_preprocessor(cfg).fit(source_features(dev.iloc[tr]))
        unique = build_preprocessor(cfg).fit(source_features(dev.iloc[utr]))
        def medians(prep):
            return prep.named_steps['columns'].named_transformers_['numeric'].named_steps['imputer'].statistics_
        a, b = medians(full), medians(unique)
        if not np.isfinite(unique.transform(source_features(dev.iloc[uva]))).all():
            raise ValueError('Preparacao deduplicada nao finita')
        rows.append(dict(repeticao=rep, fold=fold, treino_original=len(tr), treino_unico=len(utr),
                         validacao_original=len(va), validacao_unica=len(uva),
                         positivos_validacao_original=int(dev.iloc[va].y.sum()),
                         positivos_validacao_unica=int(dev.iloc[uva].y.sum()),
                         mediana_idade_original=float(a[0]), mediana_idade_unica=float(b[0]),
                         mediana_dias_original=float(a[1]), mediana_dias_unica=float(b[1])))
    table = pd.DataFrame(rows)
    table.to_csv(group/'reports/tables/sensibilidade-preparacao-e3.csv', index=False, lineterminator='\n')
    result = dict(scope='somente desenvolvimento; nenhuma metrica de desempenho ou acesso ao teste',
                  source_sha256_lf=text_sha256(Path(__file__)), folds_hash=manifest['folds_hash'],
                  original_n=len(dev), unique_n=int(keep.sum()), removed_n=int((~keep).sum()),
                  original_positive=int(dev.y.sum()), unique_positive=int(dev.loc[keep].y.sum()),
                  folds=len(folds), group_assignment_unchanged=True,
                  median_age_max_absolute_change=float((table.mediana_idade_original-table.mediana_idade_unica).abs().max()),
                  median_days_max_absolute_change=float((table.mediana_dias_original-table.mediana_dias_unica).abs().max()),
                  limitation='coincidencias canonicas nao identificam pessoas; deduplicacao nao resolve repeticoes nao observaveis')
    (group/'reports/sensibilidade-preparacao-e3.json').write_text(json.dumps(result, indent=2), encoding='utf-8')
    print(json.dumps(result, ensure_ascii=False))
    return result


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--processed-dir', type=Path, required=True)
    args = parser.parse_args()
    from src.pipeline import carregar_config
    run_preparation_sensitivity(carregar_config(ROOT/'configs/base.yaml'), args.processed_dir)


if __name__ == '__main__':
    main()
