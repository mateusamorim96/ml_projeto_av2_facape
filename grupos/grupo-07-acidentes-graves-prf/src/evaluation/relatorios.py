"""Gravação de tabelas (CSV + LaTeX) e dos números citados no artigo."""
from __future__ import annotations

import re
from pathlib import Path

import pandas as pd


def _escapar(valor) -> str:
    texto = str(valor)
    for a, b in [("\\", r"\textbackslash{}"), ("&", r"\&"), ("%", r"\%"), ("_", r"\_"), ("#", r"\#"),
                 ("{", r"\{"), ("}", r"\}"), ("$", r"\$"), ("×", r"$\times$")]:
        texto = texto.replace(a, b)
    return texto


def salvar_tabela(df: pd.DataFrame, destino_sem_ext: Path, latex: bool = True, casas: int = 3) -> None:
    destino_sem_ext.parent.mkdir(parents=True, exist_ok=True)
    df.to_csv(destino_sem_ext.with_suffix(".csv"), index=False, float_format=f"%.{casas + 1}f")
    if not latex:
        return
    formatado = df.copy()
    for c in formatado.columns:
        if pd.api.types.is_float_dtype(formatado[c]):
            formatado[c] = formatado[c].map(lambda v: "" if pd.isna(v) else f"{v:.{casas}f}")
        formatado[c] = formatado[c].map(_escapar)
    cabecalho = " & ".join(_escapar(c).replace(r"\_", " ") for c in formatado.columns) + r" \\"
    linhas = [" & ".join(r) + r" \\" for r in formatado.astype(str).to_numpy()]
    corpo = "\n".join([r"\begin{tabular}{" + "l" * len(formatado.columns) + "}", r"\toprule",
                       cabecalho, r"\midrule", *linhas, r"\bottomrule", r"\end{tabular}"])
    destino_sem_ext.with_suffix(".tex").write_text(corpo + "\n", encoding="utf-8")


def escrever_numeros(destino: Path, numeros: dict, inteiros_com_ponto: tuple = ()) -> None:
    """Cria macros LaTeX (\\nTreino, \\aucCampeao...) usadas no texto do artigo."""
    linhas = ["% Gerado por src/pipeline.py (etapa avaliacao). Não edite à mão."]
    for nome, valor in numeros.items():
        texto = _escapar(valor)
        if nome in inteiros_com_ponto:
            texto = str(valor).replace(".", "{.}")  # separador de milhar, não decimal
        elif re.fullmatch(r"-?\d+\.\d+(e-?\d+)?", str(valor)):
            # vírgula decimal e notação científica legível no artigo
            if "e" in str(valor):
                base, exp = str(valor).split("e")
                texto = rf"{base.replace('.', '{,}')} \times 10^{{{int(exp)}}}"
                texto = rf"\ensuremath{{{texto}}}"
            else:
                texto = str(valor).replace(".", "{,}")
        linhas.append(rf"\newcommand{{\{nome}}}{{{texto}}}")
    destino.write_text("\n".join(linhas) + "\n", encoding="utf-8")


def _tabela_latex(cabecalho: list[str], linhas: list[list[str]], alinhamento: str) -> str:
    corpo = [r"\begin{tabular}{" + alinhamento + "}", r"\toprule", " & ".join(cabecalho) + r" \\", r"\midrule"]
    corpo += [" & ".join(l) + r" \\" for l in linhas]
    corpo += [r"\bottomrule", r"\end{tabular}"]
    return "\n".join(corpo) + "\n"


def _v(x: float, casas: int = 3) -> str:
    """Número com vírgula decimal (padrão do artigo em português)."""
    return f"{x:.{casas}f}".replace(".", "{,}")


def _p(p: float) -> str:
    return "$<0{,}001$" if p < 0.001 else _v(p, 3)


def tabelas_artigo(pasta: Path) -> None:
    """Tabelas enxutas para o artigo, lidas dos CSVs gerados pelo pipeline."""
    cv = pd.read_csv(pasta / "tabela-cv-resumo.csv")
    teste = pd.read_csv(pasta / "tabela-teste-final.csv").set_index("modelo")
    linhas = [[_escapar(r.modelo), f"{_v(r.auc_pr_media)} $\\pm$ {_v(r.auc_pr_desvio)}",
               f"[{_v(r.auc_pr_ic95_inf)}; {_v(r.auc_pr_ic95_sup)}]", _v(r.roc_auc_media),
               _v(r.auc_pr_treino_media), _v(teste.loc[r.modelo, "auc_pr_teste"])] for r in cv.itertuples()]
    (pasta / "artigo-tabela-modelos.tex").write_text(_tabela_latex(
        ["Modelo", "AUC-PR (CV)", "IC 95\\%", "ROC-AUC (CV)", "AUC-PR treino", "AUC-PR teste 2025"], linhas, "lccccc"),
        encoding="utf-8")

    t = pd.read_csv(pasta / "tabela-testes-estatisticos.csv")
    linhas = [[_escapar(r.comparacao), f"{_v(r.diferenca_media_auc_pr)} [{_v(r.ic95_inf)}; {_v(r.ic95_sup)}]",
               _p(r.p_valor_holm), _p(r.p_t_corrigido_holm), _v(r.efeito_rank_bisserial, 2),
               f"{r.vitorias_campeao}/{r.folds}", r.significativo] for r in t.itertuples()]
    (pasta / "artigo-tabela-testes.tex").write_text(_tabela_latex(
        ["Comparação", "$\\Delta$ AUC-PR [IC 95\\%]", "$p$ Wilcoxon", "$p$ t corr.", "$r_{rb}$", "Vitórias", "Difere?"],
        linhas, "lcccccc"), encoding="utf-8")

    lim = pd.read_csv(pasta / "tabela-limiar-decisao.csv")
    linhas = [[_escapar(r.conjunto), _v(r.limiar), _v(r.recall, 2), _v(r.precisao, 2), _v(r.f1, 2),
               f"{100 * r.alertas_pct:.0f}\\%", str(r.vp), str(r.fp), str(r.fn), str(r.vn)] for r in lim.itertuples()]
    (pasta / "artigo-tabela-limiar.tex").write_text(_tabela_latex(
        ["Conjunto", "Limiar", "Recall", "Precisão", "F1", "Alertas", "VP", "FP", "FN", "VN"], linhas, "lccccccccc"),
        encoding="utf-8")

    e = pd.read_csv(pasta / "tabela-tres-erros.csv", dtype=str)
    linhas = [[_escapar(r.tipo_erro), _escapar(r.data_inversa[:10]), r.horario[:5], f"BR-{r.br} km {float(r.km):.0f}",
               _escapar(str(r.municipio).title()), _escapar(r.fase_dia), _escapar(r.tipo_pista),
               _escapar(str(r.tracado_via).replace(";", ", ")), _v(float(r.prob_grave), 2)] for r in e.itertuples()]
    (pasta / "artigo-tabela-erros.tex").write_text(_tabela_latex(
        ["Erro", "Data", "Hora", "Local", "Município", "Fase do dia", "Pista", "Traçado", "$\\hat{p}$"], linhas,
        "lllllllll"), encoding="utf-8")

    split = pd.read_csv(pasta / "tabela-split.csv")
    linhas = [[_escapar(r.conjunto), f"{r.acidentes:,}".replace(",", "."), f"{r.graves:,}".replace(",", "."),
               f"{100 * r.prevalencia:.1f}\\%".replace(".", "{,}")] for r in split.itertuples()]
    (pasta / "artigo-tabela-split.tex").write_text(_tabela_latex(
        ["Conjunto", "Acidentes", "Graves", "Proporção"], linhas, "lrrr"), encoding="utf-8")


def numeros_extras(pasta: Path) -> None:
    """Acrescenta ao numeros.tex os valores de dados, teste e subgrupos citados no texto."""
    anos = pd.read_csv(pasta / "tabela-dados-por-ano.csv")
    teste = pd.read_csv(pasta / "tabela-teste-final.csv").set_index("modelo")
    sub = pd.read_csv(pasta / "tabela-subgrupos.csv")
    imp = pd.read_csv(pasta / "tabela-importancia-atributos.csv")
    fat = pd.read_csv(pasta / "tabela-gravidade-por-fator.csv")
    cv = pd.read_csv(pasta / "tabela-cv-resumo.csv")
    tst = pd.read_csv(pasta / "tabela-testes-estatisticos.csv")
    split = pd.read_csv(pasta / "tabela-split.csv")
    nulos = pd.read_csv(pasta / "tabela-nulos.csv").set_index("coluna")["pct_nulos"]
    prev = lambda g, v: 100 * float(fat[(fat.grupo == g) & (fat.valor == v)]["prevalencia"].iloc[0])
    rec = lambda g, v: float(sub[(sub.grupo == g) & (sub.valor == v)]["recall"].iloc[0])
    extras = {
        "nTotal": f"{anos['registros_uf'].sum():,}".replace(",", "."),
        "nBrasil": f"{anos['registros_brasil'].sum():,}".replace(",", "."),
        "prevPrimeiroAno": f"{100 * anos['prevalencia_uf'].iloc[0]:.1f}",
        "prevUltimoAno": f"{100 * anos['prevalencia_uf'].iloc[-1]:.1f}",
        "prevGeral": f"{100 * (anos['graves_uf'].sum() / anos['registros_uf'].sum()):.1f}",
        "aucTesteLogistica": f"{teste.loc['Regressão logística', 'auc_pr_teste']:.3f}",
        "aucTesteGB": f"{teste.loc['Gradient Boosting', 'auc_pr_teste']:.3f}",
        "aucTesteBaseline": f"{teste.loc['Árvore rasa (baseline)', 'auc_pr_teste']:.3f}",
        "recallNoite": f"{rec('fase_dia', 'plena noite'):.2f}", "recallDia": f"{rec('fase_dia', 'pleno dia'):.2f}",
        "recallSimples": f"{rec('tipo_pista', 'simples'):.2f}", "recallDupla": f"{rec('tipo_pista', 'dupla'):.2f}",
        "recallRural": f"{rec('uso_solo', 'rural'):.2f}", "recallUrbano": f"{rec('uso_solo', 'urbano'):.2f}",
        "impTop": f"{imp['queda_auc_pr'].iloc[0]:.3f}", "impSegundo": f"{imp['queda_auc_pr'].iloc[1]:.3f}",
        "atributoTerceiro": imp["atributo"].iloc[2],
        "prevSimples": f"{prev('tipo_pista', 'simples'):.0f}", "prevDupla": f"{prev('tipo_pista', 'dupla'):.0f}",
        "prevNoite": f"{prev('fase_dia', 'plena noite'):.0f}", "prevDia": f"{prev('fase_dia', 'pleno dia'):.0f}",
        "aucTreinoCampeao": f"{cv['auc_pr_treino_media'].iloc[0]:.2f}",
        "vitoriasSegundo": str(int(tst['vitorias_campeao'].iloc[0])),
        "difTerceiro": f"{tst['diferenca_media_auc_pr'].iloc[1]:.3f}",
        "razaoBaseline": f"{tst['diferenca_media_auc_pr'].iloc[2] / tst['diferenca_media_auc_pr'].iloc[1]:.0f}",
        "nColunas": str(int(split['atributos_codificados'].iloc[0])) if "atributos_codificados" in split else "",
        "nulosClima": f"{nulos['condicao_metereologica']:.1f}",
    }
    destino = pasta / "numeros.tex"
    atual = destino.read_text(encoding="utf-8") if destino.is_file() else ""
    atual = "\n".join(l for l in atual.splitlines() if not any(f"\\{k}}}" in l for k in extras)) + "\n"
    tmp = pasta / "_extras.tex"
    escrever_numeros(tmp, extras, inteiros_com_ponto=("nTotal", "nBrasil"))
    destino.write_text(atual + "\n".join(tmp.read_text(encoding="utf-8").splitlines()[1:]) + "\n", encoding="utf-8")
    tmp.unlink()
