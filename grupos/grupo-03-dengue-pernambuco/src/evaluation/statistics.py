"""E5: comparacao exploratoria pareada, somente com agregados da E4."""
from pathlib import Path
from itertools import combinations
import json
import numpy as np
import pandas as pd
from scipy import stats
import matplotlib
matplotlib.use('Agg')
import matplotlib.pyplot as plt
from src.data.prepare import text_sha256

ROOT = Path(__file__).resolve().parents[2]
MODELS = ['baseline', 'logistica', 'arvore', 'naive_bayes']


def holm(values):
    values = np.asarray(values)
    order = np.argsort(values)
    adjusted = np.empty(len(values))
    adjusted[order] = np.minimum(1, np.maximum.accumulate(values[order] * np.arange(len(values), 0, -1)))
    return adjusted


def validate(frame):
    if set(frame.modelo) != set(MODELS) or frame.experiment_id.nunique() != 1:
        raise ValueError('Exigir quatro modelos e uma unica rodada')
    if frame.duplicated(['modelo', 'repeticao', 'fold']).any():
        raise ValueError('Folds duplicados')
    expected = {(r, f) for r in range(10) for f in range(5)}
    for _, rows in frame.groupby('modelo'):
        if set(zip(rows.repeticao, rows.fold)) != expected:
            raise ValueError('Folds incompletos ou diferentes')
    numeric = ['ap_validacao', 'n_treino', 'n_validacao', 'tn', 'fp', 'fn', 'tp']
    if frame[['modelo', 'repeticao', 'fold', 'experiment_id', 'positivos_validacao']].isna().any().any():
        raise ValueError('Identidade ou contagens ausentes')
    if not np.isfinite(frame[numeric].to_numpy()).all():
        raise ValueError('Valores nao finitos')
    if not frame.ap_validacao.between(0, 1).all() or (frame[['n_treino', 'n_validacao']] <= 0).any().any():
        raise ValueError('Metricas ou tamanhos invalidos')
    for _, rows in frame.groupby(['repeticao', 'fold']):
        if rows[['n_treino', 'n_validacao', 'positivos_validacao']].nunique().max() != 1:
            raise ValueError('Particoes nao pareadas')
    counts = frame[['tn', 'fp', 'fn', 'tp', 'n_treino', 'n_validacao', 'positivos_validacao']]
    if (counts < 0).any().any() or not (counts == np.floor(counts)).all().all():
        raise ValueError('Contagens devem ser inteiros nao negativos')
    if not (frame.tp + frame.fn == frame.positivos_validacao).all() or not ((frame.positivos_validacao > 0) & (frame.positivos_validacao < frame.n_validacao)).all():
        raise ValueError('Positivos inconsistentes ou classe ausente')
    if not (frame.tn + frame.fp + frame.fn + frame.tp == frame.n_validacao).all():
        raise ValueError('Matriz inconsistente')
    return frame.pivot(index=['repeticao', 'fold'], columns='modelo', values='ap_validacao')[MODELS]


def verify_run_log(frame, group, log_name="experiments/runs.csv"):
    """Impede analisar tabela editada que diverge do log cientifico."""
    log = pd.read_csv(group/log_name)
    identity = str(frame.experiment_id.iloc[0])
    records = {}
    for _, row in log.iterrows():
        info = json.loads(row.observacao)
        if info.get('experiment_id') != identity:
            continue
        key = (row.modelo, info['repeticao'], info['fold'])
        if key in records:
            raise ValueError('Log contem tarefa duplicada')
        records[key] = row
    if len(records) != len(frame):
        raise ValueError('Log nao cobre a rodada completa')
    for row in frame.itertuples():
        original = records.get((row.modelo, row.repeticao, row.fold))
        if original is None or not np.isclose(row.ap_validacao, original.valor_validacao, rtol=1e-12, atol=1e-15) or not np.isclose(row.ap_treino, original.valor_treino, rtol=1e-12, atol=1e-15):
            raise ValueError('Tabela de AP diverge do log cientifico')
        if json.loads(row.effective_model_params) != json.loads(original.hiperparametros):
            raise ValueError('Parametros divergem do log cientifico')


def run_statistics(group=ROOT, deduplicacao=False):
    suffix = '-deduplicacao' if deduplicacao else ''
    source = group/('reports/tables/metricas-deduplicacao-e4.csv' if deduplicacao else 'reports/tables/metricas-folds-e4.csv')
    evidence_name = 'reports/deduplicacao-e4.json' if deduplicacao else 'reports/modelagem-e4.json'
    log_name = 'experiments/runs-deduplicacao.csv' if deduplicacao else 'experiments/runs.csv'
    frame = pd.read_csv(source)
    evidence = json.loads((group/evidence_name).read_text('utf-8'))
    if set(frame.experiment_id) != {evidence['experiment_id']}:
        raise ValueError('Rodada difere da evidencia E4')
    scores = validate(frame)
    verify_run_log(frame, group, log_name)
    tables, figures = group/'reports/tables', group/'reports/figures'
    figures.mkdir(parents=True, exist_ok=True)
    summary = scores.agg(['mean', 'std']).T.rename(columns={'mean': 'ap_media', 'std': 'ap_desvio'})
    summary.to_csv(tables/f'comparacao-modelos-e5{suffix}.csv')
    friedman = stats.friedmanchisquare(*(scores[m] for m in MODELS))
    ratio = float((frame.n_validacao / frame.n_treino).mean())
    rows = []
    for a, b in combinations(MODELS, 2):
        diff = (scores[a] - scores[b]).to_numpy()
        sd = diff.std(ddof=1)
        se = np.sqrt((1 / len(diff) + ratio) * sd**2)
        mean = float(diff.mean())
        w = stats.wilcoxon(diff, alternative='two-sided', method='approx')
        p = float(2 * stats.t.sf(abs(mean / se), len(diff)-1))
        # Bonferroni simultaneous intervals for all six selected comparisons.
        margin = float(stats.t.ppf(1-0.05/(2*6), len(diff)-1) * se)
        rows.append(dict(modelo_a=a, modelo_b=b, delta_ap=mean,
                         dz_descritivo=mean/sd, wilcoxon_p=float(w.pvalue),
                         t_corrigido_p=p, ic_simultaneo_inferior=mean-margin,
                         ic_simultaneo_superior=mean+margin, erro_padrao_corrigido=se))
    pairs = pd.DataFrame(rows)
    pairs['wilcoxon_p_holm'] = holm(pairs.wilcoxon_p)
    pairs['t_corrigido_p_holm'] = holm(pairs.t_corrigido_p)
    pairs.to_csv(tables/f'comparacoes-pareadas-e5{suffix}.csv', index=False)
    ranks = scores.rank(axis=1, ascending=False).mean()
    ranks.to_csv(tables/f'ranks-e5{suffix}.csv', header=['rank_medio'])
    fig, ax = plt.subplots(figsize=(8, 4))
    ax.bar(summary.index, summary.ap_media, yerr=summary.ap_desvio, capsize=5)
    ax.set(ylabel='Average Precision', title='CV 5 × 10: média ± desvio (não é IC)')
    fig.tight_layout(); fig.savefig(figures/f'e5-01-comparacao-ap{suffix}.png', dpi=160); plt.close(fig)
    # Average counts per validation fold; never pool repeats as independent patients.
    fig, axes = plt.subplots(1, 4, figsize=(15, 4), layout='constrained')
    for ax, model in zip(axes, MODELS):
        means = frame.loc[frame.modelo == model, ['tn', 'fp', 'fn', 'tp']].mean()
        matrix = means.to_numpy().reshape(2, 2)
        heatmap = ax.imshow(matrix / matrix.sum(axis=1, keepdims=True), vmin=0, vmax=1, cmap='Blues')
        for (i, j), v in np.ndenumerate(matrix):
            ax.text(j, i, f'{v:.2f}', ha='center', va='center')
        ax.set(title=model, xlabel='Predito (limiar 0,5)', ylabel='Real', xticks=[0, 1], yticks=[0, 1])
    fig.suptitle('Matrizes: contagens médias por fold; cores normalizadas por classe')
    fig.colorbar(heatmap, ax=list(axes), label='Proporção na classe real (0–1)', shrink=0.7)
    fig.savefig(figures/f'e5-02-matrizes{suffix}.png', dpi=160); plt.close(fig)
    fig, ax = plt.subplots(figsize=(9, 5))
    ax.errorbar(pairs.delta_ap, np.arange(6), xerr=[pairs.delta_ap-pairs.ic_simultaneo_inferior, pairs.ic_simultaneo_superior-pairs.delta_ap], fmt='o', capsize=4)
    ax.axvline(0, color='grey', linestyle='--')
    ax.set(yticks=np.arange(6), yticklabels=pairs.modelo_a+' − '+pairs.modelo_b,
           xlabel='Diferença de AP', title='ICs simultâneos 95%: correção de variância + Bonferroni')
    fig.tight_layout(); fig.savefig(figures/f'e5-03-diferencas{suffix}.png', dpi=160); plt.close(fig)
    result = dict(source_sha256_lf=text_sha256(source),
                  analysis_source_sha256_lf=text_sha256(Path(__file__)),
                  primary_method='t pareado bilateral com variancia corrigida Nadeau-Bengio e Holm; aproximado',
                  exploratory_methods='Friedman e Wilcoxon-Holm nao corrigem dependencia; sem uso confirmatorio',
                  model_selected=False,
                  analysis_profile='uma linha por grupo canonico' if deduplicacao else 'coorte original',
                  scientific_log_verified=True,
                  experiment_id=str(frame.experiment_id.iloc[0]), n_folds=50,
                  friedman_statistic=float(friedman.statistic), friedman_p=float(friedman.pvalue),
                  kendall_w=float(friedman.statistic/(50*3)), validation_training_ratio=ratio,
                  scope='exploratorio; folds dependentes; um dataset; teste temporal fechado',
                  intervals='simultaneos 95%, Bonferroni seis pares, variancia Nadeau-Bengio, df=49',
                  comparisons=pairs.to_dict(orient='records'))
    (group/f'reports/estatistica-e5{suffix}.json').write_text(json.dumps(result, indent=2), encoding='utf-8')
    print('[estatistica] seis pares: t corrigido + Holm e ICs simultaneos aproximados; nenhum vencedor selecionado; teste reservado fechado')
    return result


if __name__ == '__main__':
    import argparse
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--deduplicacao', action='store_true')
    args = parser.parse_args()
    run_statistics(deduplicacao=args.deduplicacao)
