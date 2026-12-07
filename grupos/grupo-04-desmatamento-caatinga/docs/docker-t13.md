# Reprodução em contêiner

A [release base-v1.0](https://github.com/RodrigoBertipalha/projeto-ml-ods/releases/tag/base-v1.0)
contém a base processada (`base_celula_ano.parquet`), cujo SHA-256 esperado é:
`53204c087c38f4c468f3d05e22d0eebf66f94e2b7599525bcef487a6b566763a`.

## Pipeline completo (padrão do contêiner)

Na raiz do projeto, em Bash:

```bash
mkdir -p experiments reports
docker build --build-arg "GIT_COMMIT=$(git rev-parse HEAD)" -t projeto-ml .
docker run --rm \
  -v "$PWD/experiments:/app/experiments" \
  -v "$PWD/reports:/app/reports" \
  projeto-ml
```

*(Em sistemas Linux com SELinux ativo, como Fedora com Podman, adicione `:z` ou `:Z` aos volumes para permitir escrita pelo contêiner — ex.: `-v "$PWD/reports:/app/reports:z"` ou, no `docker-compose.yml`, `./reports:/app/reports:z` e `./experiments:/app/experiments:z`.)*

O `CMD` padrão (`make reproduzir`) baixa a base da release `base-v1.0` se ela não
estiver montada em `data/processed/`, verifica o SHA-256 e executa em sequência:
baselines (`src.baselines`), treino/avaliação (`src.train`), testes estatísticos
(`src.evaluation.testes_estatisticos`), interpretação (`src.evaluation.interpretacao`)
e o registro do ambiente em `reports/environment.json`.

## Apenas os baselines (execução rápida)

Para rodar somente os baselines sobre a base publicada (ou montando uma cópia local
em `data/processed/`):

```bash
mkdir -p reports
docker build --build-arg "GIT_COMMIT=$(git rev-parse HEAD)" -t projeto-ml .
docker run --rm -v "$PWD/reports:/app/reports" projeto-ml \
  sh -c "make baixar-base && python -m src.executar_baseline"
```

As PR-AUCs esperadas são **0,1490** para persistência e **0,0785** para classe
majoritária, com tolerância absoluta de **0,0001** sobre os valores registrados
com quatro casas decimais. Os resultados são acrescentados a `reports/runs.csv` e
`reports/environment.json` é sobrescrito com versões, hash informado na construção
da imagem e duração. Se o argumento `GIT_COMMIT` for omitido, o hash será
`desconhecido`.

## Automação no GitHub Actions

O workflow [Reprodução dos modelos](../.github/workflows/reproducao.yml) executa:
- **A cada `push`:** job rápido `baselines` (build da imagem `projeto-ml`, download/verificação da base, baselines e conferência das PR-AUCs);
- **Em `pull_request` para `main` e `workflow_dispatch`:** job `pipeline-completo`, que roda `docker run --rm ... projeto-ml` (`make reproduzir`), confere as PR-AUCs dos três modelos na tabela de comparação (tolerância de 0,001), verifica a geração dos artefatos de T15, T16 e `reports/environment.json`, e guarda as evidências como artefato.
