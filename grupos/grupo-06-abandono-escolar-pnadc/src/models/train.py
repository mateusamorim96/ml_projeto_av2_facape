"""Treino com validação cruzada repetida e aninhada, e ajuste final.

Protocolo:
  1. só a partição de treino entra aqui (o teste fica intocado);
  2. gera-se UMA lista de 15 folds (StratifiedGroupKFold 5 x 3 repetições,
     agrupado por domicílio) usada por TODOS os modelos -> comparação pareada;
  3. em cada fold externo, GridSearchCV com CV interna agrupada escolhe os
     hiperparâmetros só com o treino daquele fold (validação aninhada);
  4. depois, cada modelo é reajustado no treino completo (nova busca em CV) e
     avaliado UMA vez no teste.
"""
from __future__ import annotations

import csv
import json
from datetime import datetime, timezone

import numpy as np
import pandas as pd
from sklearn.base import clone
from sklearn.metrics import accuracy_score, balanced_accuracy_score, f1_score
from sklearn.model_selection import GridSearchCV, StratifiedGroupKFold

from src.models.registry import construir_modelos
from src.utils import caminho, log, versao_git


def gerar_folds(y, grupos, n_splits: int, n_repeats: int, seed: int) -> list[tuple[np.ndarray, np.ndarray]]:
    folds = []
    for r in range(n_repeats):
        sgkf = StratifiedGroupKFold(n_splits=n_splits, shuffle=True, random_state=seed + r)
        folds.extend(sgkf.split(np.zeros(len(y)), y, grupos))
    return folds


def _ajustar(spec: dict, X, y, grupos, n_inner: int, seed: int, n_jobs: int):
    est = clone(spec["estimador"])
    if not spec["grade"]:
        est.fit(X, y)
        return est, {}
    busca = GridSearchCV(
        est, spec["grade"], scoring="f1_macro", n_jobs=n_jobs, refit=True,
        cv=StratifiedGroupKFold(n_splits=n_inner, shuffle=True, random_state=seed),
    )
    busca.fit(X, y, groups=grupos)
    params = {k.replace("modelo__", ""): v for k, v in busca.best_params_.items()}
    return busca.best_estimator_, params


def _metricas(y, pred) -> dict:
    return {
        "f1_macro": f1_score(y, pred, average="macro", zero_division=0),
        "balanced_accuracy": balanced_accuracy_score(y, pred),
        "accuracy": accuracy_score(y, pred),
    }


def _registrar_run(arquivo, linha: dict) -> None:
    campos = ["timestamp", "modelo", "familia", "hiperparametros", "seed", "metrica",
              "valor_treino", "valor_validacao", "desvio", "commit", "observacao"]
    novo = not arquivo.is_file() or arquivo.stat().st_size == 0
    with arquivo.open("a", newline="", encoding="utf-8") as f:
        w = csv.DictWriter(f, fieldnames=campos)
        if novo:
            w.writeheader()
        w.writerow(linha)


def treinar(df: pd.DataFrame, cfg: dict, seed: int) -> dict:
    alvo = cfg["alvo"]["coluna"]
    atributos = cfg["atributos"]["numericos"] + cfg["atributos"]["categoricos"]
    v = cfg["validacao"]
    n_jobs = int(cfg["project"].get("n_jobs", -1))
    runs = caminho(cfg, "saidas", "runs")
    commit = versao_git()
    agora = datetime.now(timezone.utc).isoformat(timespec="seconds")

    treino = df[df["particao"] == "treino"].reset_index(drop=True)
    teste = df[df["particao"] == "teste"].reset_index(drop=True)
    X, y, g = treino[atributos], treino[alvo].to_numpy(), treino["grupo_domicilio"].to_numpy()
    X_te, y_te = teste[atributos], teste[alvo].to_numpy()

    folds = gerar_folds(y, g, v["n_splits"], v["n_repeats"], seed)
    log(f"treino={len(treino):,}  teste={len(teste):,}  folds={len(folds)} (idênticos para todos)")
    modelos = construir_modelos(cfg, seed)

    linhas = []
    for nome, spec in modelos.items():
        log(f"CV aninhada: {nome}")
        for i, (itr, iva) in enumerate(folds):
            est, params = _ajustar(spec, X.iloc[itr], y[itr], g[itr], v["cv_interna"], seed, n_jobs)
            m_va = _metricas(y[iva], est.predict(X.iloc[iva]))
            # métrica de treino (diagnóstico de sobreajuste) numa amostra fixa de até 5.000 linhas
            sub_tr = itr if len(itr) <= 5000 else np.random.default_rng(seed + i).choice(itr, 5000, replace=False)
            m_tr = _metricas(y[sub_tr], est.predict(X.iloc[sub_tr]))
            linhas.append({"modelo": nome, "fold": i, "repeticao": i // v["n_splits"],
                           "params": json.dumps(params, sort_keys=True),
                           **{f"val_{k}": x for k, x in m_va.items()},
                           **{f"tr_{k}": x for k, x in m_tr.items()}})
            _registrar_run(runs, {
                "timestamp": agora, "modelo": nome, "familia": spec["familia"],
                "hiperparametros": json.dumps(params, sort_keys=True), "seed": seed,
                "metrica": "f1_macro", "valor_treino": round(m_tr["f1_macro"], 5),
                "valor_validacao": round(m_va["f1_macro"], 5), "desvio": "",
                "commit": commit, "observacao": f"cv-externa fold={i} rep={i // v['n_splits']}",
            })
        sub = [r["val_f1_macro"] for r in linhas if r["modelo"] == nome]
        log(f"  f1_macro = {np.mean(sub):.4f} ± {np.std(sub, ddof=1):.4f}")

    scores = pd.DataFrame(linhas)

    # ajuste final no treino completo + avaliação única no teste
    finais, preds, probas, params_finais = {}, {}, {}, {}
    for nome, spec in modelos.items():
        log(f"ajuste final + teste: {nome}")
        est, params = _ajustar(spec, X, y, g, v["cv_final"], seed, n_jobs)
        finais[nome], params_finais[nome] = est, params
        preds[nome] = est.predict(X_te)
        probas[nome] = est.predict_proba(X_te)
        sub = scores[scores["modelo"] == nome]["val_f1_macro"]
        _registrar_run(runs, {
            "timestamp": agora, "modelo": nome, "familia": spec["familia"],
            "hiperparametros": json.dumps(params, sort_keys=True), "seed": seed,
            "metrica": "f1_macro",
            "valor_treino": round(f1_score(y, est.predict(X), average="macro", zero_division=0), 5),
            "valor_validacao": round(sub.mean(), 5), "desvio": round(sub.std(ddof=1), 5),
            "commit": commit,
            "observacao": f"resumo cv 15 folds; teste={f1_score(y_te, preds[nome], average='macro', zero_division=0):.5f}",
        })

    return {
        "scores": scores,
        "folds_tamanhos": [(len(a), len(b)) for a, b in folds],
        "familias": {n: s["familia"] for n, s in modelos.items()},
        "grades": {n: {k.replace("modelo__", ""): v for k, v in s["grade"].items()} for n, s in modelos.items()},
        "params_finais": params_finais,
        "finais": finais,
        "preds": preds,
        "probas": probas,
        "classes": list(finais[next(iter(finais))].classes_),
        "X_teste": X_te,
        "y_teste": y_te,
        "teste_meta": teste.drop(columns=atributos),
        "n_treino": len(treino),
        "n_teste": len(teste),
    }
