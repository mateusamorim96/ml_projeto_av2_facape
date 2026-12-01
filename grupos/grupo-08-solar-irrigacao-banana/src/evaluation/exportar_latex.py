"""Exporta tabelas CSV de E4 e E5 para fragmentos LaTeX (booktabs) usados em article/artigo.tex."""

from __future__ import annotations

from pathlib import Path

import pandas as pd


def _esc(texto: object) -> str:
    s = str(texto)
    for orig, sub in [
        ("\\", "\\textbackslash{}"),
        ("&", "\\&"),
        ("%", "\\%"),
        ("$", "\\$"),
        ("#", "\\#"),
        ("_", "\\_"),
        ("{", "\\{"),
        ("}", "\\}"),
        ("~", "\\textasciitilde{}"),
        ("^", "\\textasciicircum{}"),
    ]:
        s = s.replace(orig, sub)
    return s


def _fmt_pt(valor: float, casas: int = 4) -> str:
    return f"{valor:.{casas}f}".replace(".", ",")


def exportar_tabelas_latex_e7(cfg: dict, raiz: Path) -> None:
    """Converte as tabelas principais de E4 e E5 em arquivos .tex prontos para \\input{}."""
    pasta_tab = raiz / cfg["saidas"]["tabelas"]

    # 1. Tabela comparativa de modelos (E4)
    df_comp = pd.read_csv(pasta_tab / "e4_comparacao_modelos.csv")
    nomes_modelos = {
        "persistence_baseline": "Persistência (baseline)",
        "ridge": "Ridge Regression",
        "random_forest": "\\textbf{Random Forest}",
        "hist_gradient_boosting": "HistGradientBoosting",
    }
    linhas_comp = [
        "\\begin{table}[htbp]",
        "\\centering",
        "\\caption{Desempenho comparativo na validação cruzada temporal (5 folds) e no conjunto de teste hold-out (3.509 horas).}",
        "\\label{tab:comparacao-modelos}",
        "\\small",
        "\\begin{tabular}{lcccc}",
        "\\toprule",
        "Modelo & MAE CV (kW) & IC 95\\% (kW) & MAE Teste (kW) & $R^2$ Teste \\\\",
        "\\midrule",
    ]
    for _, r in df_comp.iterrows():
        m = nomes_modelos.get(r["modelo"], _esc(r["modelo"]))
        mae_cv = f"{_fmt_pt(r['cv_mae_media_kw'])} $\\pm$ {_fmt_pt(r['cv_mae_std_kw'])}"
        ic = f"$\\pm$ {_fmt_pt(r['cv_mae_ic95_kw'])}"
        mae_te = _fmt_pt(r["teste_mae_kw"])
        r2_te = _fmt_pt(r["teste_r2"])
        if r["modelo"] == "random_forest":
            mae_cv = f"\\textbf{{{mae_cv}}}"
            mae_te = f"\\textbf{{{mae_te}}}"
            r2_te = f"\\textbf{{{r2_te}}}"
        linhas_comp.append(f"{m} & {mae_cv} & {ic} & {mae_te} & {r2_te} \\\\")
    linhas_comp.extend(["\\bottomrule", "\\end{tabular}", "\\end{table}"])
    (pasta_tab / "e4_comparacao_modelos.tex").write_text("\n".join(linhas_comp) + "\n", encoding="utf-8")

    # 2. Tabela da regra operacional (E4)
    df_op = pd.read_csv(pasta_tab / "e4_regra_decisao_operacional.csv")
    linhas_op = [
        "\\begin{table}[htbp]",
        "\\centering",
        "\\caption{Simulação da regra operacional de acionamento ($\\ge 1{,}47\\text{ kW}$ com margem inferior de 95\\%) no conjunto de teste.}",
        "\\label{tab:regra-operacional}",
        "\\small",
        "\\begin{tabular}{lccccc}",
        "\\toprule",
        "Modelo & Margem 95\\% (kW) & Horas Ligadas & Falsos Positivos & Precisão Op. & Cobertura Útil \\\\",
        "\\midrule",
    ]
    for _, r in df_op.iterrows():
        m = nomes_modelos.get(r["modelo"], _esc(r["modelo"]))
        margem = _fmt_pt(r["ajuste_quantil_5pct_kw"])
        horas = int(r["horas_acionamento_seguro"])
        fp = int(r["falsos_positivos_risco_desarme"])
        prec = f"{_fmt_pt(r['precisao_operacional'] * 100, 2)}\\%"
        cob = f"{_fmt_pt(r['cobertura_janelas_uteis'] * 100, 2)}\\%"
        linhas_op.append(f"{m} & {margem} & {horas} & {fp} & {prec} & {cob} \\\\")
    linhas_op.extend(["\\bottomrule", "\\end{tabular}", "\\end{table}"])
    (pasta_tab / "e4_regra_decisao_operacional.tex").write_text("\n".join(linhas_op) + "\n", encoding="utf-8")

    # 3. Tabela de erros estratificados por regime (E5)
    df_reg = pd.read_csv(pasta_tab / "e5_erros_estratificados_regime.csv")
    linhas_reg = [
        "\\begin{table}[htbp]",
        "\\centering",
        "\\caption{Análise estratificada de erros do modelo vencedor (Random Forest) por regime operacional no conjunto de teste.}",
        "\\label{tab:erros-estratificados}",
        "\\small",
        "\\begin{tabular}{lcccc}",
        "\\toprule",
        "Regime Operacional & Horas (\\%) & Potência Média (kW) & MAE (kW) & Viés Médio (kW) \\\\",
        "\\midrule",
    ]
    for _, r in df_reg.iterrows():
        reg = _esc(r["regime"])
        hrs = f"{int(r['n_horas'])} ({_fmt_pt(r['pct_amostra'], 1)}\\%)"
        pot = _fmt_pt(r["potencia_real_media_kw"])
        mae = _fmt_pt(r["mae_kw"])
        vies = _fmt_pt(r["vies_medio_kw"])
        linhas_reg.append(f"{reg} & {hrs} & {pot} & {mae} & {vies} \\\\")
    linhas_reg.extend(["\\bottomrule", "\\end{tabular}", "\\end{table}"])
    (pasta_tab / "e5_erros_estratificados_regime.tex").write_text("\n".join(linhas_reg) + "\n", encoding="utf-8")

    # 4. Tabela de importancia por permutacao (Top 6 - E5)
    df_imp = pd.read_csv(pasta_tab / "e5_importancia_atributos.csv").head(6)
    linhas_imp = [
        "\\begin{table}[htbp]",
        "\\centering",
        "\\caption{Principais atributos preditivos segundo a importância por permutação ($\\Delta\\text{MAE}$) no conjunto de teste.}",
        "\\label{tab:importancia-atributos}",
        "\\small",
        "\\begin{tabular}{lcc}",
        "\\toprule",
        "Atributo & $\\Delta$MAE por Permutação (kW) & Importância por Impureza (MDI) \\\\",
        "\\midrule",
    ]
    for _, r in df_imp.iterrows():
        attr = f"\\texttt{{{_esc(r['atributo'])}}}"
        delta = f"{_fmt_pt(r['importancia_permutacao_delta_mae_kw'], 5)} $\\pm$ {_fmt_pt(r['importancia_permutacao_std_kw'], 5)}"
        mdi = _fmt_pt(r["importancia_impureza_mdi"], 5)
        linhas_imp.append(f"{attr} & {delta} & {mdi} \\\\")
    linhas_imp.extend(["\\bottomrule", "\\end{tabular}", "\\end{table}"])
    (pasta_tab / "e5_importancia_atributos.tex").write_text("\n".join(linhas_imp) + "\n", encoding="utf-8")