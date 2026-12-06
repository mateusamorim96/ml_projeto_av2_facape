"""Gera todas as tabelas LaTeX (.tex) do artigo IMRaD a partir dos CSVs de reports/tables/."""
from pathlib import Path
import argparse
import csv
import math

ROOT = Path(__file__).resolve().parents[1]

MODEL_NAMES = {
    "arvore": r"{\'A}rvore de decis{\~a}o",
    "logistica": r"Regress{\~a}o log{\'i}stica",
    "naive_bayes": "Naive Bayes gaussiano",
    "baseline": "Baseline constante",
}

MODEL_SHORT = {
    "arvore": r"{\'A}rvore",
    "logistica": r"Log{\'i}stica",
    "naive_bayes": "Naive Bayes",
    "baseline": "Baseline",
}


def tex_escape(text):
    """Escapa caracteres especiais e acentos PT-BR para LaTeX puro."""
    replacements = [
        ("\\", r"\textbackslash{}"),
        ("&", r"\&"),
        ("%", r"\%"),
        ("_", r"\_"),
        ("#", r"\#"),
        (">=", r"$\ge$"),
        ("<=", r"$\le$"),
        ("Á", r"{\'A}"), ("á", r"{\'a}"),
        ("Â", r"{\^A}"), ("â", r"{\^a}"),
        ("Ã", r"{\~A}"), ("ã", r"{\~a}"),
        ("À", r"{\`A}"), ("à", r"{\`a}"),
        ("É", r"{\'E}"), ("é", r"{\'e}"),
        ("Ê", r"{\^E}"), ("ê", r"{\^e}"),
        ("Í", r"{\'I}"), ("í", r"{\'i}"),
        ("Ó", r"{\'O}"), ("ó", r"{\'o}"),
        ("Ô", r"{\^O}"), ("ô", r"{\^o}"),
        ("Õ", r"{\~O}"), ("õ", r"{\~o}"),
        ("Ú", r"{\'U}"), ("ú", r"{\'u}"),
        ("Ç", r"{\c{C}}"), ("ç", r"{\c{c}}"),
        ("–", "--"), ("—", "---"),
    ]
    out = str(text)
    for src, dst in replacements:
        out = out.replace(src, dst)
    return out


def fmt_int(value):
    return f"{int(round(float(value))):,}".replace(",", ".")


def fmt_pt(value, decimals=6, signed=False):
    val = float(value)
    if math.isnan(val):
        return "---"
    prefix = "+" if signed and val > 0 else ("$-$" if val < 0 else "")
    body = f"{abs(val):.{decimals}f}".replace(".", ",")
    if signed and val > 0:
        return f"$+{body}$"
    if val < 0:
        return f"$-{body}$"
    return body


def fmt_sci_or_dec(value):
    val = float(value)
    if val < 1e-4:
        exp = int(math.floor(math.log10(abs(val))))
        mant = val / (10 ** exp)
        mant_str = f"{mant:.2f}".replace(".", "{,}")
        return f"${mant_str}\\times 10^{{{exp}}}$"
    return fmt_pt(val, 6)


def read_csv(path):
    with path.open(encoding="utf-8", newline="") as stream:
        return list(csv.DictReader(stream))


def write_tex(path, lines):
    path.write_text("\n".join(lines) + "\n", encoding="utf-8")


def gen_coorte(tables_dir):
    rows = read_csv(tables_dir / "resumo-dados.csv")
    tot_pe = sum(int(r["pe_rows"]) for r in rows)
    tot_hosp = sum(int(r["hospitalized_registered"]) for r in rows)
    tot_elig = sum(int(r["eligible"]) for r in rows)
    tot_pos = sum(int(r["positive"]) for r in rows)
    tot_prev = 100.0 * tot_pos / tot_elig
    lines = [
        "% Gerada automaticamente por scripts/gerar-tabelas-artigo.py",
        r"\begin{tabular}{@{}rrrrrr@{}}",
        r"\toprule",
        r"Ano & Residentes PE & Hosp. registradas & Eleg{\'i}veis & Positivos & Preval{\^e}ncia (\%) \\",
        r"\midrule",
    ]
    for r in rows:
        lines.append(
            f"{r['year']} & {fmt_int(r['pe_rows'])} & {fmt_int(r['hospitalized_registered'])} & "
            f"{fmt_int(r['eligible'])} & {fmt_int(r['positive'])} & {fmt_pt(r['prevalence_percent'], 4)} \\\\"
        )
    lines += [
        r"\midrule",
        f"\\textbf{{Total}} & \\textbf{{{fmt_int(tot_pe)}}} & \\textbf{{{fmt_int(tot_hosp)}}} & "
        f"\\textbf{{{fmt_int(tot_elig)}}} & \\textbf{{{fmt_int(tot_pos)}}} & \\textbf{{{fmt_pt(tot_prev, 4)}}} \\\\",
        r"\bottomrule",
        r"\end{tabular}",
    ]
    write_tex(tables_dir / "tabela-coorte.tex", lines)


def gen_modelos(tables_dir):
    rows = read_csv(tables_dir / "comparacao-modelos-e4.csv")
    lines = [
        "% Gerada automaticamente por scripts/gerar-tabelas-artigo.py",
        r"\begin{tabular}{@{}lccccc@{}}",
        r"\toprule",
        r"Modelo & AP treino & AP val. (m{\'e}dia $\pm$ dp) & Recall (0,5) & Prec. (0,5) & Alertas (0,5) \\",
        r"\midrule",
    ]
    for r in rows:
        name = MODEL_NAMES[r["modelo"]]
        ap_m = fmt_pt(r["ap_validacao_media"], 6).replace(",", "{,}")
        ap_s = fmt_pt(r["ap_validacao_desvio"], 6).replace(",", "{,}")
        rec = fmt_pt(100.0 * float(r["recall_diagnostico_media"]), 2) + r"\%"
        prec = fmt_pt(100.0 * float(r["precision_diagnostico_media"]), 4) + r"\%"
        alrt = fmt_pt(100.0 * float(r["alert_rate_diagnostico_media"]), 2) + r"\%"
        lines.append(
            f"{name} & {fmt_pt(r['ap_treino_media'], 6)} & ${ap_m} \\pm {ap_s}$ & {rec} & {prec} & {alrt} \\\\"
        )
    lines += [r"\bottomrule", r"\end{tabular}"]
    write_tex(tables_dir / "tabela-modelos.tex", lines)


def gen_estatistica(tables_dir):
    rows = read_csv(tables_dir / "comparacoes-pareadas-e5.csv")
    lines = [
        "% Gerada automaticamente por scripts/gerar-tabelas-artigo.py",
        r"\begin{tabular}{@{}lrrrrr@{}}",
        r"\toprule",
        r"Par ($A - B$) & $\Delta\text{AP}$ & $d_z$ & $p_{\text{Wilc-Holm}}$ (expl.) & $p_{t\text{-corr-Holm}}$ & IC 95\% simult{\^a}neo \\",
        r"\midrule",
    ]
    for r in rows:
        pair = f"{MODEL_SHORT[r['modelo_a']]} $-$ {MODEL_SHORT[r['modelo_b']]}"
        lo = float(r["ic_simultaneo_inferior"])
        hi = float(r["ic_simultaneo_superior"])
        lo_s = ("+" if lo > 0 else "-") + f"{abs(lo):.6f}".replace(".", "{,}")
        hi_s = ("+" if hi > 0 else "-") + f"{abs(hi):.6f}".replace(".", "{,}")
        ic = f"$[{lo_s};\\;{hi_s}]$"
        lines.append(
            f"{pair} & {fmt_pt(r['delta_ap'], 6, signed=True)} & {fmt_pt(r['dz_descritivo'], 3, signed=True)} & "
            f"{fmt_sci_or_dec(r['wilcoxon_p_holm'])} & {fmt_pt(r['t_corrigido_p_holm'], 6)} & {ic} \\\\"
        )
    lines += [r"\bottomrule", r"\end{tabular}"]
    write_tex(tables_dir / "tabela-estatistica.tex", lines)


def gen_deduplicacao(tables_dir):
    rows = read_csv(tables_dir / "comparacao-deduplicacao-e4.csv")
    order = ["arvore", "logistica", "naive_bayes", "baseline"]
    by_model = {r["modelo"]: r for r in rows}
    lines = [
        "% Gerada automaticamente por scripts/gerar-tabelas-artigo.py",
        r"\begin{tabular}{@{}lrrr@{}}",
        r"\toprule",
        r"Modelo & AP m{\'e}dia original & AP m{\'e}dia deduplicada & $\Delta\text{AP}$ (dedup.\ $-$ orig.) \\",
        r"\midrule",
    ]
    for m in order:
        r = by_model[m]
        lines.append(
            f"{MODEL_NAMES[m]} & {fmt_pt(r['ap_media_original'], 6)} & "
            f"{fmt_pt(r['ap_media_deduplicada'], 6)} & "
            f"{fmt_pt(r['delta_ap_deduplicacao_menos_original'], 6, signed=True)} \\\\"
        )
    lines += [r"\bottomrule", r"\end{tabular}"]
    write_tex(tables_dir / "tabela-deduplicacao.tex", lines)


def gen_subgrupos(tables_dir):
    rows = read_csv(tables_dir / "subgrupos-e7.csv")
    lines = [
        "% Gerada automaticamente por scripts/gerar-tabelas-artigo.py",
        r"\begin{tabular}{@{}llrrrrrr@{}}",
        r"\toprule",
        r"Dimens{\~a}o & Subgrupo & $n$ & Pos. & AP {\'A}rv. & Alert. {\'A}rv. & AP Log. & Alert. Log. \\",
        r"\midrule",
    ]
    last_dim = None
    for r in rows:
        dim = tex_escape(r["dimensao"])
        sub = tex_escape(r["subgrupo"])
        if last_dim is not None and dim != last_dim:
            lines.append(r"\midrule")
        last_dim = dim
        if str(r["suprimido_lgpd"]).lower() == "true":
            lines.append(f"{dim} & {sub} & $<20$ & --- & --- & --- & --- & --- \\\\")
            continue
        ap_a = fmt_pt(r["ap_arvore"], 4) if r["ap_arvore"] else "---"
        al_a = fmt_pt(100.0 * float(r["alertas_arvore_05"]), 1) + r"\%" if r["alertas_arvore_05"] else "---"
        ap_l = fmt_pt(r["ap_logistica"], 4) if r["ap_logistica"] else "---"
        al_l = fmt_pt(100.0 * float(r["alertas_logistica_05"]), 1) + r"\%" if r["alertas_logistica_05"] else "---"
        lines.append(
            f"{dim} & {sub} & {fmt_int(r['n'])} & {fmt_int(r['positivos'])} & "
            f"{ap_a} & {al_a} & {ap_l} & {al_l} \\\\"
        )
    lines += [r"\bottomrule", r"\end{tabular}"]
    write_tex(tables_dir / "tabela-subgrupos.tex", lines)


def fmt_num_pt(value, decimals=1):
    val = float(value)
    if math.isnan(val):
        return "---"
    return f"{val:,.{decimals}f}".replace(",", "_").replace(".", ",").replace("_", ".")


def gen_erros(tables_dir):
    rows = read_csv(tables_dir / "erros-e7.csv")
    short_pat = {
        "1. Falsos positivos (sobrecarga de alertas)": "1. Falsos positivos",
        "2. Falsos negativos (hospitalizações perdidas)": "2. Falsos negativos",
        "3. Episódios com atributos ausentes/ruidosos": "3. Dados ausentes/ru{\\'i}do",
    }
    short_mod = {
        "Árvore de decisão": r"{\'A}rvore",
        "Regressão logística": r"Log{\'i}stica",
    }
    lines = [
        "% Gerada automaticamente por scripts/gerar-tabelas-artigo.py",
        r"\begin{tabular}{@{}llrrp{6.2cm}@{}}",
        r"\toprule",
        r"Padr{\~a}o de erro & Modelo & Contagem & Taxa & Perfil agregado \\",
        r"\midrule",
    ]
    for r in rows:
        padrao = short_pat.get(r["padrao_erro"], tex_escape(r["padrao_erro"]))
        modelo = short_mod.get(r["modelo"], tex_escape(r["modelo"]))
        cnt = fmt_num_pt(r["contagem_media_rep"], 1)
        taxa = fmt_pt(r["taxa_pct"], 1) + r"\%"
        perfil = tex_escape(r["perfil_agregado"]).replace(".", ",")
        perfil = perfil.replace("vs,", "vs.")
        lines.append(f"{padrao} & {modelo} & {cnt} & {taxa} & {perfil} \\\\")
    lines += [r"\bottomrule", r"\end{tabular}"]
    write_tex(tables_dir / "tabela-erros.tex", lines)


def generate_all(tables_dir):
    tables_dir = Path(tables_dir)
    gen_coorte(tables_dir)
    gen_modelos(tables_dir)
    gen_estatistica(tables_dir)
    gen_deduplicacao(tables_dir)
    if (tables_dir / "subgrupos-e7.csv").is_file():
        gen_subgrupos(tables_dir)
    if (tables_dir / "erros-e7.csv").is_file():
        gen_erros(tables_dir)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--tables-dir", type=Path, default=ROOT / "reports/tables")
    args = parser.parse_args()
    generate_all(args.tables_dir)
    print(f"[artigo] tabelas LaTeX geradas em {args.tables_dir}")


if __name__ == "__main__":
    main()
