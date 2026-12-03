# Protocolo de modelagem — E4 — G03

## Objetivo e dados

Comparar uma referência constante e três famílias no desenvolvimento congelado da E3: 82.609 episódios, 116 positivos, com notificação e encerramento anteriores a 01/01/2024. A E4 não lê o CSV de teste reservado para ajustar, selecionar ou avaliar classificadores.

Os cinquenta folds externos e os grupos canônicos permanecem os da E3. Hash do CSV de desenvolvimento, hashes dos folds, corte temporal, semente e receita de preparação são conferidos antes do treino.

## Modelos e grades definidos antes da avaliação completa

| Nome | Família | Configuração fixa | Grade interna |
| --- | --- | --- | --- |
| Baseline | Referência constante | DummyClassifier, strategy=prior, seed=42 | Sem ajuste |
| Logística | Linear discriminativa | LogisticRegression, solver=liblinear, class_weight=balanced, max_iter=2000, tol=0,0001, seed=42, n_jobs=1 | C: 0,1 e 1,0 |
| Árvore | Regras não lineares | DecisionTreeClassifier, class_weight=balanced, min_samples_leaf=200, seed=42 | max_depth: 3 e 5 |
| Naive Bayes | Probabilística generativa | GaussianNB, priors estimados no treino | var_smoothing: 1e-9 e 0,001 |

Os parâmetros vêm de `configs/base.yaml`. São três famílias distintas além do baseline. A referência constante é interpretável: atribui a prevalência do treino a cada caso. A regressão logística acrescenta uma referência linear interpretável.

As grades são deliberadamente pequenas e compatíveis com a escassez de eventos. Não representam exploração exaustiva ou ótimo global. A profundidade e o mínimo de 200 registros por folha limitam fragmentação da árvore. O ajuste de C controla a regularização linear; a suavização do Naive Bayes evita variâncias numericamente nulas.

Pesos balanceados são calculados somente a partir dos rótulos do treino correspondente. Não há SMOTE, observações sintéticas ou balanceamento da validação/teste.

O GaussianNB assume independência condicional e aproximações gaussianas; essas hipóteses são limitadas para atributos one-hot. É uma referência probabilística simples, não uma garantia de que os escores estejam calibrados.

## Validação aninhada

1. Usar cada um dos cinquenta folds externos da E3: cinco folds em dez repetições.
2. Dentro do treino externo, criar três folds estratificados sobre grupos únicos.
3. A semente interna é 42 + 1000 + índice do fold externo, igual para todos os modelos naquele fold.
4. Enumerar a grade com ParameterGrid e selecionar o maior AP médio nos três folds internos.
5. Em empate exato, manter a primeira combinação na ordem da grade.
6. Ajustar o candidato selecionado no treino externo completo e avaliar na validação externa.
7. Registrar AP de treino e de validação. Repetir para os quatro modelos nos mesmos índices.

A rodada completa contém **200 avaliações externas** e **900 ajustes internos** de candidatos, além dos 200 ajustes no treino externo. São medições repetidas na mesma base, não 200 conjuntos independentes.

A seleção nunca consulta os rótulos externos do fold para escolher parâmetros. O teste temporal de 2024 permanece reservado. O “campeão por média de CV” é uma indicação preliminar; significância, efeito, IC e utilidade prática pertencem à E5.

## Preparação compartilhada sem vazamento

A preparação é invariável entre candidatos: os mesmos cinco atributos gerais, regras determinísticas, imputação, indicadores de ausência, escala e one-hot da E3.

Para evitar repetir trabalho, um Pipeline novo de atributos é ajustado para cada treino interno e outro para o treino externo. As matrizes desse treino são compartilhadas entre candidatos e famílias **somente dentro da mesma partição**. Nenhuma mediana, escala ou categoria aprendida na validação é usada no treino.

As matrizes ficam somente em memória e são marcadas como não graváveis. Cada candidato recebe um classificador novo em cada fold. Não se reutiliza `desenvolvimento-transformado.npy`, ajustado globalmente na demonstração E3.

Um ensaio funcional de um fold conferiu igualdade dos resultados com a implementação inicial por GridSearchCV. As grades e os folds foram mantidos; os resultados desse ensaio não foram acrescentados ao log científico.

## Métricas e limiar

**Seleção:** Average Precision, média não ponderada entre os três folds internos.

**Comparação preliminar:** média e desvio amostral de AP nos cinquenta folds externos, AP de treino e diferença para o baseline nos mesmos folds.

**Diagnóstico secundário:** recall, precisão, F2 e proporção de alertas em limiar fixo de 0,5. Esse limiar não foi otimizado, não é clinicamente validado e não representa a regra final de priorização.

Os escores de predict_proba não são probabilidades clínicas validadas. Isso é especialmente relevante para modelos com class_weight=balanced. Precisão e carga de alertas precisam ser consideradas junto ao recall.

## Rastreabilidade e retomada

Cada avaliação externa gera uma linha real em `experiments/runs.csv`: timestamp UTC, modelo, família, parâmetros efetivos, seed, AP de treino, AP de validação, commit e observação com experimento/repetição/fold.

O campo desvio fica vazio por avaliação individual; o desvio entre folds é calculado na tabela comparativa. O arquivo é append-only: não se apagam nem substituem execuções anteriores.

Checkpoints privados guardam escores de validação e índices fora do Git, associados a hashes dos dados, fontes, parâmetros e folds. Uma retomada confere os índices e recalcula AP a partir dos escores antes de reutilizá-los. Não duplica a mesma tarefa no log nem se apresenta como reprodução independente.

Para repetir todos os ajustes em uma rodada nova, usar `--novo-experimento`. Isso gera outro identificador e acrescenta novas linhas ao log, preservando a rodada anterior. Mudanças no protocolo alteram a assinatura e impedem reutilização de checkpoints incompatíveis.

## Verificação

Os testes da E4 verificam separação de grupos, preparação exclusiva de cada treino, comportamento matemático do baseline, isolamento dos rótulos externos na seleção, integridade de checkpoints, preservação do log e invalidação por mudança de grade.

A perturbação de rótulos de validação em um teste de software não altera a base científica, não é usada para treinar os modelos do experimento e não gera linhas no log científico.

Não haverá ajuste final de um modelo usando o desenvolvimento completo nesta etapa: a E4 entrega a comparação aninhada. O ajuste final e a avaliação externa ocorrerão somente após congelar as decisões das próximas etapas.


## Protocolo adicional de sensibilidade — E4

A comparação principal não foi apagada nem usada para escolher uma política de deduplicação mais favorável. O cenário adicional mantém uma linha por `grupo_registro` no desenvolvimento e preserva a atribuição dos grupos aos mesmos 50 folds externos. Cada modelo é reajustado, incluindo preparação e busca em três folds internos, com as mesmas grades, sementes e métrica AP. A análise é exploratória e foi acrescentada após a rodada principal, para cumprir a verificação prevista na E2.

Reprodução, na pasta do grupo e no mesmo ambiente de requirements.txt:

```text
python -B -m src.evaluation.dedup_modeling --processed-dir CAMINHO_DO_CACHE_PROCESSADO
```

São publicados um log científico separado (`experiments/runs-deduplicacao.csv`), métricas por fold (`reports/tables/metricas-deduplicacao-e4.csv`), comparação com a rodada original (`reports/tables/comparacao-deduplicacao-e4.csv`) e relatório (`reports/deduplicacao-e4.json`). Checkpoints individuais ficam no cache externo. A retomada confere escores, índices e assinaturas e não acrescenta tarefas duplicadas. Nenhuma avaliação do teste reservado ou afirmação de superioridade é autorizada por esta sensibilidade. A E5 deve repetir a interpretação estatística nos dois cenários, sem escolher o cenário pelo p-valor.
