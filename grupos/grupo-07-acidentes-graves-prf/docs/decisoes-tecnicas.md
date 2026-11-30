# Decisões Técnicas — G07 · Acidentes graves nas rodovias federais de PE

> Registro das decisões que a banca vai perguntar. Formato curto: decisão,
> alternativa rejeitada, evidência. Todos os números citados vêm de arquivos em
> `reports/tables/`, gerados pelo pipeline.

## 1. Protocolo de validação (E5)

| Item | Decisão |
| ---- | ------- |
| Split externo (holdout) | **temporal**: 2017–2024 para treino/validação (22.996 acidentes) e **2025 guardado como teste** (3.013), usado uma única vez no final |
| Esquema de CV | `RepeatedStratifiedKFold` 5 folds × 10 repetições = 50 avaliações por modelo, seed 42 |
| Folds compartilhados entre modelos | sim: a lista de folds é gerada uma vez e todos os modelos são avaliados nos mesmos 50 folds (`src/evaluation/avaliacao.py::cv_repetida`) |
| Transformações | tudo dentro do `Pipeline` (`ColumnTransformer` + modelo); imputação, escala, one-hot e indicadores de traçado são ajustados só no treino de cada fold |
| Ajuste de hiperparâmetros | `GridSearchCV` com CV interna de 3 folds **só no período 2017–2024**; o ano de teste nunca entra na busca. Todas as combinações ficam em `experiments/runs.csv` |
| Métrica de seleção | AUC-PR (`average_precision`), com ROC-AUC como secundária |
| Limiar de decisão | escolhido nas previsões fora do fold da 1ª repetição (treino): o maior limiar com recall ≥ 0,70. Depois é só aplicado em 2025 |

**Por que teste temporal e não 20% aleatório:** a proporção de graves sobe de 26,7% (2017) para 37,0% (2025)
(`reports/tables/tabela-dados-por-ano.csv`, figura `eda-1`). Um teste aleatório misturaria os anos e esconderia essa
mudança. Testar em 2025 simula o uso real: treinar com o passado e decidir sobre o ano seguinte.

## 2. Modelos comparados

| Papel / família | Implementação | Justificativa | Hiperparâmetros testados (escolhidos em **negrito**) |
| --------------- | ------------- | ------------- | ------------------------ |
| referência | `DummyClassifier(strategy="prior")` | piso: prevê a prevalência; a AUC-PR dele é a proporção de graves | — |
| baseline | `DecisionTreeClassifier(max_depth=3, min_samples_leaf=50, class_weight="balanced")` | regra interpretável que a PRF consegue ler (3 perguntas no máximo) | fixos |
| 1 — linear | `LogisticRegression(class_weight="balanced")` | modelo linear, coeficientes interpretáveis, bom quando o sinal é aditivo | C ∈ {0,01; **0,1**; 1; 10} |
| 2 — ensemble bagging | `RandomForestClassifier(class_weight="balanced_subsample", 300 árvores)` | captura interações (ex.: pista simples × noite) sem precisar especificá-las | max_depth ∈ {8, **14**, sem limite}; min_samples_leaf ∈ {**5**, 20}; max_features ∈ {**sqrt**, 0,3} |
| 3 — ensemble boosting | `HistGradientBoostingClassifier(class_weight="balanced")` | boosting de árvores, forte em dados tabulares e rápido | learning_rate ∈ {**0,03**; 0,1}; max_leaf_nodes ∈ {15, **31**}; min_samples_leaf ∈ {20, **60**}; l2 ∈ {**0**; 1} |

A Random Forest e o Gradient Boosting usam árvores, mas são famílias diferentes de ensemble (bagging com
amostragem de atributos × boosting sequencial) e erram de formas diferentes (a RF tem AUC-PR de treino 0,63 e
o GB 0,53, ou seja, a RF memoriza mais).

## 3. Teste estatístico (E5)

- **Testes escolhidos:**
  1. **Friedman** para saber se existe alguma diferença entre os 5 modelos (medidas pareadas nos mesmos 50 folds).
  2. **Wilcoxon pareado** (campeão × cada outro modelo), com **correção de Holm**.
  3. **t pareado corrigido de Nadeau & Bengio (2003)**, também com Holm, como checagem.
- **Por que esses testes:** são mais de dois modelos medidos nos mesmos folds, então as medidas são pareadas e o
  primeiro passo é um teste global não paramétrico (Friedman). O Wilcoxon não supõe normalidade das diferenças.
  Mas ele trata os 50 folds como independentes, e eles não são (cada par de folds divide ~60% dos dados de treino),
  o que deixa o p-valor otimista. Por isso só chamamos uma diferença de real quando **o Wilcoxon e o t corrigido**
  concordam (coluna `significativo` em `reports/tables/tabela-testes-estatisticos.csv`).
- **Correção múltipla:** Holm (controla o erro de família nas 4 comparações, menos conservadora que Bonferroni).
- **Tamanho de efeito:** correlação rank-bisserial pareada (−1 a 1) e a diferença média de AUC-PR em pontos.
- **Intervalo de confiança:** IC 95% da média e da diferença com a variância corrigida de Nadeau & Bengio
  (fator 1/k + n_teste/n_treino), que leva em conta a sobreposição dos folds.

**Resultado (resumo):** Friedman χ² = 184,3 (p ≈ 9×10⁻³⁹), então os modelos não são equivalentes.

| Comparação | Diferença AUC-PR [IC 95%] | p Wilcoxon (Holm) | p t corrigido (Holm) | Efeito | Conclusão |
| ---------- | ------------------------- | ----------------- | -------------------- | ------ | --------- |
| RF × Gradient Boosting | +0,004 [−0,001; +0,008] | < 0,001 | 0,13 | 0,75 | **empate prático** |
| RF × Regressão logística | +0,008 [+0,003; +0,014] | < 0,001 | 0,007 | 0,98 | diferença real, mas pequena |
| RF × Árvore rasa | +0,055 [+0,048; +0,061] | < 0,001 | < 0,001 | 1,00 | diferença real |
| RF × Dummy | +0,146 [+0,137; +0,155] | < 0,001 | < 0,001 | 1,00 | diferença real |

**A diferença entre o campeão e o segundo importa na prática? Não.** A RF ganha do GB por 0,004 de AUC-PR e o IC
corrigido inclui zero. Mesmo contra a logística, a diferença (0,008) é pequena perto do ganho dos três modelos sobre
o baseline (~0,05). No teste de 2025 a ordem até se inverte: a logística tem AUC-PR 0,505, a RF 0,498 e o GB 0,492
(`reports/tables/tabela-teste-final.csv`). A conclusão honesta é que **as três famílias empatam na prática** e
qualquer uma serviria. A RF foi mantida como modelo de referência por ter a maior média na CV, que é o critério
definido antes de olhar o teste. Para uso real, a **regressão logística** seria uma escolha defensável por ser mais
simples de explicar.

## 4. Decisões de dados

| Decisão | Alternativa rejeitada | Evidência |
| ------- | --------------------- | --------- |
| Alvo = morto **ou** ferido grave | só mortos (9,7% de prevalência e meta mais restrita) | a meta 3.6 fala de mortes **e** ferimentos; com mortos apenas sobrariam 2.519 positivos |
| Excluir causa e tipo do acidente | usar todas as colunas | são apuradas depois do acidente e não ajudam a decidir onde fiscalizar; vazariam informação |
| Categóricas nulas viram "ausente" | imputar a moda | a falta de registro do clima (1,4%) pode ter relação com o tipo de ocorrência; a moda esconderia isso |
| Numéricas: mediana + indicador de ausência | média | coordenadas e km têm distribuição assimétrica (BR-101 concentra os casos); só 0,02% nulos |
| `min_frequency=30` no one-hot | uma coluna por categoria | municípios e climas raros (neve: 1 caso) criariam colunas instáveis entre folds |
| Traçado como indicadores 0/1 | traçado como categoria única | desde 2021 a PRF registra vários traçados ("reta;declive"): 235 combinações viram ~10 indicadores |
| `uso_solo`: "Sim" = urbano | descartar a coluna | o dicionário da PRF define "Sim" como área urbana; a EDA mostra 30% de graves no urbano × 37% no rural |
| `class_weight="balanced"` | SMOTE | não cria exemplos sintéticos e não precisa de passo extra no pipeline; AUC-PR não depende do limiar |
| Teste temporal em 2025 | 20% aleatório | ver seção 1 (prevalência muda com o tempo) |

## 5. Decisões descartadas (e por quê)

- **Ano como atributo:** captaria a tendência de alta da gravidade, mas modelos de árvore não extrapolam para um ano
  que nunca viram (2025). Ficou fora; a tendência é tratada pelo split temporal e discutida como limitação.
- **Causa e tipo do acidente:** dariam AUC-PR bem maior, mas descrevem o acidente depois que ele acontece. O modelo
  ficaria "bom" e inútil para decidir onde colocar viatura.
- **Base por pessoa (idade/sexo):** dado pessoal e fora da decisão (a PRF não escolhe quem passa na rodovia).
- **KNN como terceira família:** com 135 colunas, quase todas binárias, a distância perde sentido e o custo em 50 folds
  é alto. O boosting cobre melhor dados tabulares.
- **Ajustar hiperparâmetros dentro de cada um dos 50 folds (CV aninhada completa):** custo de ~50× a busca atual. A
  busca foi feita uma vez na CV interna do treino; isso deixa a média da CV levemente otimista, e o teste em 2025
  (nunca visto) é o controle disso.

## 6. Riscos residuais

- **O sinal é moderado.** AUC-PR 0,47 contra 0,33 do acaso e ROC-AUC 0,64: o modelo ajuda a ordenar trechos e
  horários, mas não prevê acidentes individuais com segurança. No limiar de recall 0,70, 56% dos acidentes de 2025
  geram alerta e a precisão é 0,44.
- **Mudança ao longo do tempo:** a prevalência sobe quase a cada ano. Em 2025 o recall ficou em 0,67, um pouco abaixo da
  meta de 0,70, porque o limiar foi calibrado num passado com menos graves. Em uso real, o limiar teria de ser
  recalibrado a cada ano.
- **Desempenho desigual por subgrupo:** o modelo detecta bem os graves à noite (recall 0,88) e em pista simples
  (0,98), mas mal de dia (0,48) e em pista dupla (0,43) (`reports/tables/tabela-subgrupos.csv`). Ele tende a
  concentrar a fiscalização à noite e em pista simples e pode deixar trechos de pista dupla com graves sem reforço.
- **Viés de registro:** só entram acidentes atendidos pela PRF; o que acontece em rodovias estaduais ou não é
  registrado fica de fora.
- **Com mais tempo/dados:** incluir volume de tráfego (VMDa do DNIT) para separar "muito acidente" de
  "muito tráfego", testar calibração por ano e avaliar o modelo agregado por trecho de 10 km × faixa de horário,
  que é a unidade real da decisão.
