"""Run the single-page scenario checks on hosted Linux."""

import os
from pathlib import Path
import subprocess
import unittest


class ComparisonTests(unittest.TestCase):
    @unittest.skipUnless(os.getenv("GITHUB_ACTIONS") == "true", "Hosted browser required")
    def test_scenarios(self):
        root = Path(__file__).resolve().parents[1]
        subprocess.run(["node", "--test", "tests/comparison.test.mjs"], cwd=root, check=True, timeout=120)
