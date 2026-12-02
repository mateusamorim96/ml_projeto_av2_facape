"""E5: comparacao exploratoria pareada, somente com agregados da E4."""
from pathlib import Path
from itertools import combinations
import hashlib
import json
import numpy as np
import pandas as pd
from scipy import stats
import matplotlib
matplotlib.use('Agg')
import matplotlib.pyplot as plt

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
    if not np.isfinite(frame[numeric].to_numpy()).all():
        raise ValueError('Valores nao finitos')
    if not frame.ap_validacao.between(0, 1).all() or (frame[['n_treino', 'n_validacao']] <= 0).any().any():
        raise ValueError('Metricas ou tamanhos invalidos')
    for _, rows in frame.groupby(['repeticao', 'fold']):
        if rows[['n_treino', 'n_validacao', 'positivos_validacao']].nunique().max() != 1:
            raise ValueError('Particoes nao pareadas')
    if not (frame.tn + frame.fp + frame.fn + frame.tp == frame.n_validacao).all():
        raise ValueError('Matriz inconsistente')
    return frame.pivot(index=['repeticao', 'fold'], columns='modelo', values='ap_validacao')[MODELS]


def run_statistics(group=ROOT):
    source = group/'reports/tables/metricas-folds-e4.csv'
    frame = pd.read_csv(source)
    scores = validate(frame)
    tables, figures = group/'reports/tables', group/'reports/figures'
    figures.mkdir(parents=True, exist_ok=True)
    summary = scores.agg(['mean', 'std']).T.rename(columns={'mean': 'ap_media', 'std': 'ap_desvio'})
    summary.to_csv(tables/'comparacao-modelos-e5.csv')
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
    pairs.to_csv(tables/'comparacoes-pareadas-e5.csv', index=False)
    ranks = scores.rank(axis=1, ascending=False).mean()
    ranks.to_csv(tables/'ranks-e5.csv', header=['rank_medio'])
    fig, ax = plt.subplots(figsize=(8, 4))
    ax.bar(summary.index, summary.ap_media, yerr=summary.ap_desvio, capsize=5)
    ax.set(ylabel='Average Precision', title='CV 5 × 10: média ± desvio (não é IC)')
    fig.tight_layout(); fig.savefig(figures/'e5-01-comparacao-ap.png', dpi=160); plt.close(fig)
    # Average counts per validation fold; never pool repeats as independent patients.
    fig, axes = plt.subplots(1, 4, figsize=(14, 4))
    for ax, model in zip(axes, MODELS):
        means = frame.loc[frame.modelo == model, ['tn', 'fp', 'fn', 'tp']].mean()
        matrix = means.to_numpy().reshape(2, 2)
        ax.imshow(matrix / matrix.sum(axis=1, keepdims=True), vmin=0, vmax=1, cmap='Blues')
        for (i, j), v in np.ndenumerate(matrix):
            ax.text(j, i, f'{v:.2f}', ha='center', va='center')
        ax.set(title=model, xlabel='Predito (limiar 0,5)', ylabel='Real', xticks=[0, 1], yticks=[0, 1])
    fig.suptitle('Matrizes: contagens médias por fold; cores normalizadas por classe')
    fig.tight_layout(); fig.savefig(figures/'e5-02-matrizes.png', dpi=160); plt.close(fig)
    fig, ax = plt.subplots(figsize=(9, 5))
    ax.errorbar(pairs.delta_ap, np.arange(6), xerr=[pairs.delta_ap-pairs.ic_simultaneo_inferior, pairs.ic_simultaneo_superior-pairs.delta_ap], fmt='o', capsize=4)
    ax.axvline(0, color='grey', linestyle='--')
    ax.set(yticks=np.arange(6), yticklabels=pairs.modelo_a+' − '+pairs.modelo_b,
           xlabel='Diferença de AP', title='ICs simultâneos 95%: correção de variância + Bonferroni')
    fig.tight_layout(); fig.savefig(figures/'e5-03-diferencas.png', dpi=160); plt.close(fig)
    result = dict(source_sha256=hashlib.sha256(source.read_bytes()).hexdigest(),
                  experiment_id=str(frame.experiment_id.iloc[0]), n_folds=50,
                  friedman_statistic=float(friedman.statistic), friedman_p=float(friedman.pvalue),
                  kendall_w=float(friedman.statistic/(50*3)), validation_training_ratio=ratio,
                  scope='exploratorio; folds dependentes; um dataset; teste temporal fechado',
                  intervals='simultaneos 95%, Bonferroni seis pares, variancia Nadeau-Bengio, df=49',
                  comparisons=pairs.to_dict(orient='records'))
    (group/'reports/estatistica-e5.json').write_text(json.dumps(result, indent=2), encoding='utf-8')
    print(f'[estatistica] Friedman p={friedman.pvalue:.6g}; seis pares; tres figuras; teste reservado fechado')
    return result


if __name__ == '__main__':
    run_statistics()
