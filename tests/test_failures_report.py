import json
import unittest

from ragwatch.evaluation import EXPECTED_LABELS, labeled_run
from ragwatch.failures import case_labels, cluster_failures
from ragwatch.report import (
    dashboard_payload,
    render_html,
    render_json,
    render_markdown,
)
from ragwatch.sample import baseline_run, candidate_run


class TestFailures(unittest.TestCase):
    def test_exact_label_sets_on_labeled_run(self):
        for case in labeled_run().cases:
            with self.subTest(case=case.case_id):
                self.assertEqual(set(case_labels(case)), EXPECTED_LABELS[case.case_id])

    def test_candidate_clusters(self):
        result = cluster_failures(candidate_run())
        by_label = {cluster["label"]: cluster for cluster in result["clusters"]}
        self.assertEqual(by_label["unsupported_claim"]["count"], 2)
        self.assertEqual(by_label["missing_citation"]["count"], 2)
        self.assertEqual(by_label["wrong_refusal"]["examples"], ["q8"])
        self.assertEqual(result["failing_cases"], 4)
        self.assertEqual(result["clean_cases"], 4)

    def test_baseline_only_slow_cluster(self):
        result = cluster_failures(baseline_run())
        labels = [cluster["label"] for cluster in result["clusters"]]
        self.assertEqual(labels, ["slow"])

    def test_thresholds_are_configurable(self):
        case = baseline_run().cases[4]
        self.assertIn("slow", case_labels(case))
        self.assertNotIn("slow", case_labels(case, slow_ms=5000))


class TestReport(unittest.TestCase):
    def setUp(self):
        self.payload = dashboard_payload(candidate_run(), baseline=baseline_run())

    def test_markdown_sections(self):
        text = render_markdown(self.payload)
        self.assertIn("# ragwatch report: candidate-sample", text)
        self.assertIn("## Failure clusters", text)
        self.assertIn("## Regression check against baseline-sample", text)
        self.assertIn("Verdict: watch", text)

    def test_html_escapes_and_has_no_script(self):
        text = render_html(self.payload)
        self.assertIn("<table>", text)
        self.assertNotIn("<script", text)
        self.assertIn("unsupported_claim", text)

    def test_json_round_trip(self):
        parsed = json.loads(render_json(self.payload))
        self.assertEqual(parsed["run_id"], "candidate-sample")
        self.assertAlmostEqual(parsed["summary"]["faithfulness"], 0.75)
        self.assertEqual(parsed["comparison"]["verdict"], "watch")

    def test_payload_without_baseline(self):
        payload = dashboard_payload(baseline_run())
        self.assertNotIn("comparison", payload)
        self.assertIn("slow", render_markdown(payload))


if __name__ == "__main__":
    unittest.main()
