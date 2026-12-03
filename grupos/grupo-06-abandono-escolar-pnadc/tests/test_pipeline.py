"""Teste de fumaça do pipeline com microdado FICTÍCIO (apenas para testar código).

ATENÇÃO: os dados gerados aqui são artificiais e servem só para verificar que
o código roda de ponta a ponta (leitura de largura fixa, filtros, modelos,
estatística, tabelas). Nenhum resultado do artigo vem daqui: tudo é gravado em
uma pasta temporária e descartado. Os resultados reais vêm da PNADC (IBGE).

Uso:  python -m pytest -q tests/        (ou)   python tests/test_pipeline.py
"""
from __future__ import annotations

import shutil
import sys
import tempfile
import zipfile
from pathlib import Path

import numpy as np
import yaml

RAIZ = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(RAIZ))

# subconjunto do layout oficial (posições do input_PNADC_trimestre2)
LAYOUT = [
    (1, "Ano", "$", 4), (5, "Trimestre", "$", 1), (6, "UF", "$", 2), (12, "UPA", "$", 9),
    (28, "V1008", "$", 2), (30, "V1014", "$", 2), (33, "V1022", "$", 1), (50, "V1028", "", 15),
    (95, "V2007", "$", 1), (104, "V2009", "", 3), (107, "V2010", "$", 1), (109, "V3002", "$", 1),
    (175, "V3034B", "$", 2), (573, "VD3004", "$", 1), (728, "VDI5008", "", 8),
]
UFS = ["11", "15", "21", "26", "29", "31", "33", "35", "41", "43", "50", "52"]


def _linha(campos: dict) -> str:
    buf = [" "] * 740
    for ini, nome, _, larg in LAYOUT:
        v = str(campos.get(nome, ""))
        v = v.rjust(larg) if nome in ("V2009", "V1028", "VDI5008") else v.ljust(larg)
        buf[ini - 1: ini - 1 + larg] = list(v[:larg])
    return "".join(buf)


def gerar(pasta: Path, anos=(2023, 2024), n=4000, seed=0) -> None:
    rng = np.random.default_rng(seed)
    (pasta / "input_PNADC_trimestre2_20260619.txt").write_text(
        "\n".join(f"@{i:04d} {nome}   {d}{w}.   /* fixture */" for i, nome, d, w in LAYOUT), encoding="latin-1")
    for ano in anos:
        linhas = []
        for i in range(n):
            sexo = rng.choice(["1", "2"])
            idade = int(rng.integers(10, 40))
            renda = rng.lognormal(6.3, 0.8)
            p = np.array([0.40 if sexo == "1" else 0.15, 0.25, 0.0 if sexo == "1" else 0.22,
                          0.02 if sexo == "1" else 0.12, 0.06, 0.08])
            p[0] += 0.01 * (idade - 18) * (sexo == "1")
            p[1] += 0.15 * (idade < 18)
            p = np.clip(p, 0.001, None)
            p /= p.sum()
            classe = rng.choice(6, p=p)
            codigo = [1, 11, 5, 6, int(rng.choice([2, 3, 4])), int(rng.choice([7, 8, 9, 10, 12]))][classe]
            linhas.append(_linha({
                "Ano": ano, "Trimestre": 2, "UF": rng.choice(UFS), "UPA": f"{rng.integers(1e8, 1e9 - 1)}",
                "V1008": f"{rng.integers(1, 15):02d}", "V1014": f"{rng.integers(1, 9):02d}",
                "V1022": rng.choice(["1", "2"], p=[0.8, 0.2]), "V1028": f"{rng.uniform(100, 900):.6f}",
                "V2007": sexo, "V2009": idade, "V2010": rng.choice(["1", "2", "3", "4", "5", "9"], p=[.3, .1, .01, .55, .02, .02]),
                "V3002": rng.choice(["1", "2"], p=[0.15, 0.85]), "VD3004": rng.choice(["2", "3", "4", "5"]),
                "V3034B": f"{codigo:02d}", "VDI5008": "" if rng.random() < 0.03 else f"{renda:.2f}",
            }))
        with zipfile.ZipFile(pasta / f"PNADC_{ano}_trimestre2_20260619.zip", "w", zipfile.ZIP_DEFLATED) as z:
            z.writestr(f"PNADC_{ano}_trimestre2.txt", "\n".join(linhas) + "\n")


def test_pipeline_ponta_a_ponta():
    from src import pipeline

    tmp = Path(tempfile.mkdtemp(prefix="g01-fixture-"))
    try:
        (tmp / "raw").mkdir()
        gerar(tmp / "raw")
        cfg = yaml.safe_load((RAIZ / "configs/base.yaml").read_text(encoding="utf-8"))
        cfg["dados"].update({"raw": str(tmp / "raw"), "processed": str(tmp / "processed"), "anos": [2023, 2024]})
        cfg["validacao"].update({"n_repeats": 1, "cv_final": 3})
        cfg["teste_estatistico"]["bootstrap_reamostragens"] = 500
        cfg["interpretacao"]["permutation_repeats"] = 2
        for m in ("random_forest",):
            cfg["modelos"][m]["fixos"]["n_estimators"] = 40
        shutil.copy(RAIZ / "README.md", tmp / "README.md")
        cfg["saidas"] = {"tabelas": str(tmp / "tables"), "figuras": str(tmp / "figures"),
                         "ambiente": str(tmp / "environment.json"), "runs": str(tmp / "runs.csv"),
                         "readme": str(tmp / "README.md")}
        (tmp / "cfg.yaml").write_text(yaml.safe_dump(cfg, allow_unicode=True), encoding="utf-8")
        assert pipeline.main(["--config", str(tmp / "cfg.yaml")]) == 0
        for nome in ("numeros.tex", "tabela-modelos.tex", "tabela-testes.tex", "tabela-subgrupos.tex",
                     "tabela-erros.tex", "tabela-classes.tex", "manifesto-dados.csv"):
            assert (tmp / "tables" / nome).is_file(), nome
        assert len(list((tmp / "figures").glob("*.png"))) >= 11
        print("OK:", tmp)
    finally:
        if "--manter" not in sys.argv:
            shutil.rmtree(tmp, ignore_errors=True)


if __name__ == "__main__":
    test_pipeline_ponta_a_ponta()
