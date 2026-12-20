import unittest

from ragwatch.evaluation import EXPECTED, labeled_run
from ragwatch.ingest import IngestError, parse_run
from ragwatch.metrics import (
    answer_relevance,
    case_citation_precision,
    case_citation_recall,
    case_faithfulness,
    percentile,
    summarize_run,
)


class TestHandComputedMetrics(unittest.TestCase):
    def setUp(self):
        self.run = labeled_run()
        self.summary = summarize_run(self.run)

    def test_every_expected_metric_matches_by_hand(self):
        values = self.summary.to_dict()
        for name, expected in EXPECTED.items():
            with self.subTest(metric=name):
                self.assertAlmostEqual(values[name], expected, places=9)

    def test_counts_ride_along(self):
        self.assertEqual(self.summary.case_count, 4)
        self.assertEqual(self.summary.claims_total, 3)
        self.assertEqual(self.summary.claims_supported, 2)
        self.assertEqual(self.summary.citations_total, 3)
        self.assertEqual(self.summary.citations_relevant, 2)
        self.assertEqual(self.summary.relevant_total, 4)

    def test_per_case_rates(self):
        case_a, case_b, case_c, case_d = self.run.cases
        self.assertAlmostEqual(case_faithfulness(case_a), 0.5)
        self.assertAlmostEqual(case_citation_precision(case_a), 0.5)
        self.assertAlmostEqual(case_citation_recall(case_a), 0.5)
        self.assertAlmostEqual(case_faithfulness(case_b), 1.0)
        self.assertAlmostEqual(case_faithfulness(case_c), 1.0)
        self.assertAlmostEqual(case_citation_recall(case_d), 0.0)

    def test_relevance_token_f1(self):
        case_a, case_b, _, _ = self.run.cases
        self.assertAlmostEqual(answer_relevance(case_a), 1.0)
        self.assertAlmostEqual(answer_relevance(case_b), 0.8)

    def test_percentile_nearest_rank(self):
        values = [100.0, 200.0, 300.0, 400.0]
        self.assertEqual(percentile(values, 0.50), 200.0)
        self.assertEqual(percentile(values, 0.95), 400.0)
        self.assertEqual(percentile([], 0.95), 0.0)
        self.assertEqual(percentile([7.0], 0.50), 7.0)


class TestIngestValidation(unittest.TestCase):
    def base(self):
        return {
            "run_id": "r1",
            "system": "s",
            "cases": [{"case_id": "q1", "question": "x", "answer": "y"}],
        }

    def test_minimal_case_loads_with_defaults(self):
        run = parse_run(self.base())
        self.assertEqual(run.cases[0].latency_ms, 0.0)
        self.assertFalse(run.cases[0].refused)

    def test_duplicate_case_id_rejected(self):
        payload = self.base()
        payload["cases"].append({"case_id": "q1"})
        with self.assertRaises(IngestError):
            parse_run(payload)

    def test_missing_run_id_rejected(self):
        payload = self.base()
        del payload["run_id"]
        with self.assertRaises(IngestError):
            parse_run(payload)

    def test_empty_cases_rejected(self):
        payload = self.base()
        payload["cases"] = []
        with self.assertRaises(IngestError):
            parse_run(payload)

    def test_negative_latency_rejected(self):
        payload = self.base()
        payload["cases"][0]["latency_ms"] = -5
        with self.assertRaises(IngestError):
            parse_run(payload)

    def test_claim_supported_must_be_boolean(self):
        payload = self.base()
        payload["cases"][0]["claims"] = [{"text": "x", "supported": "yes"}]
        with self.assertRaises(IngestError):
            parse_run(payload)

    def test_citations_union_claim_and_case_level(self):
        payload = self.base()
        payload["cases"][0]["claims"] = [
            {"text": "x", "supported": True, "citations": ["s1"]}
        ]
        payload["cases"][0]["cited_source_ids"] = ["s2"]
        run = parse_run(payload)
        self.assertEqual(set(run.cases[0].cited_source_ids), {"s1", "s2"})


if __name__ == "__main__":
    unittest.main()
