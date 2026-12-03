"""Análise exploratória (só na partição de TREINO) — seis figuras + tabelas.

Cada figura sustenta uma decisão registrada em docs/decisoes-tecnicas.md e no
notebook notebooks/01-eda-abandono-escolar.ipynb.
"""
from __future__ import annotations

import numpy as np
import pandas as pd

from src.evaluation.plots import cores_classes, estilo, salvar
from src.utils import PALETA, ROTULOS_CLASSES, caminho, log


def _proporcoes(df, por, alvo, peso=None):
    if peso:
        t = df.groupby([por, alvo])[peso].sum().unstack(fill_value=0)
    else:
        t = df.groupby([por, alvo]).size().unstack(fill_value=0)
    return t.div(t.sum(1), axis=0)


def teto_por_perfil(df: pd.DataFrame, alvo: str) -> dict:
    """Limite superior (otimista, in-sample) de acurácia usando só o perfil.

    Discretiza idade (faixas) e renda (quintis) e conta, em cada célula
    sexo x idade x cor x região x zona x renda, quantos jovens têm o motivo
    majoritário da célula. Mesmo um classificador perfeito sobre esses
    atributos não passa muito disso: jovens com o MESMO perfil dão motivos
    diferentes (erro irredutível).
    """
    d = df.copy()
    d["faixa_idade"] = pd.cut(d["idade"], [13, 15, 17, 19, 22, 25, 29])
    d["faixa_renda"] = pd.qcut(d["renda_pc_sm"].rank(method="first"), 5, labels=False)
    d["faixa_renda"] = d["faixa_renda"].where(d["renda_pc_sm"].notna(), -1)
    chaves = ["sexo", "faixa_idade", "cor_raca", "regiao", "zona", "faixa_renda"]
    tab = d.groupby(chaves, observed=True, dropna=False)[alvo].agg(
        n="size", maioria=lambda s: s.value_counts().iloc[0])
    return {
        "n_celulas": int(len(tab)),
        "acuracia_teto": float(tab["maioria"].sum() / tab["n"].sum()),
        "pureza_por_celula": (tab["maioria"] / tab["n"]).to_numpy(),
        "n_por_celula": tab["n"].to_numpy(),
    }


def executar(df: pd.DataFrame, cfg: dict) -> dict:
    import matplotlib.pyplot as plt

    estilo()
    alvo = cfg["alvo"]["coluna"]
    figs = caminho(cfg, "saidas", "figuras")
    tabs = caminho(cfg, "saidas", "tabelas")
    tr = df[df["particao"] == "treino"]
    classes = list(cfg["alvo"]["classes"])
    cores = cores_classes(classes)
    rot = [ROTULOS_CLASSES[c] for c in classes]
    resumo: dict = {}

    # ---- figura 1: distribuição do alvo (amostral e ponderada)
    amostral = tr[alvo].value_counts(normalize=True).reindex(classes)
    ponderada = tr.groupby(alvo)["peso"].sum().reindex(classes) / tr["peso"].sum()
    fig, ax = plt.subplots(figsize=(6.4, 3.2))
    yy = np.arange(len(classes))
    ax.barh(yy + 0.2, amostral * 100, height=0.38, color=[cores[c] for c in classes], label="Amostra")
    ax.barh(yy - 0.2, ponderada * 100, height=0.38, color="#bdbdbd", label="Ponderado (V1028)")
    ax.set_yticks(yy, rot)
    ax.invert_yaxis()
    ax.set_xlabel("% dos jovens do treino")
    ax.set_title("1 · Principal motivo de abandono (classes desbalanceadas)")
    for i, v in enumerate(amostral * 100):
        ax.text(v + 0.5, i + 0.2, f"{v:.1f}%", va="center", fontsize=8)
    ax.legend(loc="lower right")
    salvar(fig, figs, "figura-eda-1-distribuicao-motivo.png")
    resumo["maior_classe"] = amostral.idxmax()
    resumo["maior_classe_pct"] = float(amostral.max() * 100)
    resumo["menor_classe"] = amostral.idxmin()
    resumo["menor_classe_pct"] = float(amostral.min() * 100)
    resumo["razao_desbalanceamento"] = float(amostral.max() / amostral.min())

    # ---- figura 2: motivo por sexo
    p_sexo = _proporcoes(tr, "sexo", alvo).reindex(columns=classes, fill_value=0)
    fig, ax = plt.subplots(figsize=(6.4, 3.2))
    largura = 0.13
    for i, c in enumerate(classes):
        ax.bar(np.arange(len(p_sexo)) + (i - 2.5) * largura, p_sexo[c] * 100, width=largura - 0.015,
               color=cores[c], label=ROTULOS_CLASSES[c])
    ax.set_xticks(np.arange(len(p_sexo)), p_sexo.index)
    ax.set_ylabel("% dentro do sexo")
    ax.set_title("2 · Motivo por sexo: perfis quase opostos")
    ax.legend(ncol=3, fontsize=7.5, loc="upper center", bbox_to_anchor=(0.5, -0.12))
    salvar(fig, figs, "figura-eda-2-motivo-por-sexo.png")
    resumo["trabalho_homens_pct"] = float(p_sexo.loc["Homem", "trabalho"] * 100) if "Homem" in p_sexo.index else float("nan")
    resumo["trabalho_mulheres_pct"] = float(p_sexo.loc["Mulher", "trabalho"] * 100) if "Mulher" in p_sexo.index else float("nan")
    resumo["gravidez_mulheres_pct"] = float(p_sexo.loc["Mulher", "gravidez"] * 100) if "Mulher" in p_sexo.index else float("nan")

    # ---- figura 3: motivo por idade
    p_idade = _proporcoes(tr, "idade", alvo).reindex(columns=classes, fill_value=0)
    fig, ax = plt.subplots(figsize=(6.4, 3.2))
    for c in classes:
        ax.plot(p_idade.index, p_idade[c] * 100, color=cores[c], label=ROTULOS_CLASSES[c])
    ax.set_xticks(range(int(p_idade.index.min()), int(p_idade.index.max()) + 1, 2))
    ax.legend(ncol=3, fontsize=7.5, loc="upper center", bbox_to_anchor=(0.5, -0.2))
    ax.set_xlabel("idade (anos)")
    ax.set_ylabel("% dentro da idade")
    ax.set_title("3 · Motivo por idade: relação não linear")
    salvar(fig, figs, "figura-eda-3-motivo-por-idade.png")

    # ---- figura 4: renda per capita
    renda = tr["renda_pc_sm"]
    fig, (a1, a2) = plt.subplots(1, 2, figsize=(7.2, 3.0))
    a1.hist(renda.dropna(), bins=60, range=(0, 3), color=PALETA[0], edgecolor="white", linewidth=0.4)
    a1.set_xlabel("renda domiciliar per capita (salários mínimos)")
    a1.set_ylabel("jovens")
    a1.set_title("4a · Renda: assimétrica à direita")
    med = [np.log1p(tr.loc[tr[alvo] == c, "renda_pc_sm"].dropna()) for c in classes]
    bp = a2.boxplot(med, vert=False, widths=0.55, showfliers=False, patch_artist=True)
    for patch, c in zip(bp["boxes"], classes):
        patch.set_facecolor(cores[c])
        patch.set_edgecolor("#555555")
    for m in bp["medians"]:
        m.set_color("#191919")
    a2.set_yticks(range(1, len(classes) + 1), rot, fontsize=7.5)
    a2.invert_yaxis()
    a2.set_xlabel("log(1 + renda em SM)")
    a2.set_title("4b · Renda por motivo")
    salvar(fig, figs, "figura-eda-4-renda.png")
    resumo["renda_nulos_pct"] = float(renda.isna().mean() * 100)
    resumo["renda_mediana_sm"] = float(renda.median())
    resumo["renda_assimetria"] = float(renda.skew())

    # ---- figura 5: região x zona (heatmap sequencial, um matiz)
    tr2 = tr.assign(regiao_zona=tr["regiao"] + " · " + tr["zona"])
    p_rz = _proporcoes(tr2, "regiao_zona", alvo).reindex(columns=classes, fill_value=0)
    fig, ax = plt.subplots(figsize=(6.6, 3.8))
    im = ax.imshow(p_rz.to_numpy() * 100, cmap="Blues", aspect="auto", vmin=0)
    ax.set_xticks(range(len(classes)), rot, rotation=25, ha="right", fontsize=7.5)
    ax.set_yticks(range(len(p_rz)), p_rz.index, fontsize=7.5)
    ax.grid(False)
    for i in range(p_rz.shape[0]):
        for j in range(p_rz.shape[1]):
            v = p_rz.iat[i, j] * 100
            ax.text(j, i, f"{v:.0f}", ha="center", va="center", fontsize=7,
                    color="white" if v > p_rz.to_numpy().max() * 60 else "#191919")
    fig.colorbar(im, ax=ax, label="% na região/zona", shrink=0.8)
    ax.set_title("5 · Motivo por região e zona")
    salvar(fig, figs, "figura-eda-5-regiao-zona.png")
    if "Nordeste" in tr["regiao"].values:
        resumo["desinteresse_nordeste_pct"] = float(
            (tr.loc[tr["regiao"] == "Nordeste", alvo] == "desinteresse").mean() * 100)

    # ---- figura 6: separabilidade (teto por perfil)
    teto = teto_por_perfil(tr, alvo)
    fig, ax = plt.subplots(figsize=(6.4, 3.0))
    ax.hist(teto["pureza_por_celula"] * 100, bins=20, range=(0, 100), weights=teto["n_por_celula"],
            color=PALETA[0], edgecolor="white", linewidth=0.4)
    ax.axvline(teto["acuracia_teto"] * 100, color="#191919", linewidth=1.2, linestyle="--")
    ax.text(teto["acuracia_teto"] * 100 + 1, ax.get_ylim()[1] * 0.9,
            f"teto ≈ {teto['acuracia_teto'] * 100:.0f}%", fontsize=8)
    ax.set_xlabel("% do motivo majoritário dentro do perfil")
    ax.set_ylabel("jovens")
    ax.set_title("6 · Mesmo perfil, motivos diferentes (erro irredutível)")
    salvar(fig, figs, "figura-eda-6-separabilidade.png")
    resumo["teto_acuracia_pct"] = teto["acuracia_teto"] * 100
    resumo["n_perfis"] = teto["n_celulas"]

    # ---- tabelas
    ponderada_sexo = _proporcoes(tr, "sexo", alvo, "peso").reindex(columns=classes, fill_value=0) * 100
    geral = (tr.groupby(alvo)["peso"].sum().reindex(classes) / tr["peso"].sum() * 100).rename("Total")
    validacao = pd.concat([ponderada_sexo.T, geral], axis=1).round(1)
    validacao.index = [ROTULOS_CLASSES[c] for c in validacao.index]
    pe = tr[tr["uf"] == 26]
    if len(pe):
        validacao["Pernambuco"] = (pe.groupby(alvo)["peso"].sum().reindex(classes, fill_value=0)
                                   / pe["peso"].sum() * 100).round(1).to_numpy()
        resumo["n_pe_treino"] = int(len(pe))
        resumo["trabalho_pe_pct"] = float(validacao.loc[ROTULOS_CLASSES["trabalho"], "Pernambuco"])
        resumo["desinteresse_pe_pct"] = float(validacao.loc[ROTULOS_CLASSES["desinteresse"], "Pernambuco"])
    validacao.to_csv(tabs / "tabela-eda-proporcoes-ponderadas.csv")
    resumo["trabalho_ponderado_pct"] = float(validacao.loc[ROTULOS_CLASSES["trabalho"], "Total"])
    resumo["desinteresse_ponderado_pct"] = float(validacao.loc[ROTULOS_CLASSES["desinteresse"], "Total"])

    atributos = ["ano", "idade", "sexo", "cor_raca", "regiao", "zona", "renda_pc_sm", "peso", alvo]
    linhas = []
    for c in atributos:
        s = df[c]
        if pd.api.types.is_numeric_dtype(s):
            faixa = f"{s.min():.2f} a {s.max():.2f}" if s.notna().any() else "-"
        else:
            faixa = ", ".join(sorted(map(str, s.dropna().unique())))
        linhas.append({"coluna": c, "tipo": "numérico" if pd.api.types.is_numeric_dtype(s) else "categórico",
                       "faixa_ou_categorias": faixa, "pct_nulos": round(s.isna().mean() * 100, 2)})
    pd.DataFrame(linhas).to_csv(tabs / "tabela-dicionario-estatisticas.csv", index=False)

    contagem = df.groupby(["ano", "particao"]).size().unstack(fill_value=0)
    contagem.loc["Total"] = contagem.sum()
    contagem.to_csv(tabs / "tabela-eda-registros-por-ano.csv")

    resumo["n_total"] = int(len(df))
    resumo["n_treino"] = int((df["particao"] == "treino").sum())
    resumo["n_teste"] = int((df["particao"] == "teste").sum())
    resumo["anos"] = sorted(df["ano"].unique().tolist())
    resumo["cor_nulos_pct"] = float(df["cor_raca"].isna().mean() * 100)
    log(f"EDA: 6 figuras; teto de acurácia por perfil ≈ {resumo['teto_acuracia_pct']:.1f}%")
    return resumo
