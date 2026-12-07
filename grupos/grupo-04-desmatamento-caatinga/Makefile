PYTHON ?= python
TRAIN_ARGS ?=
export SEED ?= 42

BASE_URL ?= https://github.com/RodrigoBertipalha/projeto-ml-ods/releases/download/base-v1.0/base_celula_ano.parquet
BASE_PATH ?= data/processed/base_celula_ano.parquet
BASE_SHA256 ?= 53204c087c38f4c468f3d05e22d0eebf66f94e2b7599525bcef487a6b566763a

.PHONY: baixar-base data baselines train avaliar interpretar tabelas-artigo ambiente reproduzir all

# Baixa a base processada da release base-v1.0 se ausente e confere o SHA-256.
baixar-base:
	@mkdir -p $(dir $(BASE_PATH))
	@if [ ! -f "$(BASE_PATH)" ]; then \
		echo "Baixando $(BASE_PATH) da release base-v1.0..."; \
		curl --fail --location --retry 3 -o "$(BASE_PATH)" "$(BASE_URL)"; \
	fi
	@echo "$(BASE_SHA256)  $(BASE_PATH)" | sha256sum --check

# Prepara o recorte do projeto com os arquivos brutos descritos em docs/fontes-de-dados.md.
data:
	$(PYTHON) src/data/grade.py
	$(PYTHON) src/features/construir_base.py

# Executa os baselines triviais e registra em experiments/runs.csv.
baselines:
	$(PYTHON) -m src.baselines

# Treina e avalia os modelos com a base processada (T14).
train:
	$(PYTHON) -m src.train $(TRAIN_ARGS)

# Testes estatísticos e intervalos por bloco (T15).
avaliar:
	$(PYTHON) -m src.evaluation.testes_estatisticos

# Interpretação do modelo campeão (T16).
interpretar:
	$(PYTHON) -m src.evaluation.interpretacao

# Gera as tabelas LaTeX utilizadas no artigo.
tabelas-artigo:
	$(PYTHON) -m src.evaluation.gerar_tabelas_artigo

# Registra versões, commit da imagem e dependências em reports/environment.json.
ambiente:
	$(PYTHON) -m src.executar_baseline --apenas-ambiente

# Pipeline completo a partir da base processada publicada (RQ-REP-01).
reproduzir:
	@set -e; \
	inicio=$$(date +%s); \
	$(MAKE) baixar-base baselines train avaliar interpretar tabelas-artigo; \
	fim=$$(date +%s); \
	duracao=$$((fim - inicio)); \
	$(PYTHON) -m src.executar_baseline --apenas-ambiente --duracao "$$duracao"; \
	echo "Pipeline completo concluído em $${duracao}s."

all: reproduzir
