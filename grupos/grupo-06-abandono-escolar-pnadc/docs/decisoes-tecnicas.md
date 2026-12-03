# Decisões Técnicas — G06 · Motivo do abandono escolar (PNADC)

> Registro das decisões que a banca vai perguntar. Formato: decisão, alternativa
> rejeitada, evidência. Números citados aqui vêm de `reports/` (gerados por script).

## 1. Protocolo de validação (E5)

| Item | Decisão |
| ---- | ------- |
| Split externo (holdout) | 20% por domicílio, estratificado pelo motivo (`StratifiedGroupKFold`, 1º fold de 5, seed 42), feito na etapa `dados`, **antes** da EDA |
| Esquema de CV | `StratifiedGroupKFold` 5 folds × 3 repetições (seeds 42, 43, 44) = 15 folds |
| Grupo | domicílio (hash de UPA + nº de seleção + painel, sem ano) |
| Folds compartilhados entre modelos | sim — a lista de 15 folds é gerada uma vez e reutilizada por todos |
| Transformações | dentro do `Pipeline` + `ColumnTransformer`; `fit` só no treino de cada fold |
| Ajuste de hiperparâmetros | `GridSearchCV` com CV interna agrupada de 3 folds **dentro** de cada fold externo (validação aninhada); para o modelo final, nova busca com 5 folds no treino completo |
| Métrica de seleção | F1-macro |
| Conjunto de teste | tocado **uma única vez**, depois de escolhido o modelo pela CV |
| Sementes | `SEED` (variável de ambiente, padrão 42) → `random`, `numpy`, `random_state` dos estimadores e dos splits |

**Por que agrupar por domicílio:** irmãos ou primos no mesmo domicílio
compartilham região, zona, renda e muitas vezes cor/raça. Se um fica no treino e
outro na validação, o modelo “reconhece” o domicílio e a métrica fica otimista.

## 2. Modelos comparados

| Família | Implementação | Justificativa | Hiperparâmetros testados |
| ------- | ------------- | ------------- | ------------------------ |
| trivial | `DummyClassifier(most_frequent)` | baseline obrigatório: “sempre trabalho” | — |
| trivial | `DummyClassifier(stratified)` | baseline mais duro para F1-macro: sorteia na proporção das classes | — |
| linear | `LogisticRegression` multinomial, `class_weight="balanced"` | referência interpretável (RQ-MOD-04); spline na idade | C ∈ {0,01; 0,1; 1; 10} |
| distância | `KNeighborsClassifier` | captura vizinhança de perfis sem forma funcional | k ∈ {25, 75, 150} |
| ensemble (bagging) | `RandomForestClassifier`, 200 árvores, `class_weight="balanced_subsample"` | interações sexo × idade × renda sem especificar | max_depth ∈ {8, 16}; min_samples_leaf ∈ {5, 25} |
| ensemble (boosting) | `HistGradientBoostingClassifier`, 200 iterações, `class_weight="balanced"` | estado da arte em dados tabulares | learning_rate ∈ {0,05; 0,1}; max_leaf_nodes ∈ {15, 31} |

Hiperparâmetros escolhidos: `reports/tables/tabela-resultados-modelos.csv`
(coluna `escolhidos`) e cada fold em `experiments/runs.csv`.

## 3. Teste estatístico (E5)

- **Teste escolhido:** Friedman (global, 6 modelos × 15 folds pareados) + pós-teste
  de **Nemenyi** (diagrama de diferença crítica); comparações par a par com
  **Wilcoxon signed-rank**; no teste, **McNemar** entre o modelo recomendado e o
  campeão (ou a regressão logística).
- **Por que esse teste:** mais de dois modelos medidos nos mesmos folds → medidas
  pareadas e sem suposição de normalidade (Demšar, 2006). Wilcoxon não exige
  normalidade das diferenças.
- **Correção múltipla:** Holm sobre as 15 comparações par a par.
- **Tamanho de efeito:** Cliff’s delta (desprezível < 0,147; pequeno < 0,33;
  médio < 0,474; grande) + diferença média com IC.
- **Intervalo de confiança:** na CV, t com variância **corrigida de Nadeau–Bengio**
  (fator 1/J + n_val/n_treino), porque folds se sobrepõem e o desvio-padrão comum
  subestima a incerteza; no teste, **bootstrap percentil** com 10.000 reamostragens.
- **Critério de significância (conservador):** uma diferença só conta se o
  Wilcoxon-Holm **e** o t corrigido de Nadeau–Bengio (também com Holm) derem
  p < 0,05. No ensaio do código os dois discordaram (Wilcoxon significativo, t
  corrigido não), e o Wilcoxon sozinho ignora a sobreposição entre folds.
- **Regra de recomendação:** entre os modelos **sem diferença significativa** em
  relação ao campeão da CV, recomenda-se o mais simples (ordem: baselines <
  logística < k-NN < Random Forest < Boosting). “Sem significância” é lido como
  “os dados não sustentam a diferença”, não como “iguais”.
- **Ressalva:** folds de CV repetida não são independentes; os p-valores de
  Wilcoxon/Friedman são aproximações (por isso reportamos também o t corrigido).

## 4. Decisões de dados

| Decisão | Alternativa rejeitada | Evidência |
| ------- | --------------------- | --------- |
| Métrica F1-macro | acurácia | figura EDA 1: “trabalho” domina; prever sempre “trabalho” já dá acurácia alta e F1-macro baixo |
| `class_weight="balanced"` | reamostragem (SMOTE) | desbalanceamento moderado; SMOTE em atributos categóricos gera perfis irreais |
| Manter sexo como atributo + análise por subgrupo | remover sexo | figura EDA 2: motivos de homens e mulheres são quase opostos (gravidez/cuidado só aparecem com força entre mulheres) |
| Spline na idade (modelos lineares) | idade linear | figura EDA 3: proporções mudam de direção ao longo da idade |
| `log1p` na renda + mediana + indicador de ausência | renda bruta; descartar linhas sem renda | figura EDA 4: renda muito assimétrica; ausência de renda pode ser informativa |
| One-hot de região e zona | só UF | figura EDA 5: diferenças regionais e rural/urbano moderadas; UF tem 27 níveis e pouca amostra em algumas |
| Agrupar 12 códigos em 6 classes | 12 classes | códigos 2, 3, 4, 7–10 têm poucos casos; agrupados por tipo de política pública |
| Renda em salários mínimos do ano | renda nominal | evita que a inflação entre 2023 e 2025 vire sinal |
| Expectativa calibrada pelo “teto” | prometer alta acurácia | figura EDA 6: jovens com o **mesmo perfil** dão motivos diferentes; há erro irredutível |
| Modelo sem pesos amostrais | `sample_weight=V1028` | o objetivo é avaliar poder preditivo na amostra; pesos usados nas proporções descritivas e na validação contra o IBGE |

## 5. Decisões descartadas (e por quê)

- **Prever “vai abandonar ou não”:** a PNAD não acompanha estudantes ao longo do
  tempo; o Censo Escolar não tem o motivo. Mudaria o tema.
- **Usar a idade em que deixou a escola (V3034A):** fora do perfil do tema e vem do
  mesmo bloco de perguntas do desfecho.
- **Usar nível de instrução (VD3004) como atributo:** ele define o universo.
- **Deep learning:** fora do escopo e sem ganho esperado em 6 atributos tabulares.
- **SVM com kernel:** custo O(n²) com dezenas de milhares de linhas e 15 folds aninhados.
- **Pós-estratificação de classes raras com 12 rótulos:** variância alta demais por classe.

## 6. Riscos residuais

- O motivo é **retrospectivo e único**: quem saiu por vários motivos escolheu um.
- O modelo descreve associações na população, não causas.
- Mudança de distribuição: políticas novas (bolsa de permanência no ensino médio)
  podem mudar os motivos após 2024; reavaliar a cada nova divulgação.
- Com mais tempo: incluir composição do domicílio (filhos, ocupação dos pais),
  calibração das probabilidades e validação temporal (treinar 2023–2024, testar 2025).
