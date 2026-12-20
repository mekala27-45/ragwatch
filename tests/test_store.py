import sys
import tempfile
import unittest
from pathlib import Path
from unittest import mock

from ragwatch.evaluation import labeled_run
from ragwatch.metrics import summarize_run
from ragwatch.sample import baseline_run, candidate_run
from ragwatch.store import RunStore


class TestRunStore(unittest.TestCase):
    def test_summary_rebuilds_from_stored_rows(self):
        run = labeled_run()
        with RunStore(":memory:") as store:
            stored = store.ingest(run)
            rebuilt = store.summary(run.run_id)
        direct = summarize_run(run)
        self.assertEqual(stored, direct)
        self.assertEqual(rebuilt, direct)

    def test_backend_is_duckdb_or_sqlite(self):
        with RunStore(":memory:") as store:
            self.assertIn(store.backend, {"duckdb", "sqlite3"})

    def test_reingest_replaces_same_run_id(self):
        with RunStore(":memory:") as store:
            store.ingest(baseline_run())
            store.ingest(baseline_run())
            runs = store.list_runs()
            self.assertEqual(len(runs), 1)
            self.assertEqual(runs[0]["case_count"], 8)

    def test_list_runs_and_case_rows(self):
        with RunStore(":memory:") as store:
            store.ingest(baseline_run())
            store.ingest(candidate_run())
            ids = [row["run_id"] for row in store.list_runs()]
            rows = store.case_rows("candidate-sample")
        self.assertEqual(ids, ["baseline-sample", "candidate-sample"])
        self.assertEqual(len(rows), 8)
        self.assertIn("claims_supported", rows[0])

    def test_sqlite_fallback_same_numbers(self):
        with mock.patch.dict(sys.modules, {"duckdb": None}):
            with RunStore(":memory:") as store:
                self.assertEqual(store.backend, "sqlite3")
                summary = store.ingest(baseline_run())
        self.assertEqual(summary, summarize_run(baseline_run()))

    def test_unknown_run_raises(self):
        with RunStore(":memory:") as store:
            with self.assertRaises(KeyError):
                store.summary("missing")

    def test_file_store_round_trip(self):
        with tempfile.TemporaryDirectory() as folder:
            path = Path(folder) / "runs.db"
            with RunStore(path) as store:
                store.ingest(baseline_run())
            with RunStore(path) as store:
                summary = store.summary("baseline-sample")
            self.assertEqual(summary.case_count, 8)
            self.assertAlmostEqual(summary.faithfulness, 1.0)


if __name__ == "__main__":
    unittest.main()
