"""Testes da E4 com registros oficiais; nao gravam no log cientifico."""
from pathlib import Path
from datetime import datetime, timezone
import argparse
import builtins
import copy
import csv
import io
import json
import os
import sys
import tempfile
import unittest
from unittest.mock import patch
import numpy as np
import pandas as pd
from sklearn.exceptions import NotFittedError
from sklearn.utils.validation import check_is_fitted

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
from src.pipeline import carregar_config
from src.data.prepare import text_sha256
from src.features.build import GeneralFeatures, source_features, NUMERIC
from src.models.build import BUILDERS, build_model
from src.evaluation.modeling import (
    LOG_FIELDS, load_development, inner_folds, prepare_fold_bundle,
    evaluate_one, append_run, checkpoint, load_checkpoint, experiment_signature,
)


class ModelingTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.cfg = carregar_config(ROOT/"configs/base.yaml")
        cls.processed = Path(os.environ["G03_PROCESSED_DIR"])
        cls.dev, cls.folds, cls.manifest, cls.sha = load_development(ROOT, cls.processed, cls.cfg)
        _, _, cls.train_index, cls.val_index = cls.folds[0]
        cls.train = cls.dev.iloc[cls.train_index].reset_index(drop=True)
        cls.val = cls.dev.iloc[cls.val_index].reset_index(drop=True)
        cls.inner = inner_folds(cls.train, cls.cfg, 0)
        cls.bundle = prepare_fold_bundle(cls.cfg, cls.train, cls.val, cls.inner)

    def test_models_are_distinct_and_start_unfitted(self):
        kinds = []
        for name in BUILDERS:
            first, second = build_model(name, self.cfg), build_model(name, self.cfg)
            self.assertIsNot(first.named_steps["features"], second.named_steps["features"])
            kinds.append(type(first.named_steps["model"]))
            with self.assertRaises(NotFittedError):
                check_is_fitted(first.named_steps["model"])
        self.assertEqual(len(set(kinds)), 4)

    def test_modeling_loader_does_not_open_holdout_or_whole_cohort(self):
        forbidden = {"teste-reservado.csv", "coorte.csv", "purgados.csv"}
        actual_open = builtins.open
        actual_path_open = Path.open
        def guarded_open(file, *a, **kw):
            if isinstance(file, (str, os.PathLike)):
                self.assertNotIn(Path(file).name, forbidden)
            return actual_open(file, *a, **kw)
        def guarded_path_open(path, *a, **kw):
            self.assertNotIn(path.name, forbidden)
            return actual_path_open(path, *a, **kw)
        with patch("builtins.open", side_effect=guarded_open), patch.object(Path, "open", guarded_path_open):
            dev, folds, _, _ = load_development(ROOT, self.processed, self.cfg)
        self.assertEqual(len(dev), len(self.dev))
        self.assertEqual(len(folds), 50)

    def test_inner_folds_are_group_disjoint_and_cover_outer_train(self):
        seen = np.zeros(len(self.train), dtype=int)
        for tr, va in self.inner:
            self.assertFalse(set(self.train.iloc[tr].grupo_registro) & set(self.train.iloc[va].grupo_registro))
            seen[va] += 1
        np.testing.assert_array_equal(seen, np.ones(len(self.train), dtype=int))
        self.assertFalse(set(self.train.grupo_registro) & set(self.val.grupo_registro))

    def test_cached_inner_preprocessing_uses_only_its_training_rows(self):
        for part in self.bundle["inner"]:
            subset = self.train.iloc[part["train_index"]]
            cleaned = GeneralFeatures(
                self.cfg["preprocessamento"]["idade_maxima_anos"],
                self.cfg["preprocessamento"]["dias_sintomas_maximo"],
            ).fit_transform(source_features(subset))
            np.testing.assert_allclose(part["training_medians"], cleaned[NUMERIC].median().to_numpy())
            self.assertFalse(part["Xtrain"].flags.writeable)
            self.assertFalse(part["Xval"].flags.writeable)

    def test_prior_baseline_matches_empirical_prevalence(self):
        record, scores = evaluate_one("baseline", self.cfg, self.train, self.val, self.inner, self.bundle)
        np.testing.assert_allclose(scores, self.train.y.mean())
        self.assertAlmostEqual(record["ap_validacao"], self.val.y.mean(), places=12)
        self.assertEqual(record["recall_diagnostico"], 0)
        self.assertEqual(record["effective_model_params"]["strategy"], "prior")

    def test_outer_validation_labels_cannot_select_hyperparameters(self):
        original, _ = evaluate_one("arvore", self.cfg, self.train, self.val, self.inner, self.bundle)
        altered = self.val.copy()
        # Perturbacao de teste de software; os dados de treino permanecem reais.
        altered["y"] = 1-altered.y
        perturbed, _ = evaluate_one("arvore", self.cfg, self.train, altered, self.inner, self.bundle)
        self.assertEqual(original["best_params"], perturbed["best_params"])
        np.testing.assert_allclose(
            [r["inner_ap_mean"] for r in original["candidates"]],
            [r["inner_ap_mean"] for r in perturbed["candidates"]],
        )

    def baseline_record(self):
        record, scores = evaluate_one("baseline", self.cfg, self.train, self.val, self.inner, self.bundle)
        record.update(
            modelo="baseline", timestamp=datetime.now(timezone.utc).isoformat(),
            source_commit="test-only-not-scientific-log", repeticao=0, fold=0,
            signature="test-signature", experiment_id="test-experiment",
        )
        return record, scores

    def test_log_is_append_only_and_resume_is_idempotent(self):
        record, _ = self.baseline_record()
        with tempfile.TemporaryDirectory(prefix="g03-log-") as temp:
            path = Path(temp)/"runs.csv"
            prefix = (",".join(LOG_FIELDS)+"\r\n").encode()
            path.write_bytes(prefix)
            self.assertTrue(append_run(path, record, "test-experiment", "task", self.cfg))
            first = path.read_bytes()
            self.assertFalse(append_run(path, record, "test-experiment", "task", self.cfg))
            self.assertEqual(first, path.read_bytes())
            self.assertTrue(first.startswith(prefix))
            with path.open(encoding="utf-8", newline="") as stream:
                self.assertEqual(len(list(csv.DictReader(stream))), 1)

    def test_checkpoint_rejects_different_validation_indices(self):
        record, scores = self.baseline_record()
        with tempfile.TemporaryDirectory(prefix="g03-checkpoint-") as temp:
            path = Path(temp)/"baseline.npz"
            checkpoint(path, record, scores, self.val_index)
            restored, values = load_checkpoint(path, "test-signature", "test-experiment", self.val_index, self.val.y.to_numpy())
            np.testing.assert_array_equal(values, scores)
            with self.assertRaises(ValueError):
                load_checkpoint(path, "test-signature", "test-experiment", self.val_index[::-1], self.val.y.to_numpy()[::-1])

    def test_grid_change_invalidates_experiment_signature(self):
        before = experiment_signature(ROOT, self.cfg, self.manifest, self.sha)
        changed = copy.deepcopy(self.cfg)
        changed["modelagem"]["modelos"]["arvore"]["grade"]["model__max_depth"] = [2]
        self.assertNotEqual(before, experiment_signature(ROOT, changed, self.manifest, self.sha))


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("--processed-dir", type=Path, required=True)
    parser.add_argument("--json", type=Path)
    args = parser.parse_args()
    os.environ["G03_PROCESSED_DIR"] = str(args.processed_dir.resolve())
    stream = io.StringIO()
    result = unittest.TextTestRunner(stream=stream, verbosity=2).run(
        unittest.defaultTestLoader.loadTestsFromTestCase(ModelingTests)
    )
    print(stream.getvalue())
    if args.json:
        args.json.parent.mkdir(parents=True, exist_ok=True)
        args.json.write_text(json.dumps({
            "tests_run": result.testsRun, "success": result.wasSuccessful(),
            "failure_count": len(result.failures), "error_count": len(result.errors),
            "test_script_sha256_lf": text_sha256(Path(__file__)),
            "log": stream.getvalue(),
            "scope": "registros reais; perturbacao restrita a teste de software; sem escrita no log cientifico",
        }, ensure_ascii=False, indent=2), "utf-8")
    sys.exit(0 if result.wasSuccessful() else 1)
