# Modelos

As três famílias de modelos são montadas em `src/train.py` por `make_pipeline` (pré-processamento + estimador): regressão logística (`LogisticRegression`), random forest (`RandomForestClassifier`) e gradient boosting (`HistGradientBoostingClassifier`).
As grades de hiperparâmetros estão em `EXPERIMENTS_PADRAO["grids"]` no próprio `src/train.py` e podem ser sobrescritas pela chave `experiments.grids` de `configs/base.yaml`; os parâmetros fixos de cada modelo e a semente vêm das seções `model` e `seed` desse arquivo.
Os baselines (persistência de t−1 e classe majoritária) estão em `src/baselines.py`.
Esta pasta não guarda modelos treinados: os resultados de cada execução ficam em `experiments/runs.csv` e `reports/tables/`.
