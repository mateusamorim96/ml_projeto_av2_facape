"""Confirmacao final no holdout de teste (E6) - G02.

Fecha o protocolo declarado em `docs/decisoes-tecnicas.md` (secoes 1 e 3.3):
o holdout de 292 municipios ficou intocado ate a E5 e e usado UMA vez para
confirmar o modelo escolhido na CV repetida.

Regras (fixadas antes de abrir o holdout, em `configs/base.yaml -> final`):
  * o modelo avaliado e o declarado em `final.modelo` (o campeao da E5), sempre
    comparado a persistencia; nada e escolhido olhando o teste;
  * os hiperparametros sao escolhidos por `GridSearchCV` (3 folds) SO no treino,
    e o Pipeline inteiro (selecao, recorte, imputacao, escala, modelo) e
    reajustado no treino completo;
  * o teste so recebe `predict`. Nenhum resultado daqui volta para a E4/E5.

Saidas: `reports/tables/holdout-*.csv`, `reports/figures/figura-e6-01-holdout.png`
e uma linha em `experiments/runs.csv`.
"""
from __future__ import annotations

import json
from datetime import datetime, timezone
from pathlib import Path

import numpy as np
import pandas as pd
from sklearn.metrics import mean_absolute_error, mean_squared_error, r2_score
from sklearn.model_selection import GridSearchCV, KFold

from src.data.carregar import ALVO_T, ALVO_T1, colunas_indicadores
from src.evaluation import estatistica as est
from src.evaluation.avaliacao import BASELINE, _pipeline_modelo, _subgrupos, _tabela_alerta
from src.models.modelagem import _registrar_runs


def executar_holdout(cfg: dict, raiz: Path, commit: str) -> pd.DataFrame:
    dados = cfg["dados"]
    final = cfg["final"]
    seed = int(cfg["project"]["seed"])
    processados = raiz / dados["processed"]
    tabelas = raiz / cfg["saidas"]["tabelas"]
    figuras = raiz / cfg["saidas"]["figuras"]

    caminhos = {n: processados / f"{n}.csv" for n in ("treino", "teste")}
    if not all(c.is_file() for c in caminhos.values()):
        raise SystemExit("treino.csv/teste.csv ausentes; execute antes 'dados' e 'features'")
    treino = pd.read_csv(caminhos["treino"])
    teste = pd.read_csv(caminhos["teste"])

    nome = final["modelo"]
    espec = cfg["modelos"][nome]
    candidatos = [ALVO_T] + colunas_indicadores(treino)
    X_tr, y_tr = treino[candidatos], treino[ALVO_T1]
    X_te, y_te = teste[candidatos], teste[ALVO_T1].to_numpy()

    # 1. escolha de hiperparametros e ajuste: SO treino
    busca = GridSearchCV(
        _pipeline_modelo(cfg, espec["familia"], seed),
        param_grid={f"modelo__{k}": v for k, v in espec["parametros"].items()},
        scoring="neg_mean_absolute_error",
        cv=KFold(n_splits=int(cfg["busca"]["cv_interna"]), shuffle=True, random_state=seed),
        refit=True,
        n_jobs=int(cfg["validacao"].get("n_jobs", -1)),
    )
    busca.fit(X_tr, y_tr)
    modelo = busca.best_estimator_
    parametros = {k.removeprefix("modelo__"): v for k, v in busca.best_params_.items()}

    # 2. teste: apenas predict
    pred = {BASELINE: X_te[ALVO_T].to_numpy(dtype=float), nome: modelo.predict(X_te)}
    mae_treino = float(mean_absolute_error(y_tr, modelo.predict(X_tr)))

    confianca = 1 - float(cfg["teste_estatistico"]["alpha"])
    n_boot = int(cfg["teste_estatistico"]["n_bootstrap"])

    def rng() -> np.random.Generator:
        # gerador novo por recorte: o mesmo recorte sempre tem o mesmo IC
        return np.random.default_rng(seed)

    # ------------------------------------------------------------ metricas gerais
    linhas = []
    for m in (BASELINE, nome):
        b = est.bootstrap_mae(y_te, pred[m], None if m == BASELINE else pred[BASELINE],
                              n_boot, rng(), confianca)
        linhas.append(
            {"modelo": m, "n_municipios": len(y_te),
             "hiperparametros": "{}" if m == BASELINE else json.dumps(parametros, sort_keys=True),
             "mae_pp": b["mae"], "mae_ic95_inferior_pp": b["mae_ic_inferior"],
             "mae_ic95_superior_pp": b["mae_ic_superior"],
             "rmse_pp": float(np.sqrt(mean_squared_error(y_te, pred[m]))),
             "r2": float(r2_score(y_te, pred[m])),
             "delta_mae_vs_persistencia_pp": b.get("delta"),
             "delta_ic95_inferior_pp": b.get("delta_ic_inferior"),
             "delta_ic95_superior_pp": b.get("delta_ic_superior")}
        )
    metricas = pd.DataFrame(linhas)

    # ------------------------------------------------------------ subgrupos
    linhas_sub = []
    for rotulo, mascara in _subgrupos(teste):
        rotulo = rotulo.replace("(treino)", "(teste)")
        for m in (BASELINE, nome):
            b = est.bootstrap_mae(y_te[mascara], pred[m][mascara],
                                  None if m == BASELINE else pred[BASELINE][mascara],
                                  n_boot, rng(), confianca)
            linhas_sub.append(
                {"subgrupo": rotulo, "n_municipios": int(mascara.sum()), "modelo": m,
                 "mae_pp": b["mae"], "mae_ic95_inferior_pp": b["mae_ic_inferior"],
                 "mae_ic95_superior_pp": b["mae_ic_superior"],
                 "delta_vs_persistencia_pp": b.get("delta"),
                 "delta_ic95_inferior_pp": b.get("delta_ic_inferior"),
                 "delta_ic95_superior_pp": b.get("delta_ic_superior"),
                 "amostra_pequena": bool(mascara.sum() < 30)}
            )
    subgrupos = pd.DataFrame(linhas_sub)

    limites = [float(v) for v in cfg.get("diagnostico", {}).get("limites_alerta_pct", [])]
    alerta = _tabela_alerta(y_te, pred, [BASELINE, nome], limites)

    # ------------------------------------------------------------ maiores erros
    n_erros = int(final.get("n_maiores_erros", 10))
    erros = pd.DataFrame(
        {"cod_IBGE": teste["cod_IBGE"], "municipio": teste["Município"], "uf": teste["UF"],
         "perda_2023_pct": teste[ALVO_T], "perda_2024_pct": y_te,
         "previsto_pct": pred[nome],
         "erro_modelo_pp": y_te - pred[nome],
         "erro_persistencia_pp": y_te - pred[BASELINE]}
    )
    erros["variacao_real_pp"] = erros["perda_2024_pct"] - erros["perda_2023_pct"]
    erros = erros.reindex(erros["erro_modelo_pp"].abs().sort_values(ascending=False).index)
    erros = erros.head(n_erros).reset_index(drop=True)

    # ------------------------------------------------------------ gravacao
    def csv(df: pd.DataFrame, arquivo: str) -> None:
        df.to_csv(tabelas / arquivo, index=False, lineterminator="\n", float_format="%.4f")

    csv(metricas, "holdout-metricas.csv")
    csv(subgrupos, "holdout-subgrupos.csv")
    csv(alerta, "holdout-alerta-limites.csv")
    csv(erros, "holdout-maiores-erros.csv")
    _figura(figuras / "figura-e6-01-holdout.png", y_te, pred, nome, metricas)

    agora = datetime.now(timezone.utc).isoformat(timespec="seconds")
    _registrar_runs(
        raiz / cfg["saidas"]["runs"],
        [{"timestamp": agora, "modelo": nome, "familia": espec["familia"],
          "hiperparametros": json.dumps(parametros, sort_keys=True), "seed": seed,
          "metrica": "MAE (p.p.)", "valor_treino": mae_treino,
          "valor_validacao": float(metricas.loc[metricas["modelo"] == nome, "mae_pp"].iloc[0]),
          "desvio": "", "commit": commit,
          "observacao": (f"E6: confirmacao unica no holdout ({len(y_te)} municipios); "
                         "hiperparametros por GridSearchCV 3-fold so no treino; "
                         "valor_validacao = MAE no teste")}],
    )

    print(f"[final] {nome} {parametros} | MAE treino {mae_treino:.2f} p.p.")
    print(metricas[["modelo", "mae_pp", "mae_ic95_inferior_pp", "mae_ic95_superior_pp",
                    "rmse_pp", "r2", "delta_mae_vs_persistencia_pp",
                    "delta_ic95_inferior_pp", "delta_ic95_superior_pp"]].to_string(index=False))
    return metricas


def _figura(destino: Path, y: np.ndarray, pred: dict, nome: str, metricas: pd.DataFrame) -> None:
    from src.evaluation import figuras as fig

    fig._estilo()
    plt = fig.plt
    figura, eixos = plt.subplots(1, 2, figsize=(10, 4.4), gridspec_kw={"width_ratios": [1, 1.3]})

    ax = eixos[0]
    for i, linha in enumerate(metricas.itertuples()):
        cor = fig._cor(linha.modelo)
        ax.errorbar(linha.mae_pp, i, xerr=[[linha.mae_pp - linha.mae_ic95_inferior_pp],
                                           [linha.mae_ic95_superior_pp - linha.mae_pp]],
                    fmt="o", color=cor, ecolor=cor, capsize=4, markersize=7, linewidth=2)
        ax.annotate(f"{linha.mae_pp:.2f}".replace(".", ","), (linha.mae_pp, i),
                    textcoords="offset points", xytext=(0, 9), ha="center",
                    fontsize=9, color=fig.TINTA)
    ax.set_yticks(range(len(metricas)), [fig._rot(m) for m in metricas["modelo"]])
    ax.set_ylim(-0.6, len(metricas) - 0.4)
    ax.set_xlabel("MAE no holdout (p.p.), IC 95% bootstrap")
    ax.set_title("Erro no teste (292 municípios)")
    ax.grid(axis="x")

    ax = eixos[1]
    ax.plot([0, 100], [0, 100], color=fig.TINTA_2, linewidth=1, linestyle="--")
    for m in (BASELINE, nome):
        ax.scatter(y, pred[m], s=12, color=fig._cor(m), alpha=0.5, linewidths=0, label=fig._rot(m))
    ax.set_xlim(0, 100)
    ax.set_ylim(0, 100)
    ax.set_xlabel("Perda observada em 2024 (%)")
    ax.set_ylabel("Perda prevista (%)")
    ax.set_title("Previsto × observado no teste")
    ax.legend(frameon=False, loc="upper left", fontsize=9)
    ax.grid()
    figura.tight_layout()
    fig._salvar(figura, destino,
                "Holdout de 292 municípios do Nordeste, separado na E3 e usado só nesta etapa. "
                "Modelo ajustado no treino completo (1.166 municípios). Linha tracejada: previsão perfeita.")
