# G03 — Classificação retrospectiva de hospitalização registrada por dengue em Pernambuco

Projeto AV2 de Machine Learning · FACAPE 2026.2 · **Entrega atual: E2 — Dados**.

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

> “Se a análise retrospectiva identificar desempenho sustentado acima das referências, a equipe do projeto proporá validação prospectiva com dados capturados na notificação; sem essa validação, não recomendará priorização clínica.”

Falsos positivos podem aumentar a carga de acompanhamento; falsos negativos podem deixar de sinalizar casos posteriormente hospitalizados. O limiar será escolhido no desenvolvimento. Não existe limiar clínico validado nem modelo treinado nesta entrega.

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

## Como reproduzir a E2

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

Pipeline de ML e Docker ainda são os arquivos iniciais do template; execução ponta a ponta, EDA e treinamento pertencem às próximas entregas. O cache fica fora do repositório para que o validador oficial não encontre dados locais em sua varredura de `data/raw/`.

## Resultados da auditoria e métricas planejadas

- [Resumo por ano](reports/tables/resumo-dados.csv).
- [Fluxo exclusivo de inclusão/exclusão](reports/tables/fluxo-coorte.csv).
- [Variáveis por ano, no recorte PE e na coorte elegível](reports/tables/dicionario-variaveis.csv).

Não existem resultados de desempenho. A métrica principal continua **Average Precision (AP)**, acompanhada de recall, precisão, F2 e carga de alertas no limiar congelado.

## Limitações e uso responsável

**108.936 registros (52,2738%)** têm hospitalização branca ou ignorada. Das 6.240 hospitalizações registradas, somente 153 atendem às regras de evento futuro e demais filtros. A coorte selecionada não representa todas as hospitalizações ou todas as pessoas com dengue em Pernambuco.

A ampliação de 2022–2024 para 2019–2024 ocorreu devido aos poucos eventos posteriores à notificação, conforme contingência prevista na E1. O esquema de 2019 contém data de nascimento; os posteriores, ano de nascimento. Os campos divergentes não serão usados em X.

Sintomas e comorbidades foram excluídos da análise principal por falta de histórico que comprove quando foram preenchidos. Mesmo com atributos gerais, a avaliação é retrospectiva sob hipótese de disponibilidade; não comprova triagem em tempo real. Há 114 excessos de linhas idênticas no recorte PE, sendo 35 na coorte, sem identificador que permita concluir se são as mesmas pessoas. A E3 deverá tratar o risco de repetição entre partições.

Hospitalização registrada depende também de acesso aos serviços, práticas assistenciais e completude. Não usar para diagnóstico, prescrição, internação automática ou recusa de atendimento. Evitar exposição de pessoas ou de pequenos subgrupos identificáveis. Não alegar redução de óbitos, internações ou transmissão sem evidência própria.

## Estrutura e próximas entregas

`src/data/`: aquisição e auditoria; `configs/dados.json`: fontes congeladas; `reports/`: evidência agregada; `docs/`: proposta e dicionário. As pastas `src/features/`, `src/models/`, `src/evaluation/`, `notebooks/`, `article/` e `slides/` serão desenvolvidas nas etapas correspondentes.

Próxima etapa: E3 — definir e congelar as partições, preparar atributos sem vazamento e produzir EDA com cinco visualizações e conclusões.

## Uso de IA

| Parte do trabalho | Ferramenta | Como foi verificado |
| --- | --- | --- |
| Apoio à estruturação e redação da proposta e do README, a partir do tema e recorte definidos pelo autor | Codex (OpenAI) | Conferência dos requisitos e consulta à documentação oficial. |
| Apoio à aquisição, programação da auditoria e documentação da E2 | Codex (OpenAI) | Leitura dos arquivos oficiais, conferência de SHA-256, inspeção do dicionário e geração de tabelas por script. |
| Apoio à interpretação dos requisitos e preparação do repositório | Codex (OpenAI) | Script oficial de criação do grupo, validador do professor, revisão de escopo e hook. |

A equipe é responsável pela revisão final, pelas decisões e pela defesa do conteúdo.


## Reformulação temporal após a auditoria E2

Esta decisão substitui a intenção inicial de triagem prospectiva da E1 e qualquer expressão anterior de disponibilidade presumida na origem. Ativa-se a contingência 4 da proposta: a fonte não contém histórico de versões por episódio que comprove o preenchimento dos atributos antes da hospitalização. Não é possível corrigir essa ausência de evidência inventando timestamps, removendo apenas campos clínicos ou tratando uma advertência como validação.

**Pergunta ativa:** discriminar retrospectivamente hospitalização registrada com data posterior à notificação, na coorte elegível, a partir de atributos gerais da base consolidada. **Decisão ativa:** avaliar se há fundamento para propor coleta e validação prospectivas; não usar os escores para priorizar atendimento. A ação pertence à equipe do projeto, sem implantação com usuários reais, conforme o escopo do professor.

Idade, sexo, gestação e intervalo desde sintomas são atributos retrospectivos, potencialmente sujeitos a correções tardias. Mês da notificação é derivado da data registrada e também não certifica um snapshot histórico. Hospitalização, internação, encerramento, evolução, classificação final e exames posteriores permanecem fora de X. Datas do desfecho servem exclusivamente à elegibilidade e auditoria. O corte temporal avalia transferência entre períodos de notificação no snapshot consolidado, não simulação de previsão em tempo real.

**Critério de aceite:** todas as conclusões e figuras devem dizer avaliação retrospectiva; nenhum ganho de AP comprova antecipação clínica, redução de internações ou benefício assistencial. Uma aplicação de triagem exigiria nova base com coleta na origem, protocolo congelado e validação própria. Nenhuma avaliação do teste reservado é autorizada por esta reformulação.

A unidade permanece episódio de notificação. Sem identificador individual, não se promete separação por pessoa. Cópias canônicas serão agrupadas; uma sensibilidade com uma linha por grupo canônico deve quantificar a influência das coincidências na preparação (E3), no desempenho (E4) e na interpretação estatística (E5), sem declarar essas linhas pacientes duplicados.
