"""Verificacoes de reprodutibilidade, Docker e contratos da E6."""
from pathlib import Path
import json
import os
import re
import sys
import unittest
from unittest.mock import patch

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
from src.pipeline import carregar_config, code_revision
from src.evaluation.modeling import revision


class ReproducibilityTests(unittest.TestCase):
    def test_config_enables_e6_and_keeps_holdout_closed(self):
        cfg = carregar_config(ROOT / "configs/base.yaml")
        self.assertEqual(cfg["project"]["grupo"], "G03")
        self.assertEqual(cfg["project"]["seed"], 42)
        self.assertEqual(cfg["escopo"]["entrega"], "E6")
        self.assertTrue(cfg["escopo"]["treinamento_modelos"])
        self.assertFalse(cfg["escopo"]["avaliacao_teste"])

    def test_revision_helpers_work_without_git_binary(self):
        with patch("subprocess.run", side_effect=FileNotFoundError("git")), patch.dict(
            os.environ, {"GIT_COMMIT": "abc1234"}, clear=False
        ):
            self.assertEqual(code_revision(ROOT), "abc1234")
            self.assertEqual(revision(ROOT), "abc1234")
        with patch("subprocess.run", side_effect=FileNotFoundError("git")), patch.dict(
            os.environ, {"GIT_COMMIT": ""}, clear=False
        ):
            self.assertEqual(code_revision(ROOT), "sem-git-no-ambiente")
            self.assertEqual(revision(ROOT), "sem-git-no-ambiente")

    def test_requirements_are_100_percent_pinned(self):
        lines = [
            ln.strip()
            for ln in (ROOT / "requirements.txt").read_text("utf-8").splitlines()
            if ln.strip() and not ln.strip().startswith("#")
        ]
        self.assertGreaterEqual(len(lines), 4)
        for line in lines:
            self.assertRegex(line, r"^[A-Za-z0-9_.-]+==[A-Za-z0-9._-]+$")

    def test_dockerfile_pins_digest_and_runs_pipeline(self):
        text = (ROOT / "Dockerfile").read_text("utf-8")
        self.assertNotIn(":latest", text)
        self.assertRegex(text, r"(?im)^\s*FROM\s+\S+@sha256:[0-9a-f]{64}\s*$")
        self.assertIn("requirements.txt", text)
        self.assertRegex(text, r"(?im)^\s*(CMD|ENTRYPOINT)\s+")
        self.assertIn("src.pipeline", text)

    def test_makefile_uses_correct_validator_relative_path(self):
        text = (ROOT / "Makefile").read_text("utf-8")
        self.assertIn("../../scripts/check_entrega.py", text)
        self.assertNotIn(" ../scripts/check_entrega.py", text)

    def test_environment_json_matches_requirements_and_seed(self):
        env_path = ROOT / "reports/environment.json"
        self.assertTrue(env_path.is_file(), "reports/environment.json ausente")
        data = json.loads(env_path.read_text("utf-8"))
        for key in ("commit", "python", "packages", "seed"):
            self.assertIn(key, data)
        self.assertEqual(data["seed"], 42)
        req_pkgs = [
            ln.split("==", 1)[0].strip().lower()
            for ln in (ROOT / "requirements.txt").read_text("utf-8").splitlines()
            if ln.strip() and not ln.strip().startswith("#")
        ]
        env_pkgs = {k.lower(): v for k, v in data["packages"].items()}
        for pkg in req_pkgs:
            self.assertIn(pkg, env_pkgs)


if __name__ == "__main__":
    unittest.main(verbosity=2)
