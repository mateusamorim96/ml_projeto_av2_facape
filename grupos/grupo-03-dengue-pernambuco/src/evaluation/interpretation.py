"""E7: interpretacao, importancia por permutacao, subgrupos e erros no desenvolvimento.

Usa exclusivamente os 50 folds congelados do desenvolvimento (2019-2023),
sem abrir o teste temporal reservado de 2024. Respeita minimizacao LGPD:
publica apenas agregados e suprime celulas com menos de minimo_registros_celula.
"""
from pathlib import Path
from datetime import datetime, timezone
import argparse
import copy
import json
import os
import numpy as np
import pandas as pd
import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
from sklearn.base import clone
from sklearn.metrics import average_precision_score, precision_score, recall_score
from sklearn.model_selection import ParameterGrid
from threadpoolctl import threadpool_limits
from src.data.prepare import text_sha256
from src.features.build import GeneralFeatures, source_features
from src.models.build import build_model
from src.evaluation.modeling import (
    load_development, inner_folds, prepare_fold_bundle,
    score_candidate, positive_scores,
)

ROOT = Path(__file__).resolve().parents[2]
INTERP_MODELS = ("arvore", "logistica")
SOURCE_COLS = ("idade_anos", "dias_sintomas", "sexo", "gestacao", "mes_notificacao")
FEATURE_LABELS = {
    "idade_anos": "Idade (anos)",
    "dias_sintomas": "Dias desde sintomas",
    "sexo": "Sexo",
    "gestacao": "Situação gestacional",
    "mes_notificacao": "Mês da notificação",
}
RACA_MAP = {
    "1": "Branca",
    "2": "Preta",
    "3": "Amarela",
    "4": "Parda",
    "5": "Indígena",
    "9": "Ignorado/Branco",
    "": "Ignorado/Branco",
}


def build_audit_columns(dev, cfg):
    """Deriva estratos de auditoria (faixa etaria, sexo, raca/cor, completude)."""
    settings = cfg["preprocessamento"]
    general = GeneralFeatures(
        settings["idade_maxima_anos"], settings["dias_sintomas_maximo"]
    ).fit_transform(source_features(dev))
    age = general["idade_anos"]
    age_band = pd.cut(
        age,
        bins=[-0.001, 14.999, 29.999, 49.999, 64.999, float(settings["idade_maxima_anos"]) + 1],
        labels=["0–14 anos", "15–29 anos", "30–49 anos", "50–64 anos", "65+ anos"],
    ).astype(object).fillna("Idade ausente")
    sex = general["sexo"].map({"F": "Feminino", "M": "Masculino"}).fillna("Ignorado/Branco")
    raca = dev["CS_RACA"].astype(str).str.strip().map(lambda v: RACA_MAP.get(v, "Ignorado/Branco"))
    incomplete_profile = (
        general["gestacao"].isna() | general["dias_sintomas"].isna() | general["idade_anos"].isna()
    )
    return pd.DataFrame({
        "idade_anos": general["idade_anos"].to_numpy(),
        "dias_sintomas": general["dias_sintomas"].to_numpy(),
        "gestacao": general["gestacao"].to_numpy(),
        "faixa_etaria": age_band.to_numpy(),
        "sexo_auditoria": sex.to_numpy(),
        "raca_auditoria": raca.to_numpy(),
        "perfil_incompleto": incomplete_profile.to_numpy(),
    }, index=dev.index)


def permute_source_feature(X_val, feature, rng):
    """Permuta a coluna-fonte correspondente na matriz de atributos de entrada."""
    permuted = X_val.copy()
    order = rng.permutation(len(permuted))
    if feature == "idade_anos":
        permuted["NU_IDADE_N"] = permuted["NU_IDADE_N"].to_numpy()[order]
    elif feature == "dias_sintomas":
        permuted["DT_SIN_PRI"] = permuted["DT_SIN_PRI"].to_numpy()[order]
    elif feature == "sexo":
        permuted["CS_SEXO"] = permuted["CS_SEXO"].to_numpy()[order]
    elif feature == "gestacao":
        permuted["CS_GESTANT"] = permuted["CS_GESTANT"].to_numpy()[order]
    elif feature == "mes_notificacao":
        # Permutar mes preservando o intervalo (DT_NOTIFIC - DT_SIN_PRI)
        delta = permuted["DT_NOTIFIC"] - permuted["DT_SIN_PRI"]
        new_notific = permuted["DT_NOTIFIC"].to_numpy()[order]
        permuted["DT_NOTIFIC"] = new_notific
        permuted["DT_SIN_PRI"] = pd.to_datetime(new_notific) - delta
    else:
        raise ValueError(f"Atributo desconhecido: {feature}")
    return permuted


def run_interpretation(cfg, group=ROOT, processed_dir=None, output_root=None):
    """Calcula importancia por permutacao, subgrupos e 3 padroes agregados de erro."""
    if cfg["escopo"]["avaliacao_teste"]:
        raise ValueError("Interpretacao E7 nao pode abrir o teste reservado")
    modeling_cfg = copy.deepcopy(cfg)
    if modeling_cfg["escopo"]["entrega"] in ["E5", "E6", "E7"]:
        modeling_cfg["escopo"]["entrega"] = "E4"
    processed = Path(processed_dir or os.environ.get("G03_PROCESSED_DIR", group / cfg["dados"]["processed"])).resolve()
    output = Path(output_root or group).resolve()
    tables = output / cfg["saidas"]["tabelas"]
    figures = output / cfg["saidas"]["figuras"]
    tables.mkdir(parents=True, exist_ok=True)
    figures.mkdir(parents=True, exist_ok=True)

    dev, folds, manifest, dev_sha = load_development(group, processed, modeling_cfg, output_root=output)
    audit = build_audit_columns(dev, cfg)
    n_repeats = int(cfg["validacao"]["n_repeats"])
    threshold = float(cfg["modelagem"]["limiar_diagnostico"])
    min_cell = int(cfg["eda"]["minimo_registros_celula"])
    seed = int(cfg["project"]["seed"])
    rng = np.random.default_rng(seed + 7000)

    # Armazena escores out-of-fold por repeticao e modelo: shape (n_repeats, len(dev))
    oof_scores = {m: np.full((n_repeats, len(dev)), np.nan, dtype=np.float64) for m in INTERP_MODELS}
    importance_rows = []

    print("[interpretacao] E7: ajustando 50 folds no desenvolvimento para importancia, subgrupos e erros", flush=True)
    for outer_index, (rep, fold, train_idx, val_idx) in enumerate(folds):
        train = dev.iloc[train_idx].reset_index(drop=True)
        val = dev.iloc[val_idx].reset_index(drop=True)
        internal = inner_folds(train, modeling_cfg, outer_index)
        bundle = prepare_fold_bundle(modeling_cfg, train, val, internal)
        X_val_src = source_features(val)
        y_train = train.y.to_numpy()
        y_val = val.y.to_numpy()

        for name in INTERP_MODELS:
            prototype = build_model(name, modeling_cfg)
            grid = modeling_cfg["modelagem"]["modelos"][name]["grade"]
            base = prototype.named_steps["model"]
            with threadpool_limits(limits=1):
                params = list(ParameterGrid(grid))
                candidates = [score_candidate(base, p, bundle["inner"]) for p in params]
                best_index = int(np.argmax([c["inner_ap_mean"] for c in candidates]))
                best_params = candidates[best_index]["parametros"]
                actual = {k.split("__", 1)[1]: v for k, v in best_params.items()}
                estimator = clone(base).set_params(**actual)
                estimator.fit(bundle["Xtrain"], y_train)
                scores = positive_scores(estimator, bundle["Xval"])
                base_ap = float(average_precision_score(y_val, scores))
                oof_scores[name][rep, val_idx] = scores

                # Importancia por permutacao nos 5 atributos-fonte (3 permutacoes por fold)
                for feat in SOURCE_COLS:
                    drops = []
                    for _ in range(3):
                        perm_df = permute_source_feature(X_val_src, feat, rng)
                        perm_mat = bundle["transformer"].transform(perm_df)
                        perm_ap = float(average_precision_score(y_val, positive_scores(estimator, perm_mat)))
                        drops.append(base_ap - perm_ap)
                    importance_rows.append({
                        "modelo": name,
                        "repeticao": rep,
                        "fold": fold,
                        "atributo": feat,
                        "rotulo": FEATURE_LABELS[feat],
                        "queda_ap": float(np.mean(drops)),
                    })
        if (outer_index + 1) % 10 == 0:
            print(f"[interpretacao] {outer_index + 1}/{len(folds)} folds concluidos", flush=True)

    for name in INTERP_MODELS:
        if not np.isfinite(oof_scores[name]).all():
            raise ValueError(f"Escores out-of-fold incompletos para {name}")

    # 1. Tabela e figura de importancia por permutacao
    imp_df = pd.DataFrame(importance_rows)
    imp_summary = (
        imp_df.groupby(["modelo", "atributo", "rotulo"], as_index=False)
        .agg(
            queda_ap_media=("queda_ap", "mean"),
            queda_ap_desvio=("queda_ap", "std"),
            folds_positivos=("queda_ap", lambda s: int((s > 0).sum())),
        )
        .sort_values(["modelo", "queda_ap_media"], ascending=[True, False])
    )
    imp_summary.to_csv(tables / "importancia-atributos-e7.csv", index=False, lineterminator="\n")

    fig, axes = plt.subplots(1, 2, figsize=(11.5, 4.2), sharey=True, constrained_layout=True)
    order_feats = (
        imp_summary[imp_summary.modelo == "arvore"]
        .sort_values("queda_ap_media", ascending=True)["rotulo"]
        .tolist()
    )
    titles = {"arvore": "Árvore de decisão", "logistica": "Regressão logística"}
    for ax, model_name in zip(axes, INTERP_MODELS):
        sub = imp_summary[imp_summary.modelo == model_name].set_index("rotulo").loc[order_feats]
        ax.barh(sub.index, sub["queda_ap_media"], xerr=sub["queda_ap_desvio"], color="#226D82", capsize=3)
        ax.axvline(0.0, color="#666666", linestyle="--", linewidth=0.9)
        ax.set_title(titles[model_name], fontweight="bold")
        ax.set_xlabel("Queda média de AP por permutação (50 folds)")
        ax.spines["top"].set_visible(False)
        ax.spines["right"].set_visible(False)
    fig.suptitle("Importância por permutação nos 50 folds de desenvolvimento (média ± desvio)", fontweight="bold")
    fig.savefig(figures / "e7-01-importancia.png", dpi=160)
    plt.close(fig)

    # 2. Analise por subgrupos (media das metricas entre as 10 repeticoes; nunca soma repeticoes)
    y_all = dev.y.to_numpy()
    subgroup_specs = [
        ("Sexo", "sexo_auditoria", ["Feminino", "Masculino", "Ignorado/Branco"]),
        ("Faixa etária", "faixa_etaria", ["0–14 anos", "15–29 anos", "30–49 anos", "50–64 anos", "65+ anos", "Idade ausente"]),
        ("Raça/cor", "raca_auditoria", ["Parda", "Branca", "Preta", "Amarela", "Indígena", "Ignorado/Branco"]),
    ]
    subgroup_rows = []
    for dim_label, col_name, categories in subgroup_specs:
        for cat in categories:
            mask = (audit[col_name] == cat).to_numpy()
            n_sub = int(mask.sum())
            if n_sub == 0:
                continue
            if n_sub < min_cell:
                subgroup_rows.append({
                    "dimensao": dim_label, "subgrupo": cat, "n": np.nan, "suprimido_lgpd": True,
                    "positivos": np.nan, "prevalencia_pct": np.nan,
                    "ap_arvore": np.nan, "recall_arvore_05": np.nan, "alertas_arvore_05": np.nan,
                    "ap_logistica": np.nan, "recall_logistica_05": np.nan, "alertas_logistica_05": np.nan,
                })
                continue
            y_sub = y_all[mask]
            pos_sub = int(y_sub.sum())
            row = {
                "dimensao": dim_label, "subgrupo": cat, "n": n_sub, "suprimido_lgpd": False,
                "positivos": pos_sub, "prevalencia_pct": 100.0 * pos_sub / n_sub,
            }
            for model_name in INTERP_MODELS:
                aps, recs, alerts = [], [], []
                for rep in range(n_repeats):
                    sc = oof_scores[model_name][rep, mask]
                    pred = (sc >= threshold).astype(int)
                    alerts.append(float(pred.mean()))
                    if pos_sub > 0 and pos_sub < n_sub:
                        aps.append(float(average_precision_score(y_sub, sc)))
                        recs.append(float(recall_score(y_sub, pred, zero_division=0)))
                row[f"ap_{model_name}"] = float(np.mean(aps)) if aps else np.nan
                row[f"recall_{model_name}_05"] = float(np.mean(recs)) if recs else np.nan
                row[f"alertas_{model_name}_05"] = float(np.mean(alerts))
            subgroup_rows.append(row)

    sub_df = pd.DataFrame(subgroup_rows)
    sub_df.to_csv(tables / "subgrupos-e7.csv", index=False, lineterminator="\n")

    # Figura de subgrupos (faixa etaria e sexo — com volume e positivos suficientes)
    plot_sub = sub_df[(~sub_df["suprimido_lgpd"]) & (sub_df["dimensao"].isin(["Sexo", "Faixa etária"])) & (sub_df["positivos"] > 0)].copy()
    fig, axes = plt.subplots(1, 2, figsize=(11.5, 4.4), sharey=True, constrained_layout=True)
    y_pos = np.arange(len(plot_sub))
    labels_sub = [f"{r.subgrupo} (n={int(r.n)}, pos={int(r.positivos)})" for r in plot_sub.itertuples()]
    h = 0.36
    axes[0].barh(y_pos - h / 2, plot_sub["ap_arvore"], height=h, label="Árvore", color="#226D82")
    axes[0].barh(y_pos + h / 2, plot_sub["ap_logistica"], height=h, label="Logística", color="#CC6845")
    axes[0].set_yticks(y_pos)
    axes[0].set_yticklabels(labels_sub, fontsize=8.5)
    axes[0].set_xlabel("Average Precision média (10 repetições OOF)")
    axes[0].set_title("Discriminação por subgrupo (AP)", fontweight="bold")
    axes[0].legend(frameon=False)
    axes[0].invert_yaxis()
    axes[0].spines["top"].set_visible(False)
    axes[0].spines["right"].set_visible(False)

    axes[1].barh(y_pos - h / 2, 100.0 * plot_sub["alertas_arvore_05"], height=h, label="Árvore", color="#226D82")
    axes[1].barh(y_pos + h / 2, 100.0 * plot_sub["alertas_logistica_05"], height=h, label="Logística", color="#CC6845")
    axes[1].set_xlabel("Taxa de alertas no limiar 0,5 (%)")
    axes[1].set_title("Carga de alertas por subgrupo", fontweight="bold")
    axes[1].spines["top"].set_visible(False)
    axes[1].spines["right"].set_visible(False)

    fig.suptitle("Desempenho e carga de alertas por sexo e faixa etária (desenvolvimento OOF; células < 20 suprimidas)", fontweight="bold")
    fig.savefig(figures / "e7-02-subgrupos.png", dpi=160)
    plt.close(fig)

    # 3. Analise quantitativa de 3 padroes agregados de erro (OOF, limiar 0,5, sem microdados)
    error_rows = []
    for model_name, model_label in [("arvore", "Árvore de decisão"), ("logistica", "Regressão logística")]:
        fp_counts, fp_age_meds, fp_50plus_pct = [], [], []
        fn_counts, fn_rates, fn_age_meds = [], [], []
        inc_alert_rates, comp_alert_rates = [], []
        inc_fn_rates, comp_fn_rates = [], []

        inc_mask = audit["perfil_incompleto"].to_numpy()
        comp_mask = ~inc_mask
        pos_mask = y_all == 1
        neg_mask = y_all == 0

        for rep in range(n_repeats):
            pred = (oof_scores[model_name][rep] >= threshold).astype(int)
            fp_mask = neg_mask & (pred == 1)
            fn_mask = pos_mask & (pred == 0)

            fp_counts.append(int(fp_mask.sum()))
            fp_age_meds.append(float(np.nanmedian(audit.loc[fp_mask, "idade_anos"])))
            fp_50plus_pct.append(100.0 * float((audit.loc[fp_mask, "idade_anos"] >= 50).mean()))

            fn_counts.append(int(fn_mask.sum()))
            fn_rates.append(100.0 * float(fn_mask.sum() / pos_mask.sum()))
            fn_age_meds.append(float(np.nanmedian(audit.loc[fn_mask, "idade_anos"])))

            inc_alert_rates.append(100.0 * float(pred[inc_mask].mean()))
            comp_alert_rates.append(100.0 * float(pred[comp_mask].mean()))
            inc_pos = pos_mask & inc_mask
            comp_pos = pos_mask & comp_mask
            inc_fn_rates.append(100.0 * float((pred[inc_pos] == 0).mean()) if inc_pos.any() else np.nan)
            comp_fn_rates.append(100.0 * float((pred[comp_pos] == 0).mean()) if comp_pos.any() else np.nan)

        error_rows.extend([
            {
                "padrao_erro": "1. Falsos positivos (sobrecarga de alertas)",
                "modelo": model_label,
                "contagem_media_rep": float(np.mean(fp_counts)),
                "taxa_pct": 100.0 * float(np.mean(fp_counts)) / int(neg_mask.sum()),
                "perfil_agregado": (
                    f"Mediana de idade {np.mean(fp_age_meds):.1f} anos; "
                    f"{np.mean(fp_50plus_pct):.1f}% com >=50 anos"
                ),
            },
            {
                "padrao_erro": "2. Falsos negativos (hospitalizações perdidas)",
                "modelo": model_label,
                "contagem_media_rep": float(np.mean(fn_counts)),
                "taxa_pct": float(np.mean(fn_rates)),
                "perfil_agregado": (
                    f"Mediana de idade {np.mean(fn_age_meds):.1f} anos "
                    f"(vs. 26,0 anos na coorte)"
                ),
            },
            {
                "padrao_erro": "3. Episódios com atributos ausentes/ruidosos",
                "modelo": model_label,
                "contagem_media_rep": float(inc_mask.sum()),
                "taxa_pct": float(np.mean(inc_fn_rates)),
                "perfil_agregado": (
                    f"Alertas {np.mean(inc_alert_rates):.1f}% (vs. {np.mean(comp_alert_rates):.1f}% completos); "
                    f"FNR {np.mean(inc_fn_rates):.1f}% vs. {np.mean(comp_fn_rates):.1f}%"
                ),
            },
        ])

    err_df = pd.DataFrame(error_rows)
    err_df.to_csv(tables / "erros-e7.csv", index=False, lineterminator="\n")

    evidence = {
        "generated_at": datetime.now(timezone.utc).isoformat(),
        "source_sha256_lf": text_sha256(Path(__file__)),
        "development_sha256": dev_sha,
        "folds_hash": manifest["folds_hash"],
        "scope": "somente desenvolvimento (50 folds OOF); teste temporal 2024 permanece fechado",
        "lgpd_min_cell": min_cell,
        "diagnostic_threshold": threshold,
        "models_analyzed": list(INTERP_MODELS),
        "n_development": len(dev),
        "n_positives": int(y_all.sum()),
        "n_incomplete_profiles": int(audit["perfil_incompleto"].sum()),
        "subgroups_suppressed": int(sub_df["suprimido_lgpd"].sum()),
        "feature_importance": json.loads(imp_summary.to_json(orient="records")),
        "subgroups": json.loads(sub_df.to_json(orient="records")),
        "error_patterns": json.loads(err_df.to_json(orient="records")),
    }
    (output / "reports/interpretacao-e7.json").write_text(
        json.dumps(evidence, ensure_ascii=False, indent=2) + "\n", encoding="utf-8"
    )
    print("[interpretacao] E7 concluida: importancia, subgrupos e 3 padroes de erro salvos; teste 2024 fechado", flush=True)
    return evidence


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--config", default="configs/base.yaml")
    parser.add_argument("--processed-dir", type=Path)
    parser.add_argument("--output-root", type=Path)
    args = parser.parse_args()
    from src.pipeline import carregar_config
    cfg_path = Path(args.config)
    if not cfg_path.is_absolute():
        cfg_path = ROOT / cfg_path
    run_interpretation(carregar_config(cfg_path), ROOT, args.processed_dir, args.output_root)


if __name__ == "__main__":
    main()
