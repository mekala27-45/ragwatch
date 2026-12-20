"""Analytics store for evaluation runs.

DuckDB is the primary engine: run history is an analytics workload, and
columnar scans over case rows stay fast as runs accumulate. When DuckDB is
not installed the store falls back to sqlite3 with the identical schema, so
the command line works anywhere and the numbers never change with the
engine.

Only metric components are stored, plus a hash of each question. Raw
question and answer text stays in the source run file, out of the store.
Summaries are rebuilt from stored rows on every read, which keeps every
reported number reproducible from stored data alone.
"""

from __future__ import annotations

import hashlib
import json
from pathlib import Path

from .metrics import RunSummary, case_row, summarize_cases
from .models import Run

_SCHEMA = [
    """
    CREATE TABLE IF NOT EXISTS runs (
        run_id VARCHAR PRIMARY KEY,
        system VARCHAR,
        created_at VARCHAR,
        config_json VARCHAR,
        case_count INTEGER
    )
    """,
    """
    CREATE TABLE IF NOT EXISTS cases (
        run_id VARCHAR,
        case_id VARCHAR,
        question_hash VARCHAR,
        claims_total INTEGER,
        claims_supported INTEGER,
        citations_total INTEGER,
        citations_relevant INTEGER,
        relevant_total INTEGER,
        retrieved_total INTEGER,
        retrieved_relevant INTEGER,
        relevance DOUBLE,
        should_refuse BOOLEAN,
        refused BOOLEAN,
        latency_ms DOUBLE,
        cost_usd DOUBLE,
        input_tokens INTEGER,
        output_tokens INTEGER,
        PRIMARY KEY (run_id, case_id)
    )
    """,
]

_CASE_COLUMNS = [
    "case_id",
    "claims_total",
    "claims_supported",
    "citations_total",
    "citations_relevant",
    "relevant_total",
    "retrieved_total",
    "retrieved_relevant",
    "relevance",
    "should_refuse",
    "refused",
    "latency_ms",
    "cost_usd",
    "input_tokens",
    "output_tokens",
]


class RunStore:
    """Store runs and rebuild summaries from stored case rows."""

    def __init__(self, path: str | Path = ":memory:") -> None:
        self.path = str(path)
        try:
            import duckdb

            self._conn = duckdb.connect(self.path)
            self.backend = "duckdb"
        except ImportError:
            import sqlite3

            self._conn = sqlite3.connect(self.path)
            self.backend = "sqlite3"
        for statement in _SCHEMA:
            self._conn.execute(statement)
        self._commit()

    def _commit(self) -> None:
        commit = getattr(self._conn, "commit", None)
        if callable(commit):
            commit()

    def close(self) -> None:
        self._conn.close()

    def __enter__(self) -> "RunStore":
        return self

    def __exit__(self, *exc: object) -> None:
        self.close()

    def ingest(self, run: Run) -> RunSummary:
        """Store one run, replacing any earlier run with the same id."""
        self._conn.execute("DELETE FROM cases WHERE run_id = ?", [run.run_id])
        self._conn.execute("DELETE FROM runs WHERE run_id = ?", [run.run_id])
        self._conn.execute(
            "INSERT INTO runs VALUES (?, ?, ?, ?, ?)",
            [
                run.run_id,
                run.system,
                run.created_at,
                json.dumps(run.config, sort_keys=True),
                len(run.cases),
            ],
        )
        for case in run.cases:
            row = case_row(case)
            question_hash = hashlib.sha256(case.question.encode("utf-8")).hexdigest()
            self._conn.execute(
                "INSERT INTO cases VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)",
                [
                    run.run_id,
                    case.case_id,
                    question_hash,
                    row["claims_total"],
                    row["claims_supported"],
                    row["citations_total"],
                    row["citations_relevant"],
                    row["relevant_total"],
                    row["retrieved_total"],
                    row["retrieved_relevant"],
                    row["relevance"],
                    row["should_refuse"],
                    row["refused"],
                    row["latency_ms"],
                    row["cost_usd"],
                    row["input_tokens"],
                    row["output_tokens"],
                ],
            )
        self._commit()
        return self.summary(run.run_id)

    def list_runs(self) -> list[dict]:
        cursor = self._conn.execute(
            "SELECT run_id, system, created_at, case_count FROM runs ORDER BY run_id"
        )
        return [
            {
                "run_id": row[0],
                "system": row[1],
                "created_at": row[2],
                "case_count": row[3],
            }
            for row in cursor.fetchall()
        ]

    def case_rows(self, run_id: str) -> list[dict]:
        columns = ", ".join(_CASE_COLUMNS)
        cursor = self._conn.execute(
            f"SELECT {columns} FROM cases WHERE run_id = ? ORDER BY case_id",
            [run_id],
        )
        rows = []
        for values in cursor.fetchall():
            row = dict(zip(_CASE_COLUMNS, values))
            row["should_refuse"] = bool(row["should_refuse"])
            row["refused"] = bool(row["refused"])
            rows.append(row)
        if not rows:
            raise KeyError(f"unknown run_id: {run_id}")
        return rows

    def summary(self, run_id: str) -> RunSummary:
        cursor = self._conn.execute(
            "SELECT system FROM runs WHERE run_id = ?", [run_id]
        )
        found = cursor.fetchone()
        if found is None:
            raise KeyError(f"unknown run_id: {run_id}")
        return summarize_cases(run_id, found[0], self.case_rows(run_id))
