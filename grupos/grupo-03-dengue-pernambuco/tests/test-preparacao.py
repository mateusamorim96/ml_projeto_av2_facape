"""Verificacoes de vazamento e particoes sobre a coorte oficial real."""
from pathlib import Path
from collections import Counter
import argparse
import copy
import hashlib
import io
import json
import os
import sys
import tempfile
import unittest
import numpy as np
import pandas as pd

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
from src.pipeline import carregar_config
from src.data.prepare import text_sha256
from src.features.build import build_preprocessor, source_features, NUMERIC
from src.evaluation.splits import temporal_split, shared_folds, freeze_partitions
from src.evaluation.eda import eda_tables


class PreparationTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.cfg = carregar_config(ROOT/"configs/base.yaml")
        cls.cache = Path(os.environ.get("G03_PROCESSED_DIR", ROOT/"data/processed"))
        cls.frame = pd.read_csv(cls.cache/"coorte.csv", dtype=str, keep_default_na=False)
        cls.frame["y"] = cls.frame["y"].astype(int)
        for c in ["DT_NOTIFIC", "DT_SIN_PRI", "DT_ENCERRA"]:
            cls.frame[c] = pd.to_datetime(cls.frame[c])
        cls.dev, cls.test, cls.purged = temporal_split(cls.frame, cls.cfg)
        cls.folds = shared_folds(cls.dev, cls.cfg)

    def test_source_hash_is_stable_across_line_endings(self):
        actual = (ROOT/"src/data/prepare.py").read_text("utf-8")
        with tempfile.TemporaryDirectory(prefix="g03-source-") as directory:
            copy_path = Path(directory)/"source.py"
            copy_path.write_bytes(actual.replace("\n", "\r\n").encode("utf-8"))
            self.assertEqual(text_sha256(copy_path), text_sha256(ROOT/"src/data/prepare.py"))

    def test_cohort_reproduces_e2(self):
        audit = json.loads((ROOT/"reports/auditoria-dados.json").read_text("utf-8"))
        self.assertEqual(len(self.frame), sum(r["eligible"]["n"] for r in audit["results"]))
        self.assertEqual(int(self.frame.y.sum()), sum(r["eligible"]["positive"] for r in audit["results"]))

    def test_temporal_boundary_and_label_availability(self):
        cut = pd.Timestamp(self.cfg["particao"]["teste_inicio"])
        self.assertTrue((self.dev.DT_NOTIFIC < cut).all())
        self.assertTrue((self.dev.DT_ENCERRA < cut).all())
        self.assertTrue((self.test.DT_NOTIFIC >= cut).all())
        self.assertTrue((self.purged.DT_NOTIFIC < cut).all())
        self.assertTrue((self.purged.DT_ENCERRA >= cut).all())
        self.assertFalse(set(self.dev.grupo_registro) & set(self.test.grupo_registro))
        self.assertEqual(len(self.frame), len(self.dev)+len(self.test)+len(self.purged))

    def test_shared_folds_keep_duplicates_together_and_cover_development(self):
        seen = {r: Counter() for r in range(self.cfg["validacao"]["n_repeats"])}
        for rep, fold, train, val in self.folds:
            self.assertFalse(set(train) & set(val))
            self.assertFalse(set(self.dev.iloc[train].grupo_registro) & set(self.dev.iloc[val].grupo_registro))
            self.assertEqual(self.dev.iloc[train].y.nunique(), 2)
            self.assertEqual(self.dev.iloc[val].y.nunique(), 2)
            seen[rep].update(val.tolist())
        for counts in seen.values():
            self.assertEqual(len(counts), len(self.dev))
            self.assertTrue(all(v == 1 for v in counts.values()))

    def test_imputation_learns_fold_training_only(self):
        _, _, train, val = self.folds[0]
        prep = build_preprocessor(self.cfg)
        Xtrain = source_features(self.dev.iloc[train])
        prep.fit(Xtrain)
        cleaned = prep.named_steps["general"].transform(Xtrain)
        expected = cleaned[NUMERIC].median().to_numpy()
        imputer = prep.named_steps["columns"].named_transformers_["numeric"].named_steps["imputer"]
        np.testing.assert_allclose(imputer.statistics_, expected)
        before = imputer.statistics_.copy()
        output = prep.transform(source_features(self.dev.iloc[val]))
        self.assertTrue(np.isfinite(output).all())
        # Aplicar transformacao a atributos reservados nao pode reajustar estatisticas.
        future = prep.transform(source_features(self.test))
        self.assertTrue(np.isfinite(future).all())
        np.testing.assert_array_equal(before, imputer.statistics_)

    def test_target_and_outcome_fields_cannot_enter_x(self):
        X = source_features(self.dev)
        for blocked in ["y", "DT_INTERNA", "DT_ENCERRA", "CLASSI_FIN", "EVOLUCAO"]:
            bad = X.copy()
            bad[blocked] = self.dev.y.to_numpy()
            with self.assertRaises(ValueError):
                build_preprocessor(self.cfg).fit(bad)

    def test_configured_cutoff_controls_split_and_eda(self):
        alternate = copy.deepcopy(self.cfg)
        alternate["particao"]["teste_inicio"] = "2023-01-01"
        dev, test, _ = temporal_split(self.frame, alternate)
        self.assertTrue((dev.DT_NOTIFIC < pd.Timestamp("2023-01-01")).all())
        self.assertTrue((dev.DT_ENCERRA < pd.Timestamp("2023-01-01")).all())
        eda_tables(dev, alternate)
        with self.assertRaises(ValueError):
            eda_tables(pd.concat([dev, test], ignore_index=True), alternate)

    def test_frozen_partition_rejects_silent_change(self):
        with tempfile.TemporaryDirectory(prefix="g03-split-") as directory:
            destination = Path(directory)
            first = freeze_partitions(self.dev, self.test, self.purged, self.folds, destination, self.cfg, "real-cohort")
            second = freeze_partitions(self.dev, self.test, self.purged, self.folds, destination, self.cfg, "real-cohort")
            self.assertEqual(first, second)
            changed = copy.deepcopy(self.cfg)
            changed["project"]["seed"] += 1
            with self.assertRaises(ValueError):
                freeze_partitions(self.dev, self.test, self.purged, self.folds, destination, changed, "real-cohort")


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("--processed-dir", type=Path)
    parser.add_argument("--json", type=Path)
    args = parser.parse_args()
    if args.processed_dir:
        os.environ["G03_PROCESSED_DIR"] = str(args.processed_dir.resolve())
    stream = io.StringIO()
    result = unittest.TextTestRunner(stream=stream, verbosity=2).run(
        unittest.defaultTestLoader.loadTestsFromTestCase(PreparationTests)
    )
    print(stream.getvalue())
    if args.json:
        args.json.parent.mkdir(parents=True, exist_ok=True)
        args.json.write_text(json.dumps({
            "tests_run": result.testsRun, "success": result.wasSuccessful(),
            "failure_count": len(result.failures), "error_count": len(result.errors),
            "test_script_sha256": text_sha256(Path(__file__)),
            "log": stream.getvalue(),
            "source": "coorte oficial com hashes verificados; nenhum modelo treinado",
        }, ensure_ascii=False, indent=2), "utf-8")
    sys.exit(0 if result.wasSuccessful() else 1)
