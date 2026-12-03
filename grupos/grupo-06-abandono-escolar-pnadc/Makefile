# Atalhos do grupo G06. `make` sem argumento mostra a ajuda.
.PHONY: help setup pipeline rapido teste docker-build docker documentos artigo slides validar entrega limpar

PY ?= python3
export PYTHONDONTWRITEBYTECODE=1
CONFIG ?= configs/base.yaml
IMAGEM ?= grupo-06:local
GRUPO ?= grupo-06-abandono-escolar-pnadc
COMMIT := $(shell git rev-parse --short HEAD 2>/dev/null || echo sem-git)

help:
	@echo "make setup        - cria venv em ~/.venvs/grupo-06 e instala requirements"
	@echo "make pipeline     - executa o pipeline completo (local)"
	@echo "make rapido       - ensaio curto (30% dos dados, 1 repeticao) - nao usar no artigo"
	@echo "make teste        - teste de fumaca com microdado ficticio"
	@echo "make docker-build - constroi a imagem"
	@echo "make docker       - executa o pipeline em container (comando unico)"
	@echo "make documentos   - compila artigo e slides em PDF (requer LaTeX)"
	@echo "make entrega E=E7 - valida a entrega informada"
	@echo "make limpar       - remove artefatos locais"

# o venv fica FORA da pasta do grupo (o validador do professor varre todos os arquivos)
VENV ?= $(HOME)/.venvs/grupo-06

setup:
	$(PY) -m venv $(VENV)
	$(VENV)/bin/pip install --upgrade pip && $(VENV)/bin/pip install -r requirements.txt
	@echo "ative com: source $(VENV)/bin/activate"

pipeline:
	GIT_COMMIT=$(COMMIT) $(PY) -m src.pipeline --config $(CONFIG)

rapido:
	GIT_COMMIT=$(COMMIT) $(PY) -m src.pipeline --config $(CONFIG) --rapido

teste:
	$(PY) -m pytest -q -p no:cacheprovider tests/

docker-build:
	docker build --build-arg GIT_COMMIT=$(COMMIT) -t $(IMAGEM) .

docker: docker-build
	docker run --rm -v "$(PWD)/data:/app/data" -v "$(PWD)/reports:/app/reports" \
	  -v "$(PWD)/experiments:/app/experiments" -v "$(PWD)/README.md:/app/README.md" $(IMAGEM)

documentos: artigo slides

artigo:
	cd article && latexmk -pdf -interaction=nonstopmode -halt-on-error artigo.tex

slides:
	cd slides && latexmk -pdf -interaction=nonstopmode -halt-on-error apresentacao.tex

validar entrega:
	$(PY) ../../scripts/check_entrega.py --raiz ../.. --grupo grupo-06 --entrega $(E)

limpar:
	find . -name '__pycache__' -type d -prune -exec rm -rf {} +
	rm -rf .venv __pycache__ .pytest_cache
	find . -name '*.pyc' -delete
	cd article && latexmk -c 2>/dev/null || true
	cd slides && latexmk -c 2>/dev/null || true
