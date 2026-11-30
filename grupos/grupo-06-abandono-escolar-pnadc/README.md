# G06 — Dá para prever o motivo do abandono escolar pelo perfil do jovem?

> Projeto AV2 de Machine Learning · FACAPE 2026.2 · Prof. Mateus Silva
> Pasta: `grupos/grupo-06-abandono-escolar-pnadc` · Entrega atual: E1

## Integrantes

| Nome | Matrícula | Papel |
| ---- | --------- | ----- |
| Ryann Carlos Silva Sousa | 25377 | dados, pipeline e Docker |
| Guilherme Dias de Oliveira | 25502 | pré-processamento e modelagem |
| Daniel Oliveira Damaceno | 25527 | avaliação e testes estatísticos |

Artigo e slides: responsabilidade compartilhada pelos três integrantes.

---

## 1. ODS, meta e problema

- **ODS:** 4 — Educação de qualidade.
- **Meta:** 4.1 — “Até 2030, garantir que todas as meninas e meninos completem o
  ensino primário e secundário livre, equitativo e de qualidade, que conduza a
  resultados de aprendizagem relevantes e eficazes” (ONU). No Brasil: concluir o
  ensino fundamental e médio. A análise por subgrupo dialoga com a meta 4.5
  (eliminar disparidades de gênero e garantir acesso igual aos mais vulneráveis).
  Fonte: <https://brasil.un.org/pt-br/sdgs/4>.
- **Problema:** em 2025, 7,7 milhões de jovens de 14 a 29 anos não tinham concluído
  o ensino médio (IBGE). Para trazê-los de volta, a oferta certa depende do motivo
  da saída (trabalho, gravidez, cuidado, desinteresse, acesso). No Nordeste, a falta
  de interesse pesa mais que no resto do país, e o Sertão pernambucano combina
  trabalho precoce e renda baixa. Perguntamos se o perfil do jovem basta para prever
  esse motivo.
- **Público/beneficiário:** equipes de busca ativa e planejamento das secretarias
  municipais de educação (ex.: Petrolina) e, por meio delas, os jovens fora da escola.

## 2. Decisão

> “Se o modelo indicar **‘precisava trabalhar’ com probabilidade ≥ 0,5** para um
> jovem localizado pela busca ativa, a **equipe de busca ativa da Secretaria
> Municipal de Educação** levará à primeira visita, **em até 15 dias**, a oferta de
> EJA/turno noturno e orientação sobre programas de permanência, **sem dispensar a
> pergunta aberta sobre o motivo**.”

- **Custo do falso positivo:** oferta errada na primeira visita (baixo: o motivo
  ainda é perguntado; risco de estereótipo).
- **Custo do falso negativo:** abordagem genérica para quem precisa de turno
  compatível com trabalho (médio).
- **Métrica principal:** **F1-macro** — seis classes desbalanceadas e cada motivo
  pede uma ação diferente; acurácia premiaria prever sempre “trabalho”.

## 3. Dados e licença

- **Fonte:** IBGE — PNAD Contínua, divulgação anual, 2º trimestre (módulo
  Educação), microdados 2023, 2024 e 2025 (revisão de 19/06/2026, reponderada pelo
  Censo 2022).
  <https://ftp.ibge.gov.br/Trabalho_e_Rendimento/Pesquisa_Nacional_por_Amostra_de_Domicilios_continua/Anual/Microdados/Trimestre/Trimestre_2/>
- **Data de acesso:** 2026-11-30; data e `sha256` de cada arquivo baixado ficam em
  `reports/tables/manifesto-dados.csv`.
- **Licença:** dados públicos do IBGE, uso livre com citação da fonte (Lei
  12.527/2011). **Base legal (LGPD):** microdados anonimizados na origem (art. 12 da
  Lei 13.709/2018); nenhum dado bruto é versionado.
- **Universo:** jovens de 14 a 29 anos que não frequentam escola, com instrução
  abaixo do médio completo e motivo informado (mesmo recorte das tabelas do IBGE).
- **Atributos:** sexo, idade, cor/raça, região, zona (urbana/rural), renda
  domiciliar per capita em salários mínimos.
- **Alvo:** principal motivo (V3034B) em 6 classes — trabalho, desinteresse,
  gravidez, afazeres/cuidado, acesso/financeiro, outros.
- Detalhes em [`docs/dicionario-de-dados.md`](docs/dicionario-de-dados.md).

## 4. Como reproduzir

Um único comando (baixa os dados do IBGE, ~700 MB, e roda tudo):

```bash
docker compose run --rm pipeline
```

Equivalente sem compose:

```bash
docker build -t grupo-06 .
docker run --rm -v "$PWD/data:/app/data" -v "$PWD/reports:/app/reports" \
  -v "$PWD/experiments:/app/experiments" -v "$PWD/README.md:/app/README.md" grupo-06
```

Sem Docker:

```bash
python3 -m venv ~/.venvs/grupo-06 && source ~/.venvs/grupo-06/bin/activate   # venv FORA da pasta
pip install -r requirements.txt
python -m src.pipeline --config configs/base.yaml          # completo
python -m src.pipeline --config configs/base.yaml --rapido # ensaio de ~5 min (não usar no artigo)
python -m pytest -q tests/                                 # teste de fumaça (dados fictícios)
```

Artigo e slides (depois do pipeline): `make documentos` (precisa de LaTeX) ou
`docker compose run --rm documentos`.

- **Tempo estimado:** download de ~700 MB + **30 a 45 min** de modelagem numa CPU de
  2 núcleos (medido: 27 min para 61 mil linhas; 15 folds aninhados × 6 modelos);
  menos com mais núcleos.
- **Saídas:** `reports/tables/` (CSV e `.tex`), `reports/figures/` (PNG),
  `reports/environment.json`, `experiments/runs.csv` e o bloco de resultados abaixo.
- **Antes do PR:** `make limpar` remove `__pycache__` (o validador do professor
  varre os arquivos da pasta, não só o que está no Git).
- **Se o download falhar** (rede/proxy): baixe pelo navegador os três `.zip` de
  `Dados/` e o `input_*.txt` de `Documentacao/` para `data/raw/` e rode de novo.

## 5. Resultados principais

<!-- RESULTADOS:INICIO -->
_Este bloco é preenchido automaticamente por `src/evaluation/avaliacao.py` ao fim do pipeline._
<!-- RESULTADOS:FIM -->

## 6. Limitações

- **O dado não cobre:** motivos múltiplos (o jovem escolhe um), composição familiar,
  trabalho infantil não declarado, município (a PNAD não é representativa por município).
- **Vieses conhecidos:** resposta retrospectiva (“na época”); “gravidez” só é
  perguntada a mulheres; amostra complexa analisada sem pesos no modelo.
- **Recorte temporal:** 2023–2025; políticas recentes (bolsa de permanência no
  ensino médio, criada em 2024) podem mudar os motivos.
- **Teto de previsibilidade:** jovens com o mesmo perfil declaram motivos
  diferentes; nenhum modelo com esses seis atributos chega perto de 100%.
- **O que o modelo não faz:** não prevê **quem** vai abandonar a escola e não
  explica causas — só associações entre perfil e motivo declarado.

## 7. Uso responsável

- **Este modelo não deve ser usado para:** decidir sozinho o atendimento de um
  jovem; negar ou condicionar vaga, bolsa ou benefício; presumir gravidez, trabalho
  ou desinteresse de alguém por sexo, cor/raça ou renda; ranquear pessoas ou
  escolas; qualquer uso fora do apoio ao planejamento da busca ativa.
- **Uso adequado:** ponto de partida para a primeira visita (com pergunta aberta) e,
  principalmente, **estimativa agregada** de demandas por território.
- **Dados pessoais:** ausentes (microdados anonimizados pelo IBGE; domicílio vira
  hash opaco; renda em faixas nas tabelas de erro).
- **Desempenho por subgrupo:** sexo, região, cor/raça, zona e recorte de
  Pernambuco em `reports/tables/tabela-subgrupos.csv` e
  `reports/figures/figura-subgrupos.png`, discutidos no artigo.
- **Uso de IA generativa:** o assistente Claude (Anthropic) foi usado para
  estruturar o código do pipeline, os testes estatísticos, a documentação, o
  rascunho do artigo e dos slides. Verificação: execução ponta a ponta do pipeline
  e do teste automatizado, conferência das categorias da V3034B no questionário
  oficial do IBGE, conferência das referências e leitura crítica de cada seção pelo
  grupo. Os números do artigo vêm exclusivamente do código executado sobre os dados
  do IBGE. A responsabilidade técnica é integralmente do grupo.

---

## Estrutura desta pasta

```text
grupo-06-abandono-escolar-pnadc/
├── README.md               ← este arquivo
├── Dockerfile · docker-compose.yml · Makefile · requirements.txt
├── configs/base.yaml       ← seed, anos, universo, classes, folds, grades, testes
├── data/raw/               ← NÃO versionado (zips do IBGE)
├── data/processed/         ← NÃO versionado (base de modelagem, resultados)
├── src/
│   ├── data/               ← download.py (IBGE + sha256), extract.py (largura fixa, universo, split)
│   ├── features/           ← build.py (ColumnTransformer: imputação, log, spline, one-hot)
│   ├── models/             ← registry.py (build_* por família), train.py (CV aninhada)
│   ├── evaluation/         ← eda.py, stats.py, avaliacao.py, plots.py
│   └── pipeline.py         ← ponto de entrada (o que o Docker roda)
├── tests/test_pipeline.py  ← teste de fumaça com microdado fictício
├── notebooks/01-eda-abandono-escolar.ipynb
├── experiments/runs.csv    ← uma linha por fold e por modelo (append-only)
├── reports/                ← tabelas, figuras e environment.json gerados
├── article/                ← artigo.tex (IMRaD) + referencias.bib
├── slides/                 ← apresentacao.tex (beamer) → apresentacao.pdf
└── docs/                   ← proposta, dicionário de dados, decisões técnicas
```
