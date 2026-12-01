"""Modelagem preliminar da E4 para o grupo G02."""
from __future__ import annotations

import csv
import json
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

import numpy as np
import pandas as pd
from sklearn.ensemble import RandomForestRegressor
from sklearn.linear_model import Ridge
from sklearn.metrics import mean_absolute_error, mean_squared_error
from sklearn.model_selection import GridSearchCV, KFold
from sklearn.neighbors import KNeighborsRegressor
from sklearn.pipeline import Pipeline

from src.data.carregar import ALVO_T, ALVO_T1
from src.features.preparacao import construir_preprocessador

COLUNAS_RUNS = [
    "timestamp",
    "modelo",
    "familia",
    "hiperparametros",
    "seed",
    "metrica",
    "valor_treino",
    "valor_validacao",
    "desvio",
    "commit",
    "observacao",
]

SCORING = {
    "mae": "neg_mean_absolute_error",
    "rmse": "neg_root_mean_squared_error",
}


def build_linear(seed: int) -> Ridge:
    """Construtor da familia linear regularizada."""
    del seed
    return Ridge()


def build_arvores(seed: int) -> RandomForestRegressor:
    """Construtor da familia de ensembles de arvores."""
    return RandomForestRegressor(n_estimators=100, random_state=seed, n_jobs=1)


def build_distancia(seed: int) -> KNeighborsRegressor:
    """Construtor da familia baseada em distancia."""
    del seed
    return KNeighborsRegressor()


BUILDERS = {
    "linear_regularizada": build_linear,
    "ensemble_arvores": build_arvores,
    "distancia": build_distancia,
}


def _metricas(y: pd.Series, predicao: np.ndarray) -> tuple[float, float]:
    return (
        float(mean_absolute_error(y, predicao)),
        float(np.sqrt(mean_squared_error(y, predicao))),
    )


def _desvio(valores) -> float:
    """Desvio-padrao amostral (ddof=1) entre folds, igual para todos os modelos.

    O `std_test_*` do GridSearchCV usa ddof=0; por isso o desvio dos modelos da
    grade e recalculado a partir da nota de cada fold com esta funcao.
    """
    return float(np.std(np.asarray(valores, dtype=float), ddof=1))


def _notas_folds(cv_resultados: dict, nome: str, indice: int, n_splits: int) -> list[float]:
    """Erro (positivo) de cada fold para o candidato `indice` da grade."""
    return [-float(cv_resultados[f"split{k}_{nome}"][indice]) for k in range(n_splits)]


def _resumo_baseline(
    X: pd.DataFrame, y: pd.Series, folds: list[tuple[np.ndarray, np.ndarray]]
) -> dict[str, float]:
    treino_mae, validacao_mae = [], []
    treino_rmse, validacao_rmse = [], []
    for indices_treino, indices_validacao in folds:
        y_treino = y.iloc[indices_treino]
        y_validacao = y.iloc[indices_validacao]
        pred_treino = X.iloc[indices_treino][ALVO_T]
        pred_validacao = X.iloc[indices_validacao][ALVO_T]
        mae_treino, rmse_treino = _metricas(y_treino, pred_treino.to_numpy())
        mae_validacao, rmse_validacao = _metricas(
            y_validacao, pred_validacao.to_numpy()
        )
        treino_mae.append(mae_treino)
        validacao_mae.append(mae_validacao)
        treino_rmse.append(rmse_treino)
        validacao_rmse.append(rmse_validacao)

    return {
        "mae_treino_cv_pp": float(np.mean(treino_mae)),
        "mae_validacao_cv_pp": float(np.mean(validacao_mae)),
        "desvio_mae_validacao_cv_pp": _desvio(validacao_mae),
        "rmse_treino_cv_pp": float(np.mean(treino_rmse)),
        "rmse_validacao_cv_pp": float(np.mean(validacao_rmse)),
        "desvio_rmse_validacao_cv_pp": _desvio(validacao_rmse),
    }


CHAVE_RUN = ("modelo", "hiperparametros", "seed", "commit", "observacao")


def _ler_runs(caminho: Path) -> list[dict[str, str]]:
    """Le as execucoes ja registradas, validando o cabecalho."""
    if not caminho.exists() or caminho.stat().st_size == 0:
        return []
    with caminho.open("r", newline="", encoding="utf-8") as arquivo:
        leitor = csv.DictReader(arquivo)
        if leitor.fieldnames != COLUNAS_RUNS:
            raise ValueError(f"cabecalho inesperado em {caminho}: {leitor.fieldnames}")
        return list(leitor)


def _registrar_runs(caminho: Path, linhas: list[dict[str, Any]]) -> None:
    """Acrescenta execucoes ao log append-only, sem duplicar.

    `docs/estrutura-projeto.md` exige que runs.csv nunca tenha linhas antigas
    sobrescritas. Uma execucao repetida no mesmo commit, com o mesmo modelo,
    hiperparametros, seed e observacao (protocolo), ja esta registrada e nao e
    acrescentada de novo; nenhuma linha existente e alterada ou removida.
    """

    def chave(linha: dict[str, Any]) -> tuple[str, ...]:
        return tuple(str(linha[c]) for c in CHAVE_RUN)

    existentes = _ler_runs(caminho)
    vistas = {chave(linha) for linha in existentes}
    novas = [linha for linha in linhas if chave(linha) not in vistas]
    if not novas:
        return
    caminho.parent.mkdir(parents=True, exist_ok=True)
    with caminho.open("a", newline="", encoding="utf-8") as arquivo:
        writer = csv.DictWriter(arquivo, fieldnames=COLUNAS_RUNS, lineterminator="\n")
        if not existentes:
            writer.writeheader()
        writer.writerows(novas)


def executar_modelagem(cfg: dict, raiz: Path, commit: str) -> pd.DataFrame:
    """Ajusta os modelos por CV interna usando somente o conjunto de treino."""
    dados = cfg["dados"]
    processados = raiz / dados["processed"]
    caminho_treino = processados / "treino.csv"
    caminho_preditores = processados / "preditores.json"
    if not caminho_treino.is_file() or not caminho_preditores.is_file():
        raise SystemExit(
            "artefatos de treino ausentes; execute antes as etapas 'dados' e "
            "'features' do pipeline"
        )

    treino = pd.read_csv(caminho_treino)
    preditores = json.loads(caminho_preditores.read_text(encoding="utf-8"))[
        "preditores"
    ]
    ausentes = sorted(set(preditores + [ALVO_T, ALVO_T1]) - set(treino.columns))
    if ausentes:
        raise ValueError(f"colunas ausentes em {caminho_treino}: {ausentes}")
    X, y = treino[preditores], treino[ALVO_T1]

    seed = int(cfg["project"]["seed"])
    n_splits = int(cfg["busca"]["cv_interna"])
    if n_splits < 2:
        raise ValueError("busca.cv_interna deve ser pelo menos 2")
    cv = KFold(n_splits=n_splits, shuffle=True, random_state=seed)
    folds = list(cv.split(X, y))

    resultados: list[dict[str, Any]] = []
    runs: list[dict[str, Any]] = []
    agora = datetime.now(timezone.utc).isoformat(timespec="seconds")
    observacao = (
        f"CV interna {n_splits}-fold no treino; selecao por MAE; "
        "holdout de teste intocado; RMSE reportado como metrica secundaria"
    )

    baseline = _resumo_baseline(X, y, folds)
    resultados.append(
        {
            "modelo": "persistencia",
            "familia": "baseline",
            "hiperparametros": "{}",
            **baseline,
        }
    )
    runs.append(
        {
            "timestamp": agora,
            "modelo": "persistencia",
            "familia": "baseline",
            "hiperparametros": "{}",
            "seed": seed,
            "metrica": "MAE (p.p.)",
            "valor_treino": baseline["mae_treino_cv_pp"],
            "valor_validacao": baseline["mae_validacao_cv_pp"],
            "desvio": baseline["desvio_mae_validacao_cv_pp"],
            "commit": commit,
            "observacao": observacao,
        }
    )

    for nome, especificacao in cfg["modelos"].items():
        if nome == "baseline":
            continue
        familia = especificacao["familia"]
        if familia not in BUILDERS:
            raise ValueError(f"familia de modelo nao suportada: {familia}")
        parametros = especificacao.get("parametros", {})
        if not parametros or any(not isinstance(valores, list) or not valores for valores in parametros.values()):
            raise ValueError(
                f"modelos.{nome}.parametros deve mapear hiperparametros para listas nao vazias"
            )

        estimador = BUILDERS[familia](seed)
        pipeline = Pipeline(
            [
                ("preparacao", construir_preprocessador(cfg)),
                ("modelo", estimador),
            ]
        )
        grade = {f"modelo__{chave}": valores for chave, valores in parametros.items()}
        busca = GridSearchCV(
            pipeline,
            param_grid=grade,
            scoring=SCORING,
            refit="mae",
            cv=folds,
            return_train_score=True,
            n_jobs=1,
        )
        busca.fit(X, y)

        indice = int(busca.best_index_)
        cv_resultados = busca.cv_results_
        melhores = {
            chave.removeprefix("modelo__"): valor
            for chave, valor in cv_resultados["params"][indice].items()
        }
        hiperparametros = json.dumps(melhores, sort_keys=True, ensure_ascii=True)
        registro = {
            "modelo": nome,
            "familia": familia,
            "hiperparametros": hiperparametros,
            "mae_treino_cv_pp": float(-cv_resultados["mean_train_mae"][indice]),
            "mae_validacao_cv_pp": float(-cv_resultados["mean_test_mae"][indice]),
            "desvio_mae_validacao_cv_pp": _desvio(
                _notas_folds(cv_resultados, "test_mae", indice, n_splits)
            ),
            "rmse_treino_cv_pp": float(-cv_resultados["mean_train_rmse"][indice]),
            "rmse_validacao_cv_pp": float(-cv_resultados["mean_test_rmse"][indice]),
            "desvio_rmse_validacao_cv_pp": _desvio(
                _notas_folds(cv_resultados, "test_rmse", indice, n_splits)
            ),
        }
        resultados.append(registro)
        runs.append(
            {
                "timestamp": agora,
                "modelo": nome,
                "familia": familia,
                "hiperparametros": hiperparametros,
                "seed": seed,
                "metrica": "MAE (p.p.)",
                "valor_treino": registro["mae_treino_cv_pp"],
                "valor_validacao": registro["mae_validacao_cv_pp"],
                "desvio": registro["desvio_mae_validacao_cv_pp"],
                "commit": commit,
                "observacao": observacao,
            }
        )

    tabela = pd.DataFrame(resultados).sort_values(
        "mae_validacao_cv_pp", ignore_index=True
    )
    tabela.insert(0, "posicao_mae_validacao", range(1, len(tabela) + 1))
    tabela["n_folds_cv"] = n_splits
    tabela["seed"] = seed
    tabela = tabela.round(
        {
            "mae_treino_cv_pp": 4,
            "mae_validacao_cv_pp": 4,
            "desvio_mae_validacao_cv_pp": 4,
            "rmse_treino_cv_pp": 4,
            "rmse_validacao_cv_pp": 4,
            "desvio_rmse_validacao_cv_pp": 4,
        }
    )

    caminho_runs = raiz / cfg["saidas"]["runs"]
    _registrar_runs(caminho_runs, runs)
    caminho_tabela = raiz / cfg["saidas"]["tabelas"] / "comparacao-modelos-preliminar.csv"
    caminho_tabela.parent.mkdir(parents=True, exist_ok=True)
    tabela.to_csv(caminho_tabela, index=False, lineterminator="\n")
    return tabela
