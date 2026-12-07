# Comparação de modelos

| modelo | família | atributos | hiperparâmetros testados | hiperparâmetros escolhidos | PR-AUC validação (média ± desvio) | PR-AUC teste | ROC-AUC teste | limiar c (curva PR) | precision@c teste | recall@c teste | F1@c teste | campeão |
|---|---|---|---|---|---|---|---|---|---|---|---|---|
| logistic | Linear | completo | C ∈ {0.01, 0.1, 1.0, 10.0} | C=0.01 | 0,153 ± 0,023 | 0,180 | 0,708 | 0,763 | 0,255 | 0,299 | 0,276 |  |
| random_forest | Árvores (bagging) | completo | n_estimators ∈ {200}; max_depth ∈ {6, 10, None}; min_samples_leaf ∈ {5, 20} | n_estimators=200, max_depth=10, min_samples_leaf=20 | 0,202 ± 0,029 | 0,231 | 0,785 | 0,677 | 0,211 | 0,479 | 0,293 |  |
| gradient_boosting | Boosting | completo | learning_rate ∈ {0.05, 0.1}; max_depth ∈ {3, 6}; max_iter ∈ {200} | learning_rate=0.05, max_depth=3, max_iter=200 | 0,205 ± 0,028 | 0,227 | 0,784 | 0,721 | 0,216 | 0,457 | 0,293 | sim |
| logistic | Linear | sem_dist_via_principal_km | C ∈ {0.01, 0.1, 1.0, 10.0} | C=0.01 | 0,147 ± 0,024 | 0,182 | 0,726 | 0,748 | 0,248 | 0,337 | 0,286 |  |
| random_forest | Árvores (bagging) | sem_dist_via_principal_km | n_estimators ∈ {200}; max_depth ∈ {6, 10, None}; min_samples_leaf ∈ {5, 20} | n_estimators=200, max_depth=10, min_samples_leaf=20 | 0,196 ± 0,030 | 0,232 | 0,786 | 0,672 | 0,197 | 0,548 | 0,289 |  |
| gradient_boosting | Boosting | sem_dist_via_principal_km | learning_rate ∈ {0.05, 0.1}; max_depth ∈ {3, 6}; max_iter ∈ {200} | learning_rate=0.05, max_depth=3, max_iter=200 | 0,201 ± 0,030 | 0,228 | 0,783 | 0,685 | 0,193 | 0,582 | 0,290 |  |
| persistence_t-1 | Baseline (sem treino) | — | — | — | — | 0,149 | — | — | 0,314 | 0,300 | 0,307 |  |
| majority_class | Baseline (sem treino) | — | — | — | — | 0,079 | — | — | 0,000 | 0,000 | 0,000 |  |
