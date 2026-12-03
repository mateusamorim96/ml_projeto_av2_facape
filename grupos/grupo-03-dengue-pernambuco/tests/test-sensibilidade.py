"""Testa sensibilidade em dados oficiais sem tratar coincidencias como pessoas."""
from pathlib import Path
import argparse
import os
import sys
import unittest
from unittest.mock import patch
import numpy as np

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
from src.evaluation.sensitivity import load_sensitivity


class SensitivityTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.processed = Path(os.environ['G03_PROCESSED_DIR'])
        cls.dev, cls.keep, cls.folds, _ = load_sensitivity(ROOT, cls.processed)

    def test_one_representative_per_group_with_same_labels(self):
        unique = self.dev.loc[self.keep]
        self.assertFalse(unique.grupo_registro.duplicated().any())
        self.assertEqual(len(unique), self.dev.grupo_registro.nunique())
        self.assertEqual(unique.groupby('grupo_registro').y.first().to_dict(),
                         self.dev.groupby('grupo_registro').y.first().to_dict())

    def test_frozen_groups_preserved_in_all_folds(self):
        for _, _, tr, va, utr, uva in self.folds:
            np.testing.assert_array_equal(utr, tr[self.keep[tr]])
            np.testing.assert_array_equal(uva, va[self.keep[va]])
            self.assertFalse(set(self.dev.iloc[utr].grupo_registro) & set(self.dev.iloc[uva].grupo_registro))
            self.assertEqual(set(self.dev.iloc[tr].grupo_registro), set(self.dev.iloc[utr].grupo_registro))
            self.assertEqual(set(self.dev.iloc[va].grupo_registro), set(self.dev.iloc[uva].grupo_registro))

    def test_sensitivity_does_not_open_holdout_or_whole_cohort(self):
        actual = Path.open
        def guarded(path, *args, **kwargs):
            self.assertNotIn(path.name, {'teste-reservado.csv', 'coorte.csv', 'purgados.csv'})
            return actual(path, *args, **kwargs)
        with patch.object(Path, 'open', guarded):
            load_sensitivity(ROOT, self.processed)


if __name__ == '__main__':
    parser = argparse.ArgumentParser()
    parser.add_argument('--processed-dir', required=True)
    args, remaining = parser.parse_known_args()
    os.environ['G03_PROCESSED_DIR'] = args.processed_dir
    unittest.main(argv=[sys.argv[0]]+remaining, verbosity=2)
