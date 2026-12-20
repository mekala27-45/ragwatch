import unittest

from ragwatch.ingest import parse_run
from ragwatch.regression import compare_runs
from ragwatch.sample import baseline_run, candidate_run


def make_run(run_id, supported_flags, latency=500):
    cases = []
    for index, supported in enumerate(supported_flags):
        claims = [{"text": "fact", "supported": True, "citations": ["s1"]}]
        if not supported:
            claims.append({"text": "invented", "supported": False, "citations": []})
        cases.append(
            {
                "case_id": f"c{index}",
                "question": "fact",
                "answer": "fact",
                "expected_answer": "fact",
                "claims": claims,
                "relevant_source_ids": ["s1"],
                "retrieved_source_ids": ["s1"],
                "latency_ms": latency,
                "cost_usd": 0.002,
            }
        )
    return parse_run({"run_id": run_id, "system": "s", "cases": cases})


class TestRegression(unittest.TestCase):
    def test_planted_faithfulness_drop_is_regression(self):
        baseline = make_run("base", [True] * 12)
        candidate = make_run("cand", [False] * 12)
        result = compare_runs(baseline, candidate)
        self.assertEqual(result["verdict"], "regression")
        self.assertIn("faithfulness", result["regressions"])
        paired = result["paired"]["faithfulness"]
        self.assertAlmostEqual(paired["mean_diff"], -0.5)
        self.assertLess(paired["ci95_high"], 0)
        self.assertEqual(paired["losses"], 12)

    def test_identical_runs_are_stable(self):
        baseline = make_run("base", [True] * 6)
        candidate = make_run("cand", [True] * 6)
        result = compare_runs(baseline, candidate)
        self.assertEqual(result["verdict"], "stable")
        self.assertEqual(result["regressions"], [])

    def test_small_sample_drop_is_watch_not_regression(self):
        result = compare_runs(baseline_run(), candidate_run())
        self.assertEqual(result["verdict"], "watch")
        self.assertIn("faithfulness", result["watch"])
        self.assertTrue(result["cautions"])

    def test_improvement_detected(self):
        baseline = make_run("base", [False] * 12)
        candidate = make_run("cand", [True] * 12)
        result = compare_runs(baseline, candidate)
        self.assertEqual(result["verdict"], "improvement")
        self.assertIn("faithfulness", result["improvements"])

    def test_latency_regression_needs_interval_support(self):
        baseline = make_run("base", [True] * 12, latency=500)
        candidate = make_run("cand", [True] * 12, latency=900)
        result = compare_runs(baseline, candidate)
        self.assertIn("latency_mean_ms", result["regressions"])

    def test_deltas_carry_both_sides(self):
        result = compare_runs(baseline_run(), candidate_run())
        delta = result["deltas"]["faithfulness"]
        self.assertAlmostEqual(delta["baseline"], 1.0)
        self.assertAlmostEqual(delta["candidate"], 0.75)
        self.assertAlmostEqual(delta["delta"], -0.25)

    def test_shared_case_count(self):
        result = compare_runs(baseline_run(), candidate_run())
        self.assertEqual(result["shared_cases"], 8)


if __name__ == "__main__":
    unittest.main()
