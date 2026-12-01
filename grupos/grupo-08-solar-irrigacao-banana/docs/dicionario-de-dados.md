# Dicionário de Dados — G08

> Entrega E2. Auditoria da base consolidada para previsão horária de potência solar fotovoltaica aplicada ao manejo de irrigação de banana Pacovan no Vale do São Francisco.

## 1. Identificação

| Campo | Valor |
| ----- | ----- |
| Fonte | NASA Langley Research Center (NASA POWER — Prediction Of Worldwide Energy Resources) e Operador Nacional do Sistema Elétrico (ONS Dados Abertos) |
| URL | `https://power.larc.nasa.gov/api/temporal/hourly/point` e `https://dados.ons.org.br/dataset/geracao-usina-2` (complementado por `https://dados.ons.org.br/dataset/capacidade-geracao`) |
| Documentação | Documentação técnica da API NASA POWER (`https://power.larc.nasa.gov/docs/methodology/`) e Dicionário de Dados de Geração por Usina do ONS (`https://dados.ons.org.br/`) |
| Data de acesso | 2026-11-28 |
| Recorte | Ponto geográfico em Santa Maria da Boa Vista/PE (`latitude = -8.807`, `longitude = -39.825`, horário local `LST`) cruzado com as usinas solares fotovoltaicas de Pernambuco (`id_estado = PE`), de `2024-01-01 00:00:00` a `2025-12-31 23:00:00` |
| Licença | Domínio Público / NASA Open Data Policy (`https://www.earthdata.nasa.gov/engage/open-data-services-and-software/data-and-information-policy`) e Licença Aberta CC-BY / Dados Abertos ONS (`https://dados.ons.org.br/`) |
| Base legal (LGPD) | Não aplicável — base exclusivamente meteorológica e de geração elétrica agregada por usina, sem qualquer dado pessoal ou titular identificável (Art. 1º e Art. 5º da Lei nº 13.709/2018) |
| Hash do arquivo | `sha256:139054f7ef6f5aaaa098bb0d57198005c1804e5e9c639c70a999e91b6193ace2` |
| Registros | 17.544 registros horários (8.784 horas em 2024 + 8.760 horas em 2025) |
| Atributos | 17 colunas (11 atributos de entrada + 1 índice temporal + 1 variável-alvo + 4 colunas auxiliares de auditoria descartadas antes do treino) |
| Arquivo versionado? | não — `data/raw/solar_vale_sf_raw.csv` e `data/raw/manifest.json` são ignorados pelo `.gitignore` e reproduzidos via `src/data/download.py` |

## 2. Critério “não-toy”

| Critério | Situação | Evidência |
| -------- | -------- | --------- |
| (a) proveniência documentada | Atendido | Coleta automatizada e reproduzível via `src/data/download.py` diretamente das APIs oficiais da NASA POWER e do portal CKAN Dados Abertos do ONS, com registro de URLs, data UTC e hash SHA-256 em `data/raw/manifest.json`. |
| (b) ≥ 5.000 registros / ≥ 40 atributos / não tabular | Atendido | 17.544 registros horários reais (mais de 3,5 vezes o mínimo exigido de 5.000 registros), cobrindo dois ciclos anuais completos (2024–2025). |
| (c) alvo não trivial | Atendido | A variável-alvo `potencia_kw` deriva da telemetria real de geração medida pelo ONS nas usinas solares de PE, enquanto as entradas vêm de reanálise atmosférica da NASA POWER e variáveis de calendário; não existe relação determinística fechada entre entradas e saída. |
| (d) licença compatível | Atendido | Ambas as fontes possuem licença aberta para uso acadêmico, científico e redistribuição de resultados derivados (Domínio Público NASA e CC-BY ONS). |

## 3. Variáveis

| Coluna | Tipo | Unidade | Faixa | % nulos | Descrição | Uso |
| ------ | ---- | ------- | ----- | ------- | --------- | --- |
| `timestamp` | `datetime64[ns]` | data/hora (`LST`) | `2024-01-01 00:00:00` a `2025-12-31 23:00:00` | 0,00% | Marcação temporal horária em horário local (UTC-3) usada para ordenar e separar temporalmente treino e teste | índice temporal |
| `ALLSKY_SFC_SW_DWN` | `float64` | $\text{W/m}^2$ | `0,0000` a `1080,2200` | 0,00% | Irradiância solar global horizontal incidente na superfície sob condições reais de nebulosidade (NASA POWER) | atributo |
| `CLRSKY_SFC_SW_DWN` | `float64` | $\text{W/m}^2$ | `0,0000` a `1086,6500` | 0,00% | Irradiância solar global horizontal teórica sob céu completamente limpo (NASA POWER) | atributo |
| `ALLSKY_KT` | `float64` | adimensional | `0,0500` a `0,8000` | 48,17% | Índice de claridade atmosférica ($K_t$, razão entre irradiância na superfície e no topo da atmosfera); ausente no período noturno | atributo |
| `T2M` | `float64` | °C | `15,0400` a `40,3900` | 0,00% | Temperatura do ar a 2 metros de altura (impacta diretamente a perda térmica dos módulos fotovoltaicos) | atributo |
| `RH2M` | `float64` | % | `14,8900` a `100,0000` | 0,00% | Umidade relativa do ar a 2 metros de altura (NASA POWER) | atributo |
| `WS10M` | `float64` | m/s | `0,1000` a `10,6300` | 0,00% | Velocidade do vento a 10 metros de altura (contribui para o resfriamento convectivo dos painéis) | atributo |
| `PRECTOTCORR` | `float64` | mm/h | `0,0000` a `11,6100` | 0,00% | Precipitação total corrigida acumulada na hora (NASA POWER) | atributo |
| `PS` | `float64` | kPa | `95,8500` a `97,5300` | 0,00% | Pressão atmosférica ao nível da superfície (NASA POWER) | atributo |
| `hora` | `int32` | hora (0–23) | `0` a `23` | 0,00% | Hora do dia extraída de `timestamp` em horário local | atributo |
| `mes` | `int32` | mês (1–12) | `1` a `12` | 0,00% | Mês do ano extraído de `timestamp` para capturar sazonalidade solar e hídrica | atributo |
| `dia_ano` | `int32` | dia (1–366) | `1` a `366` | 0,00% | Dia ordinal do ano extraído de `timestamp` (inclui dia 366 no ano bissexto de 2024) | atributo |
| `potencia_kw` | `float64` | kW | `0,0000` a `4,4000` | 0,00% | Potência elétrica solar horária escalonada para o arranjo de referência de 4,4 kWp ($\hat{P}_t = FC_t \times 4,4$) | **alvo** |
| `geracao_pe_mw` | `float64` | MW | `0,0000` a `1761,3420` | 0,00% | Geração elétrica solar agregada das usinas fotovoltaicas de Pernambuco (ONS) | descartada (vazamento) |
| `capacidade_pe_mw` | `float64` | MW | `1671,6520` a `1798,8319` | 0,00% | Capacidade instalada efetiva total das usinas fotovoltaicas ativas em Pernambuco no instante $t$ (ONS) | descartada (vazamento) |
| `fator_capacidade` | `float64` | adimensional | `0,0000` a `1,0000` | 0,00% | Fator de capacidade horário agregado ($FC_t = \text{geracao\_pe\_mw} / \text{capacidade\_pe\_mw}$) | descartada (vazamento) |
| `usinas_ativas` | `int64` | unidades | `6` a `8` | 0,00% | Quantidade de conjuntos/usinas fotovoltaicas em PE com telemetria ativa no instante $t$ (ONS) | descartada (metadado) |

> **Motivo das colunas descartadas:** `geracao_pe_mw`, `capacidade_pe_mw` e `fator_capacidade` compõem o cálculo direto da variável-alvo `potencia_kw` e não estão disponíveis antecipadamente no momento da previsão; mantê-las causaria vazamento de dados (*data leakage*). `usinas_ativas` é apenas metadado de cobertura da amostra do ONS.

## 4. Variável-alvo

- **Nome:** `potencia_kw`
- **Definição operacional:** Potência elétrica solar média horária (em kW) estimada para o arranjo fotovoltaico de referência da propriedade (8 módulos de 550 W, totalizando $4,4\text{ kWp}$), obtida multiplicando o fator de capacidade horário real das usinas fotovoltaicas de Pernambuco ($FC_t = \text{geracao\_pe\_mw} / \text{capacidade\_pe\_mw}$, limitado ao intervalo $[0, 1]$) pela potência nominal de $4,4\text{ kW}$.
- **Distribuição:** Variável contínua semicontínua no intervalo `[0,0000; 4,4000]` kW, com concentração de zeros durante o período noturno (aproximadamente 48% das horas do dia) e valores positivos concentrados entre 06:00 e 17:00, atingindo picos próximos a 4,4 kW ao meio-dia solar.
- **Por que não é trivial:** Não é cópia nem transformação determinística das variáveis de entrada. Enquanto os atributos vêm de observações meteorológicas e de satélite para Santa Maria da Boa Vista (NASA POWER), o alvo reflete a geração real despachada e medida pelo ONS nas usinas solares do estado, incorporando efeitos físicos não lineares como perda de eficiência térmica dos painéis em altas temperaturas, sombreamento por nuvens convectivas locais, sujeira nos módulos e perdas de inversão.

## 5. Qualidade e riscos

| Item verificado | Resultado | Ação |
| --------------- | --------- | ---- |
| duplicatas | 0 registros duplicados encontrados na chave `timestamp` | Garantida unicidade horária com `drop_duplicates(subset=["timestamp"])` em `src/data/download.py`. |
| nulos | 0,00% de nulos em 16 das 17 colunas; 48,17% de nulos exclusivamente em `ALLSKY_KT` | Os nulos de `ALLSKY_KT` correspondem às horas noturnas sem radiação solar (sentinela `-999` da NASA POWER convertida para `NaN`). No pipeline (E3), será avaliado o preenchimento físico com `0.0` no período noturno (com indicador explícito) ou imputação via pipeline sem vazamento. |
| valores fora de faixa | Nenhum valor fisicamente inválido identificado; `fator_capacidade` limitado a `[0, 1]` | Aplicado `clip(0.0, 1.0)` em `fator_capacidade` para evitar distorções pontuais por atualização cadastral de potência instalada entre meses. |
| inconsistência temporal | Série horária contínua sem lacunas: 17.544 horas exatas entre `2024-01-01 00:00` e `2025-12-31 23:00` | Preservar ordenação cronológica e usar divisão temporal (*hold-out* / validação cruzada temporal) sem embaralhamento aleatório. |
| subnotificação / viés de coleta | Geração agregada de 6 a 8 grandes usinas fotovoltaicas em PE (1.671 a 1.798 MW instalados) como *proxy* para um sistema rural de 4,4 kWp | Documentar na análise de erros (E4/E5) que a agregação estadual suaviza flutuações rápidas de nuvens isoladas que afetam um único telhado/arranjo local. |
| dado pessoal identificável | Nenhum dado pessoal presente na base | Nenhuma anonimização adicional necessária. |

## 6. LGPD

- **Existe dado pessoal?** Não. Os dados provêm exclusivamente de medições meteorológicas de grade espacial (NASA POWER) e telemetria elétrica agregada de usinas solares do Sistema Interligado Nacional (ONS).
- **Estratégia adotada:** Não coleta de dados pessoais na origem; agregação estadual das usinas fotovoltaicas de Pernambuco sem identificação de consumidores individuais ou propriedades privadas.
- **Risco de reidentificação:** Nulo, pois não há indivíduos, CPFs, endereços residenciais ou medidores de unidades consumidoras na base.
- **Comando de verificação:** `certutil -hashfile grupos\grupo-08-solar-irrigacao-banana\data\raw\solar_vale_sf_raw.csv SHA256` (Windows) ou `sha256sum data/raw/solar_vale_sf_raw.csv` (Linux/macOS), conferindo o digest `139054f7ef6f5aaaa098bb0d57198005c1804e5e9c639c70a999e91b6193ace2`.