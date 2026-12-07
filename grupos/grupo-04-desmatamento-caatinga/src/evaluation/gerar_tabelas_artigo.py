"""Gera as tabelas LaTeX do artigo a partir dos CSVs de avaliação."""
import csv
import re
from decimal import Decimal
from pathlib import Path

PASTA = Path(__file__).resolve().parents[2] / "reports" / "tables"
NOMES = {
    "logistic": "Regressão logística",
    "random_forest": "Random Forest",
    "gradient_boosting": "Gradient Boosting",
    "persistence_t-1": "Persistência",
    "persistencia": "Persistência",
    "majority_class": "Classe majoritária",
}
ABREV = {
    "n_estimators": "N",
    "max_depth": "D",
    "min_samples_leaf": "L",
    "learning_rate": "A",
    "max_iter": "I",
}


def ler(nome):
    with (PASTA / nome).open(encoding="utf-8-sig", newline="") as f:
        return list(csv.DictReader(f))


def latex(s):
    return (s.replace("—", "--").replace("±", r"$\pm$")
            .replace("%", r"\%").replace("_", r"\_"))


def parametros(s):
    for chave, abreviacao in ABREV.items():
        s = s.replace(chave, abreviacao)
    s = s.replace("None", "s/ limite").replace("∈", ":")
    s = s.replace("{", "(").replace("}", ")").replace(", ", "; ")
    return re.sub(r"(?<=\d)\.(?=\d)", ",", s)


def linha(*celulas):
    return " & ".join(celulas) + r" \\"


def salvar(nome, linhas):
    (PASTA / nome).write_text("\n".join(linhas) + "\n", encoding="utf-8")
    print(f"Gerado: {PASTA / nome}")


def comparativa():
    dados = ler("comparacao_modelos.csv")
    baseline = next(r for r in dados if r["modelo"] == "persistence_t-1")
    ap_base = Decimal(baseline["PR-AUC teste"].replace(",", "."))
    treinados = [r for r in dados if r["atributos"] != "—"]
    modelos = list(dict.fromkeys(r["modelo"] for r in treinados))
    t = [r"% Gerada por src/evaluation/gerar_tabelas_artigo.py a partir de comparacao_modelos.csv.",
         r"\begin{table}[htbp]", r"\centering", r"\small",
         r"\caption{Modelos, hiperparâmetros e desempenho na validação e no teste temporal.}",
         r"\label{tab:comparacao-modelos}", r"\resizebox{\linewidth}{!}{%",
         r"\begin{tabular}{llll}", r"\toprule",
         linha("Modelo", "Família", "Testados", "Escolhidos"), r"\midrule"]
    for modelo in modelos:
        grupo = [r for r in treinados if r["modelo"] == modelo]
        chaves = ["família", "hiperparâmetros testados", "hiperparâmetros escolhidos"]
        iguais = all(tuple(r[k] for k in chaves) == tuple(grupo[0][k] for k in chaves) for r in grupo)
        for r in grupo[:1] if iguais else grupo:
            nome = NOMES[modelo]
            if not iguais:
                nome += " (" + ("com OSM" if r["atributos"] == "completo" else "sem OSM") + ")"
            t.append(linha(nome, r["família"], parametros(r["hiperparâmetros testados"]),
                           parametros(r["hiperparâmetros escolhidos"])))
    t += [r"\bottomrule", r"\end{tabular}%", "}", r"\par\smallskip",
          r"\resizebox{\linewidth}{!}{%", r"\begin{tabular}{lcccccc}", r"\toprule",
          linha("Modelo", "OSM", "AP validação", "AP teste", "Ganho", "ROC-AUC", "F1"), r"\midrule"]
    for r in dados:
        nome = NOMES[r["modelo"]]
        if r["campeão"].strip().lower() == "sim":
            nome = r"\textbf{" + nome + "}"
        osm = {"completo": "Sim", "sem_dist_via_principal_km": "Não", "—": "--"}[r["atributos"]]
        ap = Decimal(r["PR-AUC teste"].replace(",", "."))
        ganho = f"{(ap / ap_base - 1) * 100:+.1f}".replace(".", ",") + r"\%" if osm != "--" else "--"
        t.append(linha(nome, osm, latex(r["PR-AUC validação (média ± desvio)"]),
                       latex(r["PR-AUC teste"]), ganho, latex(r["ROC-AUC teste"]), latex(r["F1@c teste"])))
    t += [r"\bottomrule", r"\end{tabular}%", "}", r"\par\smallskip",
          r"{\footnotesize N: árvores; D: profundidade máxima; L: mínimo por folha; A: taxa de aprendizado; I: limite de iterações. Hiperparâmetros iguais com e sem OSM são exibidos uma vez. AP: PR-AUC (precisão média); validação: média $\pm$ desvio-padrão. Ganho relativo à persistência, calculado a partir das APs arredondadas do CSV. ROC-AUC e F1: teste. Negrito: campeão.}",
          r"\end{table}"]
    salvar("tabela-comparativa.tex", t)


def estatistica():
    dados = sorted(ler("t15_resumo_modelos.csv"), key=lambda r: float(r["media"]), reverse=True)
    def fmt(s):
        return f"{float(s):.3f}".replace(".", ",")
    t = [r"% Gerada por src/evaluation/gerar_tabelas_artigo.py a partir de t15_resumo_modelos.csv.",
         r"\begin{table}[htbp]", r"\centering", r"\small",
         r"\caption{Comparação estatística dos modelos na validação de 2021 e 2022, sem OSM.}",
         r"\label{tab:comparacao-estatistica}", r"\resizebox{\linewidth}{!}{%",
         r"\begin{tabular}{lccc}", r"\toprule",
         linha("Modelo", r"PR-AUC média $\pm$ DP", "PR-AUC global média", r"IC de 95\%"), r"\midrule"]
    for r in dados:
        t.append(linha(NOMES[r["modelo"]], fmt(r["media"]) + r" $\pm$ " + fmt(r["desvio_padrao"]),
                       fmt(r["ap_global_media"]), "[" + fmt(r["ic95_inferior"]) + "; " + fmt(r["ic95_superior"]) + "]"))
    t += [r"\bottomrule", r"\end{tabular}%", "}", r"\par\smallskip",
          r"{\footnotesize DP: desvio-padrão das 30 avaliações. IC de 95\% da PR-AUC global média, por bootstrap espacial com 10.000 reamostragens.}", r"\end{table}"]
    salvar("tabela-estatistica.tex", t)


if __name__ == "__main__":
    comparativa()
    estatistica()
