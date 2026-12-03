"""Comparação estatística, interpretação e geração de TODAS as tabelas/figuras.

Nada do artigo é digitado à mão: este módulo grava
  * reports/tables/*.csv e *.tex  (tabelas do artigo via \\input)
  * reports/tables/numeros.tex    (macros \\NTotal, \\MelhorModelo, ... usadas no texto)
  * reports/figures/*.png
  * o bloco de resultados do README (entre marcadores).
"""
from __future__ import annotations

import json
import re

import numpy as np
import pandas as pd
from sklearn.inspection import permutation_importance
from sklearn.metrics import (balanced_accuracy_score, confusion_matrix, f1_score,
                             precision_recall_fscore_support, recall_score)

from src.evaluation import stats as st
from src.evaluation.plots import cores_classes, estilo, salvar
from src.utils import CINZA, PALETA, RAIZ, ROTULOS_CLASSES, ROTULOS_MODELOS, caminho, log

ROT_ATRIB = {"idade": "Idade", "renda_pc_sm": "Renda per capita", "sexo": "Sexo",
             "cor_raca": "Cor/raça", "regiao": "Região", "zona": "Zona (urbana/rural)",
             "recorte_local": "Recorte local"}


# ------------------------------------------------------------------ formato


def br(x: float, casas: int = 3) -> str:
    if x is None or (isinstance(x, float) and np.isnan(x)):
        return "--"
    return f"{x:.{casas}f}".replace(".", ",")


def pct(x: float, casas: int = 1) -> str:
    return br(x, casas) + "%"


def p_fmt(p: float) -> str:
    return "< 0,001" if p < 0.001 else br(p, 3)


def p_rel(p: float) -> str:
    """p com o sinal: '< 0,001' ou '= 0,030' (para usar como 'p \\Macro')."""
    return "< 0,001" if p < 0.001 else "= " + br(p, 3)


def tex(s: str) -> str:
    s = str(s)
    for a, b in [("\\", r"\textbackslash{}"), ("&", r"\&"), ("%", r"\%"), ("_", r"\_"),
                 ("#", r"\#"), ("{", r"\{"), ("}", r"\}"), ("<", r"$<$"), ("±", r"$\pm$"),
                 ("≈", r"$\approx$"), ("δ", r"$\delta$"), ("χ²", r"$\chi^2$"), ("×", r"$\times$"),
                 ("≥", r"$\geq$")]:
        s = s.replace(a, b)
    return s


def tabela_tex(df: pd.DataFrame, colunas: str, legenda: str, rotulo: str, pequena: bool = True,
               ajustar: bool = False) -> str:
    linhas = [r"\begin{table}[htbp]", r"\centering", r"\caption{" + legenda + "}", r"\label{" + rotulo + "}"]
    if pequena:
        linhas.append(r"\small")
    if ajustar:
        linhas.append(r"\resizebox{\linewidth}{!}{%")
    linhas += [r"\begin{tabular}{" + colunas + "}", r"\toprule",
               " & ".join(rf"\textbf{{{tex(c)}}}" for c in df.columns) + r" \\", r"\midrule"]
    for _, row in df.iterrows():
        linhas.append(" & ".join(tex(v) for v in row.tolist()) + r" \\")
    linhas += [r"\bottomrule", r"\end{tabular}" + ("}" if ajustar else ""), r"\end{table}"]
    return "\n".join(linhas) + "\n"


def faixa_renda(v: float) -> str:
    if v is None or np.isnan(v):
        return "não informada"
    lim = [0, 0.25, 0.5, 1, 2, np.inf]
    nomes = ["até 1/4 SM", "1/4 a 1/2 SM", "1/2 a 1 SM", "1 a 2 SM", "mais de 2 SM"]
    for a, b, n in zip(lim[:-1], lim[1:], nomes):
        if a <= v < b:
            return n
    return nomes[-1]


# --------------------------------------------------------------- principal


def executar(res: dict, eda: dict, cfg: dict, seed: int) -> dict:
    import matplotlib.pyplot as plt

    estilo()
    figs = caminho(cfg, "saidas", "figuras")
    tabs = caminho(cfg, "saidas", "tabelas")
    alpha = cfg["teste_estatistico"]["alpha"]
    ordem_simples = cfg["ordem_simplicidade"]
    classes = res["classes"]
    k = len(classes)
    cod = {c: i for i, c in enumerate(classes)}
    y_te = res["y_teste"]
    yt_cod = np.array([cod[c] for c in y_te])

    scores = res["scores"]
    matriz = scores.pivot(index="fold", columns="modelo", values="val_f1_macro")[list(res["finais"])]
    n_tr_fold, n_va_fold = np.mean(res["folds_tamanhos"], axis=0)
    razao = n_va_fold / n_tr_fold

    # ---------------- resumo por modelo (CV + teste)
    linhas = []
    boot = {}
    for nome in matriz.columns:
        x = matriz[nome].to_numpy()
        lo, hi = st.ic_nadeau_bengio(x, razao, alpha)
        yp = np.array([cod[c] for c in res["preds"][nome]])
        f1_te = st.f1_macro_codigos(yt_cod, yp, k)
        blo, bhi, dist = st.bootstrap_f1_macro(yt_cod, yp, k, cfg["teste_estatistico"]["bootstrap_reamostragens"], seed, alpha)
        boot[nome] = dist
        linhas.append({
            "modelo": nome, "familia": res["familias"][nome], "cv_media": x.mean(), "cv_dp": x.std(ddof=1),
            "cv_ic_lo": lo, "cv_ic_hi": hi,
            "cv_bal_acc": scores.loc[scores["modelo"] == nome, "val_balanced_accuracy"].mean(),
            "treino_media": scores.loc[scores["modelo"] == nome, "tr_f1_macro"].mean(),
            "teste_f1": f1_te, "teste_ic_lo": blo, "teste_ic_hi": bhi,
            "teste_bal_acc": balanced_accuracy_score(y_te, res["preds"][nome]),
            "teste_acc": float((res["preds"][nome] == y_te).mean()),
            "grade": json.dumps(res["grades"][nome], ensure_ascii=False),
            "escolhidos": json.dumps(res["params_finais"][nome], ensure_ascii=False),
        })
    resumo = pd.DataFrame(linhas).set_index("modelo")
    base = resumo.loc["baseline_majoritaria", "cv_media"]
    base_te = resumo.loc["baseline_majoritaria", "teste_f1"]
    resumo["ganho_vs_baseline_pct"] = (resumo["cv_media"] / base - 1) * 100 if base > 0 else np.nan
    resumo["ganho_teste_pct"] = (resumo["teste_f1"] / base_te - 1) * 100 if base_te > 0 else np.nan
    resumo = resumo.sort_values("cv_media", ascending=False)
    resumo.to_csv(tabs / "tabela-resultados-modelos.csv")
    matriz.to_csv(tabs / "tabela-cv-f1-por-fold.csv")

    campeao = resumo.index[0]
    segundo = resumo.index[1]

    # ---------------- testes estatísticos
    fr = st.friedman_nemenyi(matriz, alpha)
    pares = st.comparar_pares(matriz, razao, alpha)
    pares.to_csv(tabs / "tabela-testes-pareados.csv", index=False)
    fr["pares"].to_csv(tabs / "tabela-nemenyi.csv", index=False)
    pd.DataFrame({"rank_medio": fr["ranks_medios"]}).to_csv(tabs / "tabela-friedman-ranks.csv")

    def par(a, b):
        r = pares[((pares.modelo_a == a) & (pares.modelo_b == b)) | ((pares.modelo_a == b) & (pares.modelo_b == a))].iloc[0].copy()
        if r.modelo_a != a:  # orienta a diferença como a - b
            r["dif_media"], r["ic_lo"], r["ic_hi"] = -r["dif_media"], -r["ic_hi"], -r["ic_lo"]
            r["cliff_delta"] = -r["cliff_delta"]
        return r

    empatados = [m for m in matriz.columns if m == campeao or not par(campeao, m)["significativo"]]
    recomendado = min(empatados, key=lambda m: ordem_simples.index(m))
    aprendeu = all(par(campeao, b)["significativo"] and par(campeao, b)["dif_media"] > 0
                   for b in ("baseline_majoritaria", "baseline_estratificada"))
    p_seg = par(campeao, segundo)
    interpretado = recomendado if not recomendado.startswith("baseline") else campeao

    empatados_outros = [m for m in empatados if m != campeao]
    criterio = "Wilcoxon-Holm e t corrigido de Nadeau–Bengio"
    if not empatados_outros:
        frase = (f"O {ROTULOS_MODELOS[campeao]} supera todos os demais com diferença estatisticamente "
                 f"significativa ({criterio}, alpha = {br(alpha, 2)}); é o modelo recomendado.")
    else:
        nomes = ", ".join(ROTULOS_MODELOS[m] for m in empatados_outros)
        frase = (f"Os dados não sustentam diferença entre o {ROTULOS_MODELOS[campeao]} (campeão da CV) e: {nomes} "
                 f"({criterio}); contra o 2º colocado, a diferença foi de {br(p_seg['dif_media'] * 100, 1)} ponto(s) "
                 f"percentual(is) (Wilcoxon-Holm p {p_rel(p_seg['p_wilcoxon_holm'])}, t corrigido p "
                 f"{p_rel(p_seg['p_nb_holm'])}). Entre os empatados, recomenda-se o mais simples: "
                 f"{ROTULOS_MODELOS[recomendado]}.")
    log(frase)

    # McNemar: recomendado x campeão (ou campeão x regressão logística)
    outro = campeao if recomendado != campeao else ("regressao_logistica" if campeao != "regressao_logistica" else segundo)
    mc = st.mcnemar(y_te, res["preds"][recomendado], res["preds"][outro])
    dif_boot = boot[recomendado] - boot[outro]
    mc["par"] = f"{ROTULOS_MODELOS[recomendado]} x {ROTULOS_MODELOS[outro]}"
    mc["dif_f1_ic"] = (float(np.quantile(dif_boot, alpha / 2)), float(np.quantile(dif_boot, 1 - alpha / 2)))

    # ---------------- figura: comparação com barras de erro
    fig, ax = plt.subplots(figsize=(6.6, 3.3))
    ordem = resumo.index.tolist()[::-1]
    cor = {m: (CINZA if m.startswith("baseline") else PALETA[0]) for m in ordem}
    cor[recomendado] = PALETA[1]
    yy = np.arange(len(ordem))
    ax.barh(yy, resumo.loc[ordem, "cv_media"], color=[cor[m] for m in ordem], height=0.6)
    ax.errorbar(resumo.loc[ordem, "cv_media"], yy,
                xerr=[resumo.loc[ordem, "cv_media"] - resumo.loc[ordem, "cv_ic_lo"],
                      resumo.loc[ordem, "cv_ic_hi"] - resumo.loc[ordem, "cv_media"]],
                fmt="none", ecolor="#191919", elinewidth=1, capsize=3)
    for i, m in enumerate(ordem):
        ax.text(resumo.loc[m, "cv_ic_hi"] + 0.005, i, br(resumo.loc[m, "cv_media"]), va="center", fontsize=8)
    ax.set_yticks(yy, [ROTULOS_MODELOS[m] for m in ordem])
    ax.set_xlabel("F1-macro na validação cruzada (média, IC 95% Nadeau–Bengio)")
    ax.set_xlim(0, resumo["cv_ic_hi"].max() * 1.15)
    ax.set_title(f"F1-macro por modelo — {len(matriz)} folds pareados (laranja = recomendado)")
    salvar(fig, figs, "figura-comparacao-modelos.png")

    # ---------------- figura: diagrama de diferença crítica (Nemenyi)
    rk = fr["ranks_medios"]
    fig, ax = plt.subplots(figsize=(6.6, 2.4))
    ax.set_xlim(1, fr["k"])
    ax.invert_xaxis()
    ax.set_ylim(0, 1)
    ax.set_yticks([])
    ax.grid(False)
    for s in ("left", "right", "top"):
        ax.spines[s].set_visible(False)
    for i, (m, r) in enumerate(rk.items()):
        y = 0.85 - i * (0.7 / max(1, len(rk) - 1))
        ax.plot([r, r], [0, y], color="#888888", linewidth=0.8)
        ax.plot(r, 0, "o", color=PALETA[1] if m == recomendado else PALETA[0], markersize=6)
        ax.text(r, y + 0.02, f"{ROTULOS_MODELOS[m]} ({br(r, 2)})", ha="center", fontsize=7.5)
    ax.plot([rk.iloc[0], rk.iloc[0] + fr["cd"]], [0.95, 0.95], color="#191919", linewidth=2)
    ax.text(rk.iloc[0] + fr["cd"] / 2, 0.97, f"CD = {br(fr['cd'], 2)}", ha="center", fontsize=8)
    ax.set_xlabel("rank médio (1 = melhor)")
    ax.set_title(f"Diferença crítica de Nemenyi — Friedman p {p_rel(fr['p'])}", pad=18)
    salvar(fig, figs, "figura-diferenca-critica.png")

    # ---------------- matriz de confusão e métricas por classe (modelo interpretado)
    yp_i = res["preds"][interpretado]
    ordem_cls = [c for c in cfg["alvo"]["classes"] if c in classes]
    cm = confusion_matrix(y_te, yp_i, labels=ordem_cls, normalize="true")
    fig, ax = plt.subplots(figsize=(5.6, 4.6))
    im = ax.imshow(cm * 100, cmap="Blues", vmin=0, vmax=100)
    rot = [ROTULOS_CLASSES[c] for c in ordem_cls]
    ax.set_xticks(range(k), rot, rotation=30, ha="right", fontsize=7.5)
    ax.set_yticks(range(k), rot, fontsize=7.5)
    ax.grid(False)
    for i in range(k):
        for j in range(k):
            ax.text(j, i, f"{cm[i, j] * 100:.0f}", ha="center", va="center", fontsize=7.5,
                    color="white" if cm[i, j] > 0.55 else "#191919")
    ax.set_xlabel("motivo previsto")
    ax.set_ylabel("motivo declarado")
    fig.colorbar(im, ax=ax, label="% da linha (recall)", shrink=0.8)
    ax.set_title(f"Matriz de confusão no teste — {ROTULOS_MODELOS[interpretado]}")
    salvar(fig, figs, "figura-matriz-confusao.png")

    prec, rec, f1c, sup = precision_recall_fscore_support(y_te, yp_i, labels=ordem_cls, zero_division=0)
    por_classe = pd.DataFrame({"Motivo": rot, "Precisão": [br(v) for v in prec], "Recall": [br(v) for v in rec],
                               "F1": [br(v) for v in f1c], "Suporte (teste)": sup})
    por_classe.to_csv(tabs / "tabela-metricas-por-classe.csv", index=False)

    # ---------------- importância por permutação (no teste, atributos originais)
    imps = {}
    for nome in dict.fromkeys([interpretado, "regressao_logistica"]):
        pi = permutation_importance(res["finais"][nome], res["X_teste"], y_te, scoring="f1_macro",
                                    n_repeats=cfg["interpretacao"]["permutation_repeats"],
                                    random_state=seed, n_jobs=1)
        imps[nome] = pd.DataFrame({"atributo": res["X_teste"].columns, "media": pi.importances_mean,
                                   "dp": pi.importances_std}).sort_values("media", ascending=False)
        imps[nome].to_csv(tabs / f"tabela-importancia-{nome.replace('_', '-')}.csv", index=False)
    imp = imps[interpretado].iloc[::-1]
    fig, ax = plt.subplots(figsize=(6.0, 2.8))
    ax.barh([ROT_ATRIB[a] for a in imp["atributo"]], imp["media"], xerr=imp["dp"], color=PALETA[0],
            height=0.6, error_kw={"elinewidth": 1, "capsize": 2})
    ax.set_xlabel("queda do F1-macro ao embaralhar o atributo (teste)")
    ax.set_title(f"Importância por permutação — {ROTULOS_MODELOS[interpretado]}")
    salvar(fig, figs, "figura-importancia-atributos.png")
    top = imps[interpretado]["atributo"].tolist()

    # ---------------- análise de erros: FP, FN e caso limítrofe (classe foco)
    foco = cfg["interpretacao"]["classe_foco"]
    proba = res["probas"][interpretado]
    cls_modelo = list(res["finais"][interpretado].classes_)
    jf = cls_modelo.index(foco)
    meta = res["X_teste"].copy()
    meta["declarado"], meta["previsto"] = y_te, yp_i
    meta["p_foco"] = proba[:, jf]
    ordenado = np.sort(proba, axis=1)
    meta["margem"] = ordenado[:, -1] - ordenado[:, -2]
    meta["p_previsto"] = ordenado[:, -1]
    casos = []
    fp = meta[(meta.previsto == foco) & (meta.declarado != foco)]
    fn = meta[(meta.declarado == foco) & (meta.previsto != foco)]
    if len(fp):
        casos.append(("Falso positivo", fp.sort_values("p_foco", ascending=False).iloc[0]))
    if len(fn):
        casos.append(("Falso negativo", fn.sort_values("p_foco").iloc[0]))
    casos.append(("Caso limítrofe", meta.sort_values("margem").iloc[0]))
    erros = pd.DataFrame([{
        "Tipo": t, "Perfil": f"{r['sexo']}, {int(r['idade'])} anos, {r['cor_raca'] if isinstance(r['cor_raca'], str) else 'cor ignorada'}, "
                             f"{r['regiao']}, {r['zona'].lower()}, renda {faixa_renda(r['renda_pc_sm'])}",
        "Declarado": ROTULOS_CLASSES[r["declarado"]], "Previsto": ROTULOS_CLASSES[r["previsto"]],
        f"P({ROTULOS_CLASSES[foco]})": br(r["p_foco"], 2), "Margem top-2": br(r["margem"], 2),
    } for t, r in casos])
    erros.to_csv(tabs / "tabela-analise-erros.csv", index=False)
    n_fp, n_fn = len(fp), len(fn)

    # ---------------- desempenho por subgrupo (RQ-ÉT-02)
    linhas_sub = []
    for var in cfg["interpretacao"]["subgrupos"]:
        s = res["X_teste"][var].fillna("Ignorado")
        for nivel in sorted(s.unique()):
            m = (s == nivel).to_numpy()
            if m.sum() < 30:
                continue
            linhas_sub.append({
                "variavel": var, "grupo": nivel, "n": int(m.sum()),
                # rótulos = classes presentes no subgrupo (declaradas ou previstas): homens não têm "gravidez"
                "f1_macro": f1_score(y_te[m], yp_i[m], average="macro", zero_division=0),
                "bal_acc": balanced_accuracy_score(y_te[m], yp_i[m]),
                "recall_foco": recall_score(y_te[m] == foco, yp_i[m] == foco, zero_division=0),
            })
    # recorte local: Pernambuco (UF 26) — relevância para Petrolina/Sertão
    uf = res["teste_meta"]["uf"].to_numpy()
    for nome_uf, m in (("Pernambuco", uf == 26), ("Nordeste exceto PE", (uf // 10 == 2) & (uf != 26))):
        if m.sum() >= 30:
            linhas_sub.append({
                "variavel": "recorte_local", "grupo": nome_uf, "n": int(m.sum()),
                "f1_macro": f1_score(y_te[m], yp_i[m], average="macro", zero_division=0),
                "bal_acc": balanced_accuracy_score(y_te[m], yp_i[m]),
                "recall_foco": recall_score(y_te[m] == foco, yp_i[m] == foco, zero_division=0),
            })
    sub = pd.DataFrame(linhas_sub)
    sub.to_csv(tabs / "tabela-subgrupos.csv", index=False)
    gaps = sub.groupby("variavel")["f1_macro"].agg(lambda s: s.max() - s.min())
    pior = sub.sort_values("f1_macro").iloc[0]

    paineis = list(cfg["interpretacao"]["subgrupos"]) + (["recorte_local"] if (sub.variavel == "recorte_local").any() else [])
    fig, axes = plt.subplots(1, len(paineis), figsize=(2.1 * len(paineis), 2.9), sharex=True)
    for ax, var in zip(np.atleast_1d(axes), paineis):
        d = sub[sub.variavel == var].sort_values("f1_macro")
        ax.barh(d["grupo"].astype(str), d["f1_macro"], color=PALETA[0], height=0.6)
        ax.axvline(resumo.loc[interpretado, "teste_f1"], color="#191919", linestyle="--", linewidth=1)
        ax.set_title(ROT_ATRIB[var], fontsize=9)
        ax.tick_params(axis="y", labelsize=7)
    fig.supxlabel("F1-macro no teste (tracejado = geral)", fontsize=8.5, color="#666666")
    fig.suptitle(f"Desempenho por subgrupo — {ROTULOS_MODELOS[interpretado]}", x=0.01, ha="left",
                 fontsize=10.5, fontweight="bold")
    fig.tight_layout()
    salvar(fig, figs, "figura-subgrupos.png")

    # ---------------- tabelas LaTeX
    t_mod = pd.DataFrame({
        "Modelo": [ROTULOS_MODELOS[m] for m in resumo.index],
        "Família": resumo["familia"],
        "Grade testada": [_grade_curta(g) for g in resumo["grade"]],
        "Escolhido": [_grade_curta(g) for g in resumo["escolhidos"]],
        "F1 CV (média ± dp)": [f"{br(a)} ± {br(b)}" for a, b in zip(resumo.cv_media, resumo.cv_dp)],
        "IC 95% CV": [f"[{br(a)}; {br(b)}]" for a, b in zip(resumo.cv_ic_lo, resumo.cv_ic_hi)],
        "F1 teste [IC 95%]": [f"{br(a)} [{br(b)}; {br(c)}]" for a, b, c in zip(resumo.teste_f1, resumo.teste_ic_lo, resumo.teste_ic_hi)],
        "Ganho vs. majoritária": [pct(g, 0) if np.isfinite(g) else "--" for g in resumo.ganho_vs_baseline_pct],
    })
    (tabs / "tabela-modelos.tex").write_text(tabela_tex(
        t_mod, "llp{3.2cm}p{2.6cm}cccc",
        r"F1-macro (métrica primária) por modelo: validação cruzada aninhada 5$\times$3 agrupada por domicílio "
        r"(IC 95\% com correção de Nadeau--Bengio) e conjunto de teste tocado uma única vez (IC por bootstrap com "
        + str(cfg["teste_estatistico"]["bootstrap_reamostragens"]) + r" reamostragens). Ganho relativo ao baseline majoritário na CV.",
        "tab:modelos", ajustar=True),
        encoding="utf-8")

    sel = pares[(pares.modelo_a == campeao) | (pares.modelo_b == campeao)]
    t_par = []
    for _, r in sel.iterrows():
        outro_m = r.modelo_b if r.modelo_a == campeao else r.modelo_a
        rr = par(campeao, outro_m)
        t_par.append({"Comparação": f"{ROTULOS_MODELOS[campeao]} vs. {ROTULOS_MODELOS[outro_m]}",
                      "Dif. F1 [IC 95%]": f"{br(rr['dif_media'])} [{br(rr['ic_lo'])}; {br(rr['ic_hi'])}]",
                      "p Wilcoxon (Holm)": p_fmt(rr["p_wilcoxon_holm"]),
                      "p t-NB (Holm)": p_fmt(rr["p_nb_holm"]),
                      "Cliff δ": f"{br(rr['cliff_delta'], 2)} ({rr['magnitude']})",
                      "Decisão": "rejeita H0" if rr["significativo"] else "não rejeita H0"})
    (tabs / "tabela-testes.tex").write_text(tabela_tex(
        pd.DataFrame(t_par), "lccccc",
        rf"Comparações pareadas do campeão da CV contra os demais ({len(matriz)} folds idênticos). "
        r"H0: mediana das diferenças de F1-macro igual a zero. Holm corrige as "
        + str(len(pares)) + r" comparações; t-NB = t pareado corrigido de Nadeau--Bengio. "
        rf"Teste global de Friedman: $\chi^2$ = {br(fr['chi2'], 1)}, p {tex(p_rel(fr['p']))}. "
        r"Decisão: rejeita H0 só se Wilcoxon-Holm \emph{e} t-NB-Holm < 0,05.",
        "tab:testes", ajustar=True), encoding="utf-8")

    (tabs / "tabela-classes.tex").write_text(tabela_tex(
        por_classe, "lcccc", f"Métricas por motivo no teste — {ROTULOS_MODELOS[interpretado]}.", "tab:classes"),
        encoding="utf-8")

    t_sub = sub.assign(Variável=sub.variavel.map(ROT_ATRIB), Grupo=sub.grupo, n=sub.n,
                       **{"F1-macro": sub.f1_macro.map(br), "Acurácia bal.": sub.bal_acc.map(br),
                          f"Recall {ROTULOS_CLASSES[foco].lower()}": sub.recall_foco.map(br)})
    t_sub = t_sub[["Variável", "Grupo", "n", "F1-macro", "Acurácia bal.", f"Recall {ROTULOS_CLASSES[foco].lower()}"]]
    (tabs / "tabela-subgrupos.tex").write_text(tabela_tex(
        t_sub, "llrccc", f"Desempenho por subgrupo no teste — {ROTULOS_MODELOS[interpretado]} (grupos com n $\\geq$ 30).",
        "tab:subgrupos"), encoding="utf-8")

    (tabs / "tabela-erros.tex").write_text(tabela_tex(
        erros, "lp{6.5cm}llcc", f"Três erros reais do modelo {ROTULOS_MODELOS[interpretado]} no teste "
        f"(classe foco: {ROTULOS_CLASSES[foco].lower()}). Renda em faixas para evitar reidentificação.",
        "tab:erros", ajustar=True),
        encoding="utf-8")

    # ---------------- macros para o texto do artigo e dos slides
    r_c, r_i = resumo.loc[campeao], resumo.loc[interpretado]
    macros = {
        "NTotal": f"{eda['n_total']:,}".replace(",", "."), "NTreino": f"{eda['n_treino']:,}".replace(",", "."),
        "NTeste": f"{eda['n_teste']:,}".replace(",", "."),
        "Anos": ", ".join(map(str, eda["anos"][:-1])) + " e " + str(eda["anos"][-1]) if len(eda["anos"]) > 1 else str(eda["anos"][0]),
        "NFolds": str(len(matriz)), "NModelos": str(fr["k"]),
        "MaiorClasse": ROTULOS_CLASSES[eda["maior_classe"]].lower(), "MaiorClassePct": pct(eda["maior_classe_pct"]),
        "MenorClasse": ROTULOS_CLASSES[eda["menor_classe"]].lower(), "MenorClassePct": pct(eda["menor_classe_pct"]),
        "RazaoDesbal": br(eda["razao_desbalanceamento"], 1),
        "TrabalhoHomens": pct(eda["trabalho_homens_pct"]), "TrabalhoMulheres": pct(eda["trabalho_mulheres_pct"]),
        "GravidezMulheres": pct(eda["gravidez_mulheres_pct"]), "RendaNulos": pct(eda["renda_nulos_pct"]),
        "RendaMediana": br(eda["renda_mediana_sm"], 2), "CorNulos": pct(eda["cor_nulos_pct"], 2),
        "DesinteresseNordeste": pct(eda.get("desinteresse_nordeste_pct", float("nan"))),
        "TetoAcuracia": pct(eda["teto_acuracia_pct"]),
        "TrabalhoPonderado": pct(eda["trabalho_ponderado_pct"]), "DesinteressePonderado": pct(eda["desinteresse_ponderado_pct"]),
        "TrabalhoPE": pct(eda.get("trabalho_pe_pct", float("nan"))), "DesinteressePE": pct(eda.get("desinteresse_pe_pct", float("nan"))),
        "NPETreino": str(eda.get("n_pe_treino", 0)), "NPerfis": f"{eda['n_perfis']:,}".replace(",", "."),
        "Campeao": ROTULOS_MODELOS[campeao], "Segundo": ROTULOS_MODELOS[segundo],
        "Recomendado": ROTULOS_MODELOS[recomendado], "Interpretado": ROTULOS_MODELOS[interpretado],
        "CampeaoCV": br(r_c.cv_media), "CampeaoCVdp": br(r_c.cv_dp),
        "CampeaoICLo": br(r_c.cv_ic_lo), "CampeaoICHi": br(r_c.cv_ic_hi),
        "CampeaoTeste": br(r_c.teste_f1), "CampeaoTesteLo": br(r_c.teste_ic_lo), "CampeaoTesteHi": br(r_c.teste_ic_hi),
        "InterpretadoCV": br(r_i.cv_media), "InterpretadoTeste": br(r_i.teste_f1),
        "InterpretadoTesteLo": br(r_i.teste_ic_lo), "InterpretadoTesteHi": br(r_i.teste_ic_hi),
        "InterpretadoBalAcc": br(r_i.teste_bal_acc), "InterpretadoAcc": pct(r_i.teste_acc * 100),
        "InterpretadoTreino": br(r_i.treino_media),
        "BaseCV": br(base), "BaseTeste": br(base_te),
        "BaseEstCV": br(resumo.loc["baseline_estratificada", "cv_media"]),
        "BaseAcc": pct(resumo.loc["baseline_majoritaria", "teste_acc"] * 100),
        "GanhoBase": pct(resumo.loc[interpretado, "ganho_vs_baseline_pct"], 0),
        "GanhoBaseEst": pct((r_i.cv_media / resumo.loc["baseline_estratificada", "cv_media"] - 1) * 100, 0),
        "FriedmanChi": br(fr["chi2"], 1), "FriedmanP": p_rel(fr["p"]),
        "FriedmanDecisao": "rejeita-se" if fr["p"] < alpha else "não se rejeita",
        "NemenyiCD": br(fr["cd"], 2),
        "DifSegundo": br(p_seg["dif_media"]), "DifSegundoPP": br(p_seg["dif_media"] * 100, 1),
        "DifSegundoLo": br(p_seg["ic_lo"]), "DifSegundoHi": br(p_seg["ic_hi"]),
        "PSegundo": p_rel(p_seg["p_wilcoxon_holm"]), "PSegundoNB": p_rel(p_seg["p_nb_holm"]),
        "CliffSegundo": br(p_seg["cliff_delta"], 2), "MagnitudeSegundo": p_seg["magnitude"],
        "SegundoDecisao": "é estatisticamente significativa" if p_seg["significativo"] else "não é estatisticamente significativa",
        "FraseConclusao": frase,
        "AprendeuTrivial": "sim" if aprendeu else "não",
        "RespostaCurta": "Sim, mas só parcialmente" if aprendeu else "Não de forma conclusiva",
        "RespostaFinal": ("O perfil ajuda a planejar ofertas de forma agregada, mas não substitui a escuta individual."
                          if aprendeu else "Com esses atributos, o perfil não basta para prever o motivo; a escuta individual continua indispensável."),
        "AprendeuFrase": ("Sim: o campeão supera os dois baselines com diferença significativa em todos os testes."
                          if aprendeu else "Não de forma conclusiva: o campeão não supera os dois baselines com significância."),
        "McNemarPar": mc["par"], "McNemarP": p_rel(mc["p"]), "McNemarB": str(mc["b"]), "McNemarC": str(mc["c"]),
        "McNemarDifLo": br(mc["dif_f1_ic"][0]), "McNemarDifHi": br(mc["dif_f1_ic"][1]),
        "ImportanciaUm": ROT_ATRIB[top[0]].lower(), "ImportanciaDois": ROT_ATRIB[top[1]].lower(),
        "ImportanciaTres": ROT_ATRIB[top[2]].lower(),
        "ImportanciaUltimo": ROT_ATRIB[top[-1]].lower(),
        "ImportanciaUmValor": br(imps[interpretado].iloc[0]["media"]),
        "ImportanciaLRUm": ROT_ATRIB[imps["regressao_logistica"].iloc[0]["atributo"]].lower(),
        "ClasseFoco": ROTULOS_CLASSES[foco].lower(), "NFP": str(n_fp), "NFN": str(n_fn),
        "RecallFoco": br(recall_score(y_te == foco, yp_i == foco)),
        "MelhorClasseF": ROTULOS_CLASSES[ordem_cls[int(np.argmax(f1c))]].lower(), "MelhorClasseFValor": br(f1c.max()),
        "PiorClasseF": ROTULOS_CLASSES[ordem_cls[int(np.argmin(f1c))]].lower(), "PiorClasseFValor": br(f1c.min()),
        "GapSexo": br(gaps.get("sexo", np.nan)), "GapRegiao": br(gaps.get("regiao", np.nan)),
        "GapCor": br(gaps.get("cor_raca", np.nan)), "GapZona": br(gaps.get("zona", np.nan)),
        "PiorSubgrupo": f"{ROT_ATRIB[pior.variavel].lower()} = {pior.grupo}", "PiorSubgrupoF": br(pior.f1_macro),
        "PiorSubgrupoN": str(int(pior.n)),
        "PEF": br(sub.loc[sub.grupo == "Pernambuco", "f1_macro"].iloc[0]) if (sub.grupo == "Pernambuco").any() else "--",
        "PEN": str(int(sub.loc[sub.grupo == "Pernambuco", "n"].iloc[0])) if (sub.grupo == "Pernambuco").any() else "0",
        "Seed": str(seed),
    }
    with (tabs / "numeros.tex").open("w", encoding="utf-8") as f:
        f.write("% gerado por src/evaluation/avaliacao.py — NÃO editar à mão\n")
        for nome, valor in macros.items():
            assert re.fullmatch(r"[A-Za-z]+", nome), nome
            f.write(f"\\newcommand{{\\{nome}}}{{{tex(valor)}}}\n")
    (tabs / "numeros.json").write_text(json.dumps(macros, ensure_ascii=False, indent=2), encoding="utf-8")

    _atualizar_readme(cfg, resumo, macros, recomendado)
    log(f"avaliação concluída: campeão={campeao}, recomendado={recomendado}")
    return macros


def _grade_curta(js: str) -> str:
    d = json.loads(js)
    if not d:
        return "--"
    return "; ".join(f"{k}={v}" for k, v in d.items()).replace("_", " ")


def _atualizar_readme(cfg, resumo, m, recomendado) -> None:
    readme = RAIZ / cfg["saidas"]["readme"]
    if not readme.is_file():
        return
    texto = readme.read_text(encoding="utf-8")
    ini, fim = "<!-- RESULTADOS:INICIO -->", "<!-- RESULTADOS:FIM -->"
    if ini not in texto or fim not in texto:
        return
    linhas = ["| Modelo | F1-macro CV (média ± dp) | IC 95% (CV) | F1-macro teste [IC 95%] | Ganho vs. majoritária |",
              "| ------ | ------------------------ | ----------- | ----------------------- | --------------------- |"]
    for nome, r in resumo.iterrows():
        nome_md = f"**{ROTULOS_MODELOS[nome]}**" if nome == recomendado else ROTULOS_MODELOS[nome]
        ganho = pct(r.ganho_vs_baseline_pct, 0) if np.isfinite(r.ganho_vs_baseline_pct) else "--"
        linhas.append(f"| {nome_md} | {br(r.cv_media)} ± {br(r.cv_dp)} | [{br(r.cv_ic_lo)}; {br(r.cv_ic_hi)}] | "
                      f"{br(r.teste_f1)} [{br(r.teste_ic_lo)}; {br(r.teste_ic_hi)}] | {ganho} |")
    bloco = "\n".join([
        ini,
        "_Bloco gerado automaticamente por `src/evaluation/avaliacao.py`. Não edite à mão._",
        "",
        f"**Métrica primária: F1-macro.** Base: {m['NTotal']} jovens ({m['Anos']}), {m['NFolds']} folds pareados.",
        "",
        *linhas,
        "",
        f"- **Friedman:** χ² = {m['FriedmanChi']}, p {m['FriedmanP']} → {m['FriedmanDecisao']} H0 de desempenho igual.",
        f"- **Campeão da CV vs. 2º colocado:** diferença {m['DifSegundo']} [{m['DifSegundoLo']}; {m['DifSegundoHi']}], "
        f"Wilcoxon-Holm p {m['PSegundo']}, t corrigido p {m['PSegundoNB']}, Cliff δ = {m['CliffSegundo']} ({m['MagnitudeSegundo']}).",
        f"- **Conclusão prática:** {m['FraseConclusao']}",
        f"- **Aprendeu além do trivial?** {m['AprendeuFrase']}",
        f"- **Teto empírico:** jovens com o mesmo perfil dão motivos diferentes; mesmo um classificador perfeito "
        f"sobre esses 6 atributos acertaria no máximo ≈ {m['TetoAcuracia']} (in-sample).",
        f"- **Atributos mais importantes:** {m['ImportanciaUm']}, {m['ImportanciaDois']} e {m['ImportanciaTres']}.",
        f"- **Pior subgrupo:** {m['PiorSubgrupo']} (F1-macro {m['PiorSubgrupoF']}, n = {m['PiorSubgrupoN']}).",
        "",
        "Figuras: [comparação](reports/figures/figura-comparacao-modelos.png) · "
        "[diferença crítica](reports/figures/figura-diferenca-critica.png) · "
        "[matriz de confusão](reports/figures/figura-matriz-confusao.png) · "
        "[importância](reports/figures/figura-importancia-atributos.png) · "
        "[subgrupos](reports/figures/figura-subgrupos.png)",
        fim,
    ])
    texto = texto[: texto.index(ini)] + bloco + texto[texto.index(fim) + len(fim):]
    readme.write_text(texto, encoding="utf-8")
