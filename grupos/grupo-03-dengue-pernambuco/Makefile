# Atalhos do grupo G03. `make` sem argumento mostra a ajuda.
.PHONY: help setup pipeline docker docker-build validar entrega testar limpar

PY ?= python3
CONFIG ?= configs/base.yaml
IMAGEM ?= grupo-03
E ?= E6

help:
	@echo "make setup        - cria .venv e instala requirements"
	@echo "make pipeline     - executa o pipeline completo (local)"
	@echo "make docker-build - constroi a imagem"
	@echo "make docker       - executa o pipeline em container limpo"
	@echo "make validar      - valida a pasta do grupo (strict)"
	@echo "make entrega E=E6 - valida exatamente a entrega informada"
	@echo "make testar       - executa os testes de estatistica e reprodutibilidade"
	@echo "make limpar       - remove artefatos locais"

setup:
	$(PY) -m venv .venv
	. .venv/bin/activate && pip install --upgrade pip && pip install -r requirements.txt

pipeline:
	$(PY) -B -m src.pipeline --config $(CONFIG)

docker-build:
	docker build --build-arg GIT_COMMIT=$$(git rev-parse HEAD 2>/dev/null || echo sem-git-no-ambiente) -t $(IMAGEM) .

docker:
	docker run --rm $(IMAGEM)

validar:
	$(PY) -B ../../scripts/check_entrega.py --grupo grupo-03 --entrega $(E) --strict
	$(PY) -B ../../scripts/check_entrega.py --namespace

entrega:
	$(PY) -B ../../scripts/check_entrega.py --grupo grupo-03 --entrega $(E)

testar:
	$(PY) -B tests/test-estatistica.py
	$(PY) -B tests/test-reprodutibilidade.py

limpar:
	rm -rf .venv __pycache__ .pytest_cache
	find . -name '*.pyc' -delete
