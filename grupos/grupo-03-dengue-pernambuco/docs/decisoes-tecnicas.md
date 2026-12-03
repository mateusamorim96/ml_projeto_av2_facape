# Decisões técnicas — G03

Entrega E4 · Preparação, EDA e modelagem · Configuração em `configs/base.yaml`.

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

A E5 deverá reportar média, desvio, efeito, IC e comparação pareada com tratamento explícito da dependência dos folds. O template recomenda Friedman e pós-teste para três ou mais modelos; a interpretação precisa respeitar o desenho da avaliação.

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

Evidências: [modelagem](../reports/modelagem-e4.json), [tabela comparativa](../reports/tables/comparacao-modelos-e4.csv), [nove testes E4](../reports/testes-modelagem-e4.json) e [oito testes de preparação](../reports/testes-preparacao-e4.json). O log científico contém parâmetros efetivos e o commit usado no treino; os resultados são gerados por script. A E5 tratará incerteza, comparação estatística e relevância prática.


## Sensibilidade à coincidência canônica — E3

Foi executada preparação com uma linha por grupo canônico no desenvolvimento, preservando a atribuição dos grupos nos mesmos 50 folds. São 82.609 linhas originais e 82.553 representantes (56 excessos retirados), com os mesmos 116 positivos. Em cada treino externo, as medianas de idade e dias desde sintomas tiveram diferença máxima zero. Isso verifica a estabilidade dessas duas estatísticas, não a igualdade do encoding, dos classificadores ou da identidade das pessoas.

Reprodução na pasta do grupo:

```text
python -B -m src.evaluation.sensitivity --processed-dir CAMINHO_DO_CACHE_PROCESSADO
python -B tests/test-sensibilidade.py --processed-dir CAMINHO_DO_CACHE_PROCESSADO
```

O caminho é o mesmo cache externo documentado na reprodução E3. Evidências: `reports/sensibilidade-preparacao-e3.json`, `reports/tables/sensibilidade-preparacao-e3.csv` e `reports/testes-sensibilidade-e3.txt` (três testes aprovados). Apenas desenvolvimento; o teste reservado não é aberto. A sensibilidade de preparação E3 não avalia classificadores. Uma linha por coincidência não equivale a uma linha por paciente e não permite prometer ausência de pessoas repetidas.
