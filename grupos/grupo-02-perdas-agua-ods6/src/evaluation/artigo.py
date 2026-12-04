"""Tabelas e numeros do artigo (E7), gerados a partir das tabelas do pipeline.

Le os CSV de `reports/tables/` (gerados pelas etapas dados -> final) e escreve:

* `reports/tables/artigo-numeros.tex`: um comando LaTeX por numero citado no
  texto (ex.: `\\MaeRfCv`), para que nenhum numero do artigo seja digitado a mao;
* `reports/tables/artigo-tabela-*.tex`: as tabelas do artigo em `booktabs`.

O artigo (`article/artigo.tex`) so faz `\\input{}` desses arquivos. Rodar o
pipeline de novo regenera tudo; se um resultado mudar, o texto muda junto.
Nada aqui ajusta modelo ou le dados brutos: so formata o que ja foi medido.
"""
from __future__ import annotations

import json
import math
from pathlib import Path

import pandas as pd

NOMES = {
    "persistencia": "Persistência (baseline)",
    "ridge": "Ridge",
    "random_forest": "Random Forest",
    "knn": "KNN",
}
HP = {
    "max_depth": "prof.",
    "min_samples_leaf": "folha",
    "alpha": r"$\alpha$",
    "n_neighbors": "k",
    "weights": "peso",
}
CURTOS = {
    "persistencia": "Persistência",
    "ridge": "Ridge",
    "random_forest": "RF",
    "knn": "KNN",
}


# ------------------------------------------------------------------ formatacao


def num(valor: float, casas: int = 2) -> str:
    """Numero com virgula decimal (pt-BR), sinal de menos tipografico."""
    texto = f"{float(valor):.{casas}f}".replace(".", "{,}")
    return texto.replace("-", "$-$") if texto.startswith("-") else texto


def sinal(valor: float, casas: int = 2) -> str:
    """Como `num`, mas sempre com sinal (+/-)."""
    return ("+" if float(valor) >= 0 else "") + num(valor, casas)


def inteiro(valor: float) -> str:
    """Inteiro com ponto de milhar (1.458)."""
    return f"{int(round(float(valor))):,}".replace(",", ".")


def ic(inf: float, sup: float, casas: int = 2) -> str:
    return f"[{num(inf, casas)}; {num(sup, casas)}]"


def pvalor(p: float) -> str:
    """p-valor legivel. Os CSV guardam 4 casas: abaixo disso so da para dizer < 0,0001."""
    p = float(p)
    if p < 0.0001:
        return "$<0{,}0001$"
    return num(p, 4) if p < 0.001 else num(p, 3)


def valor_hp(v) -> str:
    if v is None:
        return "livre"
    if isinstance(v, float) and v.is_integer():
        return str(int(v))
    return {"distance": "distância", "uniform": "uniforme"}.get(v, str(v))


def escapar(texto: str) -> str:
    for antigo, novo in (("\\", r"\textbackslash{}"), ("&", r"\&"), ("%", r"\%"),
                         ("_", r"\_"), ("#", r"\#")):
        texto = texto.replace(antigo, novo)
    return texto


def tabela(cabecalho: list[str], linhas: list[list[str]], alinhamento: str,
           legenda: str, rotulo: str, nota: str | None = None) -> str:
    corpo = [
        "% Gerado por src/evaluation/artigo.py -- nao edite a mao.",
        "\\begin{table}[htbp]",
        "\\centering\\small",
        f"\\caption{{{legenda}}}",
        f"\\label{{{rotulo}}}",
        "\\begin{adjustbox}{max width=\\linewidth}",
        f"\\begin{{tabular}}{{{alinhamento}}}",
        "\\toprule",
        " & ".join(cabecalho) + " \\\\",
        "\\midrule",
    ]
    for linha in linhas:
        if linha == ["\\midrule"]:
            corpo.append("\\midrule")
        else:
            corpo.append(" & ".join(linha) + " \\\\")
    corpo += ["\\bottomrule", "\\end{tabular}", "\\end{adjustbox}"]
    if nota:
        corpo.append(f"\\par\\smallskip\\parbox{{0.95\\linewidth}}{{\\footnotesize {nota}}}")
    corpo.append("\\end{table}")
    return "\n".join(corpo) + "\n"


# -------------------------------------------------------------------- tabelas


def _ler(tabelas: Path, nome: str) -> pd.DataFrame:
    caminho = tabelas / f"{nome}.csv"
    if not caminho.is_file():
        raise SystemExit(f"[artigo] falta {caminho}: rode antes as etapas avaliacao e final")
    return pd.read_csv(caminho)


def tabela_cv(cv: pd.DataFrame) -> str:
    linhas = []
    for _, r in cv.sort_values("posicao").iterrows():
        nome = NOMES[r["modelo"]]
        if int(r["posicao"]) == 1:
            nome = f"\\textbf{{{nome}}}"
        hp = json.loads(r["hiperparametros_mais_frequentes"])
        hp_txt = ", ".join(f"{HP.get(k, k)}={valor_hp(v)}" for k, v in hp.items()) or "—"
        linhas.append([
            nome,
            f"{num(r['mae_media_pp'])} $\\pm$ {num(r['mae_desvio_pp'])}",
            ic(r["mae_ic95_inferior_pp"], r["mae_ic95_superior_pp"]),
            num(r["rmse_media_pp"]),
            num(r["mae_treino_media_pp"]),
            num(r["posto_medio_friedman"]),
            f"{hp_txt} ({r['folds_com_esses_hiperparametros']})",
        ])
    return tabela(
        ["Modelo", "MAE (p.p.)", "IC 95\\% corrigido", "RMSE", "MAE ajuste", "Posto", "Hiperparâmetros (folds)"],
        linhas, "lcccccl",
        "Validação cruzada repetida 5$\\times$10 aninhada no treino "
        "(média $\\pm$ desvio entre os 50 folds externos; IC com a correção de Nadeau--Bengio).",
        "tab:cv",
        "MAE de ajuste: erro na própria parte de ajuste do fold (indica sobreajuste). "
        "Posto: posto médio no teste de Friedman (1 = melhor). Fonte: "
        "\\texttt{cv-repetida-resumo.csv}.",
    )


def tabela_pares(pares: pd.DataFrame) -> str:
    linhas = []
    for _, r in pares.iterrows():
        linhas.append([
            f"{CURTOS[r['modelo_a']]} $\\times$ {CURTOS[r['modelo_b']]}",
            num(r["ganho_mae_pp"]),
            ic(r["ganho_ic95_inferior_pp"], r["ganho_ic95_superior_pp"]),
            num(r["dz_cohen"]),
            f"{int(r['folds_a_vence'])}/50",
            pvalor(r["p_holm_wilcoxon"]),
            pvalor(r["p_holm_nadeau_bengio"]),
        ])
    return tabela(
        ["A $\\times$ B", "Ganho de A", "IC 95\\% corrigido", "$d_z$", "A vence",
         "$p$ Wilcoxon", "$p$ corrigido"],
        linhas, "lcccccc",
        "Comparações pareadas por fold: ganho de MAE de A sobre B (p.p.; positivo = A erra menos).",
        "tab:pares",
        "$p$ ajustados por Holm (6 comparações). $p$ corrigido: t pareado de "
        "Nadeau--Bengio. Uma diferença só é afirmada se os dois $p$ forem $<0{,}05$ e só é "
        "chamada de relevante se o IC inteiro ficar acima de 1 p.p. Fonte: "
        "\\texttt{teste-comparacoes-pareadas.csv}.",
    )


def tabela_holdout(hold: pd.DataFrame) -> str:
    h = hold.set_index("modelo")
    linhas = []
    for modelo in ("random_forest", "persistencia"):
        r = h.loc[modelo]
        nome = NOMES[modelo] if modelo != "random_forest" else r"\textbf{Random Forest}"
        linhas.append([nome, num(r["mae_pp"]), ic(r["mae_ic95_inferior_pp"], r["mae_ic95_superior_pp"]),
                       num(r["rmse_pp"]), num(r["r2"])])
    rf = h.loc["random_forest"]
    linhas.append([r"\midrule"])
    linhas.append(["Diferença (RF $-$ persistência)", sinal(rf["delta_mae_vs_persistencia_pp"]),
                   ic(rf["delta_ic95_inferior_pp"], rf["delta_ic95_superior_pp"]), "", ""])
    return tabela(
        ["Modelo", "MAE (p.p.)", r"IC 95\% (bootstrap)", "RMSE (p.p.)", "$R^2$"],
        linhas, "lcccc",
        f"Confirmação única no holdout ({int(rf['n_municipios'])} municípios nunca usados antes).",
        "tab:holdout",
        r"IC por bootstrap de municípios (2.000 reamostragens). Fonte: \texttt{holdout-metricas.csv}.",
    )


def tabela_alerta(alerta: pd.DataFrame) -> str:
    a = alerta.set_index(["limite_pct", "modelo"])
    linhas = []
    for limite in sorted(alerta["limite_pct"].unique()):
        p, r = a.loc[(limite, "persistencia")], a.loc[(limite, "random_forest")]
        linhas.append([
            f"{int(limite)}\\%",
            str(int(p["municipios_acima"])),
            f"{int(p['falsos_negativos'])} $\\to$ {int(r['falsos_negativos'])}",
            f"{int(p['falsos_positivos'])} $\\to$ {int(r['falsos_positivos'])}",
            f"{num(p['sensibilidade'])} $\\to$ {num(r['sensibilidade'])}",
            f"{num(p['precisao'])} $\\to$ {num(r['precisao'])}",
        ])
    return tabela(
        ["Limite", "Acima", "Não alertados", "Alarmes falsos", "Sensibilidade", "Precisão"],
        linhas, "cccccc",
        r"Decisão de alerta no holdout: persistência $\to$ Random Forest.",
        "tab:alerta",
        "Acima: municípios com perda observada em 2024 acima do limite. Não alertados: "
        "falsos negativos (o erro mais caro para a meta 6.4). Fonte: "
        r"\texttt{holdout-alerta-limites.csv}.",
    )


def tabela_subgrupos(cv_sub: pd.DataFrame, hold_sub: pd.DataFrame, uf_fora: pd.DataFrame) -> str:
    def delta(df, subgrupo):
        r = df[(df["subgrupo"] == subgrupo) & (df["modelo"] == "random_forest")]
        if r.empty:
            return "—", "—"
        r = r.iloc[0]
        txt = f"{sinal(r['delta_vs_persistencia_pp'])} {ic(r['delta_ic95_inferior_pp'], r['delta_ic95_superior_pp'])}"
        return txt, str(int(r["n_municipios"]))

    def rotulo_cv(sub):
        return sub.replace("Nordeste (teste)", "Nordeste (treino)")

    ordem = ["Nordeste (teste)", "PE+BA", "RIDE Petrolina-Juazeiro"] + sorted(
        s for s in hold_sub["subgrupo"].unique() if s.startswith("UF ")
    )
    linhas = []
    for sub in ordem:
        d_cv, n_cv = delta(cv_sub, rotulo_cv(sub))
        d_h, n_h = delta(hold_sub, sub)
        pequeno = bool(hold_sub.loc[hold_sub["subgrupo"] == sub, "amostra_pequena"].any())
        nome = "Nordeste" if sub.startswith("Nordeste") else sub.replace("RIDE Petrolina-Juazeiro", "RIDE Petrolina--Juazeiro")
        if pequeno:
            nome += "$^{*}$"
        linhas.append([nome, n_cv, d_cv, n_h, d_h])
    linhas.append(["\\midrule"])
    todas = uf_fora[(uf_fora["uf_fora"] == "todas") & (uf_fora["modelo"] == "random_forest")].iloc[0]
    linhas.append(["UF não vista (CV deixa uma UF de fora)", str(int(todas["n_municipios"])),
                   f"{sinal(todas['delta_vs_persistencia_pp'])} "
                   f"{ic(todas['delta_ic95_inferior_pp'], todas['delta_ic95_superior_pp'])}", "—", "—"])
    return tabela(
        ["Subgrupo", "$n$ CV", "$\\Delta$ MAE CV [IC 95\\%]", "$n$ teste", "$\\Delta$ MAE teste [IC 95\\%]"],
        linhas, "lcccc",
        "Diferença de MAE do Random Forest em relação à persistência por subgrupo "
        "(p.p.; negativo = o RF erra menos).",
        "tab:subgrupos",
        "CV: previsões fora do fold no treino (média das 10 repetições). Teste: holdout. "
        "IC por bootstrap de municípios. $^{*}$Amostra pequena no teste ($n<20$): não permite "
        "conclusão. Fontes: \\texttt{erro-subgrupos.csv}, \\texttt{holdout-subgrupos.csv} e "
        "\\texttt{sensibilidade-cv-por-uf.csv}.",
    )


def tabela_erros(erros: pd.DataFrame, n: int = 6) -> str:
    linhas = []
    for _, r in erros.head(n).iterrows():
        linhas.append([
            f"{escapar(str(r['municipio']))}/{r['uf']}",
            f"{num(r['perda_2023_pct'], 1)} $\\to$ {num(r['perda_2024_pct'], 1)}",
            num(r["previsto_pct"], 1),
            sinal(r["erro_modelo_pp"], 1),
            sinal(r["erro_persistencia_pp"], 1),
        ])
    return tabela(
        ["Município", "Perda 2023 $\\to$ 2024 (\\%)", "Previsão RF (\\%)", "Erro RF (p.p.)",
         "Erro persistência (p.p.)"],
        linhas, "lcccc",
        f"Os {n} maiores erros absolutos do Random Forest no holdout.",
        "tab:erros",
        "Erro = observado $-$ previsto. Fonte: \\texttt{holdout-maiores-erros.csv}.",
    )


# -------------------------------------------------------------------- numeros


def numeros(t: Path) -> dict[str, str]:
    cv = _ler(t, "cv-repetida-resumo").set_index("modelo")
    fr = _ler(t, "teste-friedman").iloc[0]
    pares = _ler(t, "teste-comparacoes-pareadas")
    rf_p = pares[(pares["modelo_a"] == "random_forest") & (pares["modelo_b"] == "persistencia")].iloc[0]
    rf_r = pares[(pares["modelo_a"] == "random_forest") & (pares["modelo_b"] == "ridge")].iloc[0]
    p_r = pares[(pares["modelo_a"] == "persistencia") & (pares["modelo_b"] == "ridge")].iloc[0]
    hold = _ler(t, "holdout-metricas").set_index("modelo")
    split = _ler(t, "preparacao-split").set_index("conjunto")
    sel = _ler(t, "preparacao-selecao-preditores")
    rec = _ler(t, "cobertura-recortes").set_index("recorte")
    cob = _ler(t, "cobertura-nordeste-uf").set_index("UF")
    qual = _ler(t, "qualidade-alvo-nordeste").set_index("metrica")["valor"]
    imp = _ler(t, "importancia-atributos").sort_values("aumento_mae_media_pp", ascending=False)
    alerta_cv = _ler(t, "alerta-limites").set_index(["limite_pct", "modelo"])
    alerta_h = _ler(t, "holdout-alerta-limites").set_index(["limite_pct", "modelo"])
    uf = _ler(t, "sensibilidade-cv-por-uf")
    uf_todas = uf[uf["uf_fora"] == "todas"].set_index("modelo")
    hsub = _ler(t, "holdout-subgrupos")
    csub = _ler(t, "erro-subgrupos")

    def sub(df, nome):
        return df[(df["subgrupo"] == nome) & (df["modelo"] == "random_forest")].iloc[0]

    pb_h, rn_h, pb_cv = sub(hsub, "PE+BA"), sub(hsub, "UF RN"), sub(csub, "PE+BA")
    se_cv = sub(csub, "UF SE")
    rf, pe = hold.loc["random_forest"], hold.loc["persistencia"]
    n_cand = len(sel) + 1                      # + a perda de 2023 (alvo_t)
    n_pred = int(sel["selecionado"].sum()) + 1
    a40c_p, a40c_r = alerta_cv.loc[(40.0, "persistencia")], alerta_cv.loc[(40.0, "random_forest")]
    a40h_p, a40h_r = alerta_h.loc[(40.0, "persistencia")], alerta_h.loc[(40.0, "random_forest")]
    a50h_p, a50h_r = alerta_h.loc[(50.0, "persistencia")], alerta_h.loc[(50.0, "random_forest")]
    a30h_p, a30h_r = alerta_h.loc[(30.0, "persistencia")], alerta_h.loc[(30.0, "random_forest")]

    return {
        # dados
        "NBase": inteiro(split.loc["base", "municipios"]),
        "NTreino": inteiro(split.loc["treino", "municipios"]),
        "NTeste": inteiro(split.loc["teste", "municipios"]),
        "NCandidatos": str(n_cand),
        "NIndicadores": str(len(sel)),
        "NPIArquivoTUm": str(int(qual["municipios_arquivo_t1_PI"])),
        "NPIArquivoT": str(int(cob.loc["PI", "municipios_no_arquivo_t"])),
        "NPreditores": str(n_pred),
        "NMunicipiosNordesteArquivo": inteiro(qual["municipios_arquivo_t_regiao"]),
        "NSemLinhaTUm": inteiro(qual["sem_linha_em_t1_regiao"]),
        "NSaltos": inteiro(qual["pares_salto"]),
        "NExtremos": inteiro(qual["pares_extremos"]),
        "PerdaMediaNordeste": num(rec.loc["Nordeste", "alvo_t1_media"], 1),
        "PerdaMediaBrasil": num(rec.loc["Brasil", "alvo_t1_media"], 1),
        "DesvioAlvo": num(rec.loc["Nordeste", "alvo_t1_desvio"], 1),
        "CoberturaPI": num(cob.loc["PI", "cobertura_pct"], 1),
        "NPI": str(int(cob.loc["PI", "pares_validos"])),
        "NPEBA": inteiro(rec.loc["PE+BA", "pares_validos"]),
        "NRIDE": str(int(rec.loc["RIDE Petrolina-Juazeiro", "pares_validos"])),
        # CV
        "MaeRfCv": num(cv.loc["random_forest", "mae_media_pp"]),
        "MaeRfCvDesvio": num(cv.loc["random_forest", "mae_desvio_pp"]),
        "MaeRfCvIC": ic(cv.loc["random_forest", "mae_ic95_inferior_pp"], cv.loc["random_forest", "mae_ic95_superior_pp"]),
        "MaeRfTreino": num(cv.loc["random_forest", "mae_treino_media_pp"]),
        "MaePersCv": num(cv.loc["persistencia", "mae_media_pp"]),
        "MaeRidgeCv": num(cv.loc["ridge", "mae_media_pp"]),
        "MaeKnnCv": num(cv.loc["knn", "mae_media_pp"]),
        "FriedmanQui": num(fr["qui_quadrado"], 1),
        "FriedmanGl": str(int(fr["gl"])),
        "FriedmanW": num(fr["w_kendall"]),
        "GanhoRfPers": num(rf_p["ganho_mae_pp"]),
        "GanhoRfPersIC": ic(rf_p["ganho_ic95_inferior_pp"], rf_p["ganho_ic95_superior_pp"]),
        "GanhoRfPersRel": num(rf_p["ganho_relativo_pct"], 1),
        "GanhoRfPersP": pvalor(rf_p["p_holm_nadeau_bengio"]),
        "GanhoRfPersPW": pvalor(rf_p["p_holm_wilcoxon"]),
        "FoldsRfVence": str(int(rf_p["folds_a_vence"])),
        "GanhoRfRidge": num(rf_r["ganho_mae_pp"]),
        "PersRidgeP": pvalor(p_r["p_holm_nadeau_bengio"]),
        "PersRidgePW": pvalor(p_r["p_holm_wilcoxon"]),
        # alerta CV
        "AlertaCvAcima": inteiro(a40c_p["municipios_acima"]),
        "AlertaCvFnPers": str(int(a40c_p["falsos_negativos"])),
        "AlertaCvFnRf": str(int(a40c_r["falsos_negativos"])),
        "AlertaCvSensPers": num(a40c_p["sensibilidade"]),
        "AlertaCvSensRf": num(a40c_r["sensibilidade"]),
        # holdout
        "MaeRfTeste": num(rf["mae_pp"]),
        "MaeRfTesteIC": ic(rf["mae_ic95_inferior_pp"], rf["mae_ic95_superior_pp"]),
        "MaePersTeste": num(pe["mae_pp"]),
        "MaePersTesteIC": ic(pe["mae_ic95_inferior_pp"], pe["mae_ic95_superior_pp"]),
        "DeltaTeste": sinal(rf["delta_mae_vs_persistencia_pp"]),
        "DeltaTesteIC": ic(rf["delta_ic95_inferior_pp"], rf["delta_ic95_superior_pp"]),
        "RDoisRfTeste": num(rf["r2"]),
        "RDoisPersTeste": num(pe["r2"]),
        "AlertaTesteAcima": str(int(a40h_p["municipios_acima"])),
        "AlertaTesteFnPers": str(int(a40h_p["falsos_negativos"])),
        "AlertaTesteFnRf": str(int(a40h_r["falsos_negativos"])),
        "AlertaTesteFpPers": str(int(a40h_p["falsos_positivos"])),
        "AlertaTesteFpRf": str(int(a40h_r["falsos_positivos"])),
        "AlertaTrintaFnPers": str(int(a30h_p["falsos_negativos"])),
        "AlertaTrintaFnRf": str(int(a30h_r["falsos_negativos"])),
        "AlertaCinquentaFnPers": str(int(a50h_p["falsos_negativos"])),
        "AlertaCinquentaFnRf": str(int(a50h_r["falsos_negativos"])),
        # subgrupos
        "DeltaPEBATeste": sinal(pb_h["delta_vs_persistencia_pp"]),
        "DeltaPEBATesteIC": ic(pb_h["delta_ic95_inferior_pp"], pb_h["delta_ic95_superior_pp"]),
        "DeltaPEBACv": sinal(pb_cv["delta_vs_persistencia_pp"]),
        "DeltaPEBACvIC": ic(pb_cv["delta_ic95_inferior_pp"], pb_cv["delta_ic95_superior_pp"]),
        "DeltaRNTeste": sinal(rn_h["delta_vs_persistencia_pp"]),
        "DeltaRNTesteIC": ic(rn_h["delta_ic95_inferior_pp"], rn_h["delta_ic95_superior_pp"]),
        "NRNTeste": str(int(rn_h["n_municipios"])),
        "DeltaSECv": sinal(se_cv["delta_vs_persistencia_pp"]),
        "MaeRfUfFora": num(uf_todas.loc["random_forest", "mae_pp"]),
        "MaePersUfFora": num(uf_todas.loc["persistencia", "mae_pp"]),
        "DeltaUfFora": sinal(uf_todas.loc["random_forest", "delta_vs_persistencia_pp"]),
        "DeltaUfForaIC": ic(uf_todas.loc["random_forest", "delta_ic95_inferior_pp"],
                            uf_todas.loc["random_forest", "delta_ic95_superior_pp"]),
        # importancia
        "ImpPerdaAnterior": num(imp.iloc[0]["aumento_mae_media_pp"], 1),
        "ImpSegundo": escapar(str(imp.iloc[1]["preditor"])),
        "ImpSegundoValor": num(imp.iloc[1]["aumento_mae_media_pp"], 1),
        "ImpTerceiro": escapar(str(imp.iloc[2]["preditor"])),
        "ImpTerceiroValor": num(imp.iloc[2]["aumento_mae_media_pp"], 1),
        "ImpQuarto": escapar(str(imp.iloc[3]["preditor"])),
        "ImpQuartoValor": num(imp.iloc[3]["aumento_mae_media_pp"], 1),
    }


def escrever_numeros(valores: dict[str, str], destino: Path) -> None:
    linhas = ["% Gerado por src/evaluation/artigo.py -- nao edite a mao.",
              "% Cada comando e um numero lido de reports/tables/*.csv."]
    for nome, valor in valores.items():
        if not nome.isalpha():
            raise ValueError(f"nome de comando LaTeX invalido: {nome}")
        linhas.append(f"\\newcommand{{\\{nome}}}{{{valor}}}")
    destino.write_text("\n".join(linhas) + "\n", encoding="utf-8", newline="\n")


# ---------------------------------------------------------------------- etapa


def gerar_artigo(cfg: dict, raiz: Path) -> list[Path]:
    """Gera os .tex do artigo a partir das tabelas do pipeline."""
    t = raiz / cfg["saidas"]["tabelas"]
    saidas = {
        "artigo-tabela-cv.tex": tabela_cv(_ler(t, "cv-repetida-resumo")),
        "artigo-tabela-pares.tex": tabela_pares(_ler(t, "teste-comparacoes-pareadas")),
        "artigo-tabela-holdout.tex": tabela_holdout(_ler(t, "holdout-metricas")),
        "artigo-tabela-alerta.tex": tabela_alerta(_ler(t, "holdout-alerta-limites")),
        "artigo-tabela-subgrupos.tex": tabela_subgrupos(_ler(t, "erro-subgrupos"),
                                                        _ler(t, "holdout-subgrupos"),
                                                        _ler(t, "sensibilidade-cv-por-uf")),
        "artigo-tabela-erros.tex": tabela_erros(_ler(t, "holdout-maiores-erros")),
    }
    escritos = []
    for nome, conteudo in saidas.items():
        caminho = t / nome
        caminho.write_text(conteudo, encoding="utf-8", newline="\n")
        escritos.append(caminho)
    caminho = t / "artigo-numeros.tex"
    escrever_numeros(numeros(t), caminho)
    escritos.append(caminho)
    return escritos
