# G02 — Previsão de perdas de água em municípios do Nordeste

> Projeto AV2 de Machine Learning · FACAPE 2026.2 · ODS 6, meta 6.4  
> Pasta: `grupos/grupo-02-perdas-agua-ods6` · Entrega atual: **E7** (artigo e
> slides: [`article/artigo.tex`](article/artigo.tex) e
> [`slides/apresentacao-g02.pptx`](slides/apresentacao-g02.pptx))

## Resumo executivo

- **Problema:** as equipes de abastecimento precisam escolher onde fazer
  avaliações técnicas de perdas de água. A pergunta é se os indicadores
  municipais do SINISA de 2023 preveem a perda de 2024 melhor do que
  simplesmente repetir o valor de 2023.
- **Abordagem:** regressão em 1.458 municípios do Nordeste, com baseline de
  persistência e três famílias de modelos (Ridge, Random Forest e KNN). A
  validação usa CV repetida 5×10 aninhada, testes de Friedman, Wilcoxon e t
  corrigido, IC 95% e uma única confirmação em um holdout de 292 municípios.
- **Resultado:** o Random Forest é o melhor modelo e erra **0,58 p.p.** a menos
  que a persistência. O ganho foi confirmado na CV (IC [0,14; 1,01]), mas é
  pequeno: fica abaixo do mínimo relevante de 1 p.p. que o grupo definiu antes
  de ver os resultados. No holdout o ganho teve o mesmo tamanho, mas o IC
  cruzou o zero ([−1,40; +0,19]).
- **Recomendação:** usar o modelo só como **apoio à triagem**, nas UFs presentes
  no treino e com limite de alerta de 30–40%. Repetir o valor de 2023 continua
  sendo uma referência forte e muito mais simples.
- **Reprodução:** `docker build -t grupo-02 . && docker run --rm grupo-02`
  baixa os dados oficiais, confere o SHA-256 e executa o pipeline inteiro em
  menos de 2 minutos (máquina de 32 núcleos).

## Integrantes

| Nome | Matrícula | Papel |
| ---- | --------- | ----- |
| Alan Herculino Siqueira | 25782 | Coordenação e proposta (E1): ODS, pergunta, decisão e riscos |
| Davi Cordeiro Gomes | 25794 | Dados e auditoria (E2); comparação estatística (E5) |
| Henderson Silva | 25883 | EDA e preparação (E3); repositório, Docker e README (E6) |
| Bruno Barros da Silva | 25932 | Modelagem (E4): baseline, três famílias e comparação |

## 1. ODS, meta e problema

- **ODS 6 — Água potável e saneamento. Meta 6.4:** aumentar a eficiência do uso
  da água e enfrentar a escassez hídrica.
- **Problema:** no Nordeste, cerca de 40% da água que entra na rede de
  distribuição se perde antes do consumo (média de 2024 no recorte; a média
  nacional é 33%). As equipes de abastecimento têm pouco tempo e poucos
  recursos para inspeções e precisam priorizar.
- **Pergunta de ML:** com os indicadores municipais do SINISA no ano `t`
  (2023), é possível prever o percentual de perdas em `t+1` (2024) com MAE
  menor que o da persistência (repetir o valor de `t`)?
- **Relevância local:** inclui o semiárido e a bacia do São Francisco, onde fica
  a FACAPE. PE+BA e a RIDE Petrolina–Juazeiro são analisados como subgrupos.
- **Público:** equipes de operação do abastecimento e gestores municipais de
  saneamento. Proposta completa em [`docs/proposta.md`](docs/proposta.md).

## 2. Decisão

> “Se o modelo indicar uma previsão de perdas de água acima de um limite
> previamente definido, a equipe responsável pelo abastecimento poderá priorizar
> uma avaliação técnica do sistema em até 30 dias.”

- **Falso positivo:** avaliar um sistema que não está entre os de maior perda,
  gastando uma visita que poderia ir para outro local.
- **Falso negativo:** atrasar a avaliação de um sistema com perda alta. É o erro
  mais caro para a meta 6.4.
- **Métrica principal:** MAE em pontos percentuais (p.p.), na mesma unidade do
  alvo e fácil de explicar a um gestor. RMSE e R² são secundárias. Acurácia não
  se aplica: o alvo é contínuo.
- **Limite de alerta:** foram avaliados os limites de 30, 40 e 50%. Os
  resultados (seção 5) sustentam **30–40%**: em 50% o modelo perde
  sensibilidade. O limite oficial deve ser validado com quem decide.

## 3. Dados e licença

| Item | Valor |
| ---- | ----- |
| Fonte | SINISA — Sistema Nacional de Informações em Saneamento Básico, módulo Água, **Base Municipal** |
| Instituição | Ministério das Cidades |
| Arquivos | [ZIP referência 2023](https://www.gov.br/cidades/pt-br/acesso-a-informacao/acoes-e-programas/saneamento/sinisa/arquivos/SINISA_Resultados_Ref2023.zip) (preditores) e [ZIP referência 2024](https://www.gov.br/cidades/pt-br/acesso-a-informacao/acoes-e-programas/saneamento/sinisa/resultados-sinisa/SINISA_Resultados_Ref2024.zip) (alvo, versão “Retificação”) |
| Integridade | SHA-256 dos dois XLSX registrado em [`configs/base.yaml`](configs/base.yaml) e [`reports/tables/hashes-dados-brutos.csv`](reports/tables/hashes-dados-brutos.csv); o pipeline para se o arquivo baixado for diferente |
| Acesso | Páginas consultadas em 25–26/11/2026; download conferido de novo em 30/11/2026 (hashes idênticos) |
| Recorte | 1.458 municípios do Nordeste com perda válida (0–100%) nos dois anos; 1.166 de treino e 292 de teste |
| Atributos | 55 indicadores de 2023 (critério “não-toy” de ≥ 40 atributos); 53 preditores após a regra de ≤ 20% de ausentes |
| Alvo | `IAG2013` — perdas totais de água na distribuição (%), ano 2024 |
| Licença | O portal declara [CC BY-ND 3.0](https://creativecommons.org/licenses/by-nd/3.0/) para o conteúdo do site; não foi localizada licença específica das planilhas. Por isso o grupo **não redistribui** os dados: o pipeline baixa os arquivos da fonte oficial |
| LGPD | Dados agregados por município; nenhum dado de pessoa natural. Nomes e códigos de município e prestador não entram como preditores |

Auditoria completa (cobertura, qualidade do alvo, extremos e ressalvas
metodológicas): [`docs/dicionario-de-dados.md`](docs/dicionario-de-dados.md).

## 4. Como reproduzir

### Opção A — Docker (um comando, ambiente limpo)

Requer apenas Docker e acesso à internet (para baixar os dados oficiais, ~39 MB).

```bash
# a partir de grupos/grupo-02-perdas-agua-ods6/
docker build -t grupo-02 --build-arg GIT_COMMIT=$(git rev-parse --short HEAD) .
docker run --rm grupo-02
```

- **Tempo medido:** build de ~40 s na primeira vez (instala as dependências) e
  execução de **~1 min 40 s** (download de ~20 s + pipeline), em uma máquina
  de 32 núcleos (Docker Desktop/WSL2). A etapa `avaliacao` roda os 50 folds em
  paralelo e responde por mais da metade do tempo. Em máquinas com menos
  núcleos, ela fica proporcionalmente mais lenta.
- O `docker run --rm` acima imprime todos os resultados no terminal e descarta
  o container. Para **guardar as saídas** na pasta do grupo, use
  `docker compose run --rm pipeline` ou `make docker-saidas`. Os dois montam
  `data/raw/`, `reports/` e `experiments/`.
- Evidência de reprodução: [`reports/reproducao-docker.txt`](reports/reproducao-docker.txt)
  é o log do `docker run --rm` em ambiente limpo, sem dados locais e sem
  volumes. Todas as tabelas CSV geradas no container (Linux) são idênticas,
  byte a byte, às geradas no Windows. As figuras PNG diferem só na
  renderização das fontes.

### Opção B — Python local (3.11+)

```bash
python -m venv .venv
.venv/Scripts/activate            # Windows (Linux/macOS: source .venv/bin/activate)
python -m pip install -r requirements.txt
python -m src.pipeline --config configs/base.yaml          # pipeline completo
python -m src.pipeline --config configs/base.yaml --etapa avaliacao   # só uma etapa
make eda                          # opcional: reexecuta o notebook de EDA (~30 s)
```

Sem `make` (Windows), o equivalente de `make eda` é:

```bash
python -c "import nbformat; from nbclient import NotebookClient; p='notebooks/01-eda-perdas-agua.ipynb'; nb=nbformat.read(p, 4); NotebookClient(nb, timeout=600, kernel_name='python3', resources={'metadata': {'path': 'notebooks'}}).execute(); nbformat.write(nb, p)"
```

### O que o pipeline executa

| Etapa | O que faz | Saídas |
| ----- | --------- | ------ |
| `download` | Baixa os ZIPs oficiais e extrai os dois XLSX, conferindo o SHA-256. Se os arquivos já estão em `data/raw/`, só confere | `data/raw/` (não versionado) |
| `dados` | Lê 2023 e 2024, pareia por código IBGE e aplica o recorte | `data/processed/base-nordeste.csv` |
| `features` | Split 80/20 estratificado **antes** de qualquer `fit`; preparação ajustada só no treino | `data/processed/`, `reports/tables/preparacao-*.csv` |
| `modelos` | Baseline e três famílias com busca em grade (comparação preliminar da E4) | `comparacao-modelos-preliminar.csv`, `experiments/runs.csv` |
| `avaliacao` | CV 5×10 aninhada, Friedman, Wilcoxon/Holm, t de Nadeau–Bengio, IC, subgrupos e importância | `cv-repetida-*.csv`, `teste-*.csv`, `figura-e5-*.png` |
| `final` | Confirmação **única** do campeão no holdout de teste | `holdout-*.csv`, `figura-e6-01-holdout.png` |
| `artigo` | Formata as tabelas e os números do artigo, só a partir de `reports/tables/` e `reports/figures/` (não ajusta nada) | `reports/tables/artigo-*.tex` |

### Artigo e slides (E7)

- **Artigo:** [`article/artigo.tex`](article/artigo.tex) (IMRaD, 8 páginas, 20
  referências em [`referencias.bib`](article/referencias.bib)). Nenhum número
  é digitado no texto: cada número é um comando LaTeX definido em
  `reports/tables/artigo-numeros.tex`, e as seis tabelas entram por `\input{}`
  dos `.tex` gerados pela etapa `artigo`. As figuras são as do pipeline.
- **Compilar:** `make pdf`, que usa o `latexmk` local ou, se não houver, a
  imagem Docker `texlive/texlive`. Sem `make`:
  `cd article && latexmk -pdf artigo.tex`. O PDF compilado fica em
  [`article/artigo.pdf`](article/artigo.pdf).
- **Slides:** [`slides/apresentacao-g02.pptx`](slides/apresentacao-g02.pptx)
  (cópia em PDF: [`slides/apresentacao-g02.pdf`](slides/apresentacao-g02.pdf)),
  12 slides no roteiro ODS/decisão → dados → método → resultados com IC →
  interpretação → limitações → demo do `docker run` → próximos passos.
- Para regenerar só as tabelas e os números do artigo, sem rodar os modelos de novo:
  `python -m src.pipeline --etapa artigo` (≈ 3 s).

**Reprodutibilidade:** a semente 42 (`configs/base.yaml → project.seed`) é
propagada para `random`, `numpy`, `PYTHONHASHSEED` e o `random_state` dos
splits, da CV, do Random Forest, da importância por permutação e do bootstrap.
As dependências estão fixadas com `==` em [`requirements.txt`](requirements.txt),
e a imagem base está fixada por digest. Cada execução grava
[`reports/environment.json`](reports/environment.json) com o commit, a versão
do Python, a plataforma e as versões dos pacotes, e acrescenta linhas a
[`experiments/runs.csv`](experiments/runs.csv).

## 5. Resultados principais

Todos os números abaixo são lidos das tabelas em `reports/tables/`, geradas
pelo pipeline. Nenhum foi digitado à mão.

**Validação cruzada repetida 5×10 aninhada no treino** (1.166 municípios;
[`cv-repetida-resumo.csv`](reports/tables/cv-repetida-resumo.csv)):

| Modelo | MAE (p.p.) média ± desvio | IC 95% corrigido | RMSE (p.p.) |
|---|---|---|---|
| **Random Forest** | **7,45 ± 0,62** | [6,80; 8,10] | 11,98 |
| Persistência (baseline) | 8,03 ± 0,81 | [7,18; 8,87] | 13,37 |
| Ridge | 8,29 ± 0,62 | [7,64; 8,93] | 12,51 |
| KNN | 9,42 ± 0,68 | [8,71; 10,13] | 13,35 |

- **Friedman:** χ²(3) = 130,6, p ≈ 4 × 10⁻²⁸ (W de Kendall = 0,87).
- **Random Forest × persistência:** ganho de 0,58 p.p. [0,14; 1,01], p (Holm)
  = 0,021 no t corrigido. O RF vence em 46 dos 50 folds. A diferença é real,
  mas a relevância prática é incerta, porque o IC cruza o mínimo de 1 p.p.
- Ridge não se distingue da persistência no teste corrigido; KNN é o pior em
  todas as análises.

**Confirmação única no holdout** (292 municípios nunca usados antes;
[`holdout-metricas.csv`](reports/tables/holdout-metricas.csv)):

| Modelo | MAE (p.p.) [IC 95% bootstrap] | RMSE (p.p.) | R² |
|---|---|---|---|
| **Random Forest** | **8,46** [7,26; 9,75] | 13,70 | 0,52 |
| Persistência | 9,04 [7,71; 10,51] | 15,38 | 0,40 |
| Diferença | −0,58 [−1,40; +0,19] | | |

O ganho no teste tem o mesmo tamanho do medido na CV, mas o holdout sozinho
não tem poder para confirmá-lo (o IC cruza o zero).

**Na decisão de alerta** (holdout, [`holdout-alerta-limites.csv`](reports/tables/holdout-alerta-limites.csv)):

| Limite | Municípios acima | Não alertados: persistência → RF | Alarmes falsos: persistência → RF |
|---|---|---|---|
| 30% | 184 | 32 → **21** | 27 → 31 |
| 40% | 123 | 21 → **17** | 21 → 24 |
| 50% | 86 | 23 → **29** (pior) | 11 → 15 |

![Holdout: MAE com IC e previsto × observado](reports/figures/figura-e6-01-holdout.png)

**O que mais pesa na previsão** (importância por permutação;
[`importancia-atributos.csv`](reports/tables/importancia-atributos.csv)): a
perda de 2023 domina (embaralhá-la aumenta o MAE em 6,3 p.p.). Em seguida vêm
as perdas por ligação (`IAG2015`, +1,5), os dias de faturamento a receber
(`IFA1005`, +0,7) e o consumo em relação ao volume disponibilizado
(`IAG2010`, +0,5).

**Onde o modelo erra** ([`holdout-maiores-erros.csv`](reports/tables/holdout-maiores-erros.csv)):
os três maiores erros (Santo André/PB 11% → 100%, Riacho dos Cavalos/PB
0% → 100% e Dom Pedro/MA 80% → 7%) são saltos de um ano para o outro que
nenhum indicador de 2023 antecipa. Nesses casos a persistência erra o mesmo, e
é provável que sejam erros de preenchimento. Em 6 dos 10 maiores erros o RF
erra mais que a persistência, porque puxa as previsões para a média. Análise
completa em [`docs/decisoes-tecnicas.md`](docs/decisoes-tecnicas.md), seções 3.5 e 3.6.

## 6. Limitações

- **Uma única transição anual (2023 → 2024).** Nada aqui mede o desempenho em
  2025 ou depois. Além disso, os critérios de não cálculo do alvo diferem entre
  os anos, então a série não é plenamente comparável.
- **Ganho pequeno e frágil:** 0,58 p.p. sobre repetir o ano anterior, abaixo do
  mínimo relevante. No holdout, o IC cruza o zero.
- **Não generaliza para UF não vista:** quando uma UF inteira fica fora do
  ajuste, o RF erra **mais** que a persistência (9,37 contra 8,03 p.p.;
  [`sensibilidade-cv-por-uf.csv`](reports/tables/sensibilidade-cv-por-uf.csv)).
  O modelo aprende o padrão do prestador estadual a partir dos vizinhos.
- **Desempenho desigual entre subgrupos:** no holdout o RF é pior que a
  persistência no RN (+2,8 p.p.). Em PE+BA o RF foi melhor no holdout
  (−1,4 p.p.) mas não na CV, um resultado instável. O Piauí tem só 17
  municípios na base (cobertura de 9,4%) e a RIDE Petrolina–Juazeiro tem 8.
- **Dados autodeclarados pelos prestadores:** há valores implausíveis (perda de
  0% ou 100%) e saltos de mais de 30 p.p. em 65 municípios. A winsorização
  limita o efeito nos preditores, mas não corrige o alvo.
- **Licença das planilhas não confirmada:** os dados não são redistribuídos.
- O modelo usa indicadores agregados por município e **não identifica a causa**
  das perdas nem o trecho da rede.

## 7. Uso responsável e usos inadequados

**Este modelo não deve ser usado para:**

- decidir automaticamente investimentos, intervenções ou cortes;
- penalizar, ranquear ou comparar publicamente municípios ou prestadores;
- servir de diagnóstico da rede ou substituir medição e inspeção local;
- prever municípios do **Piauí**, de UFs fora do Nordeste ou de prestadores
  ausentes do treino;
- prever anos diferentes de 2024 sem nova validação;
- interpretar a importância dos atributos como causa das perdas.

**Uso adequado:** gerar uma lista de prioridade para avaliação técnica, revisada
por uma pessoa, em municípios de UFs presentes no treino. Municípios com
variação informada acima de 30 p.p. entre os anos devem ter o dado conferido
antes de qualquer previsão.

**Ética e subgrupos:** o modelo não afeta pessoas individualmente, mas pode
desviar recursos entre municípios. Por isso o erro é reportado por UF, PE+BA e
RIDE em [`erro-subgrupos.csv`](reports/tables/erro-subgrupos.csv) (CV) e
[`holdout-subgrupos.csv`](reports/tables/holdout-subgrupos.csv) (teste). Onde o
modelo é pior que a persistência (RN, PI, UF não vista), a recomendação é usar
a persistência.

## 8. Uso de IA generativa

| Entrega | Parte | Ferramenta | Como foi verificado |
| ------- | ----- | ---------- | ------------------- |
| E1–E2 | Organização e redação dos documentos iniciais | Assistente de IA | Decisões revisadas pelo grupo; fontes e números conferidos com os arquivos oficiais |
| E3 | Código de carga e preparação, notebook de EDA, rascunho das justificativas | Claude | Pipeline executado do zero; auditoria da E2 reexecutada e reproduzida; hashes conferidos |
| E5 | `src/evaluation/`, seção 3 de `docs/decisoes-tecnicas.md` | Claude | Funções estatísticas testadas com dados sintéticos; duas execuções idênticas; números conferidos com as tabelas |
| E6 | `src/data/baixar.py`, `src/evaluation/holdout.py`, Dockerfile/compose/Makefile, seções 3.5–3.6 de `docs/decisoes-tecnicas.md` e este README | Claude | Download conferido pelo SHA-256 da E2; pipeline completo executado no Windows e no container Linux com tabelas idênticas às da E5; afirmações sobre o holdout conferidas com as tabelas (uma afirmação errada foi corrigida na revisão) |
| E7 | `src/evaluation/artigo.py`, texto de `article/artigo.tex` e `referencias.bib` | Claude | Números do texto e das tabelas gerados das tabelas do pipeline (nenhum digitado); artigo compilado sem avisos no TeX Live; os dados bibliográficos das referências devem ser conferidos pelo grupo; pipeline completo executado de novo no container |

O grupo é responsável por revisar as decisões metodológicas, em especial o
mínimo relevante de 1 p.p. e o limite de alerta.

## 9. Estrutura do repositório

```text
grupo-02-perdas-agua-ods6/
├── README.md                  # este documento
├── Dockerfile                 # python:3.11-slim fixado por digest; CMD = pipeline
├── docker-compose.yml         # alternativa que grava as saídas no host
├── Makefile                   # setup, pipeline, docker, docker-saidas, validar
├── requirements.txt           # todas as versões com ==
├── configs/base.yaml          # seed, caminhos, URLs + SHA-256, grades, testes
├── data/
│   ├── raw/                   # XLSX baixados (não versionados)
│   └── processed/             # base pareada, treino e teste (não versionados)
├── src/
│   ├── data/                  # baixar.py (E6), auditoria_sinisa.py (E2), carregar.py (E3)
│   ├── features/              # preparacao.py: split e preparação sem vazamento (E3)
│   ├── models/                # modelagem.py: baseline e três famílias (E4)
│   ├── evaluation/            # avaliacao.py, estatistica.py, figuras.py (E5), holdout.py (E6)
│   └── pipeline.py            # ponto de entrada (o que o Docker executa)
├── notebooks/01-eda-perdas-agua.ipynb   # EDA com 6 visualizações (E3)
├── experiments/runs.csv       # log append-only das execuções
├── reports/
│   ├── tables/                # todas as tabelas, geradas por script
│   ├── figures/               # figuras de EDA, E5 e E6
│   ├── environment.json       # versões, plataforma e commit da última execução
│   └── reproducao-docker.txt  # log do docker run em ambiente limpo
├── article/                   # artigo.tex (IMRaD), referencias.bib e artigo.pdf (E7)
├── slides/                    # apresentacao-g02.pptx e .pdf (E7)
└── docs/
    ├── proposta.md            # E1: ODS, pergunta, decisão e riscos
    ├── dicionario-de-dados.md # E2: fonte, licença, variáveis e qualidade
    └── decisoes-tecnicas.md   # E3–E6: preparação, protocolo, testes, holdout e erros
```

Validação da estrutura (a partir da raiz do repositório):
`python scripts/check_entrega.py --grupo grupo-02 --entrega E7`.
