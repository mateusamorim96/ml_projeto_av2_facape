# G03 — Classificação retrospectiva de hospitalização registrada por dengue em Pernambuco

> Projeto AV2 de Machine Learning · FACAPE 2026.2  
> Pasta: `grupos/grupo-03-dengue-pernambuco` · **Entrega atual: E7 — Artigo IMRaD, interpretação e subgrupos (slides pendentes)**

## Integrantes

| Nome | Matrícula | Papel principal |
| --- | --- | --- |
| Victor Brito | 25982 | Aquisição/auditoria de dados, pipeline de preparação, modelagem aninhada e análise estatística |
| Henrique Lima | 25796 | Containerização Docker, reprodutibilidade em ambiente limpo, testes de integração e README executivo |
| Ian Gabriel | 26073 | Responsável pela apresentação do projeto e defesa oral (E8) |

Todos os integrantes compreendem e defendem todas as etapas (dados, código, estatística, Docker e limitações).

---

## 1. ODS, meta e problema

- **ODS:** ODS 3 — Saúde e Bem-Estar.
- **Meta:** 3.3 — Combater epidemias e doenças transmissíveis até 2030.
- **Problema:** Investigar, em dados públicos consolidados do SINAN/Dengue referentes a residentes em Pernambuco (2019–2024), se atributos gerais da ficha permitem discriminar retrospectivamente episódios com hospitalização registrada em data estritamente posterior à notificação.
- **Público/beneficiário:** Pesquisadores, equipes técnicas de vigilância epidemiológica e, indiretamente após eventual validação prospectiva independente, pessoas notificadas com dengue em Pernambuco.

Documentação detalhada do raciocínio e da auditoria:
- [Proposta inicial e contingências (E1)](docs/proposta.md)
- [Dicionário e auditoria dos dados (E2)](docs/dicionario-de-dados.md)
- [Decisões técnicas, EDA, E5 e E6](docs/decisoes-tecnicas.md)
- [Protocolo de modelagem aninhada (E4)](docs/protocolo-modelagem.md)
- [Revisão de anti-padrões (E1–E5)](docs/revisao-antipadroes.md)
- [Correções metodológicas e sensibilidade](docs/correcoes-metodologicas.md)

---

## 2. Decisão

> “Se a análise retrospectiva identificar desempenho sustentado acima das referências, a equipe do projeto proporá coleta e validação prospectivas com dados capturados na notificação; sem essa validação, não recomendará priorização clínica.”

Esta formulação aplica a **contingência 4** da proposta: a base pública consolidada do SINAN não possui histórico de versões por episódio que comprove o preenchimento dos atributos antes da internação. Assim, o estudo permanece estritamente retrospectivo e acadêmico.

- **Custo do falso positivo:** em eventual uso futuro com dados prospectivos, aumentaria a carga de avaliação/acompanhamento sobre a equipe de saúde.
- **Custo do falso negativo:** deixaria de sinalizar um episódio que evoluiria para hospitalização; ausência de alerta nunca autoriza negar atendimento.
- **Métrica principal:** **Average Precision (AP)** (`average_precision_score`), adequada ao forte desbalanceamento da classe positiva (0,1404% no desenvolvimento). A acurácia não é critério principal porque um classificador constante que prevê sempre "não hospitalizado" atingiria > 99,8% de acurácia sem identificar nenhum caso positivo.
- **Métricas diagnósticas secundárias:** recall, precisão, F2, matriz de confusão e taxa de alertas em limiar fixo de 0,5 (apenas diagnóstico, sem otimização ou validação clínica).

---

## 3. Dados e licença

- **Fonte:** [Ministério da Saúde — SINAN/Dengue](https://dadosabertos.saude.gov.br/dataset/arboviroses-dengue) (seis recursos anuais nacionais `DENGBR19`–`DENGBR24` + dicionário oficial em PDF).
- **Data de acesso:** 01/12/2026 (URLs, IDs, tamanhos, timestamps UTC e SHA-256 congelados em [configs/dados.json](configs/dados.json)).
- **Licença:** Creative Commons Atribuição (`cc-by`, `isopen=true`), extraída dos metadados estruturados do catálogo ([reports/licenca-fonte.json](reports/licenca-fonte.json)).
- **Volume e critério não-toy:**
  - **208.397** notificações de residentes em Pernambuco (`SG_UF=26`).
  - **91.673** episódios elegíveis pelas regras temporais e de completude (**153 positivos** e **91.520 negativos**; prevalência **0,1669%**).
  - 119 campos originais em 2019 e 121 em 2020–2024 (118 em comum); **5 atributos gerais** na análise principal (idade convertida, sexo, situação gestacional, mês da notificação e dias desde primeiros sintomas).
- **Alvo:** `HOSPITALIZ=1` (`y=1`) vs. `HOSPITALIZ=2` (`y=0`), exigindo encerramento válido e, para positivos, internação estritamente posterior à notificação e até o encerramento. Branco/ignorado nunca vira negativo.
- **Partição temporal congelada (corte 01/01/2024):**

| Partição | Registros | Positivos | Regra |
| --- | ---: | ---: | --- |
| Desenvolvimento | 82.609 | 116 | Notificação e encerramento anteriores a 01/01/2024 |
| Teste reservado (fechado) | 8.830 | 35 | Notificação a partir de 01/01/2024 |
| Purgados de fronteira | 234 | 2 | Notificação anterior ao corte com encerramento posterior |

- **Política de dados e LGPD:** `data/raw/` e `data/processed/` **nunca são versionados** (somente `.gitkeep`). Nenhum microdado ou identificador individual é publicado; os relatórios trazem apenas estatísticas agregadas.

---

## 4. Como reproduzir

### 4.1 Via Docker (ambiente limpo — método recomendado)

Na pasta `grupos/grupo-03-dengue-pernambuco/`, com Python 3.10+ (somente biblioteca padrão no host), Git e Docker Desktop em execução:

```bash
# Constrói a imagem, identifica as fontes e executa com saídas persistentes
python scripts/docker-e6.py run

# Alternativa Compose com os mesmos registros e cache em volumes Docker
python scripts/docker-e6.py compose

# Reprodução completa com testes e comparação das 200 APs publicadas
python scripts/docker-e6.py run --verify
```

O script fornece automaticamente o commit de origem e o estado de alterações locais ao build. Cada execução cria uma pasta nova em `outputs/<data-UTC>-<identificador>/`, ignorada pelo Git, com log, tabelas, figuras, `experiments/runs.csv` e `reports/environment.json`. Essa pasta permanece no computador após a remoção do container. O fluxo direto não monta caches; o Compose reutiliza apenas os caches de dados. Uma pasta nova por execução mantém os logs científicos separados.

O relatório de ambiente inclui `commit` e `provenance`: `git_commit`, `git_dirty`, `source_sha256` e hashes individuais das fontes. Se `git_dirty=true`, o commit identifica a base e o snapshot identifica as alterações efetivamente testadas. A imagem confere esse snapshot durante a execução. Não se deve apresentar uma árvore modificada como reprodução exata de um commit limpo.

Via Makefile, `make docker` executa o mesmo fluxo com build e saída persistente (`PY=python` se necessário).

Para usar Docker diretamente em Bash:

```bash
docker build --build-arg GIT_COMMIT="$(git rev-parse HEAD)" \
  --build-arg GIT_DIRTY="$(test -z "$(git status --porcelain -- .)" && echo false || echo true)" \
  -t grupo-03 .
mkdir -p outputs/manual
docker run --rm --mount "type=bind,source=$(pwd)/outputs/manual,target=/outputs" grupo-03
```

Use uma pasta de saída nova para uma rodada independente. O build básico `docker build -t grupo-03 .` também funciona, mas sem argumentos não consegue descobrir o commit do repositório pai: registra essa ausência e identifica as fontes pelo SHA-256. O wrapper acima é o caminho recomendado para registrar também o Git. O Compose exige os metadados e recebe ambos automaticamente pelo wrapper.

- **Etapas:** download dos 7 recursos oficiais (~418 MB) com SHA-256, auditoria E2, preparação e 5 figuras E3, 200 avaliações aninhadas E4, estatística e 3 figuras E5, ambiente e snapshot E6. O teste temporal permanece fechado.
- **Estimativa histórica:** build inicial ~8 min e pipeline 5 min 39 s no ambiente original; rede e hardware podem alterar esses tempos.
- **Evidência original:** os registros `reports/pipeline-docker-e6.txt` e `reports/testes-docker-e6.txt` documentam a execução relatada por Henrique. O ambiente original está preservado em `reports/environment-e6-original.json`. O hash informado naquela execução era da E5, portanto esses registros não identificam integralmente as fontes da E6.
- **Verificação das correções:** pipeline em 352,8 s (~5 min 53 s), **41/41 testes aprovados** e **200/200 APs iguais em seis casas**. Consulte `reports/verificacao-docker-e6.json`, o ambiente atualizado e os logs `reports/verificacao-*.txt`. São registros gerados pela nova execução; não substituem o histórico por afirmações manuais.

### 4.2 Execução local (Python 3.11) e etapas isoladas

Em um ambiente virtual Python 3.11 fora da pasta do grupo (para manter `data/raw/` limpo para o validador):

```bash
python3.11 -m venv /tmp/g03-venv
source /tmp/g03-venv/bin/activate
pip install -r requirements.txt

# Pipeline completo com cache externo
python -B -m src.pipeline --config configs/base.yaml \
  --raw-dir /tmp/g03-raw --processed-dir /tmp/g03-processed

# Etapas isoladas (opcional)
python -B -m src.pipeline --config configs/base.yaml --etapa preparacao --raw-dir /tmp/g03-raw --processed-dir /tmp/g03-processed
python -B -m src.pipeline --config configs/base.yaml --etapa modelagem --processed-dir /tmp/g03-processed
python -B -m src.pipeline --config configs/base.yaml --etapa estatistica

# Sensibilidade à deduplicação canônica (opcional)
python -B -m src.evaluation.sensitivity --processed-dir /tmp/g03-processed
python -B -m src.evaluation.dedup_modeling --processed-dir /tmp/g03-processed
python -B -m src.evaluation.statistics --deduplicacao
```

### 4.3 Testes e validação oficial da entrega

```bash
# Testes automatizados (na pasta do grupo)
python -B tests/test-preparacao.py --processed-dir /tmp/g03-processed
python -B tests/test-modelagem.py --processed-dir /tmp/g03-processed
python -B tests/test-estatistica.py
python -B tests/test-sensibilidade.py --processed-dir /tmp/g03-processed
python -B tests/test-reprodutibilidade.py

# Validador oficial da disciplina (na raiz do repositório)
python -B scripts/check_entrega.py --grupo grupo-03 --entrega E6 --strict
python -B scripts/check_entrega.py --namespace
```

---

## 5. Resultados principais

Protocolo: validação cruzada repetida 5 × 10 (50 folds externos idênticos entre modelos, agrupados por fingerprint canônico, `SEED=42`), busca interna aninhada em 3 folds, transformações ajustadas exclusivamente em cada treino, sem abrir o teste temporal de 2024.

### 5.1 Comparação no desenvolvimento (coorte original — 82.609 registros, 116 positivos)

| Modelo | Família | AP treino (média) | AP validação (média ± desvio) | ΔAP vs baseline | IC simultâneo 95% vs baseline | p corrigido–Holm vs baseline |
| --- | --- | ---: | ---: | ---: | --- | ---: |
| Árvore de decisão | Árvore | 0,005761 | 0,003310 ± 0,001276 | +0,001905 | [+0,000083; +0,003728] | 0,029830 |
| Regressão logística | Linear | 0,003268 | 0,002797 ± 0,001002 | +0,001392 | [−0,000043; +0,002828] | 0,041416 |
| Naive Bayes gaussiano | Probabilística | 0,002667 | 0,002256 ± 0,000493 | +0,000852 | [+0,000141; +0,001564] | 0,011043 |
| Baseline constante | Referência | 0,001404 | 0,001404 ± 0,000024 | — | — | — |

- **Análise principal (E5):** t pareado bilateral com correção de variância de Nadeau–Bengio (`df=49`), correção múltipla de Holm nos 6 pares e intervalos de confiança simultâneos aproximados de 95% (Bonferroni). Friedman (`p = 3,213e-23`, Kendall `W = 0,7189`) e Wilcoxon–Holm são reportados apenas como análise exploratória por não corrigirem a dependência entre folds repetidos.
- **Árvore vs. Regressão logística:** `ΔAP = +0,000513`, IC simultâneo 95% `[−0,001492; +0,002518]`, `p corrigido–Holm = 0,485133`. **Não há evidência suficiente de superioridade, equivalência ou utilidade clínica** (`model_selected = false`).
- **Carga de alertas no limiar diagnóstico 0,5:** a árvore sinalizou em média 32,26% dos episódios (recall 50,71%, precisão 0,2225%), demonstrando taxa elevada de falsos positivos e reforçando a ausência de suporte para uso assistencial.
- **Sensibilidade à deduplicação canônica (82.553 representantes, 116 positivos):** a maior alteração absoluta de AP média foi `0,000017` (árvore), e o contraste árvore vs. logística permaneceu inconclusivo (`ΔAP = +0,000527`, IC 95% `[−0,001460; +0,002514]`, `p corrigido–Holm = 0,469139`).

Tabelas completas geradas por script:
- [Comparação de modelos (E4)](reports/tables/comparacao-modelos-e4.csv) e [métricas por fold (E4)](reports/tables/metricas-folds-e4.csv)
- [Comparações pareadas, efeitos e ICs (E5)](reports/tables/comparacoes-pareadas-e5.csv) e [ranks médios](reports/tables/ranks-e5.csv)
- [Sensibilidade à deduplicação (E4/E5)](reports/tables/comparacao-deduplicacao-e4.csv) e [pares deduplicados](reports/tables/comparacoes-pareadas-e5-deduplicacao.csv)

### 5.2 Figuras geradas por script

- **EDA (E3, somente desenvolvimento):** [classes](reports/figures/eda-01-classes.png), [volume mensal](reports/figures/eda-02-volume.png), [ausência](reports/figures/eda-03-ausencia.png), [idade](reports/figures/eda-04-idade.png) e [intervalo desde sintomas](reports/figures/eda-05-atraso.png) ([notebook executado](notebooks/01-eda-dengue-pernambuco.ipynb)).
- **Comparação estatística (E5):**

![AP média e desvio](reports/figures/e5-01-comparacao-ap.png)
![Matrizes médias por fold](reports/figures/e5-02-matrizes.png)
![Diferenças e ICs simultâneos](reports/figures/e5-03-diferencas.png)

---

## 6. Limitações

- **Completude do alvo:** 108.936 registros de PE (52,2738%) têm `HOSPITALIZ` em branco ou ignorado; das 6.240 hospitalizações registradas no estado, apenas 153 atendem às regras de evento posterior à notificação e encerramento válido.
- **Validade temporal retrospectiva:** a base consolidada do SINAN não tem histórico de versões que comprove quando os campos foram preenchidos ou corrigidos; sintomas e comorbidades da investigação foram excluídos da análise principal por esse motivo.
- **Ausência de identificador individual:** sem chave de paciente, o agrupamento por fingerprint canônico reduz contaminação de cópias idênticas entre folds, mas não garante que uma mesma pessoa não apareça em episódios distintos.
- **Desempenho absoluto baixo e descalibração:** a AP permanece muito baixa (~0,0033 frente à prevalência de 0,0014), escores com `class_weight=balanced` não são probabilidades calibradas e o limiar 0,5 é apenas diagnóstico.
- **Viés de serviço e subnotificação:** hospitalização registrada reflete também acesso à rede, conduta local e preenchimento da ficha, não apenas gravidade biológica.
- **Dependência entre folds e holdout reservado:** folds de CV repetida são dependentes (tratados de forma aproximada via Nadeau–Bengio); o teste temporal de 2024 permanece fechado nesta entrega (E6) e será avaliado uma única vez após o fechamento final da modelagem/interpretação.

---

## 7. Uso responsável, LGPD e usos inadequados

- **Este modelo não deve ser usado para:**
  - diagnóstico clínico de dengue ou prescrição médica;
  - decisão automatizada de internação, triagem, priorização de fila ou recusa/adiamento de atendimento;
  - ranqueamento ou exposição de indivíduos ou de pequenos subgrupos populacionais identificáveis;
  - alegação de redução de hospitalizações, mortalidade ou transmissão sem ensaio/validação prospectiva independente.
- **Privacidade e LGPD:** uso acadêmico exclusivo da disseminação pública desidentificada do Ministério da Saúde; dados brutos e processados permanecem fora do Git; campos de data/ano de nascimento e identificadores de serviços ficam fora dos atributos; nenhuma tentativa de reidentificação é realizada; contagens mensais entre 1 e 19 são suprimidas na EDA.
- **Equidade e subgrupos:** variáveis como faixa etária, sexo, regional de residência e raça/cor foram preservadas apenas para auditoria agregada de subgrupos (sem inclusão automática de raça/cor ou localização como preditores), evitando células pequenas identificáveis.

### Uso de IA generativa

| Etapa / Parte do trabalho | Ferramenta | Como foi verificado |
| --- | --- | --- |
| E1 — Estruturação e redação da proposta | Codex (OpenAI) | Conferência dos requisitos da disciplina e consulta às fontes oficiais (ONU, SES-PE, SINAN). |
| E2 — Aquisição, auditoria e dicionário | Codex (OpenAI) | Download dos arquivos oficiais, conferência binária de SHA-256, inspeção do PDF oficial e geração de tabelas por script. |
| E3 — Preparação, EDA e testes | Codex (OpenAI) | Execução em dados oficiais, 8 testes de vazamento/partição, inspeção das 5 figuras e execução real do notebook. |
| E4 — Modelagem aninhada e logs | Codex (OpenAI) | Execução real das 200 avaliações externas, 9 testes de modelagem e conferência do log append-only. |
| E5 — Estatística, revisão de anti-padrões e sensibilidade | Codex (OpenAI) | Execução sobre os agregados reais, validação cruzada contra logs, 12 testes estatísticos e 3 de sensibilidade. |
| E6 — Docker, reprodutibilidade, testes e README executivo | Antigravity (Google DeepMind) e Codex (OpenAI) | Build e verificação completa via `python scripts/docker-e6.py run --verify` (352,8 s), 200/200 APs (`max_diff=0.0`), 41/41 testes e `check_entrega.py --entrega E6 --strict`. |
| E7 — Interpretação, análise por subgrupos/erros, gerador de tabelas LaTeX e artigo IMRaD | Antigravity (Google DeepMind) | Execução real de `src/evaluation/interpretation.py` nos 50 folds em Docker, regeneração das 6 tabelas `.tex`, compilação do `article/artigo.pdf` (7 páginas, 10 referências) e testes em `tests/test-artigo.py`. |

A equipe assume integralmente a revisão, as decisões metodológicas e a defesa oral do trabalho.

---

## 8. Estrutura desta pasta

```text
grupo-03-dengue-pernambuco/
├── README.md                    ← este README executivo (E6)
├── Dockerfile                   ← base python:3.11-slim fixada por digest SHA-256 + CMD (E6)
├── docker-compose.yml           ← execução alternativa com volumes de cache externos (E6)
├── Makefile                     ← atalhos setup/pipeline/docker/validar/testar (E6)
├── requirements.txt             ← 12 dependências 100% pinadas com == (E6)
├── .gitignore / .dockerignore   ← bloqueio de dados brutos, processados e temporários
├── configs/
│   ├── base.yaml                ← SEED=42, partição, pré-processamento, CV e grades
│   └── dados.json               ← URLs, tamanhos e hashes SHA-256 oficiais do SINAN
├── data/
│   ├── raw/.gitkeep             ← nunca versionado (download em execução)
│   └── processed/.gitkeep       ← gerado pelo pipeline
├── src/
│   ├── data/                    ← aquisição (adquirir.py), auditoria E2 e carga (prepare.py)
│   ├── features/                ← transformador GeneralFeatures e ColumnTransformer
│   ├── models/                  ← baseline + 3 famílias (logística, árvore, Naive Bayes)
│   ├── evaluation/              ← splits, EDA, modelagem aninhada, estatística e sensibilidade
│   └── pipeline.py              ← ponto de entrada único executado pelo Docker
├── notebooks/
│   └── 01-eda-dengue-pernambuco.ipynb ← EDA executada com 5 visualizações
├── experiments/
│   ├── runs.csv                 ← log append-only principal (200 avaliações)
│   └── runs-deduplicacao.csv    ← log separado da sensibilidade canônica (200 avaliações)
├── reports/
│   ├── environment.json         ← ambiente, commit de origem, alterações locais e snapshot das fontes
│   ├── pipeline-docker-e6.txt   ← evidência de reprodução limpa por terceiro em Docker (E6)
│   ├── testes-docker-e6.txt     ← log dos 38/38 testes executados no container (E6)
│   ├── figures/                 ← figuras geradas por script (EDA + E5 + sensibilidade)
│   └── tables/                  ← tabelas CSV geradas por script
├── tests/                       ← suítes E3, E4, E5, sensibilidade e reprodutibilidade E6
├── scripts/                     ← geração de tabelas E2 e executor real de notebook
├── article/                     ← artigo IMRaD e referências (E7)
├── slides/                      ← apresentação (E7/E8)
└── docs/                        ← proposta, dicionário, decisões, protocolo e revisões
```

**Entrega E7 (artigo concluído; slides pendentes):** [article/artigo.tex](article/artigo.tex) (compilado em [article/artigo.pdf](article/artigo.pdf), 7 páginas, 10 referências em [article/referencias.bib](article/referencias.bib), 6 tabelas geradas por `scripts/gerar-tabelas-artigo.py` e 5 figuras por script), apoiado pela análise de interpretação, subgrupos e erros em [src/evaluation/interpretation.py](src/evaluation/interpretation.py) ([reports/interpretacao-e7.json](reports/interpretacao-e7.json)). Os slides em `slides/` serão acrescentados separadamente antes da defesa (E8).

## 9. Histórico e participação

A participação de Ian Gabriel está definida como responsável pela apresentação do projeto e defesa oral (E8). Essa atividade faz parte da divisão de responsabilidades da equipe e será evidenciada na apresentação. Todos os integrantes continuam responsáveis por compreender o projeto e responder à arguição, conforme os requisitos da disciplina.

No recorte revisado da E6, anterior às correções de reprodutibilidade, há 21 commits na pasta do grupo, entre 01 e 03/12/2026, com autoria de Victor Brito e Henrique Lima. A responsabilidade de Ian pela apresentação não equivale a autoria de commits. O requisito de contribuições no Git distribuídas por quatro semanas e presença de todos os integrantes permanece sem comprovação integral nesse histórico; datas e autorias devem corresponder ao trabalho efetivamente realizado.
