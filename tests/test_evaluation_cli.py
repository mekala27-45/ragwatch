import contextlib
import io
import json
import tempfile
import unittest
from pathlib import Path

from ragwatch.cli import main
from ragwatch.evaluation import run_evaluation
from ragwatch.sample import baseline_payload, candidate_payload


def run_cli(argv):
    buffer = io.StringIO()
    with contextlib.redirect_stdout(buffer):
        code = main(argv)
    return code, buffer.getvalue()


class TestEvaluation(unittest.TestCase):
    def test_evaluation_gates_pass(self):
        result = run_evaluation()
        self.assertTrue(result["passed"])
        self.assertEqual(result["metric_exactness"], 1.0)
        self.assertEqual(result["cluster_accuracy"], 1.0)
        self.assertTrue(result["regression_detected"])
        self.assertTrue(result["store_reproducible"])


class TestCli(unittest.TestCase):
    def test_demo(self):
        code, output = run_cli(["demo"])
        self.assertEqual(code, 0)
        self.assertIn("verdict: watch", output)
        self.assertIn("cluster unsupported_claim: 2 cases", output)

    def test_eval(self):
        code, output = run_cli(["eval"])
        self.assertEqual(code, 0)
        self.assertIn("passed: True", output)

    def test_analyze_markdown_and_json(self):
        with tempfile.TemporaryDirectory() as folder:
            base = Path(folder) / "base.json"
            cand = Path(folder) / "cand.json"
            base.write_text(json.dumps(baseline_payload()), encoding="utf-8")
            cand.write_text(json.dumps(candidate_payload()), encoding="utf-8")
            code, output = run_cli(
                ["analyze", str(cand), "--baseline", str(base)]
            )
            self.assertEqual(code, 0)
            self.assertIn("ragwatch report: candidate-sample", output)
            code, output = run_cli(["analyze", str(cand), "--format", "json"])
            self.assertEqual(code, 0)
            self.assertEqual(json.loads(output)["run_id"], "candidate-sample")

    def test_ingest_report_compare_round_trip(self):
        with tempfile.TemporaryDirectory() as folder:
            base = Path(folder) / "base.json"
            cand = Path(folder) / "cand.json"
            db = str(Path(folder) / "runs.db")
            base.write_text(json.dumps(baseline_payload()), encoding="utf-8")
            cand.write_text(json.dumps(candidate_payload()), encoding="utf-8")
            self.assertEqual(run_cli(["ingest", str(base), "--db", db])[0], 0)
            self.assertEqual(run_cli(["ingest", str(cand), "--db", db])[0], 0)
            code, output = run_cli(
                ["report", "--db", db, "--run", "baseline-sample"]
            )
            self.assertEqual(code, 0)
            self.assertIn("stored cases: 8", output)
            code, output = run_cli(
                ["compare", "--db", db, "--baseline", "baseline-sample",
                 "--candidate", "candidate-sample"]
            )
            self.assertEqual(code, 0)
            self.assertIn("faithfulness delta: -0.250", output)

    def test_missing_file_returns_error_code(self):
        code, _ = run_cli(["analyze", "/tmp/ragwatch-missing-file.json"])
        self.assertEqual(code, 2)


if __name__ == "__main__":
    unittest.main()
