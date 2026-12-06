# Decisões técnicas — G03

Entrega E5 · Preparação, EDA e modelagem · Configuração em `configs/base.yaml`.

## 1. População, origem e disponibilidade do desfecho

A elegibilidade permanece a da E2: 91.673 episódios, sendo 153 hospitalizações posteriores à notificação, nos recursos de 2019–2024 e com residência em Pernambuco. A origem de previsão é a data de notificação, não a data de digitação ou de internação.

A E3 acrescenta a separação temporal e a disponibilidade do rótulo na fronteira de desenvolvimento. O código verifica SHA-256, esquema e fluxo de exclusões contra a evidência da E2 antes de construir a coorte. Uma cache só é reutilizada se os hashes dos dados, das regras, do leitor e do CSV continuarem compatíveis.

## 2. Teste externo reservado

**Corte:** 01/01/2024, definido no YAML. A divisão usa as datas reais, não o nome anual do arquivo. Isso inclui corretamente os registros próximos à virada do ano epidemiológico.

| Partição | Registros | Positivos | Regra |
| --- | --- | --- | --- |
| Desenvolvimento | 82.609 | 116 | Notificação e encerramento anteriores a 01/01/2024 |
| Teste reservado | 8.830 | 35 | Notificação a partir de 01/01/2024 |
| Purgados da fronteira | 234 | 2 | Notificação anterior ao corte, mas encerramento a partir do corte |

Os 234 registros não estavam com desfecho encerrado antes do período reservado. Permanecem no cache para auditoria, mas não entram no desenvolvimento nem são transferidos para o teste. Não se alterou a definição de hospitalização para aumentar os positivos.

O teste corresponde ao período mais recente elegível, e não a uma amostra aleatória de 20%. A prioridade é uma avaliação externa temporal com uma janela anual. A E3 não estima desempenho, não escolhe limiar e não treina classificadores. As contagens de classes e as verificações de integridade não constituem avaliação de desempenho.

**Alternativa rejeitada:** misturar anos aleatoriamente no teste externo ou treinar com desfechos encerrados depois da fronteira. Isso produziria uma avaliação diferente do objetivo temporal.

## 3. Registros idênticos e folds internos

A E2 identificou 35 excessos de linhas completamente idênticas na coorte, comparando os arquivos em seus esquemas originais. Na E3, os registros recebem um fingerprint canônico a partir dos **118 campos comuns** aos seis anos. Isso agrupa também coincidências que diferem apenas nos campos descartados por mudança de esquema. Foram identificados 57 excessos canônicos: 56 no desenvolvimento e um no teste.

Esses valores não são estimativas de pacientes duplicados: os arquivos públicos não permitem identificar todas as pessoas. Os registros foram mantidos, sem deduplicação automática. As cópias canônicas ficam no mesmo fold, reduzindo contaminação entre treino e validação. Fingerprints individuais e índices de linha ficam somente no cache, fora do Git; não constituem anonimização formal.

**CV interna planejada para a E4:** cinco folds × dez repetições, semente 42. O código cria uma tabela de grupos únicos, verifica que cada grupo possui um único rótulo, estratifica essa tabela com `StratifiedKFold` e expande os índices aos registros. Grupos com mais de uma ocorrência podem causar pequenas diferenças no equilíbrio contado por linha.

Os cinquenta folds são materializados uma vez e deverão ser compartilhados por todos os modelos. Cada registro participa exatamente uma vez da validação em cada repetição. A busca aninhada interna será implementada na E4, também respeitando grupos.

Essa CV embaralhada é uma **comparação interna no período de desenvolvimento**. Não é uma simulação de previsão por origem móvel, pois pode misturar datas de 2019–2023 entre os folds. A avaliação de generalização temporal dependerá do teste externo reservado. Folds repetidos são dependentes; a E5 deverá explicitar essa limitação ao interpretar testes estatísticos.

Arquivos locais `particoes.json` e `folds.npz` congelam a atribuição e os índices. Os hashes agregados e os tamanhos dos folds são versionados; os índices não. Se o manifesto existente divergir, o pipeline interrompe a execução, evitando sobrescrever uma partição silenciosamente.

## 4. Atributos e tratamento de qualidade

A interface de X aceita apenas os cinco campos-fonte autorizados. A presença de alvo, encerramento, internação ou qualquer outro campo adicional gera erro.

| Atributo derivado | Origem | Tratamento e justificativa |
| --- | --- | --- |
| `idade_anos` | `NU_IDADE_N` | Primeiro dígito define hora/dia/mês/ano; converter para anos. Códigos inválidos ou idade fora de 0–130 viram ausentes. O código composto não é uma idade contínua diretamente. |
| `dias_sintomas` | `DT_NOTIFIC - DT_SIN_PRI` | Intervalos fora de 0–60 dias viram desconhecidos, preservando o registro e o indicador de ausência. O limite define a janela de qualidade do atributo neste estudo; não é critério diagnóstico nem recomendação clínica. |
| `sexo` | `CS_SEXO` | Admitir M/F; demais códigos viram desconhecidos. |
| `gestacao` | `CS_GESTANT` | Admitir 1–6; 6 é “não se aplica”, diferente de desconhecido. O código 9 e valores inválidos viram ausentes. |
| `mes_notificacao` | `DT_NOTIFIC` | Categoria 1–12, conhecida na origem. One-hot evita impor distâncias lineares entre meses. |

A E2 já havia identificado datas históricas implausíveis de sintomas. O limite de 60 dias foi definido antes de treinar modelos, como regra explícita e configurável para esse atributo. Não se descartam negativos ou positivos com base em benefício para uma métrica. Sensibilidade a esse limite, se estudada, deverá usar somente o desenvolvimento, antes de abrir o teste.

Sintomas, comorbidades da investigação, exames, sinais de alarme, gravidade, classificação final, evolução, data/local de internação e encerramento continuam fora de X. Raça/cor e localização permanecem para auditoria agregada posterior, sem inclusão automática como preditores.

### Pipeline de transformação

1. `GeneralFeatures`, compatível com `TransformerMixin`, aplica regras determinísticas a cada registro.
2. Numéricas: `SimpleImputer(strategy="median", add_indicator=True, keep_empty_features=True)` e `StandardScaler`.
3. Categóricas: categoria explícita `nao_informado`, seguida de `OneHotEncoder(handle_unknown="ignore", min_frequency=5)`.
4. Os componentes ficam dentro de `Pipeline` e `ColumnTransformer`, recriados em cada treino na E4.

A categoria desconhecida evita afirmar que gestação ausente seja “não” ou “não se aplica”. Indicadores numéricos preservam a informação de ausência. Mediana e escala são ajustadas somente na partição de treino correspondente; não há normalização global antes do split, interpolação futura ou preenchimento pelo rótulo.

A E3 demonstra um ajuste sobre o desenvolvimento após separar o teste e obtém uma matriz de 26 colunas. Esse ajuste e `desenvolvimento-transformado.npy` são **demonstrativos**: não devem ser reutilizados como entrada pré-ajustada da CV na E4. A CV deverá partir dos campos-fonte e ajustar um novo Pipeline dentro de cada treino. O número de colunas pode variar entre folds conforme as categorias presentes.

## 5. EDA com cinco visualizações

O notebook [01-eda-dengue-pernambuco.ipynb](../notebooks/01-eda-dengue-pernambuco.ipynb) lê o CSV de desenvolvimento, verifica seu hash e recalcula os gráficos usando as mesmas funções do pipeline. Foi executado em kernel real: sete células de código, cinco saídas PNG e nenhum erro.

| Figura | Achado no desenvolvimento | Consequência para modelagem |
| --- | --- | --- |
| [Classes](../reports/figures/eda-01-classes.png) | 116 positivos em 82.609 registros: 0,1404% | Manter AP, recall e precisão; acurácia isolada é insuficiente. Não balancear o teste. |
| [Volume mensal](../reports/figures/eda-02-volume.png) | Pico de 6.370 episódios elegíveis em maio de 2019 | Preservar teste temporal e reconhecer variação no período. Não interpretar volume selecionado como incidência. |
| [Ausência](../reports/figures/eda-03-ausencia.png) | Situação gestacional tem 11,06% de ausência efetiva | Manter desconhecido como categoria e ajustar imputações no treino. |
| [Idade](../reports/figures/eda-04-idade.png) | Mediana válida de 26 anos | Converter o código corretamente e avaliar erros por faixa etária nas próximas etapas. |
| [Intervalo desde sintomas](../reports/figures/eda-05-atraso.png) | 1.003 intervalos ficam desconhecidos após a regra de qualidade | Evitar tratar datas implausíveis como atraso real; preservar indicador e imputar no treino. |

Nenhuma figura usa o teste reservado. A função de EDA rejeita dados com notificação ou encerramento a partir do corte configurado. Contagens mensais entre 1 e 19 são suprimidas no gráfico e na tabela correspondente; não há dados individuais nos outputs do notebook.

As tabelas `eda-*.csv`, `particoes-e3.csv` e `folds-e3.csv` são geradas pelo pipeline, sem digitação manual de resultados.

## 6. Verificações executadas

Oito testes sobre a coorte oficial verificam:

- estabilidade do hash dos fontes entre finais de linha Windows e Linux;
- reprodução das contagens da E2;
- fronteira temporal e disponibilidade dos rótulos;
- grupos disjuntos e cobertura da CV;
- mediana aprendida no treino de um fold e mantida ao transformar validação/atributos futuros;
- rejeição de campos proibidos em X;
- respeito a um corte alternativo de configuração e bloqueio de EDA com futuro;
- recusa de mudança silenciosa do manifesto congelado.

A transformação de atributos reservados no teste de software verifica apenas finitude e ausência de reajuste. Não treina um classificador, não calcula métricas e não orienta seleção de modelo ou limiar.

Evidências: [preparação](../reports/preparacao-e3.json), [testes](../reports/testes-e3.json), [execução do notebook](../reports/notebook-e3.json) e [log do pipeline](../reports/pipeline-e3.txt). A revisão de código e os hashes indicam a versão executada, sem exigir que um relatório contenha o hash do commit que inclui o próprio relatório.

## 7. Próximas etapas e riscos residuais

A E4 implementou baseline constante, regressão logística, árvore e Naive Bayes gaussiano nos folds compartilhados, com três folds internos para ajuste de hiperparâmetros. O [protocolo da E4](protocolo-modelagem.md) registra grades, preparação, seleção e rastreabilidade. Não foram calculados p-valores nem desempenho no teste.

A E5 reporta média, desvio, efeito, IC e comparação pareada com tratamento explícito da dependência dos folds na seção 9. O template recomenda Friedman e pós-teste para três ou mais modelos; a interpretação precisa respeitar o desenho da avaliação.

Persistem poucos positivos, seleção pelo preenchimento do alvo e pelas datas, ausência de identificador individual, mudanças entre anos e incerteza sobre disponibilidade real dos dados gerais. Hospitalização registrada continua dependente do acesso aos serviços. O projeto permanece retrospectivo e acadêmico.

## Referências técnicas

- [Scikit-learn 1.5 — Pipelines e transformadores compostos](https://scikit-learn.org/1.5/modules/compose.html).
- [Scikit-learn 1.5 — SimpleImputer](https://scikit-learn.org/1.5/modules/generated/sklearn.impute.SimpleImputer.html).
- Regras do professor em `docs/requisitos-entrega.md`, `docs/estrutura-projeto.md` e `docs/templates/tabela-teste-estatistico.md` na raiz.

Os hashes dos fontes são calculados em UTF-8 com finais de linha normalizados em LF, para permitir conferência entre Windows e Linux. Os hashes dos dados brutos continuam binários, sem normalização. O notebook é salvo em LF antes de calcular seu hash.

## 8. Resultados preliminares da E4

| Modelo | AP de treino (média) | AP de validação (média ± desvio) |
| --- | --- | --- |
| Árvore de decisão | 0.005761 | 0.003310 ± 0.001276 |
| Regressão logística | 0.003268 | 0.002797 ± 0.001002 |
| Naive Bayes gaussiano | 0.002667 | 0.002256 ± 0.000493 |
| Baseline constante | 0.001404 | 0.001404 ± 0.000024 |

A comparação contém 200 avaliações externas, 50 por modelo. As grades foram fixadas antes da execução completa. O desvio é descritivo de folds dependentes, sem constituir IC ou prova de superioridade. A preparação é reajustada exclusivamente por treino interno/externo e compartilhada apenas dentro da mesma partição; os classificadores são novos em cada ajuste.

A AP permanece baixa em termos absolutos. Diagnósticos de recall, precisão, F2 e carga de alertas usam 0,5 sem escolha operacional. Class_weight e diferenças de calibração impedem interpretar diretamente os escores como risco clínico. Não há modelo final ajustado no desenvolvimento completo nem avaliação do teste de 2024.

Evidências: [modelagem](../reports/modelagem-e4.json), [tabela comparativa](../reports/tables/comparacao-modelos-e4.csv), [nove testes E4](../reports/testes-modelagem-e4.json) e [oito testes de preparação](../reports/testes-preparacao-e4.json). O log científico contém parâmetros efetivos e o commit usado no treino; os resultados são gerados por script. A seção 9 registra a incerteza, a comparação estatística e a relevância prática da E5.


## 9. Comparação estatística — E5

### Protocolo e tabela de decisão

Reutilizamos a única rodada E4: quatro modelos, cinco folds externos por dez repetições (50 pares por modelo), com os mesmos grupos e índices congelados, semente 42. Cada treino externo inclui busca em três folds internos; transformações são ajustadas no treino correspondente. AP continua a métrica principal. Nenhum ajuste ou avaliação usa o teste temporal de 2024. Esta E5 analisa agregados, sem novos ajustes de classificadores.

| Situação | Método e decisão |
| --- | --- |
| Quatro modelos nos mesmos folds | Friedman global, seguido de Wilcoxon bilateral nos seis pares e Holm; segue o roteiro do curso, mas é exploratório devido à dependência dos folds. |
| Sobreposição dos treinos da CV | Análise principal com t pareado de variância corrigida de Nadeau–Bengio, bilateral, 49 graus de liberdade e Holm nos seis pares. |
| Magnitude e incerteza | Diferença média de AP (efeito principal, escala 0–1), dz descritivo e ICs simultâneos aproximados de 95% com Bonferroni nos seis pares. |
| Vários datasets independentes | Não disponíveis; não interpretar folds como datasets independentes. |
| McNemar no teste | Não aplicável: teste temporal permanece fechado. |

A variância corrigida é `(1/50 + média(n_validação/n_treino)) × variância_amostral(diferenças)`, com razão aproximadamente 0,25. Os ICs usam t com quantil `1 − 0,05/(2×6)`. A correção é uma aproximação para sobreposição dos treinos; não resolve dependência entre episódios da mesma pessoa, mudança temporal ou seleção da coorte. Não fizemos bootstrap ingênuo dos 50 folds. Os ICs Bonferroni e p-valores Holm usam ajustes diferentes e podem levar a decisões diferentes perto do limite.

### Resultados e relevância prática

| Modelo | AP média ± desvio amostral |
| --- | --- |
| Árvore | 0.003310 ± 0.001276 |
| Logística | 0.002797 ± 0.001002 |
| Naive Bayes | 0.002256 ± 0.000493 |
| Baseline | 0.001404 ± 0.000024 |

Friedman: estatística 107,832; p = 3,213e-23; Kendall W = 0,71888 (concordância descritiva dos ranks). Os seis Wilcoxon após Holm têm p < 0,05, mas esses p-valores não incorporam a dependência entre folds. Não são a base isolada para afirmar superioridade.

Árvore menos logística: ΔAP = 0,000512904 (0,05129 ponto percentual), dz = 0,3655; Wilcoxon–Holm p = 0,002249, enquanto t corrigido–Holm p = 0,485133. IC simultâneo corrigido: [−0,001492041; 0,002517850]. Assim, a maior média da árvore não estabelece superioridade ou equivalência. O par foi destacado por ocupar as duas maiores médias observadas; todos os seis pares foram mantidos para evitar omissão seletiva.

A magnitude absoluta é pequena, a AP continua baixa e não foi definido um ganho mínimo clinicamente relevante. No limiar diagnóstico 0,5, a árvore apresenta recall médio de 50,71%, precisão de 0,2225% e cerca de 32,26% de alertas. A diferença não justifica implantação ou benefício clínico: seriam necessários validação temporal, definição de custos e limiar, calibração e avaliação prospectiva. Não há campeão operacional selecionado.

### Artefatos e reprodução

Na pasta do grupo, no ambiente de requirements.txt:

```text
python -B -m src.pipeline --config configs/base.yaml --etapa estatistica
python -B tests/test-estatistica.py
```

A etapa estatística lê `reports/tables/metricas-folds-e4.csv`, confere a identidade em `reports/modelagem-e4.json` e compara AP de treino/validação e parâmetros de cada tarefa com `experiments/runs.csv`. Exige uma única rodada completa e pareada e registra hashes SHA-256 com LF dos agregados e do código de análise. Não abre cache ou microdados. O pipeline completo também executa a E5 após preparação e modelagem; a etapa isolada permite reproduzir a análise dos agregados publicados sem acessar dados externos.

- [Relatório com p-valores, efeitos e ICs](../reports/estatistica-e5.json).
- [Seis comparações pareadas](../reports/tables/comparacoes-pareadas-e5.csv).
- [Médias e desvios](../reports/tables/comparacao-modelos-e5.csv).
- [Ranks médios](../reports/tables/ranks-e5.csv).
- [Comparação com barras de desvio](../reports/figures/e5-01-comparacao-ap.png).
- [Matrizes de confusão](../reports/figures/e5-02-matrizes.png): contagens médias por fold; não somar repetições como pacientes independentes; limiar 0,5 sem otimização. Cores normalizadas por classe.
- [Diferenças e ICs simultâneos](../reports/figures/e5-03-diferencas.png).

Referência da correção: [exemplo oficial do scikit-learn sobre comparação estatística](https://scikit-learn.org/stable/auto_examples/model_selection/plot_grid_search_stats.html). O exemplo mostra a correção de variância; aqui usamos testes bilaterais, multiplicidade e ICs simultâneos. A escolha foi registrada após os resultados E4, como análise exploratória, sem alegação de pré-registro.

## 10. Reprodutibilidade, containerização e verificação limpa — E6

A imagem base continua fixada por tag e digest SHA-256 e os 12 requisitos diretos usam versões exatas. As sementes permanecem fixadas. Nenhum teste temporal é aberto.

### Registro das fontes e preservação das saídas

`python scripts/docker-e6.py run` consulta o Git, passa `GIT_COMMIT` e `GIT_DIRTY` ao build e cria uma pasta nova de saída em `outputs/`. O Dockerfile calcula `source-provenance.json` a partir das fontes, configurações, testes e arquivos de build realmente copiados. O pipeline inclui esse snapshot em `reports/environment.json` e rejeita fontes alteradas depois do build. O commit é a base; `git_dirty=true` informa que há mudanças locais e o hash das fontes identifica o código testado. O build sem argumentos registra commit indisponível e mantém o snapshot, sem inventar um hash Git.

O wrapper monta a pasta de saída em `/outputs`; o CMD usa `--output-root /outputs`. Assim, remoção do container não remove tabelas, gráficos, ambiente ou o log científico produzido. `python scripts/docker-e6.py compose` aplica o mesmo contrato, com volumes Docker apenas para cache bruto/processado. O Compose exige os metadados Git fornecidos pelo wrapper. Saídas novas evitam misturar rodadas com o log versionado.

### Evidências históricas e nova verificação

A execução original relatada por Henrique (339,5 s, 38 testes, 200 APs iguais em seis casas) passou manualmente `GIT_COMMIT=64bf45a88117d70fc98ce622da9717e9d9d1db19`, anterior à implementação E6. Os logs originais foram preservados, e seu ambiente foi arquivado em `reports/environment-e6-original.json`. Isso limita a rastreabilidade daquela execução e não comprova o snapshot exato da E6.

`python scripts/docker-e6.py run --verify` executa preparação, modelagem e estatística em container sem cache de dados montado, roda as cinco suítes e compara as 200 APs produzidas com as publicadas. Grava códigos de saída, tempos e comparação automaticamente. As três novas verificações de fingerprint cobrem modificação de fontes, adulteração após build e estabilidade entre LF/CRLF. O teste de ambiente confere versões exatas e usa o relatório recém-gerado durante a verificação.

Verificação concluída em 03/12/2026: pipeline em 352,8 s, 41/41 testes aprovados (8 preparação, 9 modelagem, 12 estatística, 3 sensibilidade e 9 reprodutibilidade), 200/200 APs iguais em seis casas decimais. O snapshot do ambiente confere com as fontes atuais; commit de origem b039a49 com alterações locais explicitadas.

Evidências atuais: `reports/verificacao-docker-e6.json`, `reports/environment.json` e logs `reports/verificacao-*.txt`. O README registra separadamente a pendência real de cronograma e participação no Git.

A revisão posterior da E5 tornou o t corrigido a análise principal. Os resultados numéricos não mudaram; Friedman/Wilcoxon continuam exploratórios. Isso não remove a dependência do desenho nem transforma a aproximação em prova confirmatória. Não foi aberto o teste para tentar obter significância.


## Sensibilidade à coincidência canônica — E3

Foi executada preparação com uma linha por grupo canônico no desenvolvimento, preservando a atribuição dos grupos nos mesmos 50 folds. São 82.609 linhas originais e 82.553 representantes (56 excessos retirados), com os mesmos 116 positivos. Em cada treino externo, as medianas de idade e dias desde sintomas tiveram diferença máxima zero. Isso verifica a estabilidade dessas duas estatísticas, não a igualdade do encoding, dos classificadores ou da identidade das pessoas.

Reprodução na pasta do grupo:

```text
python -B -m src.evaluation.sensitivity --processed-dir CAMINHO_DO_CACHE_PROCESSADO
python -B tests/test-sensibilidade.py --processed-dir CAMINHO_DO_CACHE_PROCESSADO
```

O caminho é o mesmo cache externo documentado na reprodução E3. Evidências: `reports/sensibilidade-preparacao-e3.json`, `reports/tables/sensibilidade-preparacao-e3.csv` e `reports/testes-sensibilidade-e3.txt` (três testes aprovados). Apenas desenvolvimento; o teste reservado não é aberto. A sensibilidade de preparação E3 não avalia classificadores. Uma linha por coincidência não equivale a uma linha por paciente e não permite prometer ausência de pessoas repetidas.


## Sensibilidade estatística à deduplicação — E5

A análise principal permanece a rodada original. O cenário adicional retira 56 excessos de coincidências canônicas, mantém os 116 positivos e os grupos nos mesmos 50 folds externos; as 200 avaliações são reais, com transformação e busca interna refeitas na E4. Não houve escolha da política de deduplicação pelo p-valor. Ambos os cenários ficam publicados, com logs e identificadores separados.

A análise estatística repete Friedman, pós-testes Wilcoxon–Holm exploratórios e t pareado corrigido–Holm bilateral, com efeitos e ICs simultâneos aproximados de 95% para seis pares. A razão validação/treino é recalculada no cenário deduplicado. A dependência dos folds não desaparece; os resultados permanecem aproximados e relativos a um único dataset retrospectivo.

Para árvore menos logística, após deduplicação: ΔAP = 0.000527143, IC simultâneo aproximado [-0.001459617; 0.002513904], p corrigido–Holm = 0.469139. No cenário original, p = 0.485133. A deduplicação não muda a conclusão de ausência de evidência suficiente de superioridade entre esses dois modelos; não demonstra equivalência, ausência de pessoas repetidas ou benefício clínico.

Reprodução na pasta do grupo:

```text
python -B -m src.evaluation.statistics
python -B -m src.evaluation.statistics --deduplicacao
python -B tests/test-estatistica.py
```

As duas primeiras etapas conferem AP e parâmetros de cada tarefa com seu próprio log científico. O teste adicional rejeita a mistura de métricas deduplicadas com o log da rodada principal.

Evidências do cenário adicional:

- `reports/estatistica-e5-deduplicacao.json`.
- `reports/tables/comparacao-modelos-e5-deduplicacao.csv`.
- `reports/tables/comparacoes-pareadas-e5-deduplicacao.csv`.
- `reports/figures/e5-01-comparacao-ap-deduplicacao.png`.
- `reports/figures/e5-02-matrizes-deduplicacao.png`.
- `reports/figures/e5-03-diferencas-deduplicacao.png`.

Essa sensibilidade atende à verificação prevista na auditoria E2. O limite de identificação de pessoas e a ausência de snapshots na origem não podem ser eliminados por código. Por isso a pergunta e a decisão foram reformuladas para avaliação retrospectiva e planejamento de validação prospectiva, conforme a contingência da proposta; não há promessa de triagem ou priorização clínica.

## 11. Interpretação, subgrupos, padrões de erro e artigo IMRaD — E7

- **Análise de interpretação (`src/evaluation/interpretation.py`):** executada sobre os 50 folds congelados de desenvolvimento (2019–2023), mantendo o holdout temporal de 2024 fechado (`avaliacao_teste: false`).
  - **Importância por permutação (3 permutações/fold em AP):** na Árvore, `dias_sintomas` ($+0{,}001222 \pm 0{,}001125$, 46/50 folds) e `idade_anos` ($+0{,}000878 \pm 0{,}001051$, 44/50 folds) concentram o sinal; na Logística, `idade_anos` ($+0{,}000303$) e `gestacao` ($+0{,}000247$) lideram (`reports/figures/e7-01-importancia.png`).
  - **Desempenho por subgrupos (média das 10 repetições OOF; supressão LGPD $<20$ registros):** sexo, faixa etária e raça/cor (`reports/tables/subgrupos-e7.csv` e `reports/figures/e7-02-subgrupos.png`). A faixa `0–14 anos` concentra 72,7% (Árvore) e 79,7% (Logística) de alertas no limiar 0,5; `Ignorado/Branco` representa 27,1% em raça/cor, e estratos com 0–4 positivos apresentam variância extrema.
  - **Três padrões agregados de erro (`reports/tables/erros-e7.csv`):** (1) falsos positivos concentrados em crianças/jovens (mediana 11,5 e 14,4 anos); (2) falsos negativos atingindo principalmente adultos (mediana 24,0 e 35,2 anos); (3) sub-sinalização em episódios com atributos ausentes/ruidosos ($n=10.020$, taxa de alertas 10,5% vs. 35,3% na Árvore e 2,6% vs. 48,3% na Logística).
- **Artigo IMRaD sem tabelas manuais:** `scripts/gerar-tabelas-artigo.py` gera `tabela-coorte.tex`, `tabela-modelos.tex`, `tabela-estatistica.tex`, `tabela-deduplicacao.tex`, `tabela-subgrupos.tex` e `tabela-erros.tex`, incluídas em `article/artigo.tex` exclusivamente via `\input{}`. Compilado em `article/artigo.pdf` (7 páginas, 10 referências em `article/referencias.bib`).
- **Verificação:** `tests/test-artigo.py` valida estrutura IMRaD, ausência de `\begin{tabular}` manual em `artigo.tex`, integridade das 6 tabelas `.tex` frente ao script gerador, ≥ 8 referências e respeito à supressão LGPD. Os slides em `slides/` permanecem pendentes para inclusão posterior pela equipe.
