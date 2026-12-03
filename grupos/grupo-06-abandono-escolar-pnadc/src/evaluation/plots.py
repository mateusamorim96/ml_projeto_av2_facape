"""Estilo único das figuras (matplotlib, PNG para o artigo e os slides)."""
from __future__ import annotations

from pathlib import Path

import matplotlib

matplotlib.use("Agg")
import matplotlib.pyplot as plt  # noqa: E402

from src.utils import CINZA, PALETA, ROTULOS_CLASSES  # noqa: E402

TEXTO = "#191919"
TEXTO_2 = "#666666"
GRADE = "#e6e6e6"


def estilo() -> None:
    plt.rcParams.update({
        "figure.dpi": 110, "savefig.dpi": 200, "savefig.bbox": "tight",
        "font.size": 9.5, "axes.titlesize": 10.5, "axes.titleweight": "bold",
        "axes.titlelocation": "left", "axes.labelcolor": TEXTO_2, "axes.edgecolor": "#bdbdbd",
        "axes.spines.top": False, "axes.spines.right": False, "axes.grid": True,
        "grid.color": GRADE, "grid.linewidth": 0.6, "axes.axisbelow": True,
        "xtick.color": TEXTO_2, "ytick.color": TEXTO_2, "legend.frameon": False,
        "text.color": TEXTO, "lines.linewidth": 2.0,
    })


def cores_classes(classes: list[str]) -> dict[str, str]:
    """Cor segue a classe (ordem fixa do YAML), nunca o ranking."""
    ordem = list(ROTULOS_CLASSES)
    return {c: PALETA[ordem.index(c)] if c in ordem else CINZA for c in classes}


def salvar(fig, pasta: Path, nome: str) -> Path:
    destino = pasta / nome
    fig.savefig(destino, facecolor="white")
    plt.close(fig)
    return destino
