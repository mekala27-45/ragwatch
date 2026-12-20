"""Keep the static lab synchronized with the Python engine and public examples."""

import json
import re
import shutil
import subprocess
import unittest

from ragwatch import cluster_failures, compare_runs
from tools.build_demo import OUTPUT, ROOT, build, fixtures


class TestDemo(unittest.TestCase):
    def test_published_pairs_match_examples_and_evaluation(self):
        source = OUTPUT.read_text(encoding="utf-8")
        self.assertEqual(source, build(), "Regenerate with PYTHONPATH=src python tools/build_demo.py")
        pairs = json.loads(source.split("const PAIRS = ", 1)[1].strip().removesuffix(";"))
        for key, (_, candidate) in fixtures().items():
            data = pairs[key]
            cases = {row["id"]: row["labels"] for row in data["cases"]}
            self.assertEqual(cases, cluster_failures(candidate)["labels_by_case"])
            for row in data["metrics"].values():
                self.assertGreaterEqual(min(row["low"], row["next"] - row["base"]), -0.60)
                self.assertLessEqual(max(row["high"], row["next"] - row["base"]), 0.20)

    def test_static_entrypoint(self):
        docs = ROOT / "docs"
        html = (docs / "index.html").read_text(encoding="utf-8")
        self.assertIn('href="lab.css"', html)
        self.assertTrue((docs / "lab.css").is_file())
        self.assertEqual(re.findall(r'<script defer src="([^"]+)"', html), ["pairs.js", "lab.js"])
        self.assertEqual(re.findall(r'data-pair="([^"]+)"', html), list(fixtures()))
        ids = re.findall(r'\bid="([^"]+)"', html)
        self.assertEqual(len(ids), len(set(ids)))
        script = (docs / "lab.js").read_text(encoding="utf-8")
        self.assertFalse(set(re.findall(r"\$\('([^']+)'\)", script)) - set(ids))

    @unittest.skipUnless(shutil.which("node"), "Node is required for the static lab interaction check")
    def test_decisions_and_case_inspector(self):
        result = subprocess.run(
            ["node", "tests/demo.cjs"], cwd=ROOT, capture_output=True, text=True, timeout=15,
        )
        self.assertEqual(result.returncode, 0, result.stderr)
        observed = json.loads(result.stdout)
        for key, (baseline, candidate) in fixtures().items():
            expected = [
                compare_runs(baseline, candidate, quality_threshold=points / 100)["verdict"]
                for points in range(1, 51)
            ]
            self.assertEqual(observed[key], expected, key)
