# Decisões Técnicas — G02

> Registro das decisões metodológicas do projeto de previsão de perdas de água na distribuição (ODS 6, meta 6.4). O documento identifica a decisão adotada, as alternativas rejeitadas e as evidências disponíveis. Seções 1 e 3: protocolo e comparação estatística (E5); seções 3.5 e 3.6: confirmação no holdout e análise de erros (E6); seção 2: modelos (E4); seção 4: preparação (E3). Todos os números das seções 1 e 3 vêm de `reports/tables/` e são gerados por `python -m src.pipeline`.

## 1. Protocolo de validação

| Item | Decisão |
|---|---|
| Unidade de análise | Município da Região Nordeste (9 UFs); PE+BA e RIDE Petrolina–Juazeiro como subgrupos (dicionário de dados, seção 2) |
| Preditores | Indicadores de 2023 |
| Variável-alvo | Percentual de perdas de água em 2024 (`IAG2013`) |
| Amostra preparada | 1.458 municípios do Nordeste com IAG2013 válido em 2023 e 2024 |
| Holdout | 20% da amostra: 292 municípios para teste e 1.166 para treinamento. Intocado até a E5; usado uma única vez na E6 para confirmar o campeão (seção 3.5) |
| Semente aleatória | 42 |
| Estratificação | Quintis do percentual de perdas de 2024 |
| Validação cruzada E5 | `RepeatedKFold`, 5 folds × 10 repetições (seed 42) **sobre o treino**: 50 folds externos, os mesmos para todos os modelos. Cada fold externo tem ~933 municípios de ajuste e ~233 de validação |
| Ajuste de hiperparâmetros | **Busca aninhada**: em cada fold externo, `GridSearchCV` com 3 folds internos só na parte de ajuste; a parte de validação externa só mede o erro |
| Seleção de preditores | Regra de > 20% de ausentes refeita **dentro de cada fold** (`SeletorAusencia` no `Pipeline`); IAG0005 e IAG3002 saíram nos 150 ajustes |
| Análise de sensibilidade | CV que deixa uma UF inteira de fora (9 folds, também aninhada), para medir a generalização para uma UF e um prestador estadual não vistos |
| Métrica principal | MAE, em pontos percentuais |
| Métrica secundária | RMSE |
| Baseline | Persistência do indicador `IAG2013` de 2023 |

**Justificativa do holdout:** A estratificação por quintis busca preservar diferentes faixas de perdas na amostra de avaliação, especialmente os municípios com percentuais elevados. Como utiliza o alvo conhecido de 2024 para organizar a separação, esse procedimento representa uma avaliação retrospectiva, não uma situação prospectiva de implantação.

**Ausência de validação temporal:** O estudo utiliza apenas uma transição anual, de 2023 para 2024. Portanto, a avaliação verifica a capacidade de generalização para municípios não utilizados no treinamento nessa transição, mas não comprova desempenho em anos posteriores.

**Controle de vazamento:** seleção de colunas por ausência, recorte de extremos, imputação e padronização ficam dentro do `Pipeline` e são ajustados só na parte de ajuste de cada fold (externo e interno). Na E4 a regra de ausentes ainda era medida no treino inteiro; na E5 ela passou para dentro do fold.

**Validação aninhada:** implementada na E5 (`src/evaluation/avaliacao.py`). Na E4 a mesma CV escolhia os hiperparâmetros e media o erro, o que deixava as métricas otimistas; agora quem escolhe (CV interna) não é quem mede (fold externo). O holdout de 292 municípios **não é lido** na E5: fica reservado a uma única confirmação final do modelo escolhido.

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

### 3.1 Escolha do teste (declarada antes dos resultados)

| Situação no projeto | Teste | Por quê | Alternativa rejeitada |
|---|---|---|---|
| 4 modelos (persistência, Ridge, Random Forest, KNN), MAE em 50 folds pareados | **Friedman** (omnibus), H₀: os quatro modelos têm a mesma distribuição de postos de MAE | Regra do curso para ≥ 3 modelos; não supõe normalidade; usa o pareamento por fold | ANOVA de medidas repetidas (supõe normalidade e esfericidade) |
| Comparação par a par após o Friedman (6 pares) | **Wilcoxon signed-rank** pareado, bilateral, com **Holm** | Post-hoc pareado por fold; Holm controla o erro familiar e é menos conservador que Bonferroni | Nemenyi (exige biblioteca extra e é mais conservador); 6 testes t sem correção (infla falso positivo) |
| Folds de CV repetida compartilham municípios (não são independentes) | **t pareado corrigido de Nadeau–Bengio**, com Holm, como teste **conservador** | Wilcoxon e Friedman tratam os 50 folds como independentes e subestimam a incerteza; a correção multiplica a variância por (1/J + n_validação/n_ajuste) = 1/50 + 233/933 | Usar só o Wilcoxon (p-valores otimistas) |
| Intervalo de confiança | **IC 95% t com variância corrigida** (mesma correção) para a média de cada modelo e para cada diferença; **bootstrap** de municípios (2.000 reamostragens) nos subgrupos | O IC precisa refletir a dependência entre folds; nos subgrupos a unidade reamostrada é o município | IC ingênuo média ± 1,96·s/√50 (estreito demais) |
| Tamanho de efeito | **Ganho de MAE em p.p.** (efeito principal, na unidade do alvo) + ganho relativo (%), dz de Cohen e correlação rank-bisserial | A decisão da E1 é em pontos percentuais de perda | Só p-valor |

**Regra de decisão** (`configs/base.yaml → teste_estatistico`, aplicada por `_conclusao`): uma diferença só é afirmada se (1) o Friedman for significativo, (2) o Wilcoxon com Holm **e** o t corrigido com Holm derem p < 0,05. Ela só é chamada de **relevante** se o IC 95% corrigido inteiro ficar acima de **1,0 p.p.** de ganho de MAE. Esse mínimo foi fixado antes de rodar a E5: é cerca de 12% do erro da persistência (8 p.p.) e 5% do desvio do alvo (20 p.p.). Abaixo disso, a diferença some diante do ruído dos dados autodeclarados (65 municípios variam mais de 30 p.p. entre os anos). É uma convenção do grupo e deve ser validada com quem toma a decisão.

### 3.2 Resultados (CV repetida 5×10 aninhada, 1.166 municípios do treino)

| Modelo | MAE (p.p.) média ± desvio | IC 95% corrigido | RMSE (p.p.) | MAE de ajuste | Posto médio | Hiperparâmetros mais escolhidos |
|---|---|---|---|---|---|---|
| Random Forest | **7,45 ± 0,62** | [6,80; 8,10] | 11,98 | 4,22 | 1,08 | sem limite de profundidade, folha mínima 5 (40/50 folds) |
| Persistência | 8,03 ± 0,81 | [7,18; 8,87] | 13,37 | 8,03 | 2,20 | — |
| Ridge | 8,29 ± 0,62 | [7,64; 8,93] | 12,51 | 7,55 | 2,74 | `alpha` = 100 (40/50) |
| KNN | 9,42 ± 0,68 | [8,71; 10,13] | 13,35 | 0,00 | 3,98 | 5 vizinhos, peso por distância (25/50) |

Fonte: `reports/tables/cv-repetida-resumo.csv`; fold a fold em `cv-repetida-folds.csv`; figura `figura-e5-01-mae-cv-ic.png`.

**Friedman:** χ²(3) = 130,6; p ≈ 4 × 10⁻²⁸; W de Kendall = 0,87 (ordenação muito consistente entre folds). Fonte: `teste-friedman.csv`.

| Comparação (A melhor que B?) | Ganho de MAE de A (p.p.) [IC 95% corrigido] | Ganho relativo | p Holm Wilcoxon | p Holm corrigido | Conclusão pela regra |
|---|---|---|---|---|---|
| Random Forest vs persistência | **0,58 [0,14; 1,01]** | 7,2% | 4 × 10⁻¹¹ | 0,021 | diferença confirmada; relevância incerta (IC cruza 1 p.p.) |
| Random Forest vs Ridge | 0,84 [0,52; 1,15] | 10,1% | 1 × 10⁻¹⁴ | 1 × 10⁻⁵ | diferença confirmada; relevância incerta |
| Random Forest vs KNN | 1,97 [1,53; 2,42] | 20,9% | 1 × 10⁻¹⁴ | 6 × 10⁻¹¹ | diferença confirmada e relevante |
| Persistência vs Ridge | 0,26 [−0,22; 0,74] | 3,1% | 4 × 10⁻⁴ | 0,28 | só o Wilcoxon detecta; o teste corrigido não confirma |
| Persistência vs KNN | 1,40 [0,73; 2,06] | 14,8% | 1 × 10⁻¹⁴ | 3 × 10⁻⁴ | diferença confirmada; relevância incerta |
| Ridge vs KNN | 1,14 [0,72; 1,55] | 12,1% | 2 × 10⁻¹⁴ | 6 × 10⁻⁶ | diferença confirmada; relevância incerta |

Fonte: `teste-comparacoes-pareadas.csv` (inclui dz, rank-bisserial e em quantos folds A vence); figura `figura-e5-02-comparacoes-pareadas.png`. O Random Forest erra menos que a persistência em 46 dos 50 folds.

### 3.3 A diferença entre o campeão e o segundo colocado importa?

O campeão é o **Random Forest** e o segundo é a **persistência** (repetir a perda de 2023), que é justamente a referência da pergunta da E1.

- **Estatisticamente, sim:** os dois testes rejeitam a igualdade após Holm, e o IC do ganho não inclui zero.
- **Na prática, o ganho é pequeno e incerto:** 0,58 p.p. de MAE, com IC de 0,14 a 1,01 p.p. Quase o intervalo inteiro fica abaixo do mínimo relevante de 1 p.p.
- **Na decisão de alerta, o ganho aparece:** com o limite de 40% (`alerta-limites.csv`, previsões fora do fold), o Random Forest deixa de alertar 76 dos 501 municípios acima do limite, contra 101 da persistência (sensibilidade de 0,85 contra 0,80), com precisão parecida (0,86 contra 0,86; 69 contra 67 alarmes falsos). Com o limite de 50%, os municípios não alertados caem de 118 para 97.
- **O ganho não é uniforme** (`erro-subgrupos.csv`, figura 5):
  - vem principalmente de SE (−5,2 p.p.), AL, MA e PB;
  - em PE+BA, região da FACAPE, o ganho é de só 0,16 p.p., com IC [−0,27; 0,57], ou seja, sem evidência de melhora;
  - no PI (12 municípios) e na RIDE Petrolina–Juazeiro (6), as amostras são pequenas demais para concluir.
- **O ganho depende de ver municípios da mesma UF no ajuste:** na análise de sensibilidade que deixa uma UF inteira de fora (`sensibilidade-cv-por-uf.csv`), o Random Forest **erra mais** que a persistência (9,37 contra 8,03 p.p.; diferença de +1,34 [0,93; 1,77]). Ridge e KNN pioram ainda mais. Os municípios de SE, por exemplo, tiveram alta média de 8,4 p.p. em 2024 e compartilham os indicadores financeiros do mesmo prestador estadual (só 7 valores distintos de IFA1003 em 58 municípios). O modelo aprende o padrão do prestador a partir dos vizinhos. Isso é útil para prever municípios de UFs já representadas no ajuste, mas **não** sustenta o uso em uma UF ou prestador sem dados de treino.
- **Importância:** a perda de 2023 domina (embaralhá-la aumenta o MAE em 6,3 p.p.). Em seguida vêm perdas por ligação (IAG2015, +1,5), dias de faturamento a receber (IFA1005, +0,7) e consumo em relação ao volume disponibilizado (IAG2010, +0,5). Fonte: `importancia-atributos.csv` e figura 4. Preditores correlacionados dividem a importância, então a ordem dos demais é instável.
- **Sobreajuste:** o Random Forest tem MAE de ajuste de 4,2 p.p. contra 7,4 p.p. na validação. A busca aninhada preferiu folha mínima 5, mais regularizada que a da E4.

**Decisão do grupo:** o Random Forest é o candidato para a confirmação única no holdout. Ele deve ser apresentado como uma melhora **modesta** sobre repetir o valor do ano anterior, útil sobretudo para reduzir municípios de perda alta que deixariam de ser alertados, e não como um ganho grande de precisão. A persistência continua sendo uma referência forte e muito mais simples. O Ridge não se distingue dela pelo teste corrigido, e o KNN é o pior modelo em todas as análises.

### 3.4 Limitações da inferência

- Os folds de CV repetida não são independentes. O Wilcoxon e o Friedman produzem p-valores otimistas; por isso a conclusão exige também o t corrigido.
- Há só uma transição anual (2023 → 2024): nada aqui mede o desempenho em 2025.
- O ganho medido na CV por município é otimista para UFs ou prestadores não vistos (seção 3.3).
- Os subgrupos usam a média das previsões fora do fold nas 10 repetições. Por isso o MAE do Nordeste nessa tabela (7,34) difere um pouco da média por fold (7,45).

### 3.5 Confirmação única no holdout (E6)

**Regras fixadas antes de abrir o teste** (`configs/base.yaml → final`; código em `src/evaluation/holdout.py`):

- o modelo avaliado é o campeão da E5 (Random Forest), sempre comparado à persistência. Ridge e KNN não são avaliados no teste, porque nenhum deles seria escolhido;
- os hiperparâmetros são escolhidos por `GridSearchCV` com 3 folds **só no treino**, e o `Pipeline` inteiro é reajustado nos 1.166 municípios de treino. O teste (292 municípios) só recebe `predict`;
- nada do que aparece no teste volta para a escolha de modelo, de grade ou de limite. Rodar o pipeline de novo reproduz o mesmo número, mas não é uma “segunda tentativa”;
- IC 95% por bootstrap de municípios (2.000 reamostragens), com o mesmo gerador para cada recorte.

**Resultado** (`reports/tables/holdout-metricas.csv`, figura `figura-e6-01-holdout.png`):

| Modelo | MAE (p.p.) [IC 95%] | RMSE (p.p.) | R² |
|---|---|---|---|
| Random Forest (folha mínima 2, sem limite de profundidade) | **8,46** [7,26; 9,75] | 13,70 | 0,52 |
| Persistência | 9,04 [7,71; 10,51] | 15,38 | 0,40 |
| Diferença (RF − persistência) | **−0,58** [−1,40; +0,19] | | |

- **O ganho tem o mesmo tamanho da CV (0,58 p.p.), mas o holdout sozinho não o confirma:** o IC da diferença cruza o zero. Com 292 municípios, o teste tem pouco poder para detectar um efeito desse tamanho. A leitura correta é “consistente com a E5, sem evidência adicional forte”, e não “o modelo foi confirmado”.
- O erro absoluto no teste é maior que na CV para os dois modelos (persistência: 9,04 contra 8,03 p.p.). Isso não indica sobreajuste, porque o baseline não ajusta nada e piorou na mesma proporção. Os 292 municípios do teste simplesmente variaram mais entre 2023 e 2024: mesmo sem os saltos acima de 30 p.p., a persistência erra 7,13 p.p. no teste e 6,15 no treino. Os saltos não explicam a diferença (3,8% dos municípios do teste e 4,6% do treino).
- **Alerta de 40%** (`holdout-alerta-limites.csv`): o RF deixa de alertar 17 dos 123 municípios acima do limite, contra 21 da persistência (sensibilidade 0,86 contra 0,83), com 24 alarmes falsos contra 21. **No limite de 50% a vantagem se inverte** (29 contra 23 não alertados): o RF puxa previsões extremas para o meio da distribuição.
- **Subgrupos** (`holdout-subgrupos.csv`): em PE+BA (114 municípios) o RF erra 1,39 p.p. a menos [−2,59; −0,36], o que contraria a E5, onde PE+BA não mostrava ganho. Os dois resultados vêm de amostras pequenas e de municípios diferentes, então o grupo não toma nenhum dos dois como definitivo. No RN (31) o RF é **pior** que a persistência (+2,82 [1,18; 4,50]). PI (5), SE (17), AL (16) e a RIDE (2) têm amostra pequena demais para conclusões.
- A busca no treino completo escolheu folha mínima 2. Na E5 o valor mais escolhido entre os folds foi 5 (40/50). As duas opções têm MAE de CV muito próximo, e a escolha não muda a conclusão.

### 3.6 Análise de erros (E6)

Os 10 maiores erros absolutos do RF no teste estão em `reports/tables/holdout-maiores-erros.csv`. Os três maiores:

| Município | Perda 2023 → 2024 | Previsão RF | Erro RF | Erro persistência | Leitura |
|---|---|---|---|---|---|
| Santo André/PB | 11,5% → 99,97% | 18,4% | +81,5 p.p. | +88,5 p.p. | Perda de ~100% significa que quase nenhuma água produzida foi consumida. É fisicamente implausível para um sistema em operação e é mais provável que seja erro de preenchimento do volume consumido ou faturado em 2024 |
| Riacho dos Cavalos/PB | 0% → 100% | 24,4% | +75,6 p.p. | +100 p.p. | Já sinalizado na auditoria da E2 (dicionário, seção 6) como par implausível. Os dois extremos são suspeitos |
| Dom Pedro/MA | 79,8% → 6,7% | 79,2% | −72,5 p.p. | −73,0 p.p. | Queda de 73 p.p. em um ano. Pode ser uma obra real, mas é mais provável que seja uma mudança na medição ou no preenchimento. O RF segue a perda de 2023, como a persistência |

**O que os erros ensinam:**

1. Os maiores erros vêm de **saltos entre os anos** que nenhum indicador de 2023 antecipa. Neles o RF erra quase o mesmo que a persistência. O modelo não detecta mudanças abruptas, e essas mudanças são justamente os casos em que um dado autodeclarado tem mais chance de estar errado.
2. Em alguns casos o RF erra **mais** que a persistência (Zabelê/PB, Extremoz/RN, Caririaçu/CE, Vera Mendes/PI: 6 dos 10 maiores erros). Ele puxa a previsão para a média do Nordeste quando os indicadores parecem com os de municípios de perda média. O mesmo efeito explica a perda de sensibilidade no limite de 50%.
3. **Consequência para o uso:** antes de usar a previsão, a equipe deve conferir os municípios em que o valor informado de 2024 difere mais de 30 p.p. do de 2023. Esses casos pedem verificação do dado e não uma previsão de perda.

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