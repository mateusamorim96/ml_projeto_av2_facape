# Atalhos do grupo G07. `make` sem argumento mostra a ajuda.
.PHONY: help setup pipeline docker docker-build validar entrega limpar

PY ?= python3
CONFIG ?= configs/base.yaml
IMAGEM ?= grupo-07-acidentes-graves-prf:local

help:
	@echo "make setup        - cria .venv e instala requirements"
	@echo "make pipeline     - executa o pipeline completo (local)"
	@echo "make docker-build - constroi a imagem"
	@echo "make docker       - executa o pipeline em container"
	@echo "make validar      - valida a pasta do grupo"
	@echo "make entrega E=E6 - valida exatamente a entrega informada"
	@echo "make limpar       - remove artefatos locais"

setup:
	$(PY) -m venv .venv
	. .venv/bin/activate && pip install --upgrade pip && pip install -r requirements.txt

pipeline:
	$(PY) -m src.pipeline --config $(CONFIG)

docker-build:
	docker build --build-arg GIT_COMMIT=$$(git rev-parse --short HEAD) -t $(IMAGEM) .

docker:
	docker run --rm -v "$(PWD)/data/raw:/app/data/raw" -v "$(PWD)/reports:/app/reports" -v "$(PWD)/experiments:/app/experiments" $(IMAGEM)

validar:
	$(PY) ../../scripts/check_entrega.py --raiz ../.. --grupo grupo-07 --entrega $(E)

entrega:
	$(PY) ../../scripts/check_entrega.py --raiz ../.. --grupo grupo-07 --entrega $(E)

limpar:
	rm -rf .venv __pycache__ .pytest_cache
	find . -name '*.pyc' -delete
