"""Cinco visualizacoes exclusivamente do desenvolvimento, com conclusoes."""
from pathlib import Path
import numpy as np
import pandas as pd
import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
from src.features.build import GeneralFeatures, source_features

LABELS = {
    "idade_anos": "Idade", "dias_sintomas": "Dias desde sintomas",
    "sexo": "Sexo", "gestacao": "Situação gestacional",
    "mes_notificacao": "Mês da notificação",
}


def eda_tables(dev, cfg):
    cut = pd.Timestamp(cfg["particao"]["teste_inicio"])
    if (dev["DT_NOTIFIC"] >= cut).any() or (dev["DT_ENCERRA"] >= cut).any():
        raise ValueError("EDA recebeu observacoes ou desfechos posteriores ao corte")
    settings = cfg["preprocessamento"]
    general = GeneralFeatures(
        settings["idade_maxima_anos"], settings["dias_sintomas_maximo"]
    ).fit_transform(source_features(dev))
    classes = pd.DataFrame({
        "classe": ["Não hospitalizado", "Hospitalização posterior"],
        "registros": [int((dev.y == 0).sum()), int(dev.y.sum())],
    })
    monthly = dev.groupby(dev["DT_NOTIFIC"].dt.to_period("M")).size()
    monthly = monthly.reindex(pd.period_range(monthly.index.min(), monthly.index.max(), freq="M"), fill_value=0)
    monthly = monthly.rename_axis("mes").reset_index(name="registros")
    minimum = int(cfg["eda"]["minimo_registros_celula"])
    monthly.loc[monthly["registros"].between(1, minimum - 1), "registros"] = np.nan
    monthly["mes"] = monthly["mes"].astype(str)
    missing = general.isna().sum().rename_axis("atributo").reset_index(name="ausentes")
    missing["percentual"] = 100 * missing["ausentes"] / len(dev)
    age_counts, age_bins = np.histogram(general.idade_anos.dropna(), bins=np.arange(0, 131, 10))
    age = pd.DataFrame({
        "limite_inferior": age_bins[:-1], "limite_superior": age_bins[1:],
        "registros": age_counts,
    })
    delay_bins = [-0.5, 0.5, 1.5, 3.5, 7.5, 14.5, 30.5, 60.5]
    delay_counts, _ = np.histogram(general.dias_sintomas.dropna(), bins=delay_bins)
    delays = pd.DataFrame({
        "intervalo_dias": ["0", "1", "2–3", "4–7", "8–14", "15–30", "31–60"],
        "registros": delay_counts,
    })
    pos = int(dev.y.sum())
    peak = monthly.loc[monthly.registros.idxmax()]
    largest_missing = missing.loc[missing.percentual.idxmax()]
    invalid_delay = int(general.dias_sintomas.isna().sum())
    conclusions = [
        f"No desenvolvimento há {pos} positivos entre {len(dev)} registros "
        f"({100 * pos / len(dev):.4f}%). Acurácia pode ocultar falhas na classe rara; "
        "manter AP, recall e precisão e não balancear o teste.",
        f"O maior volume mensal elegível foi {int(peak.registros)} em {peak['mes']}. "
        "A amostra varia no tempo; manter teste externo temporal. "
        "Essas contagens não estimam incidência populacional.",
        f"{LABELS[largest_missing.atributo]} apresenta a maior ausência efetiva "
        f"({largest_missing.percentual:.2f}%). Preservar desconhecido e ajustar "
        "imputações apenas no treino, dentro do Pipeline.",
        f"A mediana de idade válida no desenvolvimento é "
        f"{general.idade_anos.median():.2f} anos. Usar idade convertida, "
        "tratar códigos inválidos como ausentes e avaliar erros por faixa etária.",
        f"{invalid_delay} intervalos desde sintomas são ausentes após a regra "
        f"de qualidade de {settings['dias_sintomas_maximo']} dias. Não usar datas "
        "históricas implausíveis como atraso real; imputar no treino e "
        "preservar indicador de ausência.",
    ]
    return {
        "classes": classes, "volume": monthly, "ausencia": missing,
        "idade": age, "atraso": delays,
    }, conclusions


def plot_eda(name, table):
    plt.rcParams.update({
        "font.family": "DejaVu Sans", "font.size": 10,
        "axes.spines.top": False, "axes.spines.right": False,
        "axes.titleweight": "bold",
    })
    fig, ax = plt.subplots(figsize=(9, 4.6), constrained_layout=True)
    if name == "classes":
        bars = ax.bar(table.classe, table.registros, color=["#226D82", "#CC6845"], width=0.55)
        ax.set_yscale("log")
        ax.set_ylabel("Registros (escala logarítmica)")
        ax.set_title("1. Forte desbalanceamento no desenvolvimento")
        for bar, n in zip(bars, table.registros):
            ax.annotate(f"{n:,}".replace(",", "."), (bar.get_x()+bar.get_width()/2, n),
                        ha="center", va="bottom", xytext=(0, 5), textcoords="offset points")
        ax.margins(y=0.25)
    elif name == "volume":
        ax.plot(pd.to_datetime(table.mes), table.registros, color="#226D82", linewidth=2)
        ax.set_title("2. Volume mensal de notificações elegíveis")
        ax.set_ylabel("Registros selecionados"); ax.set_xlabel("Mês da notificação")
        ax.grid(axis="y", alpha=0.2)
    elif name == "ausencia":
        names = table.atributo.map(LABELS)
        bars = ax.barh(names, table.percentual, color="#226D82")
        ax.set_title("3. Ausência efetiva antes da imputação")
        ax.set_xlabel("Registros com atributo desconhecido (%)")
        ax.set_xlim(0, max(5, table.percentual.max()*1.25))
        for bar, value in zip(bars, table.percentual):
            ax.text(value+0.15, bar.get_y()+bar.get_height()/2,
                    f"{value:.2f}%", va="center", fontsize=9)
        ax.invert_yaxis()
    elif name == "idade":
        ax.bar(table.limite_inferior, table.registros,
               width=9.5, align="edge", color="#226D82")
        ax.set_title("4. Distribuição de idade válida")
        ax.set_xlabel("Idade aproximada (anos)"); ax.set_ylabel("Registros")
        ax.set_xticks(np.arange(0, 131, 10))
    elif name == "atraso":
        ax.bar(table.intervalo_dias, table.registros, color="#226D82")
        ax.set_title("5. Tempo entre primeiros sintomas e notificação")
        ax.set_xlabel("Intervalo (dias)"); ax.set_ylabel("Registros com intervalo válido")
        ax.set_ylim(0, float(table.registros.max()) * 1.15)
    else:
        raise ValueError(name)
    fig.supxlabel("Fonte: SINAN/MS • somente desenvolvimento • G03", fontsize=8, color="#555555")
    return fig


def save_eda(dev, cfg, figure_dir, table_dir):
    figure_dir.mkdir(parents=True, exist_ok=True)
    table_dir.mkdir(parents=True, exist_ok=True)
    tables, conclusions = eda_tables(dev, cfg)
    for i, (name, table) in enumerate(tables.items(), 1):
        table.to_csv(table_dir / f"eda-{name}.csv", index=False, lineterminator="\n")
        fig = plot_eda(name, table)
        fig.savefig(figure_dir / f"eda-{i:02d}-{name}.png", dpi=150)
        plt.close(fig)
    return conclusions
