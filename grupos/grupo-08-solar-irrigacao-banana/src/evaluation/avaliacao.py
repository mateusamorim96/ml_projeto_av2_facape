"""Avaliacao temporal sem vazamento, registro de experimentos e figuras."""

from __future__ import annotations

from datetime import datetime, timezone
from pathlib import Path

import matplotlib

matplotlib.use("Agg")
import matplotlib.pyplot as plt
import numpy as np
import pandas as pd
from sklearn.base import clone
from sklearn.metrics import mean_absolute_error, r2_score, root_mean_squared_error
from sklearn.model_selection import TimeSeriesSplit


def avaliar_pipeline_temporal(
    nome_modelo: str,
    pipeline,
    contexto: dict,
    cfg: dict,
    raiz: Path,
) -> dict:
    X_treino = contexto["X_treino"]
    y_treino = contexto["y_treino"]
    X_teste = contexto["X_teste"]
    y_teste = contexto["y_teste"]
    t_teste = contexto["t_teste"]

    n_splits = int(cfg["validacao"]["n_splits"])
    tscv = TimeSeriesSplit(n_splits=n_splits)

    registros_folds = []
    for fold, (idx_tr, idx_va) in enumerate(tscv.split(X_treino), start=1):
        modelo_fold = clone(pipeline)
        modelo_fold.fit(X_treino.iloc[idx_tr], y_treino.iloc[idx_tr])
        pred_va = modelo_fold.predict(X_treino.iloc[idx_va])

        mae_f = float(mean_absolute_error(y_treino.iloc[idx_va], pred_va))
        rmse_f = float(root_mean_squared_error(y_treino.iloc[idx_va], pred_va))
        r2_f = float(r2_score(y_treino.iloc[idx_va], pred_va))
        registros_folds.append(
            {
                "modelo": nome_modelo,
                "fold": fold,
                "n_treino": len(idx_tr),
                "n_validacao": len(idx_va),
                "mae_kw": round(mae_f, 4),
                "rmse_kw": round(rmse_f, 4),
                "r2": round(r2_f, 4),
            }
        )

    df_folds = pd.DataFrame(registros_folds)
    mae_media = float(df_folds["mae_kw"].mean())
    mae_std = float(df_folds["mae_kw"].std(ddof=1))
    rmse_media = float(df_folds["rmse_kw"].mean())
    r2_media = float(df_folds["r2"].mean())
    ic95 = float(1.96 * mae_std / np.sqrt(n_splits))

    # Ajuste final no treino completo e avaliacao no conjunto de teste hold-out
    modelo_final = clone(pipeline)
    modelo_final.fit(X_treino, y_treino)
    pred_teste = modelo_final.predict(X_teste)

    mae_teste = float(mean_absolute_error(y_teste, pred_teste))
    rmse_teste = float(root_mean_squared_error(y_teste, pred_teste))
    r2_teste = float(r2_score(y_teste, pred_teste))

    pasta_tab = raiz / cfg["saidas"]["tabelas"]
    pasta_fig = raiz / cfg["saidas"]["figuras"]
    pasta_tab.mkdir(parents=True, exist_ok=True)
    pasta_fig.mkdir(parents=True, exist_ok=True)

    df_folds.to_csv(pasta_tab / "e3_baseline_cv_folds.csv", index=False, encoding="utf-8")

    resumo = pd.DataFrame(
        [
            {
                "modelo": nome_modelo,
                "cv_esquema": cfg["validacao"]["esquema"],
                "n_splits": n_splits,
                "cv_mae_media_kw": round(mae_media, 4),
                "cv_mae_std_kw": round(mae_std, 4),
                "cv_mae_ic95_kw": round(ic95, 4),
                "cv_rmse_media_kw": round(rmse_media, 4),
                "cv_r2_media": round(r2_media, 4),
                "teste_mae_kw": round(mae_teste, 4),
                "teste_rmse_kw": round(rmse_teste, 4),
                "teste_r2": round(r2_teste, 4),
            }
        ]
    )
    resumo.to_csv(pasta_tab / "e3_baseline_resumo.csv", index=False, encoding="utf-8")

    # Registro append-only em experiments/runs.csv
    caminho_runs = raiz / cfg["saidas"]["runs"]
    caminho_runs.parent.mkdir(parents=True, exist_ok=True)
    nova_linha = pd.DataFrame(
        [
            {
                "timestamp_utc": datetime.now(timezone.utc).isoformat(timespec="seconds"),
                "entrega": "E3",
                "modelo": nome_modelo,
                "params": "{}",
                "seed": int(cfg["project"]["seed"]),
                "cv_mae": round(mae_media, 4),
                "cv_rmse": round(rmse_media, 4),
                "teste_mae": round(mae_teste, 4),
                "teste_rmse": round(rmse_teste, 4),
                "teste_r2": round(r2_teste, 4),
            }
        ]
    )
    if caminho_runs.is_file() and caminho_runs.stat().st_size > 0:
        existente = pd.read_csv(caminho_runs)
        if not set(nova_linha.columns).issubset(set(existente.columns)):
            nova_linha.to_csv(caminho_runs, index=False, encoding="utf-8")
        else:
            nova_linha.to_csv(caminho_runs, mode="a", header=False, index=False, encoding="utf-8")
    else:
        nova_linha.to_csv(caminho_runs, index=False, encoding="utf-8")

    # Grafico de janela de 7 dias no conjunto de teste
    janela = min(168, len(y_teste))
    fig, ax = plt.subplots(figsize=(10, 4.2))
    ax.plot(t_teste.iloc[:janela], y_teste.iloc[:janela], label="Potência real (kW)", color="#1d4ed8", linewidth=1.6)
    ax.plot(
        t_teste.iloc[:janela],
        pred_teste[:janela],
        label=f"Baseline Persistência (MAE teste = {mae_teste:.3f} kW)",
        color="#d97706",
        linestyle="--",
        linewidth=1.4,
    )
    ax.axhline(1.47, color="#dc2626", linestyle=":", linewidth=1.3, label="Limiar motobomba 2 cv (1,47 kW)")
    ax.set_title("Baseline de Persistência — Janela de 7 Dias no Conjunto de Teste Hold-Out")
    ax.set_xlabel("Data / Hora")
    ax.set_ylabel("Potência (kW)")
    ax.legend(loc="upper right")
    fig.autofmt_xdate()
    fig.tight_layout()
    fig.savefig(pasta_fig / "e3_baseline_serie_temporal.png", dpi=150)
    plt.close(fig)

    print(
        f"[avaliacao] {nome_modelo} | CV MAE = {mae_media:.4f} +- {mae_std:.4f} kW "
        f"(IC95% +- {ic95:.4f}) | Teste MAE = {mae_teste:.4f} kW | Teste R2 = {r2_teste:.4f}"
    )
    return resumo.iloc[0].to_dict()