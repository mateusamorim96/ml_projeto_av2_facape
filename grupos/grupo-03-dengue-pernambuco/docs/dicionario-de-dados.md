# Dicionário e auditoria dos dados — G03

Entrega E2 · Dengue em Pernambuco · Acesso e auditoria: 01/12/2026.

## 1. Identificação, proveniência e licença

| Campo | Valor |
| --- | --- |
| Instituição | Ministério da Saúde — SINAN/Dengue |
| Catálogo | https://dadosabertos.saude.gov.br/dataset/arboviroses-dengue |
| Dataset ID | 4d5e5d44-58a8-4d67-b8aa-4ef1e4b00a1c |
| Recursos | CSVs nacionais DENGBR19 a DENGBR24, compactados em ZIP, e dicionário oficial em PDF |
| Recorte efetivo | Notificações de residentes em Pernambuco, `SG_UF=26`, 2019–2024 |
| Acesso | 01/12/2026; timestamps UTC por arquivo na tabela de hashes |
| Licença específica do conjunto | Creative Commons Atribuição, `license_id=cc-by`, `isopen=true`, conforme metadados do próprio catálogo |
| URL da licença informada pelo catálogo | http://www.opendefinition.org/licenses/cc-by |
| Evidência da licença | [reports/licenca-fonte.json](../reports/licenca-fonte.json), extraída de `__NEXT_DATA__.props.pageProps` no HTML do catálogo |
| Arquivos versionados? | Brutos não; apenas código, metadados e estatísticas agregadas |
| Registros nacionais lidos | 14.397.683, sem exportação dos microdados |
| Registros de residentes em PE | 208.397 |
| Registros elegíveis pela regra temporal | 91.673, com 153 positivos e 91.520 negativos |
| Campos originais | 119 em 2019; 121 em 2020–2024; 118 em comum |
| Atributos previstos na análise principal | Cinco derivados: idade, sexo, situação gestacional, mês e dias desde primeiros sintomas |

A licença específica do dataset é **CC Atribuição**. Ela foi localizada nos metadados estruturados, resolvendo a pendência da E1. O aviso genérico de CC BY-ND no cabeçalho do site não foi usado para inferir a licença do recurso. Os metadados não fixam uma versão numerada de CC BY; não se atribui uma versão por conta própria. O código mantém a licença do repositório; a atribuição dos dados deve citar Ministério da Saúde/SINAN.

Os recursos selecionados tinham atualização declarada em novembro de 2026. São snapshots de anos anteriores, não uma promessa de imutabilidade. URLs, IDs dos recursos, datas declaradas, tamanhos, cabeçalhos HTTP e hashes estão em [configs/dados.json](../configs/dados.json). Uma revisão do provedor pode mudar os bytes: o downloader falha em caso de hash divergente, preservando o cache para investigação.

**Documentação oficial utilizada:** [dicionário do recurso](https://s3.sa-east-1.amazonaws.com/ckan.saude.gov.br/SINAN/Dengue/dic_dados_dengue.pdf), especialmente páginas 3–6 (idade, dados gerais e residência), 9 (hospitalização) e 13 (encerramento); [ficha e instruções SINAN](https://portalsinan.saude.gov.br/sinan-dengue-chikungunya). A codificação de `HOSPITALIZ` e `DT_INTERNA` também foi conferida visualmente na página 9 do PDF baixado.

## 2. Critério não-toy e volume

| Critério | Evidência |
| --- | --- |
| (a) Proveniência institucional e documentação | Ministério da Saúde, catálogo e dicionário oficial com hash |
| (b) Volume real | 91.673 registros elegíveis, acima de 5.000; tabular, sem fabricação de observações |
| (c) Alvo não trivial | Hospitalização subsequente observada, sem seus campos em X; há perfis candidatos com ambos os rótulos |
| (d) Licença | `cc-by` identificada no catálogo, com atribuição e sem publicação dos microdados |

**Número de campos originais não é número de atributos de modelo.** A maioria dos 119/121 campos será excluída por informação posterior, identificadores, redundância ou falta de comprovação temporal. O critério de volume é atendido pelos registros, sem depender de usar dezenas de atributos inadequados.

| Ano do recurso | Residentes PE | Hospitalizações registradas, antes dos filtros | Elegíveis | Positivos elegíveis | Prevalência elegível |
| --- | --- | --- | --- | --- | --- |
| 2019 | 64.096 | 2.540 | 29.575 | 61 | 0,2063% |
| 2020 | 36.764 | 673 | 13.805 | 19 | 0,1376% |
| 2021 | 61.244 | 1.219 | 29.030 | 19 | 0,0654% |
| 2022 | 16.103 | 614 | 6.991 | 10 | 0,1430% |
| 2023 | 7.960 | 338 | 3.442 | 9 | 0,2615% |
| 2024 | 22.230 | 856 | 8.830 | 35 | 0,3964% |

Em 2022–2024 havia somente 54 positivos elegíveis. Foi aplicada a contingência já prevista na E1: ampliar os anos mantendo Pernambuco. A janela efetiva passou a **2019–2024**, resultando em 153 positivos e prevalência de **0,1669%**. Esses totais são episódios, não pessoas únicas.

A fonte contém 6.240 hospitalizações registradas no recorte estadual. Somente 153 atendem à regra temporal e aos demais filtros. Isso **não** estima que as demais não foram hospitalizadas: elas não pertencem à população elegível para prever um evento posterior à notificação. A avaliação será muito restrita e não representará todas as hospitalizações por dengue do estado.

## 3. Variáveis, tipos, unidades e ausência

A tabela resume os campos usados em elegibilidade, atributos candidatos e auditoria. As faixas são **observadas no recorte PE antes dos filtros**, não limites de validade. Percentuais usam 208.397 como denominador. Branco e código ignorado são contados separadamente; a coluna “ignorado” não transforma “não se aplica” em ausência.

| Campo | Tipo | Unidade/código | Faixa observada | Branco (%) | Ignorado (%) | Significado e uso |
| --- | --- | --- | --- | --- | --- | --- |
| `NU_IDADE_N` | Inteiro composto | unidade codificada | 0 a 4440 | 0,0000% | 0,0000% | Idade; converter unidade e tratar codigos invalidos como ausentes; Fonte de atributo |
| `CS_SEXO` | Categoria | M/F/I | F a M | 0,0014% | 0,1411% | Sexo; I significa ignorado; Atributo e auditoria |
| `CS_GESTANT` | Categoria | 1–6/9 | 1 a 9 | 0,0317% | 14,7598% | Situacao gestacional; 6 nao se aplica e 9 ignorado; Atributo |
| `DT_NOTIFIC` | Data | dia ISO | 2018-12-30 a 2024-12-28 | 0,0000% | 0,0000% | Origem temporal; extrair mes, sem usar data bruta em X; Fonte de atributo e particao |
| `DT_SIN_PRI` | Data | dia ISO | 1939-06-01 a 2024-12-28 | 0,0067% | 0,0000% | Primeiros sintomas; derivar dias ate notificacao; Fonte de atributo |
| `HOSPITALIZ` | Categoria | 1/2/9 | 1 a 9 | 50,9302% | 1,3436% | 1 sim, 2 nao, 9 ignorado; Alvo; fora de X |
| `DT_INTERNA` | Data | dia ISO | 2001-05-17 a 2024-12-27 | 97,3738% | 0,0000% | Data de internacao; Elegibilidade e auditoria; fora de X |
| `DT_ENCERRA` | Data | dia ISO | 2019-01-04 a 2025-06-16 | 1,4813% | 0,0000% | Data de encerramento; Elegibilidade e auditoria; fora de X |
| `SG_UF` | Codigo | IBGE | 26 a 26 | 0,0000% | 0,0000% | UF de residencia; filtro 26; Filtro; fora de X |
| `ID_MN_RESI` | Codigo | IBGE municipal | 260005 a 261650 | 0,0178% | 0,0000% | Municipio de residencia; Auditoria geografica; fora de X principal |
| `ID_RG_RESI` | Codigo | regional | 1497 a 26011 | 0,0182% | 0,0000% | Regional de residencia; Auditoria geografica; fora de X principal |
| `CS_RACA` | Categoria | 1–5/9 | 1 a 9 | 0,0029% | 31,7457% | Raca/cor; 9 ignorado; Auditoria de equidade; fora de X principal |
| `CS_ESCOL_N` | Categoria | 0–10/99 | 0 a 10 | 20,2791% | 44,2545% | Escolaridade; 9/09/99 ignorado e 10 nao se aplica; Auditoria; fora de X principal |

A tabela completa [reports/tables/dicionario-variaveis.csv](../reports/tables/dicionario-variaveis.csv) possui 1.448 linhas: cada campo existente por ano, para o recorte PE e para a coorte elegível. Inclui nome, descrição, tipo, unidade, faixa, quantidade e percentual de brancos, ignorados, origem, papel e motivo de exclusão. Códigos numéricos são categorias; suas faixas não devem ser interpretadas como quantidades contínuas. Colunas ausentes de um esquema não são preenchidas artificialmente para aparentar equivalência.

**Tratamentos definidos antes do ajuste:**

- `NU_IDADE_N` não é idade em anos diretamente: o primeiro dígito indica hora, dia, mês ou ano. Foram encontrados 93 códigos incompatíveis com a regra de quatro dígitos e idade convertida entre 0 e 130 anos; 35 estão na coorte elegível. Converter para anos e tratar valores inválidos como ausentes; qualquer imputação será ajustada só no treino. A aproximação usa 365,25 dias/ano e 12 meses/ano.
- `CS_SEXO=I` é ignorado; `CS_GESTANT=9` é ignorado e `6` é não se aplica. Na coorte elegível, há 92 sexos ignorados e 10.245 registros com gestação ignorada, além de 22 brancos nesse campo. Não inventar sintomas ou gestação.
- Raça/cor e escolaridade têm ausência/ignorados relevantes. Ficam fora de X principal e poderão ser usados em auditoria agregada, com discussão de viés de completude.
- Datas são usadas para elegibilidade e para derivar calendário/tempo desde sintomas; datas de internação e encerramento nunca entram em X.
- O mês da notificação é conhecido na origem; o ano serve à separação temporal. Município e regional ficam fora de X principal para reduzir atalhos de acesso ao serviço.
- Sintomas e comorbidades da investigação, exames, sinais de alarme, gravidade, classificação final, evolução e óbito ficam fora da análise principal: o arquivo consolidado não fornece histórico de preenchimento suficiente para assegurar disponibilidade inicial.

### Compatibilidade entre anos

2019 contém `DT_NASC` e não contém `ANO_NASC`, `DT_DIGITA` ou `MIGRADO_W`. De 2020 a 2024 os 121 nomes de campos são iguais. Os cinco campos-fonte dos atributos principais e os campos de alvo/elegibilidade estão presentes em todos os seis arquivos. Data/ano de nascimento e campos administrativos divergentes são excluídos.

A interseção de 118 nomes e o dicionário sustentam a compatibilidade estrutural dos campos selecionados; não provam estabilidade das práticas de notificação, do acesso hospitalar ou da distribuição entre anos. Mudanças no período da pandemia e em epidemias serão limitações da análise.

As bases anuais não equivalem necessariamente a anos civis estritos: há datas de notificação próximas à virada do ano em recursos adjacentes. A E3 deverá separar por datas reais e auditar sobreposição, sem usar apenas o nome do arquivo como data. Também há datas históricas implausíveis de primeiros sintomas (mínimo observado 1939), que deverão ser investigadas no tratamento de qualidade da E3; não se afirma que todas as datas cronologicamente ordenadas sejam clinicamente plausíveis.

## 4. Alvo e população elegível

**Unidade:** episódio notificado de dengue de residente em Pernambuco, sem exigir confirmação posterior da doença. Não filtrar a população principal por classificação final, pois ela não era conhecida na origem de previsão.

**Mapeamento:** `HOSPITALIZ=1` gera `y=1`; `HOSPITALIZ=2` gera `y=0`. Branco, ignorado (9) e códigos inválidos são excluídos, nunca recodificados como negativos.

**Origem de previsão:** data de notificação. **Desfecho:** hospitalização posterior registrada no mesmo episódio até o encerramento, sem promessa de horizonte fixo de 24 horas ou sete dias.

Os filtros são aplicados nessa ordem e cada linha recebe um motivo exclusivo:

1. `SG_UF=26`; agravo A90/A91; notificação individual `TP_NOT=2`; excluir duplicidade marcada pela fonte `NDUPLIC_N=2`.
2. Alvo explicitamente sim ou não.
3. Notificação e primeiros sintomas válidos, com início de sintomas até a notificação.
4. Encerramento válido e não anterior à notificação.
5. Negativos: hospitalização “não” e nenhuma data de internação.
6. Positivos: internação válida, estritamente posterior à notificação e até o encerramento. Excluir o mesmo dia, pois não há horário que ordene os acontecimentos.

| Motivo exclusivo após selecionar residência PE | Registros |
| --- | --- |
| Alvo branco, ignorado ou invalido | 108.936 |
| Elegivel: negativo | 91.520 |
| Internacao anterior a notificacao | 3.562 |
| Internacao no mesmo dia da notificacao | 1.363 |
| Encerramento ausente/invalido ou anterior a notificacao | 2.081 |
| Elegivel: positivo | 153 |
| Alvo sim sem data valida de internacao | 771 |
| Internacao posterior ao encerramento | 8 |
| Inicio de sintomas ausente/invalido ou posterior | 1 |
| Notificacao nao individual | 1 |
| Agravo fora de A90/A91 | 1 |

A soma dos motivos é 208.397. As regras são implementadas em [src/data/auditar-dados.py](../src/data/auditar-dados.py); a decomposição por ano está em [reports/tables/fluxo-coorte.csv](../reports/tables/fluxo-coorte.csv).

Há perfis com os mesmos cinco atributos candidatos e ambos os desfechos em todos os anos; o script publica apenas a contagem agregada desses perfis. Portanto, o alvo não é uma regra determinística dos atributos admitidos. Não é usada a simples presença de data de internação para prever o rótulo.

**Limite de validade temporal:** a data posterior da internação não comprova que o arquivo final reproduza exatamente a ficha disponível naquele dia. Os atributos principais foram restritos a dados gerais e calendário, mas ainda se trata de uma avaliação retrospectiva sob hipótese de disponibilidade, sem histórico de versões por paciente. Não há validação de triagem clínica em tempo real.

## 5. Qualidade, duplicatas, maturidade e viés

- **Leitura:** 14.397.683 linhas nacionais lidas em fluxo; nenhuma linha com quantidade irregular de colunas. Não foram gerados CSVs nacionais descompactados nem exportação de registros individuais.
- **Alvo incompleto:** 106.137 brancos e 2.800 ignorados, total 108.937 (52,2738%). A população com alvo conhecido pode diferir sistematicamente da população excluída.
- **Duplicatas aparentes:** 114 ocorrências excedentes de linhas idênticas no recorte PE, das quais 35 na coorte elegível. A fonte não oferece um identificador individual que permita distinguir todas as pessoas. Não se excluíram automaticamente essas linhas: pessoas diferentes podem coincidir nos campos públicos. A E3 deverá impedir separação de cópias exatas entre folds e examinar sensibilidade à deduplicação. `NDUPLIC_N=1` significa “não é duplicidade”, não autorização para remover.
- **Datas:** oito encerramentos anteriores à internação aparecem no recorte. A coorte elimina essa inconsistência. Um encerramento anterior à notificação e um início de sintomas ausente/inválido ou posterior também são capturados pelas regras, conforme prioridade dos filtros.
- **Prazo de encerramento:** há registros encerrados mais de 60 dias depois da notificação. O atraso é medido na auditoria; 60 dias não foram impostos artificialmente como horizonte do desfecho. Os dados vão até 2024 e foram publicados em 2026, mas o snapshot tardio não garante completude perfeita.
- **Censura:** registros sem encerramento são excluídos. Isso reduz indefinição do acompanhamento registrado, mas não resolve perdas de seguimento nem sub-registro de hospitalização.
- **Desbalanceamento:** 153 positivos contra 91.520 negativos. Nos dados de 2024 existem somente 35 positivos elegíveis; estimativas futuras nesse período terão incerteza relevante.
- **Viés:** hospitalização depende de acesso, capacidade dos serviços, conduta e registro. O alvo não mede diretamente necessidade de internação nem gravidade biológica. Não atribuir causalidade a associações do modelo.
- **Teste:** não houve treino nem escolha de modelo. A escolha de partições e seu congelamento ocorrerão na E3. Contagens e qualidade foram examinadas para definir viabilidade, sem usar desempenho de teste para ajustar modelos.

## 6. Privacidade e LGPD

A fonte é a disseminação pública do Ministério da Saúde; não foi realizado acesso a prontuários privados nem vinculação com outras bases. Isso não elimina o caráter sensível dos dados de saúde ou o risco de reidentificação.

A inspeção do esquema não encontrou colunas nominais de nome, CPF, CNS, telefone ou endereço completo. Entretanto, há data de nascimento em 2019, datas de eventos, idade, município e outras combinações potencialmente identificáveis. **Não se declara anonimização formal comprovada.**

Medidas adotadas: leitura local, dados brutos fora do Git, nenhum microdado nos relatórios, nenhuma tentativa de reidentificação, exclusão de nascimento e identificadores do modelo e publicação somente de estatísticas agregadas. A análise pretende uso acadêmico de disseminação pública desidentificada, respeitando seus termos e a minimização; não é autorização para uso assistencial ou tratamento adicional de dados identificáveis. Caso surja necessidade de vinculação ou acesso restrito, interromper o fluxo e reavaliar a governança aplicável.

Resultados por subgrupo deverão evitar pequenas células que permitam identificar pessoas. Raça/cor e localização detalhada não serão automaticamente utilizadas como preditores.

## 7. Hashes dos arquivos brutos

Os sete arquivos permanecem no cache externo `$env:TEMP/codex-g03-e2/raw`, fora do repositório. Na pasta do grupo, `data/raw/` e `data/processed/` contêm somente os marcadores vazios oficiais.

| Arquivo | Bytes | SHA-256 | Acesso UTC |
| --- | --- | --- | --- |
| dengbr19.csv.zip | 75.137.086 | `204a68f2bbcd591ec2043de63c7bbbe69a7c06408ce2c13464b6abc4fbb2148c` | 2026-12-01T21:43:10.022828+00:00 |
| dengbr20.csv.zip | 44.632.325 | `2ed5ba9fd7fe6617fb18eaf17a72f95bc67403dfb6bf50ca46c8ceb2ca356851` | 2026-12-01T21:43:10.357120+00:00 |
| dengbr21.csv.zip | 29.616.632 | `d7c8a5b3358fd59125b9d51fa838b164aa937f2dce7600ad78dbd76629f3369c` | 2026-12-01T21:43:07.371128+00:00 |
| dengbr22.csv.zip | 41.866.445 | `31966b27b5aed1e5ce724dd7b9cacbef536f9fd0e49b3a2b2cfa7305bbdb33b5` | 2026-12-01T21:40:23.684472+00:00 |
| dengbr23.csv.zip | 39.499.188 | `9a376a7be58b3c0e84bfac82474515f407fd7f135eae19660515428e6ccc0b9c` | 2026-12-01T21:40:27.271849+00:00 |
| dengbr24.csv.zip | 187.264.443 | `1b6b7bf7f6b1fdab4ed2314edc2f57919c33b8103988383f22b7d4776c4a931a` | 2026-12-01T21:40:38.698195+00:00 |
| dic_dados_dengue.pdf | 387.274 | `d15122f38b32c4b3caf58cca7e717065b24c888771ecad8e7a3ed02e0efd16a1` | 2026-12-01T21:40:15.508422+00:00 |

As URLs completas estão em `configs/dados.json`, uma por arquivo. O downloader verifica tamanho e SHA-256 e não sobrescreve cache divergente. No PowerShell, a conferência manual equivalente é `Get-FileHash -Algorithm SHA256 <arquivo>`; em Linux, `sha256sum <arquivo>`.

## 8. Reprodução da E2

Executar na pasta do grupo com Python 3.11 ou superior. Estes scripts utilizam somente a biblioteca padrão; não é necessário instalar as dependências de ML para a auditoria.

```powershell
$dadosG03 = Join-Path $env:TEMP 'codex-g03-e2/raw'
python -B src/data/adquirir.py --raw-dir $dadosG03 --verify-only
# Em outra maquina ou sem cache, retirar --verify-only para baixar os recursos.
python -B src/data/auditar-dados.py --raw-dir $dadosG03 --source-config configs/dados.json --output-dir reports
python -B scripts/gerar-tabelas-e2.py --report reports/audit.json --output-dir reports/tables
```

O auditor grava `audit.json` e relatórios por ano no diretório escolhido. A evidência versionada desta execução está em [reports/auditoria-dados.json](../reports/auditoria-dados.json), equivalente ao `audit.json` produzido. O hash do script executado consta no relatório. Regenerar tabelas a partir dessa evidência usa `--report reports/auditoria-dados.json`. Relatórios novos podem diferir por timestamp; comparar os números e hashes de entrada, não os bytes completos de JSON.

Download inicial aproximado: 418 MB compactados, incluindo o dicionário. A leitura descompactada ocorre em fluxo. Tempo de auditoria observado nesta máquina: ordem de poucos minutos, dependente de CPU e rede; não foi feito benchmark padronizado.

Validar a entrega na raiz:

```sh
python -B scripts/check_entrega.py --grupo grupo-03 --entrega E2
python -B scripts/check_entrega.py --namespace
```

O cache foi mantido fora do repositório porque o validador do professor examina arquivos locais em `data/raw/` mesmo quando ignorados pelo Git. Nenhuma regra ou script do professor foi alterado.

## Situação da E2

Fonte, licença, volume, dicionário, alvo, ausência, hashes, compatibilidade e privacidade estão documentados com dados reais. EDA e preparação de atributos permanecem para a E3. A baixa prevalência e a seleção temporal são limitações do estudo, não resultados de desempenho.

## Atualização da preparação na E3

A coorte auditada da E2 continua com 91.673 registros e 153 positivos. Para a avaliação temporal, 82.609 registros (116 positivos) compõem o desenvolvimento; 8.830 (35 positivos) ficam reservados a partir de 01/01/2024; outros 234 (dois positivos) são purgados porque o encerramento ocorreu após a fronteira.

O agrupamento canônico usa os 118 campos comuns aos anos e encontra 57 excessos de coincidências, enquanto os 35 excessos da E2 foram contados por linha completa no esquema original de cada arquivo. Nenhum desses valores demonstra identidade de paciente. Os registros são mantidos, agrupando coincidências nos folds.

Na E3, idade codificada inválida vira desconhecida; sexo ignorado e gestação ignorada são tratados como ausentes; gestação 6 permanece “não se aplica”. Intervalos de sintomas fora de 0–60 dias ficam desconhecidos, sem excluir o episódio. A imputação e a escala são ajustadas somente no treino correspondente, dentro do Pipeline.

As cinco visualizações usam apenas desenvolvimento, com notificação e encerramento anteriores ao corte. Regras, estatísticas e decisões: [decisoes-tecnicas.md](decisoes-tecnicas.md). Os processados continuam fora do Git, no diretório externo configurado na execução.

## Atualização de modelagem na E4

A modelagem da E4 conserva o alvo, os cinco atributos e as partições da E3. O carregador verifica o hash do desenvolvimento e dos folds; não abre o CSV de teste reservado. Imputação, escala e categorias são aprendidas novamente em cada treino interno/externo. Nenhum microdado ou escore individual foi acrescentado ao Git. Resultados agregados e configurações estão em [protocolo-modelagem.md](protocolo-modelagem.md) e no README.


## Reformulação temporal após a auditoria E2

Esta decisão substitui a intenção inicial de triagem prospectiva da E1 e qualquer expressão anterior de disponibilidade presumida na origem. Ativa-se a contingência 4 da proposta: a fonte não contém histórico de versões por episódio que comprove o preenchimento dos atributos antes da hospitalização. Não é possível corrigir essa ausência de evidência inventando timestamps, removendo apenas campos clínicos ou tratando uma advertência como validação.

**Pergunta ativa:** discriminar retrospectivamente hospitalização registrada com data posterior à notificação, na coorte elegível, a partir de atributos gerais da base consolidada. **Decisão ativa:** avaliar se há fundamento para propor coleta e validação prospectivas; não usar os escores para priorizar atendimento. A ação pertence à equipe do projeto, sem implantação com usuários reais, conforme o escopo do professor.

Idade, sexo, gestação e intervalo desde sintomas são atributos retrospectivos, potencialmente sujeitos a correções tardias. Mês da notificação é derivado da data registrada e também não certifica um snapshot histórico. Hospitalização, internação, encerramento, evolução, classificação final e exames posteriores permanecem fora de X. Datas do desfecho servem exclusivamente à elegibilidade e auditoria. O corte temporal avalia transferência entre períodos de notificação no snapshot consolidado, não simulação de previsão em tempo real.

**Critério de aceite:** todas as conclusões e figuras devem dizer avaliação retrospectiva; nenhum ganho de AP comprova antecipação clínica, redução de internações ou benefício assistencial. Uma aplicação de triagem exigiria nova base com coleta na origem, protocolo congelado e validação própria. Nenhuma avaliação do teste reservado é autorizada por esta reformulação.

A unidade permanece episódio de notificação. Sem identificador individual, não se promete separação por pessoa. Cópias canônicas serão agrupadas; uma sensibilidade com uma linha por grupo canônico deve quantificar a influência das coincidências na preparação (E3), no desempenho (E4) e na interpretação estatística (E5), sem declarar essas linhas pacientes duplicados.


## Sensibilidade à coincidência canônica — E3

Foi executada preparação com uma linha por grupo canônico no desenvolvimento, preservando a atribuição dos grupos nos mesmos 50 folds. São 82.609 linhas originais e 82.553 representantes (56 excessos retirados), com os mesmos 116 positivos. Em cada treino externo, as medianas de idade e dias desde sintomas tiveram diferença máxima zero. Isso verifica a estabilidade dessas duas estatísticas, não a igualdade do encoding, dos classificadores ou da identidade das pessoas.

Reprodução na pasta do grupo:

```text
python -B -m src.evaluation.sensitivity --processed-dir CAMINHO_DO_CACHE_PROCESSADO
python -B tests/test-sensibilidade.py --processed-dir CAMINHO_DO_CACHE_PROCESSADO
```

O caminho é o mesmo cache externo documentado na reprodução E3. Evidências: `reports/sensibilidade-preparacao-e3.json`, `reports/tables/sensibilidade-preparacao-e3.csv` e `reports/testes-sensibilidade-e3.txt` (três testes aprovados). Apenas desenvolvimento; o teste reservado não é aberto. A sensibilidade de preparação E3 não avalia classificadores. Uma linha por coincidência não equivale a uma linha por paciente e não permite prometer ausência de pessoas repetidas.
