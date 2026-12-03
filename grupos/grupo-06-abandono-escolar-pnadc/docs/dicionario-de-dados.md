# Dicionário de Dados — G06 · PNAD Contínua (Educação, 2º trimestre)

> Entrega E2. Auditoria do dataset: de onde veio, o que significa cada coluna e o
> que não podemos usar. Números de contagem, nulos e faixas são **gerados pelo
> pipeline** em `reports/tables/` (não digitados aqui).

## 1. Identificação

| Campo | Valor |
| ----- | ----- |
| Fonte | IBGE — Pesquisa Nacional por Amostra de Domicílios Contínua (PNAD Contínua), divulgação anual, 2º trimestre (módulo Educação) |
| URL | <https://ftp.ibge.gov.br/Trabalho_e_Rendimento/Pesquisa_Nacional_por_Amostra_de_Domicilios_continua/Anual/Microdados/Trimestre/Trimestre_2/> |
| Arquivos | `Dados/PNADC_{2023,2024,2025}_trimestre2_20260619.zip` (~225 MB cada) e `Documentacao/input_PNADC_trimestre2_20260619.txt` (layout) |
| Documentação | dicionário `dicionario_PNADC_microdados_trimestre2_20260619.xls`; questionário do módulo Educação (quesito 34b); notas técnicas do IBGE |
| Revisão | arquivos de 19/06/2026, já **reponderados pelo Censo 2022** (série 2016–2025) |
| Data de acesso | 2026-11-30 (listagem do diretório verificada); data e hash de cada download são registrados automaticamente |
| Recorte | anos 2023–2025; pessoas de 14 a 29 anos que não frequentam escola, com instrução abaixo do médio completo e motivo informado |
| Licença | dados públicos do IBGE; reprodução e uso permitidos desde que citada a fonte (Lei de Acesso à Informação, Lei 12.527/2011) |
| Base legal (LGPD) | microdados anonimizados na origem pelo IBGE (sem nome, endereço ou documento); dado anonimizado não é dado pessoal (art. 12 da Lei 13.709/2018); uso para estudo acadêmico |
| Hash do arquivo | `sha256` de cada zip gravado em `reports/tables/manifesto-dados.csv` pelo `src/data/download.py` |
| Registros | **58.480 jovens** no universo (2023: 20.345 · 2024: 20.077 · 2025: 18.058), de ~475 mil pessoas por arquivo anual; treino 46.768 e teste 11.712 (`reports/tables/tabela-eda-registros-por-ano.csv`) |
| Atributos | 6 preditores + alvo, de 746 variáveis do layout oficial |
| Arquivo versionado? | não — `data/raw/` é ignorado; só o manifesto (URL + hash) vai para o Git |

Verificação manual do hash: `sha256sum data/raw/PNADC_2025_trimestre2_*.zip`
e comparar com o manifesto.

### Validação da extração contra o IBGE

Proporções **ponderadas** (peso V1028) no treino, geradas em
`reports/tables/tabela-eda-proporcoes-ponderadas.csv`. Batem com o informativo
do IBGE (necessidade de trabalhar em torno de 40% no total, maioria entre os
homens; gravidez em torno de um quarto entre as mulheres):

| Motivo | Homens | Mulheres | Total | Pernambuco |
| ------ | ------ | -------- | ----- | ---------- |
| Precisava trabalhar | 53,2% | 25,6% | 42,0% | 40,0% |
| Sem interesse | 27,1% | 21,7% | 24,9% | 24,2% |
| Gravidez | 0,0% | 23,5% | 9,5% | 11,7% |
| Afazeres/cuidado | 0,9% | 9,0% | 4,2% | 4,7% |
| Acesso/financeiro | 2,7% | 4,3% | 3,3% | 2,2% |
| Outros | 16,2% | 15,8% | 16,1% | 17,2% |

## 2. Critério “não-toy”

| Critério | Situação | Evidência |
| -------- | -------- | --------- |
| (a) proveniência documentada | atende | IBGE, layout oficial lido em tempo de execução, questionário e dicionário públicos |
| (b) ≥ 5.000 registros / ≥ 40 atributos | atende | 58.480 jovens no universo; arquivos com ~475 mil pessoas e 746 variáveis por ano |
| (c) alvo não trivial | atende | motivo **autodeclarado** em pergunta própria; não é derivado de nenhum atributo nem regra |
| (d) desbalanceamento / ausentes / ruído | atende | “trabalho” perto de 40% (IBGE) contra classes de cuidado e acesso muito menores (razão exata na figura EDA 1); renda com ausentes; cor “ignorada”; perfis idênticos com motivos diferentes |
| (e) licença compatível | atende | dado público com citação obrigatória |

## 3. Variáveis

Estatísticas (faixa e % de nulos) geradas em
`reports/tables/tabela-dicionario-estatisticas.csv`.

| Coluna (base) | Origem IBGE | Tipo | Unidade | Faixa / categorias | Descrição | Uso |
| ------------- | ----------- | ---- | ------- | ------------------ | --------- | --- |
| `sexo` | V2007 | categórico | — | Homem, Mulher | sexo do morador | atributo |
| `idade` | V2009 | numérico | anos | 14–29 | idade na data de referência | atributo |
| `cor_raca` | V2010 | categórico | — | Branca, Preta, Amarela, Parda, Indigena (9 = ignorado → ausente) | cor ou raça autodeclarada | atributo |
| `regiao` | UF (1º dígito) | categórico | — | Norte, Nordeste, Sudeste, Sul, Centro-Oeste | grande região | atributo |
| `zona` | V1022 | categórico | — | Urbana, Rural | situação do domicílio | atributo |
| `renda_pc_sm` | VDI5008 ÷ salário mínimo do ano | numérico | salários mínimos | ≥ 0 | rendimento habitual domiciliar per capita | atributo |
| `motivo` | V3034B agrupada | categórico | — | 6 classes (seção 4) | principal motivo de ter deixado / nunca ter frequentado a escola | **alvo** |
| `codigo_motivo` | V3034B | inteiro | — | 1–12 | código original | auditoria (não entra no modelo) |
| `peso` | V1028 | numérico | pessoas | > 0 | peso amostral calibrado | só estatística descritiva |
| `ano` | Ano | inteiro | — | 2023–2025 | ano da pesquisa | auditoria (não entra no modelo) |
| `uf` | UF | inteiro | — | 11–53 | unidade da federação | recorte local (PE = 26), não entra no modelo |
| `grupo_domicilio` | hash(UPA, V1008, V1014) | inteiro | — | código opaco | agrupa moradores do mesmo domicílio | só para o split agrupado |
| `particao` | gerada | categórico | — | treino, teste | holdout de 20% por domicílio | controle |

Variáveis lidas só para **filtrar** o universo e depois descartadas: V3002
(frequenta escola = 2), VD3004 (nível de instrução 1–4).

**Descartadas e por quê:**

| Variável | Motivo |
| -------- | ------ |
| UPA, V1008, V1014 (identificação) | identificadores; substituídos por hash opaco e removidos |
| V3034A (idade em que deixou a escola) | fora do perfil definido no tema; informação do mesmo bloco do desfecho (risco de vazamento) |
| VD3004 (nível de instrução) | define o universo; usá-la como atributo mudaria a pergunta |
| Pesos replicados (V1028001…) | só servem à variância amostral do IBGE |
| Demais 1.000+ colunas | fora do tema |

## 4. Variável-alvo

- **Nome:** `motivo`.
- **Definição operacional:** resposta ao quesito 34b do módulo Educação — “Na época,
  qual foi o principal motivo de ___ ter deixado de frequentar a escola?” (ou “de
  nunca ter frequentado”). Agrupamento em `configs/base.yaml`:

| Classe | Códigos V3034B | Texto do questionário |
| ------ | -------------- | --------------------- |
| trabalho | 1 | precisava trabalhar |
| desinteresse | 11 | não tinha interesse em estudar |
| gravidez | 5 | por gravidez (pergunta só exibida para mulheres) |
| afazeres_cuidado | 6 | afazeres domésticos ou cuidar de criança, idoso ou pessoa com deficiência |
| acesso_financeiro | 2, 3, 4 | sem escola na localidade; sem vaga ou turno; sem dinheiro para mensalidade, transporte ou material |
| outros | 7, 8, 9, 10, 12 | desistiu por não aprender/repetência; concluiu o que desejava; escola não adaptada a deficiência; problema de saúde permanente; outro |

- **Distribuição:** figura `reports/figures/figura-eda-1-distribuicao-motivo.png`
  e tabela `reports/tables/tabela-eda-proporcoes-ponderadas.csv`.
- **Por que não é trivial:** é uma resposta autodeclarada a uma pergunta própria,
  não calculada a partir de outra coluna. A única restrição estrutural é que
  “gravidez” não aparece para homens — o que o modelo precisa aprender e o que a
  análise por subgrupo discute.

## 5. Qualidade e riscos

| Item verificado | Resultado | Ação |
| --------------- | --------- | ---- |
| duplicatas | cada linha é uma pessoa-entrevista; o mesmo domicílio pode aparecer em dois anos (painel rotativo) | grupo de domicílio sem ano → a mesma casa nunca fica em treino e teste |
| nulos | renda (domicílios sem rendimento declarado) e cor ignorada | imputação por mediana/moda dentro do pipeline + indicador de ausência na renda |
| valores fora de faixa | idade filtrada 14–29; renda ≥ 0; renda = 99999999 é o código do IBGE para “ignorado” (43 jovens em 2023–2025) | código 99999999 vira ausente na extração; `log1p` com corte em zero |
| inconsistência temporal | renda nominal muda entre anos | renda convertida em salários mínimos do próprio ano |
| viés de coleta | resposta retrospectiva (“na época”); motivo único quando há vários | limitação declarada no artigo |
| desenho amostral | amostra complexa (estratos, conglomerados, pesos) | pesos usados na estatística descritiva e na validação contra o IBGE; modelo sem pesos (declarado) |
| dado pessoal identificável | não há | — |

## 6. LGPD

- **Existe dado pessoal?** Não. O IBGE publica microdados sem nome, endereço,
  telefone ou documento.
- **Estratégia adotada:** os identificadores de domicílio viram hash opaco usado só
  para agrupar a validação; nenhum arquivo de dados é versionado; tabelas de erro
  mostram renda em faixas, não valores exatos.
- **Risco de reidentificação:** muito baixo (perfil de 6 atributos em amostra
  nacional, sem município).
- **Comando de verificação:** `sha256sum data/raw/<arquivo>` contra
  `reports/tables/manifesto-dados.csv`.
