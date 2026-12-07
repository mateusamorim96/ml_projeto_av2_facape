# Ablação do OSM (dist_via_principal_km); ganho = completo − sem

| modelo | PR-AUC val. completo | PR-AUC val. sem_dist_via_principal_km | ganho val. (pareado, média ± desvio) | folds em que completo ≥ sem | PR-AUC teste completo | PR-AUC teste sem_dist_via_principal_km | ganho teste | IC95% ganho teste (blocos) | leitura |
|---|---|---|---|---|---|---|---|---|---|
| logistic | 0,153 ± 0,023 | 0,147 ± 0,024 | 0,005 ± 0,003 | 14/15 | 0,180 | 0,182 | -0,001 | [-0,007; 0,005] | IC95% inclui 0: sem diferença detectável |
| random_forest | 0,202 ± 0,029 | 0,196 ± 0,030 | 0,006 ± 0,005 | 14/15 | 0,231 | 0,232 | -0,001 | [-0,011; 0,010] | IC95% inclui 0: sem diferença detectável |
| gradient_boosting | 0,205 ± 0,028 | 0,201 ± 0,030 | 0,004 ± 0,006 | 12/15 | 0,227 | 0,228 | -0,001 | [-0,008; 0,005] | IC95% inclui 0: sem diferença detectável |
