# Atalhos do grupo G02. `make` sem argumento mostra a ajuda.
.PHONY: help setup pipeline eda artigo pdf docker docker-build docker-saidas validar entrega limpar

PY ?= python3
CONFIG ?= configs/base.yaml
IMAGEM ?= grupo-02
COMMIT := $(shell git rev-parse --short HEAD 2>/dev/null || echo sem-git)
E ?= E7
TEXLIVE ?= texlive/texlive:latest

help:
	@echo "make setup         - cria .venv e instala requirements"
	@echo "make pipeline      - executa o pipeline completo (local, ~5 min)"
	@echo "make eda           - executa o notebook de EDA (depois do pipeline)"
	@echo "make artigo        - regenera tabelas/numeros do artigo (rapido)"
	@echo "make pdf           - compila article/artigo.tex (latexmk local ou Docker TeX Live)"
	@echo "make docker-build  - constroi a imagem (grava o hash do commit)"
	@echo "make docker        - docker run --rm: pipeline em ambiente limpo"
	@echo "make docker-saidas - igual, mas grava as saidas em reports/ e experiments/"
	@echo "make validar       - valida a pasta do grupo (E=E7 por padrao)"
	@echo "make limpar        - remove artefatos locais"

setup:
	$(PY) -m venv .venv
	. .venv/bin/activate && pip install --upgrade pip && pip install -r requirements.txt

pipeline:
	$(PY) -m src.pipeline --config $(CONFIG)

EDA ?= notebooks/01-eda-perdas-agua.ipynb
eda:
	$(PY) -c "import nbformat; from nbclient import NotebookClient; nb = nbformat.read('$(EDA)', 4); NotebookClient(nb, timeout=600, kernel_name='python3', resources={'metadata': {'path': 'notebooks'}}).execute(); nbformat.write(nb, '$(EDA)')"

artigo:
	$(PY) -m src.pipeline --config $(CONFIG) --etapa artigo

pdf: artigo
	if command -v latexmk >/dev/null 2>&1; then cd article && latexmk -pdf artigo.tex; \
	else docker run --rm -v "$(CURDIR):/w" -w /w/article $(TEXLIVE) latexmk -pdf artigo.tex; fi

docker-build:
	docker build -t $(IMAGEM) --build-arg GIT_COMMIT=$(COMMIT) .

docker:
	docker run --rm $(IMAGEM)

docker-saidas:
	docker run --rm -v "$(CURDIR)/data/raw:/app/data/raw" -v "$(CURDIR)/reports:/app/reports" \
		-v "$(CURDIR)/experiments:/app/experiments" $(IMAGEM)

validar entrega:
	cd ../.. && $(PY) scripts/check_entrega.py --grupo grupo-02 --entrega $(E)

limpar:
	rm -rf .venv __pycache__ .pytest_cache data/processed/*.csv data/processed/*.json
	find . -name '*.pyc' -delete
