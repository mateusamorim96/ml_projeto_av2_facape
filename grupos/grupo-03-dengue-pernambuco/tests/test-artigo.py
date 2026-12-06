"""Verificacoes automatizadas do artigo IMRaD, tabelas por script e subgrupos (E7)."""
from pathlib import Path
import csv
import importlib.util
import json
import re
import sys
import tempfile
import unittest

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

GEN_PATH = ROOT / "scripts/gerar-tabelas-artigo.py"
_spec = importlib.util.spec_from_file_location("gerar_tabelas_artigo", GEN_PATH)
gen_mod = importlib.util.module_from_spec(_spec)
_spec.loader.exec_module(gen_mod)


class ArticleE7Tests(unittest.TestCase):
    def test_artigo_has_imrad_and_reproducibility_statement(self):
        tex = (ROOT / "article/artigo.tex").read_text("utf-8")
        self.assertIn(r"\documentclass", tex)
        for section in ("Introdu", "M{\\'e}todos", "Resultados", "Discuss", "Conclus"):
            self.assertIn(section, tex)
        self.assertIn("v1.0-entrega", tex)
        self.assertIn("docker run", tex)
        self.assertRegex(tex, r"python:3\.11-slim@sha256:[0-9a-f]{64}")

    def test_all_tables_and_figures_come_from_scripts(self):
        tex = (ROOT / "article/artigo.tex").read_text("utf-8")
        # Nenhuma tabela digitada manualmente dentro de artigo.tex
        self.assertNotIn(r"\begin{tabular}", tex)
        inputs = re.findall(r"\\input\{([^}]+)\}", tex)
        self.assertGreaterEqual(len(inputs), 6)
        for rel in inputs:
            target = (ROOT / "article" / rel).resolve()
            self.assertTrue(target.is_file(), f"Tabela ausente: {rel}")
        figures = re.findall(r"\\includegraphics(?:\[[^\]]*\])?\{([^}]+)\}", tex)
        self.assertGreaterEqual(len(figures), 4)
        figures_dir = ROOT / "reports/figures"
        for rel in figures:
            self.assertTrue(rel.startswith("../reports/figures/"), f"Figura fora de reports/figures: {rel}")
            if figures_dir.is_dir():
                target = (ROOT / "article" / rel).resolve()
                self.assertTrue(target.is_file(), f"Figura ausente: {rel}")

    def test_referencias_bib_has_at_least_eight_entries(self):
        bib = (ROOT / "article/referencias.bib").read_text("utf-8")
        entries = re.findall(r"(?m)^@\w+\{([^,]+),", bib)
        self.assertGreaterEqual(len(entries), 8)
        self.assertEqual(len(entries), len(set(entries)))

    def test_generated_tex_tables_match_script_output(self):
        tables = ROOT / "reports/tables"
        with tempfile.TemporaryDirectory(prefix="g03-tex-") as tmp:
            tmp_dir = Path(tmp)
            for csv_file in tables.glob("*.csv"):
                (tmp_dir / csv_file.name).write_bytes(csv_file.read_bytes())
            gen_mod.generate_all(tmp_dir)
            for tex_file in sorted(tmp_dir.glob("tabela-*.tex")):
                published = (tables / tex_file.name).read_text("utf-8")
                regenerated = tex_file.read_text("utf-8")
                self.assertEqual(published, regenerated, f"Divergencia em {tex_file.name}")

    def test_subgroups_and_errors_respect_lgpd_and_closed_holdout(self):
        evidence = json.loads((ROOT / "reports/interpretacao-e7.json").read_text("utf-8"))
        self.assertIn("fechado", evidence["scope"])
        self.assertEqual(evidence["lgpd_min_cell"], 20)
        self.assertEqual(evidence["n_development"], 82609)
        self.assertEqual(evidence["n_positives"], 116)
        with (ROOT / "reports/tables/subgrupos-e7.csv").open(encoding="utf-8", newline="") as stream:
            rows = list(csv.DictReader(stream))
        self.assertGreaterEqual(len(rows), 10)
        for r in rows:
            if str(r["suprimido_lgpd"]).lower() == "false":
                self.assertGreaterEqual(int(float(r["n"])), 20)
        with (ROOT / "reports/tables/erros-e7.csv").open(encoding="utf-8", newline="") as stream:
            err_rows = list(csv.DictReader(stream))
        self.assertGreaterEqual(len({r["padrao_erro"] for r in err_rows}), 3)


if __name__ == "__main__":
    unittest.main(verbosity=2)
