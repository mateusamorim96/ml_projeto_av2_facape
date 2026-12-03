"""Verifica pareamento, multiplicidade e integridade com resultados reais."""
import sys
from pathlib import Path
import unittest
import numpy as np
import pandas as pd
sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from src.evaluation.statistics import ROOT, validate, holm, verify_run_log


class StatisticsTests(unittest.TestCase):
    def setUp(self):
        self.frame = pd.read_csv(ROOT/'reports/tables/metricas-folds-e4.csv')

    def test_pairing_is_order_independent(self):
        pd.testing.assert_frame_equal(validate(self.frame), validate(self.frame.sample(frac=1, random_state=42)))

    def test_missing_fold_rejected(self):
        with self.assertRaises(ValueError):
            validate(self.frame.iloc[1:])

    def test_duplicate_rejected(self):
        with self.assertRaises(ValueError):
            validate(pd.concat([self.frame, self.frame.iloc[:1]]))

    def test_mismatched_sizes_rejected(self):
        self.frame.loc[0, 'n_treino'] += 1
        with self.assertRaises(ValueError):
            validate(self.frame)

    def test_missing_experiment_identity_rejected(self):
        self.frame.loc[0, "experiment_id"] = None
        with self.assertRaises(ValueError):
            validate(self.frame)

    def test_wrong_positive_counts_rejected(self):
        self.frame.loc[0, "fn"] += 1
        self.frame.loc[0, "tn"] -= 1
        with self.assertRaises(ValueError):
            validate(self.frame)

    def test_negative_confusion_counts_rejected(self):
        self.frame.loc[0, "tp"] = -1
        self.frame.loc[0, "fn"] += 1
        with self.assertRaises(ValueError):
            validate(self.frame)

    def test_manual_metric_edit_rejected_against_log(self):
        self.frame.loc[0, "ap_validacao"] += 0.001
        with self.assertRaises(ValueError):
            verify_run_log(self.frame, ROOT)

    def test_published_metrics_match_scientific_log(self):
        verify_run_log(self.frame, ROOT)

    def test_deduplicated_metrics_match_own_log(self):
        unique = pd.read_csv(ROOT/'reports/tables/metricas-deduplicacao-e4.csv')
        validate(unique)
        verify_run_log(unique, ROOT, 'experiments/runs-deduplicacao.csv')
        self.assertTrue((unique.n_treino + unique.n_validacao == 82553).all())

    def test_deduplicated_round_cannot_use_primary_log(self):
        unique = pd.read_csv(ROOT/'reports/tables/metricas-deduplicacao-e4.csv')
        with self.assertRaises(ValueError):
            verify_run_log(unique, ROOT)

    def test_holm_known_values(self):
        np.testing.assert_allclose(holm([0.04, 0.001, 0.03]), [0.06, 0.003, 0.06])


if __name__ == '__main__':
    unittest.main(verbosity=2)
