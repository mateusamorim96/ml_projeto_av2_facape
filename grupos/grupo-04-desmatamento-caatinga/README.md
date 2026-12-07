# Previsão de risco de desmatamento na Caatinga (ODS 15)

Projeto Integrador de Machine Learning — FACAPE, 2026.2.

## Configuração (uma vez por clone)

O ambiente Docker usa Python 3.13. Para usar a mesma versão localmente,
instale Python 3.13 e crie o ambiente virtual com esse interpretador:

```bash
python3.13 -m venv .venv
source .venv/bin/activate
python -m pip install -r requirements.txt
git config core.hooksPath .githooks   # ativa o bloqueio de arquivos > 20 MB no commit
```

O comando de ativação acima é para Bash no Linux. A instalação das dependências
foi verificada no contêiner com Python 3.13.

Os dados (`data/raw/`, `data/interim/`, `data/processed/`) nunca são versionados.

## Objetivo

O projeto está vinculado ao **ODS 15 — Vida Terrestre**, em especial às metas 15.2 (combate ao desmatamento) e 15.3 (combate à desertificação e recuperação de terras degradadas). Busca avaliar se modelos de aprendizado de máquina conseguem prever o risco anual de desmatamento em Petrolina (PE) e Juazeiro (BA) com PR-AUC superior à de uma linha de base por persistência.

A intenção é apoiar órgãos ambientais na priorização de células para análise por imagens de satélite, conforme um limiar definido na validação. Consulte a [proposta](docs/proposta.md) e as [decisões técnicas](docs/decisoes-tecnicas.md).

## Decisão

Se o modelo indicar risco de desmatamento igual ou superior ao limiar c, definido na validação, propõe-se que as equipes de monitoramento ambiental da Agência Estadual de Meio Ambiente (CPRH), em Pernambuco, e do Instituto do Meio Ambiente e Recursos Hídricos (INEMA), na Bahia, priorizem a análise da célula por imagens de satélite em até sete dias. O limiar c e o modelo campeão estão em [`reports/tables/limiar_c.json`](reports/tables/limiar_c.json).

**Uso inadequado:** o risco previsto serve apenas para priorizar a análise por imagens. O modelo não deve ser usado para autuar nem como prova de infração ambiental: ele não verifica a legalidade da supressão, e o PRODES apenas quantifica e espacializa as ocorrências.

## Dados

O estudo utiliza células de 1 km² e rótulos anuais de 2017 a 2025. O alvo indica incremento de desmatamento PRODES de pelo menos 1 hectare na célula e no ano. As fontes utilizadas no recorte de teste são:

- **PRODES Caatinga (INPE/TerraBrasilis):** incrementos anuais e desmatamento acumulado.
- **MapBiomas Coleção 10:** cobertura e uso da terra; dados sob licença CC BY 4.0, exportados pelo Google Earth Engine.
- **Programa Queimadas (INPE):** focos de queimadas do satélite de referência.
- **IBGE, via geobr:** limites municipais para construção da grade.

A base completa acrescenta precipitação do **CHIRPS** e distância a vias principais do **OpenStreetMap**, com o controle de vazamento descrito nas [decisões técnicas](docs/decisoes-tecnicas.md). Origens, arquivos e hashes das fontes utilizadas estão em [fontes de dados](docs/fontes-de-dados.md); cada coluna da base está descrita no [dicionário de dados](docs/dicionario-de-dados.md).

### Licenças dos dados

A licença MIT do repositório vale para o código, não para os dados. Cada base mantém a sua:

| Base | Licença | Atribuição |
|---|---|---|
| PRODES Caatinga (INPE/TerraBrasilis) | CC BY-SA 4.0 | INPE, Programa BiomasBR/PRODES |
| Focos de queimada (INPE/BDQueimadas) | Dados abertos do INPE (licença específica não indicada na página de download) | INPE, Programa Queimadas |
| MapBiomas Coleção 10 | CC BY 4.0 | Projeto MapBiomas; Souza et al. (2020) |
| CHIRPS v2.0 | Domínio público (CC0) | Climate Hazards Center/UCSB; Funk et al. (2015) |
| OpenStreetMap (Geofabrik) | ODbL 1.0 | © OpenStreetMap contributors |
| Malha municipal (IBGE, via geobr) | Dados públicos do IBGE | IBGE |

A base derivada (`data/processed/`) herda as cláusulas de compartilhamento pela mesma licença do PRODES (CC BY-SA 4.0) e do OSM (ODbL) se for redistribuída.

**LGPD:** a base não contém dados pessoais. Cada linha é uma célula de terreno de 1 km² num ano, sem informação sobre proprietários, ocupantes ou qualquer pessoa identificável; por isso a LGPD (Lei 13.709/2018) não se aplica. A [base processada está publicada na release base-v1.0](https://github.com/RodrigoBertipalha/projeto-ml-ods/releases/tag/base-v1.0), que informa as condições de atribuição e compartilhamento das fontes.

## Estrutura do repositório

```text
configs/              Configurações do projeto
data/raw/             Dados brutos locais
data/processed/       Dados processados locais
src/data/             Obtenção e preparação dos dados
src/features/         Construção de atributos
src/models/           Modelagem
src/evaluation/       Avaliação
notebooks/            Análises exploratórias
experiments/          Registros de experimentos
reports/figures/      Figuras geradas
reports/tables/       Tabelas geradas
article/              Artigo
docs/                 Proposta, fontes e decisões técnicas
slides/               Apresentação
Dockerfile            Imagem fixada por digest; executa make reproduzir
docker-compose.yml    Comando único com volumes de saída
Makefile              Etapas do pipeline (make all = make reproduzir)
```

Os resultados e registros de experimentos estão em `reports/` e `experiments/`.

## Como reproduzir

Com Docker (ou Podman) instalado, execute na raiz do repositório:

```bash
docker build -t projeto-ml .
docker run --rm projeto-ml
```

O comando padrão executa `make reproduzir` (`make all`), que baixa a base processada da [release base-v1.0](https://github.com/RodrigoBertipalha/projeto-ml-ods/releases/tag/base-v1.0) se ela não existir em `data/processed/`, verifica o SHA-256 e executa em sequência os baselines (`src.baselines`), o treino e avaliação dos modelos (`src.train`), os testes estatísticos (`src.evaluation.testes_estatisticos`), a interpretação do campeão (`src.evaluation.interpretacao`), a geração automática das tabelas LaTeX do artigo (`src.evaluation.gerar_tabelas_artigo`) e o registro de ambiente (`reports/environment.json`).

A semente é a variável de ambiente `SEED` (padrão 42, definida no Dockerfile e no Makefile), que tem prioridade sobre o campo `seed` de `configs/base.yaml` e é propagada para `random`, `numpy` e todos os `random_state`. O commit do código é gravado em `reports/environment.json` a partir dos metadados do `.git` copiados no build, mesmo sem `--build-arg`.

Alternativa em um único comando, já com os volumes de saída (`docker-compose.yml`):

```bash
docker compose up --build
```

Para salvar os resultados gerados (`experiments/` e `reports/`) no computador com `docker run`, informando o commit explicitamente:

```bash
mkdir -p experiments reports
docker build --build-arg "GIT_COMMIT=$(git rev-parse HEAD)" -t projeto-ml .
docker run --rm \
  -v "$PWD/experiments:/app/experiments" \
  -v "$PWD/reports:/app/reports" \
  projeto-ml
```

*(Em sistemas Linux com SELinux ativo, como Fedora com Podman, adicione `:z` ou `:Z` ao final dos volumes para evitar `PermissionError` ao gravar resultados — tanto no `docker run`, ex.: `-v "$PWD/reports:/app/reports:z"`, quanto nos volumes do `docker-compose.yml`, ex.: `./reports:/app/reports:z` e `./experiments:/app/experiments:z`.)*

**Tempo estimado:** em uma máquina x86_64 com 8 núcleos / 16 threads, 16 GB de RAM e SSD NVMe, o build do zero levou ~1 min (depende da conexão) e o pipeline completo levou **~25 min** (~5 min para download, baselines e treino T14; ~19 min para os testes estatísticos T15 — ~3 min nos 30 folds em paralelo com `evaluation.jobs: -1` e ~16 min nos 10.000 bootstraps por bloco; < 1 min para a interpretação T16). Em runners padrão do GitHub Actions (2–4 vCPUs), o pipeline completo pode levar ~30–40 min.

### Etapas individuais e reconstrução a partir dos dados brutos

- **Apenas baselines (rápido, < 1 s após o build):** consulte [execução em contêiner](docs/docker-t13.md).
- **Apenas treino e avaliação (T14):**
  ```bash
  mkdir -p experiments reports
  docker run --rm \
    -v "$PWD/experiments:/app/experiments" \
    -v "$PWD/reports:/app/reports" \
    projeto-ml sh -c "make baixar-base train"
  ```
- **Reconstrução dos dados brutos (`make data`, opcional):** MapBiomas e CHIRPS são exportados manualmente no Google Earth Engine ([MapBiomas](src/data/gee_mapbiomas.js) e [CHIRPS](src/data/gee_chirps.js)) e copiados para `data/raw/mapbiomas/` e `data/raw/chirps/`. Os demais dados são baixados e conferidos por `python src/data/download.py` (e o dicionário por `python src/data/dicionario.py`); consulte [fontes de dados](docs/fontes-de-dados.md). Com os dados brutos presentes, monte `data/` para gerar a grade e a base processada:
  ```bash
  docker run --rm -v "$PWD/data:/app/data" projeto-ml make data
  ```

## Resultados

Na comparação registrada em [reports/tables/comparacao_modelos.md](reports/tables/comparacao_modelos.md), o Gradient Boosting foi escolhido pela validação e obteve PR-AUC de 0,227 no teste; o baseline de persistência obteve 0,149. Os resultados completos, incluindo intervalos e análise estatística exploratória, estão em [docs/avaliacao-t15.md](docs/avaliacao-t15.md).

## Limitações

O estudo se restringe a Petrolina e Juazeiro; não se propõe a generalizar para outros biomas nem a identificar infratores ou fiscalizar em tempo real. Entre os riscos estão o desbalanceamento, a qualidade dos dados, o vazamento de informações e a dependência espacial e temporal. O modelo não deve ser usado como evidência de infração ambiental.
## Uso de inteligência artificial generativa
Durante o desenvolvimento deste trabalho, foram utilizadas as ferramentas ChatGPT, Codex, Claude, Claude Code e T3 Code para auxiliar nas diferentes etapas do projeto. Na pesquisa acadêmica, essas ferramentas contribuíram para a busca de referências, a compreensão dos artigos científicos, a organização das informações e o apoio à escrita e revisão dos textos.

Na parte técnica, foram utilizadas no planejamento e na distribuição das tarefas, na consulta aos requisitos do professor, na geração de scripts para construção e processamento da base de dados, na implementação e correção de códigos, na documentação técnica e no gerenciamento de issues, commits e pull requests no GitHub.

A verificação dos conteúdos gerados com auxílio dessas ferramentas ocorreu por meio da revisão manual dos textos e códigos, da consulta às fontes originais, da conferência dos requisitos das tarefas e da validação das decisões técnicas pelos integrantes. Também foram realizadas validações com dados externos, regeneração da base de dados com conferência do hash SHA-256 e recálculo dos resultados numéricos apresentados no artigo.
## Integrantes

- Rodrigo Otavio Bertipalha de Paula Martins
- Pamela Cardoso Araujo
- Lucas Henrique Cipriano Lima
- Sebastião Araujo Rodrigues

## Licença

Este projeto está disponível sob a licença MIT; consulte [LICENSE](LICENSE).
