# Dicionário de Dados — G07 · Acidentes graves nas rodovias federais de PE

> Entrega E2. Auditoria do dataset: de onde veio, o que significa cada coluna e o que
> não pode ser usado no modelo. Os números desta página saem de
> `reports/tables/tabela-dados-por-ano.csv` e `reports/tables/tabela-nulos.csv`, gerados pela etapa
> `dados` do pipeline.

## 1. Identificação

| Campo | Valor |
| ----- | ----- |
| Fonte | Polícia Rodoviária Federal (PRF), Ministério da Justiça e Segurança Pública |
| Conjunto | "Documento CSV de Acidentes (Agrupados por ocorrência)", um arquivo por ano (datatran) |
| URL | <https://www.gov.br/prf/pt-br/acesso-a-informacao/dados-abertos/dados-abertos-da-prf> (links "Baixar planilha"; ids do Google Drive em `configs/base.yaml`) |
| Documentação | Definições do Anuário Estatístico da PRF (tipos de pista, traçado, classificação dos acidentes) e cabeçalhos dos próprios CSVs |
| Data de acesso | 2026-11-30 |
| Recorte | UF = PE, anos 2017 a 2025 (2017–2024 para treino/validação; 2025 guardado como teste) |
| Licença | Dados abertos governamentais: formato aberto, uso, reúso e redistribuição livres, exigindo apenas crédito à fonte (Decreto nº 8.777/2016, art. 2º, III; Plano de Dados Abertos da PRF) |
| Base legal (LGPD) | Dado público disponibilizado pelo órgão; a base por ocorrência não contém dado pessoal identificável (ver seção 6) |
| Hash dos arquivos | sha256 de cada zip em `configs/base.yaml` (`dados.sha256`), conferido a cada execução por `src/data/baixar.py` |
| Registros | 26.009 acidentes em PE (de 632.713 no Brasil nos 9 anos); 22.996 em 2017–2024 e 3.013 em 2025 |
| Atributos | 30 colunas originais por arquivo; 15 usadas como atributo (após engenharia: 135 colunas no modelo) |
| Arquivo versionado? | não — `data/raw/` e `data/processed/` são ignorados pelo Git |

sha256 dos arquivos usados:

| Arquivo | sha256 |
| ------- | ------ |
| datatran2017.zip | `b5d40934c644e61fed2d70b332aca55b5f4bb293a90cf1771749cd2e2fc20fba` |
| datatran2018.zip | `a8eab316cc17c1af4d2295a5617c5cce37b57b4737a0d76ce902ed4e7c91084c` |
| datatran2019.zip | `3a7022edf4690334aae309cb1b01a7c98649bd9a0a05ce7d0bd3e7416183155d` |
| datatran2020.zip | `92cb80217a17268c4f6fb8f91f36284ce90f28aac7053f0e857fafa5e838c9d8` |
| datatran2021.zip | `a246e0d1205860a475335f8996b532cbe2ca4c1c349bb5a1531bf47a779e3901` |
| datatran2022.zip | `5ace05699b82c720e47e28768323630310ef7fe300db57388da246fb448c8855` |
| datatran2023.zip | `b233c47d16b3980a6692472f9fe1bbab57698700fbb918d22628a5c0a382d985` |
| datatran2024.zip | `905dac836867297b261e4edefff6cdb470809814e7e1796b3f2f57517099d165` |
| datatran2025.zip | `52c8a631ac9d428bf845e2fa996b8c61f66b219f7014a61d292f9d95d186bb0f` |

Volume por ano em PE:

| Ano | 2017 | 2018 | 2019 | 2020 | 2021 | 2022 | 2023 | 2024 | 2025 |
| --- | ---- | ---- | ---- | ---- | ---- | ---- | ---- | ---- | ---- |
| Acidentes | 3.441 | 2.716 | 2.739 | 2.562 | 2.556 | 2.749 | 3.001 | 3.232 | 3.013 |
| Proporção de graves | 26,7% | 29,7% | 31,4% | 33,3% | 34,3% | 35,4% | 34,6% | 35,7% | 37,0% |

## 2. Critério “não-toy”

| Critério | Situação | Evidência |
| -------- | -------- | --------- |
| (a) proveniência documentada | atende | órgão federal, URL oficial, data de acesso e sha256 registrados |
| (b) ≥ 5.000 registros / ≥ 40 atributos / não tabular | atende | 26.009 registros no recorte de PE (5,2× o mínimo) |
| (c) alvo não trivial | atende | ver seção 4: não é cópia de nenhuma coluna mantida no modelo |
| (d) licença compatível | atende | dados abertos com uso e redistribuição livres mediante citação da fonte |

## 3. Variáveis

Tipos: `cat` = categórica, `num` = numérica, `txt` = texto/identificador. "% nulos" é sobre os 26.009 registros de PE
depois da padronização (`reports/tables/tabela-nulos.csv`).

| Coluna | Tipo | Unidade | Faixa | % nulos | Descrição | Uso |
| ------ | ---- | ------- | ----- | ------- | --------- | --- |
| id | txt | — | identificador único | 0 | número da ocorrência na PRF | descartada (identificador); usada só para remover duplicatas (0 encontradas) |
| data_inversa | txt (data) | AAAA-MM-DD | 2017-01-01 a 2025-12-31 | 0 | data do acidente | gera `mes` e `ano` |
| ano | num | ano | 2017–2025 | 0 | ano do arquivo | só para o split temporal; **não** é atributo |
| mes | num | mês | 1–12 | 0 | mês do acidente (derivado) | atributo |
| dia_semana | cat | — | 7 categorias | 0 | dia da semana (grafias unificadas) | atributo |
| fim_de_semana | num (0/1) | — | 0–1 | 0 | sábado ou domingo (derivado) | atributo |
| horario | txt | HH:MM:SS | 00:00–23:59 | 0 | horário do acidente | gera `hora` |
| hora | num | hora | 0–23 | 0 | hora cheia (derivada) | atributo |
| fase_dia | cat | — | 4 categorias | 0 | amanhecer, pleno dia, anoitecer, plena noite | atributo |
| uf | cat | — | — | 0 | unidade federativa | filtro (= PE); não é atributo |
| br | cat | número da BR | 15 rodovias | 0 | rodovia federal | atributo |
| km | num | km | 0–559,4 | 0 | quilômetro da rodovia | atributo |
| municipio | cat | — | 94 municípios | 0 | município do acidente | atributo (categorias com < 30 casos agrupadas) |
| latitude | num | graus | −9,43 a −7,45 | 0,02 | coordenada do acidente | atributo; 5 valores fora de PE viraram nulo |
| longitude | num | graus | −41,02 a −34,86 | 0,02 | coordenada do acidente | atributo; idem |
| sentido_via | cat | — | crescente/decrescente | 0,23 | sentido em relação à quilometragem | atributo ("não informado" → ausente) |
| condicao_metereologica | cat | — | 8 categorias | 1,39 | céu claro, chuva, nublado, sol... | atributo ("ignorado" → ausente) |
| tipo_pista | cat | — | simples/dupla/múltipla | 0 | número de pistas | atributo |
| tracado_via | cat (lista) | — | 235 combinações | 0 | reta, curva, declive, viaduto... (pode ter vários separados por ";") | atributo, vira indicadores 0/1 por traçado |
| uso_solo | cat | — | urbano/rural | 0 | "Sim" = área urbana, "Não" = rural, como no arquivo original | atributo |
| causa_acidente | cat | — | — | — | causa presumida, apurada **depois** do acidente | **descartada** (só conhecida depois; não ajuda a decidir onde fiscalizar) |
| tipo_acidente | cat | — | — | — | colisão, saída de pista... (depois do acidente) | **descartada** (idem) |
| classificacao_acidente | cat | — | 3 categorias | — | sem vítimas / com feridos / com mortos | **descartada** (vazamento do alvo) |
| mortos | num | pessoas | ≥ 0 | 0 | número de mortos | **só para criar o alvo** (vazamento) |
| feridos_graves | num | pessoas | ≥ 0 | 0 | número de feridos graves | **só para criar o alvo** (vazamento) |
| feridos_leves, feridos, ilesos, ignorados, pessoas | num | pessoas | ≥ 0 | — | contagens de envolvidos | **descartadas** (conhecidas depois e relacionadas ao alvo) |
| veiculos | num | veículos | ≥ 1 | — | veículos envolvidos | **descartada** (só conhecida depois) |
| regional, delegacia, uop | cat | — | — | — | unidade da PRF que atendeu | **descartadas** (administrativas, redundantes com a localização) |
| acidente_grave | num (0/1) | — | 0–1 | 0 | **variável-alvo** (seção 4) | alvo |

A lista de colunas proibidas fica em `configs/base.yaml` (`atributos.proibidas`). O pipeline para com erro se
alguma delas aparecer entre os atributos (`src/features/atributos.py::colunas_modelo`).

## 4. Variável-alvo

- **Nome:** `acidente_grave`
- **Definição operacional:** `1` se `mortos > 0` **ou** `feridos_graves > 0` na ocorrência; `0` caso contrário
  (só feridos leves, ilesos ou sem vítimas). Código: `src/data/carregar.py::construir_alvo`.
- **Distribuição:** 8.595 graves em 26.009 acidentes (33,0%). No treino (2017–2024) são 32,5%; no teste (2025), 37,0%.
- **Por que não é trivial:** o alvo não é cópia de nenhuma coluna que entra no modelo. A coluna oficial
  `classificacao_acidente` também não resolve o problema: dos 17.849 acidentes "Com Vítimas Feridas", 6.076 são graves e
  11.773 não são. Todas as colunas de vítimas e a classificação ficam **fora** do modelo; o que se tenta prever é a
  gravidade a partir só do contexto (local, horário, via e clima), que é o que a PRF conhece **antes** de um acidente.

## 5. Qualidade e riscos

| Item verificado | Resultado | Ação |
| --------------- | --------- | ---- |
| duplicatas | 0 ids repetidos entre os 9 arquivos | `drop_duplicates(subset="id")` mantido no código |
| nulos | só `condicao_metereologica` (1,39%), `sentido_via` (0,23%) e coordenadas (0,02%) | categóricas: categoria "ausente"; numéricas: mediana + indicador, **dentro** do pipeline |
| valores fora de faixa | 5 coordenadas fora de PE (ex.: latitude positiva) | viraram nulo no carregamento |
| inconsistência temporal | grafias mudam entre anos ("Céu Claro"/"céu claro", "Ignorado"/"Ignorada", "-feira") | texto em minúsculo, sem acento; tabela de equivalências em `harmonizar()` |
| mudança de prevalência | proporção de graves sobe de 26,7% (2017) para 37,0% (2025) | teste temporal em 2025; limiar escolhido só no treino |
| subnotificação / viés de coleta | só entram acidentes atendidos pela PRF em rodovias federais; acidentes sem vítima podem não ser registrados (DAT online) | limitação declarada; não generalizar para rodovias estaduais/municipais |
| dado pessoal identificável | nenhum (sem nome, CPF, placa, idade ou sexo) | ver seção 6 |

## 6. LGPD

- **Existe dado pessoal?** Não na base usada. A base "agrupada por ocorrência" tem uma linha por acidente, sem
  nome, CPF, placa, idade ou sexo dos envolvidos. A base "por pessoa" (que traz idade e sexo) **não** foi usada.
- **Risco de reidentificação:** data, horário e quilômetro de um acidente com morto poderiam ser cruzados com
  notícias. Por isso o `id` não é atributo, nenhum registro individual é publicado no repositório e a análise dos
  3 erros (`reports/tables/tabela-tres-erros.csv`) mostra só o contexto da via, sem vítimas.
- **Tratamento:** dados brutos fora do Git (`data/raw/`), uso restrito à pesquisa acadêmica e resultados
  só agregados.
