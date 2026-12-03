# G03 — Triagem de risco de hospitalização por dengue em Pernambuco

Projeto AV2 de Machine Learning · FACAPE 2026.2 · **Entrega atual: E5 — Comparação estatística**.

## Integrantes

| Nome | Matrícula | Papel |
| --- | --- | --- |
| Victor Brito | 25982 | Distribuição de responsabilidades a definir pela equipe |
| Henrique Lima | 25796 | Distribuição de responsabilidades a definir pela equipe |
| Ian Gabriel | Ainda não informada | Distribuição de responsabilidades a definir pela equipe |

Todos os integrantes deverão compreender e defender todas as etapas.

## ODS, meta e problema

**ODS 3 — Saúde e Bem-Estar; meta 3.3 — combate às epidemias e doenças transmissíveis.** O projeto investigará hospitalização subsequente à notificação de dengue entre residentes em Pernambuco.

A [proposta](docs/proposta.md) apresenta a pergunta, a decisão e os riscos. A [auditoria E2 e o dicionário](docs/dicionario-de-dados.md) documentam as restrições encontradas nos dados reais.

## Decisão

> “Se o modelo indicar risco de hospitalização acima de um limiar previamente definido na validação, a equipe de saúde poderá priorizar o caso para avaliação clínica e acompanhamento, conforme os protocolos vigentes.”

Falsos positivos podem aumentar a carga de acompanhamento; falsos negativos podem deixar de sinalizar casos posteriormente hospitalizados. O limiar será escolhido no desenvolvimento. Existem modelos avaliados retrospectivamente na E4; ainda não existe limiar clínico validado.

## Dados e licença

Fonte: [Ministério da Saúde — SINAN/Dengue](https://dadosabertos.saude.gov.br/dataset/arboviroses-dengue). Foram baixados e auditados seis recursos anuais nacionais, **2019–2024**, filtrando a UF de residência `SG_UF=26`.

- **208.397** notificações de residentes em Pernambuco.
- **91.673** registros elegíveis pelas regras temporais e de completude, com **153 positivos** e **91.520 negativos**.
- Prevalência elegível: **0,1669%**.
- 119 campos originais em 2019 e 121 nos demais anos; 118 nomes em comum.
- Cinco atributos previstos na análise principal: idade convertida, sexo, situação gestacional, mês de notificação e dias desde os primeiros sintomas.
- **Licença:** Creative Commons Atribuição (`cc-by`) nos metadados específicos do conjunto. Evidência em [reports/licenca-fonte.json](reports/licenca-fonte.json).
- **Data de acesso:** 01/12/2026. URLs, IDs, tamanhos, datas e hashes dos sete recursos, incluindo o dicionário oficial: [configs/dados.json](configs/dados.json).

**Alvo:** `HOSPITALIZ=1` versus `2`, com internação estritamente posterior à notificação para os positivos e coerente com o encerramento. Branco/ignorado não vira negativo. A coorte exige encerramento válido. A população inclui episódios notificados, sem seleção pela confirmação final da doença.

Os brutos ficam em cache externo, fora do Git; os relatórios contêm estatísticas agregadas. Não são publicados microdados de pacientes. Data/ano de nascimento e identificadores de serviços são excluídos do modelo.

## Preparação e EDA — E3

O [notebook executado](notebooks/01-eda-dengue-pernambuco.ipynb) contém cinco visualizações recalculadas em kernel real, cada uma com conclusão para modelagem. O [registro técnico](docs/decisoes-tecnicas.md) documenta as decisões e suas limitações.

| Partição | Registros | Positivos |
| --- | --- | --- |
| Desenvolvimento, com notificação e desfecho conhecidos antes de 2024 | 82.609 | 116 |
| Teste reservado, notificações a partir de 01/01/2024 | 8.830 | 35 |
| Purgados por encerramento posterior à fronteira | 234 | 2 |

A EDA usa somente o desenvolvimento. Mediana, escala e encoding são ajustados depois da separação externa; na E4, um Pipeline novo é ajustado dentro de cada treino interno e externo de CV. Foram congelados **50 folds externos da comparação aninhada**, por cinco divisões e dez repetições sobre grupos canônicos, sem separar cópias idênticas entre treino e validação.

O desbalanceamento no desenvolvimento é **0,1404% de positivos**. A situação gestacional tem **11,06% de ausência efetiva**, a mediana de idade válida é **26 anos** e **1.003 intervalos desde sintomas** são tratados como desconhecidos pela regra de qualidade de 0–60 dias. O pico de volume mensal elegível foi de 6.370 registros em maio de 2019; isso não estima incidência populacional.

### Como reproduzir a E3

Na pasta do grupo, com Python 3.11 ou superior. Para manter o ambiente e os dados fora da varredura local do validador:

~~~powershell
python -m venv "$env:TEMP/facape-dengue-venv"
$pyG03 = Join-Path $env:TEMP 'facape-dengue-venv/Scripts/python.exe'
& $pyG03 -m pip install -r requirements.txt
$dadosG03 = Join-Path $env:TEMP 'codex-g03-e2/raw'
$processadosG03 = Join-Path $env:TEMP 'codex-g03-e3/processed-v2'
& $pyG03 -B -m src.pipeline --config configs/base.yaml --etapa preparacao --raw-dir $dadosG03 --processed-dir $processadosG03
& $pyG03 -B tests/test-preparacao.py --processed-dir $processadosG03 --json reports/testes-e3.json
& $pyG03 -B scripts/executar-notebook.py --processed-dir $processadosG03
~~~

Em Linux, use o executável `bin/python` do ambiente e diretórios externos equivalentes. Sem os argumentos de diretório, o pipeline usa os caminhos de `configs/base.yaml`. O primeiro processamento lê os seis ZIPs em fluxo; execuções seguintes conferem os hashes e reutilizam a cache compatível. Fonte revisada interrompe a verificação de hashes; CSV processado alterado é reconstruído a partir dos brutos verificados; manifesto de partições divergente provoca erro.

**Saídas:** CSVs e matrizes processadas no cache externo; tabelas agregadas em `reports/tables/`; cinco figuras em `reports/figures/`; notebook com outputs reais em `notebooks/`. O arquivo `desenvolvimento-transformado.npy` é uma demonstração de preparação e não deve ser reutilizado como matriz pré-ajustada na CV da E4.

**Evidências:** [preparação](reports/preparacao-e3.json), [oito testes](reports/testes-e3.json), [execução do notebook](reports/notebook-e3.json) e [log](reports/pipeline-e3.txt). Essas evidências pertencem à preparação da E3; os resultados posteriores de modelagem estão na seção E4. Nenhuma métrica de desempenho no teste foi calculada.

Na raiz do repositório:

~~~sh
python -B scripts/check_entrega.py --grupo grupo-03 --entrega E3
python -B scripts/check_entrega.py --namespace
~~~

## Modelagem — E4

Foram comparados baseline constante, regressão logística, árvore de decisão e Naive Bayes gaussiano nos **mesmos 50 folds externos** congelados na E3. Os três modelos ajustáveis usam busca aninhada em três folds internos por treino externo. Há **200 avaliações externas reais**, registradas com parâmetros, semente, métricas e commit em [experiments/runs.csv](experiments/runs.csv).

| Modelo | AP de treino (média) | AP de validação (média ± desvio) |
| --- | --- | --- |
| Árvore de decisão | 0.005761 | 0.003310 ± 0.001276 |
| Regressão logística | 0.003268 | 0.002797 ± 0.001002 |
| Naive Bayes gaussiano | 0.002667 | 0.002256 ± 0.000493 |
| Baseline constante | 0.001404 | 0.001404 ± 0.000024 |

AP é Average Precision, em escala 0–1; não é a área trapezoidal sob a curva PR. O desvio é amostral entre os 50 folds dependentes; não constitui intervalo de confiança. A ordem das médias é preliminar, sem alegação de superioridade estatística ou utilidade clínica. Mesmo o maior AP continua baixo em termos absolutos.

A preparação é ajustada exclusivamente em cada treino interno/externo. Cada candidato usa um classificador novo; as matrizes de preparação só são compartilhadas no mesmo fold. Pesos balanceados são aprendidos no treino da logística e da árvore. Não há SMOTE nem seleção pelos rótulos da validação externa.

Recall, precisão, F2 e proporção de alertas são diagnósticos em limiar fixo **0,5**, sem otimização ou validação clínica. Nesse limiar, a árvore sinalizou em média 32,26% dos registros de validação, com recall de 50,71% e precisão de apenas 0,2225%. Esses valores descrevem carga elevada de alertas e muitos falsos positivos na coorte selecionada; não sustentam aplicação assistencial. Os escores não devem ser interpretados como probabilidades clínicas calibradas. O teste temporal de 2024 permanece reservado, sem avaliação de classificadores na E4.

Protocolo, grades, escolha por AP e limitações: [docs/protocolo-modelagem.md](docs/protocolo-modelagem.md). Evidências: [relatório da rodada](reports/modelagem-e4.json), [tabela comparativa](reports/tables/comparacao-modelos-e4.csv), [métricas por fold](reports/tables/metricas-folds-e4.csv), [busca interna](reports/tables/busca-interna-e4.csv), [frequência de parâmetros](reports/tables/hiperparametros-e4.csv) e [log](reports/pipeline-e4.txt).

### Como reproduzir a E4

Após instalar `requirements.txt` e preparar o cache externo com os comandos acima, executar na pasta do grupo:

~~~powershell
& $pyG03 -B -m src.pipeline --config configs/base.yaml --etapa modelagem --processed-dir $processadosG03
& $pyG03 -B tests/test-modelagem.py --processed-dir $processadosG03 --json reports/testes-modelagem-e4.json
& $pyG03 -B tests/test-preparacao.py --processed-dir $processadosG03 --json reports/testes-preparacao-e4.json
~~~

O comando sem `--etapa` executa preparação, modelagem e, na configuração E5, estatística. Para executar somente a preparação e a EDA, usar `--etapa preparacao`. O cache deve estar fora do repositório, como na E3. As configurações E4/E5 habilitam o treino e proíbem avaliação de teste.

Checkpoints externos permitem retomar tarefas interrompidas sem duplicar linhas no log. A assinatura vincula fontes, dados, folds e configuração. Para repetir todos os ajustes como nova rodada, acrescentar `--novo-experimento`; isso preserva o histórico e acrescenta outra rodada ao CSV. Uma retomada não é uma reprodução independente. A rodada registrada levou aproximadamente 2.6 minutos de modelagem nesta máquina; o tempo depende do ambiente e do cache.

**Verificação:** nove testes de modelagem e oito testes de preparação passaram: [E4](reports/testes-modelagem-e4.json) e [regressão da E3](reports/testes-preparacao-e4.json). O teste de isolamento bloqueia o acesso aos arquivos de teste reservado no carregador de modelagem; outros testes verificam grupos, imputação por treino, referência constante, seleção sem rótulos externos, checkpoints e log append-only.

Na raiz do repositório:

~~~sh
python -B scripts/check_entrega.py --grupo grupo-03 --entrega E4
python -B scripts/check_entrega.py --namespace
~~~

## Como reproduzir a auditoria E2

Na pasta do grupo, com Python 3.11 ou superior. Os scripts de aquisição e auditoria usam apenas a biblioteca padrão.

```powershell
$dadosG03 = Join-Path $env:TEMP 'codex-g03-e2/raw'
python -B src/data/adquirir.py --raw-dir $dadosG03
python -B src/data/auditar-dados.py --raw-dir $dadosG03 --source-config configs/dados.json --output-dir reports
python -B scripts/gerar-tabelas-e2.py --report reports/audit.json --output-dir reports/tables
```

Para conferir somente o cache existente, acrescentar `--verify-only` ao downloader. Download inicial: aproximadamente 418 MB; a auditoria lê os CSVs compactados em fluxo e leva poucos minutos nesta máquina. SHA-256 divergente interrompe a execução para investigação de revisão do provedor.

Evidência da rodada executada: [reports/auditoria-dados.json](reports/auditoria-dados.json), com hash do auditor e hashes dos dados. Para regenerar somente as tabelas já auditadas:

```sh
python -B scripts/gerar-tabelas-e2.py --report reports/auditoria-dados.json --output-dir reports/tables
```

Na raiz do repositório, verificar a entrega:

```sh
python -B scripts/check_entrega.py --grupo grupo-03 --entrega E2
python -B scripts/check_entrega.py --namespace
```

O pipeline executa preparação, EDA e modelagem da E4. A validação de Docker pertence à E6. O cache fica fora do repositório para que o validador oficial não encontre dados locais em sua varredura de `data/raw/`.

## Resultados da auditoria e métricas planejadas

- [Resumo por ano](reports/tables/resumo-dados.csv).
- [Fluxo exclusivo de inclusão/exclusão](reports/tables/fluxo-coorte.csv).
- [Variáveis por ano, no recorte PE e na coorte elegível](reports/tables/dicionario-variaveis.csv).

Os resultados de desenvolvimento estão na seção E4. A métrica principal é **Average Precision (AP)**; recall, precisão, F2 e carga de alertas são diagnósticos no limiar fixo de 0,5, ainda sem escolha de limiar operacional.

## Limitações e uso responsável

**108.936 registros (52,2738%)** têm hospitalização branca ou ignorada. Das 6.240 hospitalizações registradas, somente 153 atendem às regras de evento futuro e demais filtros. A coorte selecionada não representa todas as hospitalizações ou todas as pessoas com dengue em Pernambuco.

A ampliação de 2022–2024 para 2019–2024 ocorreu devido aos poucos eventos posteriores à notificação, conforme contingência prevista na E1. O esquema de 2019 contém data de nascimento; os posteriores, ano de nascimento. Os campos divergentes não serão usados em X.

Sintomas e comorbidades foram excluídos da análise principal por falta de histórico que comprove quando foram preenchidos. Mesmo com atributos gerais, a avaliação é retrospectiva sob hipótese de disponibilidade; não comprova triagem em tempo real. Há 114 excessos de linhas idênticas no recorte PE, sendo 35 na coorte, sem identificador que permita concluir se são as mesmas pessoas. A E3 agrupou cópias canônicas nos folds; a E4 mantém esse agrupamento na busca interna. Isso não identifica todas as repetições de uma pessoa.

Hospitalização registrada depende também de acesso aos serviços, práticas assistenciais e completude. Não usar para diagnóstico, prescrição, internação automática ou recusa de atendimento. Evitar exposição de pessoas ou de pequenos subgrupos identificáveis. Não alegar redução de óbitos, internações ou transmissão sem evidência própria.

## Estrutura e próximas entregas

`src/data/`: aquisição e auditoria; `configs/dados.json`: fontes congeladas; `reports/`: evidência agregada; `docs/`: proposta e dicionário. `src/features/` implementa os atributos e o pré-processador; `src/evaluation/` contém partições e EDA; `notebooks/` contém a análise executada. `src/models/` contém as quatro referências; `src/evaluation/modeling.py` executa a comparação aninhada. Artigo e slides permanecem para etapas posteriores.

Próxima etapa: E5 — comparação estatística, intervalos de confiança, análise de efeito prático e figuras, respeitando a dependência dos folds e preservando o teste até congelar as decisões.

## Uso de IA

| Parte do trabalho | Ferramenta | Como foi verificado |
| --- | --- | --- |
| Apoio à estruturação e redação da proposta e do README, a partir do tema e recorte definidos pelo autor | Codex (OpenAI) | Conferência dos requisitos e consulta à documentação oficial. |
| Apoio à aquisição, programação da auditoria e documentação da E2 | Codex (OpenAI) | Leitura dos arquivos oficiais, conferência de SHA-256, inspeção do dicionário e geração de tabelas por script. |
| Apoio à programação da preparação, EDA e verificações E3 | Codex (OpenAI) | Execução com dados oficiais, testes de separação e imputação, inspeção das cinco figuras e execução real do notebook. |
| Apoio à implementação e documentação da modelagem E4 | Codex (OpenAI) | Execução das 200 avaliações em dados oficiais, nove testes de modelagem, oito de preparação e conferência das tabelas e do validador. |
| Apoio à interpretação dos requisitos e preparação do repositório | Codex (OpenAI) | Script oficial de criação do grupo, validador do professor, revisão de escopo e hook. |

A equipe é responsável pela revisão final, pelas decisões e pela defesa do conteúdo.

Os hashes dos fontes são calculados em UTF-8 com finais de linha normalizados em LF, para permitir conferência entre Windows e Linux. Os hashes dos dados brutos continuam binários, sem normalização. O notebook é salvo em LF antes de calcular seu hash.


## Comparação estatística — E5

A comparação mantém os mesmos 50 folds externos da E4 (5 × 10). A análise principal usa t pareado bilateral com variância corrigida de Nadeau–Bengio, Holm nos seis pares e ICs simultâneos aproximados. Friedman e Wilcoxon são análises exploratórias exigidas pelo roteiro: não corrigem a dependência dos folds e não sustentam sozinhos uma declaração de superioridade.

A árvore tem a maior média, mas árvore − logística apresenta ΔAP = 0,000512904, IC simultâneo 95% [−0,001492041; 0,002517850] e p corrigido–Holm = 0,485133. Não há evidência suficiente de superioridade nem demonstração de equivalência ou utilidade clínica. A AP permanece baixa e a carga de alertas é elevada no limiar diagnóstico.

[Protocolo, tabela de decisão e discussão](docs/decisoes-tecnicas.md#9-comparação-estatística--e5), [resultados completos](reports/estatistica-e5.json) e [comparações pareadas](reports/tables/comparacoes-pareadas-e5.csv).

Reprodução na pasta do grupo, com o ambiente de requirements.txt:

```text
python -B -m src.pipeline --config configs/base.yaml --etapa estatistica
python -B tests/test-estatistica.py
```

Essa etapa confere os agregados publicados da E4 contra o log científico; o teste temporal continua reservado. Três figuras geradas por script:

![AP média e desvio](reports/figures/e5-01-comparacao-ap.png)
![Matrizes médias por fold](reports/figures/e5-02-matrizes.png)
![Diferenças e ICs simultâneos](reports/figures/e5-03-diferencas.png)

Uso de IA na E5: Codex (OpenAI) apoiou implementação, análise e documentação; verificação por execução sobre os agregados reais da E4, testes de pareamento e multiplicidade e validador oficial.

Verificação E5: dez testes estatísticos, nove de modelagem e oito de preparação aprovados. Evidências em `reports/testes-estatistica-e5.txt`, `reports/testes-modelagem-e5.json` e `reports/testes-preparacao-e5.json`. O validador E5 retornou APROVADO (`reports/validacao-e5.txt`), com o aviso já existente sobre digest do Docker.

[Revisão de anti-padrões por entrega](docs/revisao-antipadroes.md): achados, correções, evidências e requisitos ainda futuros.
