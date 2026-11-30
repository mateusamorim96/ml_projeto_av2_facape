# Decisões Técnicas — G02

> Registro das decisões metodológicas do projeto de previsão de perdas de água na distribuição (ODS 6, meta 6.4). O documento identifica a decisão adotada, as alternativas rejeitadas e as evidências disponíveis. As decisões da E3 estão documentadas; os procedimentos de modelagem e inferência deverão ser confirmados nas entregas E4 e E5.

## 1. Protocolo de validação

| Item | Decisão |
|---|---|
| Unidade de análise | Município da Região Nordeste (9 UFs); PE+BA e RIDE Petrolina–Juazeiro como subgrupos (dicionário de dados, seção 2) |
| Preditores | Indicadores de 2023 |
| Variável-alvo | Percentual de perdas de água em 2024 (`IAG2013`) |
| Amostra preparada | 1.458 municípios do Nordeste com IAG2013 válido em 2023 e 2024 |
| Holdout | 20% da amostra: 292 municípios para teste e 1.166 para treinamento |
| Semente aleatória | 42 |
| Estratificação | Quintis do percentual de perdas de 2024 |
| Validação cruzada E5 | `RepeatedKFold`, 5 folds × 10 repetições, com as mesmas partições para todos os modelos |
| Ajuste de hiperparâmetros | Busca em grade com 3 folds internos |
| Métrica principal | MAE, em pontos percentuais |
| Métrica secundária | RMSE |
| Baseline | Persistência do indicador `IAG2013` de 2023 |

**Justificativa do holdout:** A estratificação por quintis busca preservar diferentes faixas de perdas na amostra de avaliação, especialmente os municípios com percentuais elevados. Como utiliza o alvo conhecido de 2024 para organizar a separação, esse procedimento representa uma avaliação retrospectiva, não uma situação prospectiva de implantação.

**Ausência de validação temporal:** O estudo utiliza apenas uma transição anual, de 2023 para 2024. Portanto, a avaliação verifica a capacidade de generalização para municípios não utilizados no treinamento nessa transição, mas não comprova desempenho em anos posteriores.

**Controle de vazamento:** As transformações dependentes dos dados, incluindo imputação, padronização, recorte de extremos e seleção de colunas, deverão ser ajustadas exclusivamente sobre as partições de treinamento de cada fold.

**Validação aninhada:** Na E5, o ajuste de hiperparâmetros deverá ocorrer dentro de cada fold externo, preservando a separação entre seleção e avaliação de modelos. O holdout permanecerá reservado à avaliação final.

**Representatividade:** É necessário documentar como a base municipal original foi reduzida aos 1.458 municípios utilizados na modelagem e verificar possíveis vieses decorrentes dessa seleção.

## 2. Modelos comparados

| Família | Modelo | Justificativa | Hiperparâmetros |
|---|---|---|---|
| Baseline | Persistência | Verificar se os modelos superam a previsão baseada no valor de 2023 | Sem ajuste |
| Linear regularizada | `Ridge` | Controlar efeitos da colinearidade e modelar relações lineares | `alpha`: 0,1; 1; 10; 100; 300; 1.000; 3.000 (grade estendida porque o melhor valor, 100, estava no limite) |
| Ensemble de árvores | `RandomForestRegressor` | Capturar relações não lineares e interações | `max_depth`: sem limite/10; `min_samples_leaf`: 2/5 |
| Distância | `KNeighborsRegressor` | Comparar com um método não paramétrico baseado em vizinhos | `n_neighbors`: 5/15/30; `weights`: uniforme/distância |

### Procedimento da E4

A busca em grade utiliza três folds de validação cruzada sobre a base de treinamento, com MAE como critério de seleção e RMSE como métrica secundária.

O pré-processamento permanece dentro do `Pipeline` de cada modelo e deve ser ajustado novamente em cada fold.

Os experimentos são registrados em `experiments/runs.csv`, e a tabela `reports/tables/comparacao-modelos-preliminar.csv` é gerada automaticamente.

As métricas da E4 são preliminares, porque os mesmos folds participam da seleção dos melhores hiperparâmetros. A comparação final deve utilizar o protocolo de avaliação da E5.

## 3. Comparação e testes estatísticos (E5)

**Situação:** procedimento ainda não concluído.

A comparação utilizará os mesmos folds de validação externa para todos os modelos, permitindo calcular diferenças pareadas de MAE.

A seleção do teste estatístico deverá considerar que os folds repetidos compartilham observações e, portanto, não são independentes.

Como possibilidade, será avaliado o teste t pareado corrigido de Nadeau–Bengio para comparações previamente definidas. Para a comparação de três ou mais modelos, será discutida a adequação de Friedman e de seus pós-testes, conforme os requisitos do professor e as limitações de utilizar folds correlacionados de uma única base.

Ainda será necessário definir e justificar:

- Hipótese nula e teste estatístico.
- Correção para múltiplas comparações.
- Intervalos de confiança de 95%.
- Tamanho de efeito, preferencialmente expresso como diferença de MAE em pontos percentuais.
- Relevância prática das diferenças observadas.

A conclusão não deverá se basear exclusivamente no menor MAE ou no p-valor. Também serão considerados a magnitude do ganho, a incerteza, a simplicidade e a interpretabilidade dos modelos.

## 4. Decisões sobre preparação dos dados (E3)

| Decisão | Justificativa e evidência |
|---|---|
| Split antes do ajuste das transformações | Evita utilizar informações do teste para preparar os modelos. A base foi separada em 1.166 municípios de treino e 292 de teste. |
| Exclusão de preditores com mais de 20% de ausências | No treino inicial, `IAG0005` apresentou 41,9% e `IAG3002`, 40,6% de ausências. A seleção deverá ser refeita dentro dos folds, quando baseada nos dados de cada partição. |
| `Não Calc.` convertido para `NaN` | Impede que valores não calculados sejam interpretados incorretamente como zero. |
| Imputação pela mediana | Reduz a influência de distribuições assimétricas. Segundo a EDA, 33 dos 53 preditores apresentam assimetria absoluta superior a 2. |
| Indicadores binários de ausência | Preservam informações sobre padrões de dados ausentes. Foram registrados 41 indicadores adicionais no conjunto de treinamento inicial. |
| Winsorização P1–P99 | Limita a influência de valores extremos nos preditores, utilizando limites calculados exclusivamente no treino. |
| Padronização com `StandardScaler` | Evita que variáveis de grande escala dominem os modelos Ridge e KNN. |
| `IAG2013` de 2023 como preditor | Permite aproveitar o histórico das perdas, cuja correlação com o alvo de 2024 foi relatada como aproximadamente 0,78. |
| Exclusão de identificadores, UF e prestador do modelo principal | Evita utilizar identificadores como atributos preditivos. UF poderá ser avaliada em análise de sensibilidade. |
| Manutenção de valores extremos do alvo | Evita excluir casos difíceis com base no resultado que se pretende prever. |
| Diagnóstico dos limites de 30%, 40% e 50% | Permite caracterizar municípios com diferentes faixas de perdas, sem transformar o problema principal de regressão em classificação. |

### Evidências do pré-processamento

De acordo com os resultados registrados pela equipe:

- Proporção de municípios com perdas superiores a 40%: 42,8% na base, 43,0% no treino e 42,1% no teste.
- Ausência do indicador `IAG3001`: mediana de perdas de 54,6%, contra 34,7% quando esse indicador está disponível.
- Foram preservados 20 pares extremos e 54 saltos no treinamento.
- Os saltos correspondem a aproximadamente 4,6% das observações e a cerca de 27% do erro do baseline de persistência.

Esses resultados devem permanecer vinculados aos gráficos, tabelas e scripts que os produziram, evitando transcrição manual de números sem correspondência com a execução.

## 5. Decisões descartadas e análises de sensibilidade

**Seleção de atributos baseada na correlação com o alvo fora da CV:** descartada para evitar vazamento de informação. A EDA identificou correlação próxima de −1,00 entre `IAG2011` e `IAG2012`, além de aproximadamente −0,97 entre `IAG2010` e o alvo de 2023. Essas relações também devem ser examinadas à luz das fórmulas oficiais dos indicadores.

**Validação em anos futuros:** não realizada, devido à disponibilidade de apenas uma transição anual na base preparada.

**UF como atributo preditor:** não incluída no modelo principal. Poderá ser testada em análise de sensibilidade, com atenção às diferenças regionais.

**Indicadores técnicos e financeiros de 2024 como preditores:** descartados para evitar utilizar informações do ano do desfecho. A inclusão de novas variáveis deve priorizar informações disponíveis até 2023.

**Indicadores binários de ausência:** sua contribuição poderá ser avaliada por meio da comparação dos modelos com e sem esses indicadores.

## 6. Riscos e limitações

**Limitação temporal:** o estudo utiliza apenas a transição 2023–2024. Não existem evidências suficientes para afirmar que o mesmo desempenho será obtido em anos futuros.

**Viés de seleção:** a amostra final possui 1.458 municípios. É necessário documentar os critérios que levaram à exclusão ou ausência dos demais municípios e discutir o impacto disso na generalização.

**Qualidade das informações:** valores extremos podem representar erros de preenchimento, diferenças metodológicas ou mudanças operacionais. A winsorização reduz sua influência, mas não resolve a origem dessas inconsistências.

**Desigualdade regional:** o conjunto preparado apresenta apenas 17 municípios do Piauí, limitando conclusões específicas sobre esse estado.

**Dependência estatística:** folds repetidos utilizam observações compartilhadas; essa dependência precisa ser considerada nos testes e intervalos de confiança.

**Interpretação dos resultados:** a previsão deve ser utilizada para apoiar a priorização de avaliações técnicas. O modelo não identifica, por si só, a causa das perdas e não deve determinar automaticamente intervenções ou investimentos.

**Critério de alerta:** um possível limite de 40% de perdas permanece preliminar e deverá ser justificado de acordo com a finalidade operacional e os custos de erros.

A escolha final do modelo será baseada não apenas em desempenho numérico, mas também na confiabilidade da avaliação estatística, na interpretabilidade e na possibilidade de apoiar decisões de gestão do abastecimento de água.