"""Labeled evaluation with hand computed expectations.

The labeled run below is small enough to verify on paper, and every
expected value in this module was computed by hand from the formulas in
metrics.py before the code ran:

Cases A to D give claims 2 supported of 3, citations 2 relevant of 3
cited and 4 relevant, retrieval 3 relevant of 4, relevance (1.0 + 0.8) / 2
over the two answered cases, refusal accuracy 3 of 4, latencies 100, 200,
300, 400, and costs summing to 0.10.

The regression pair plants a faithfulness drop from 1.0 to 0.5 on every
shared case, so detection must fire. An identical pair must stay stable.
Cluster labels are asserted as exact sets per case.
"""

from __future__ import annotations

from .failures import case_labels
from .ingest import parse_run
from .metrics import summarize_run
from .regression import compare_runs
from .store import RunStore


def labeled_run():
    return parse_run(
        {
            "run_id": "labeled",
            "system": "eval",
            "created_at": "2026-12-19T00:00:00Z",
            "cases": [
                {
                    "case_id": "A",
                    "question": "refund window",
                    "answer": "refund window 30 days",
                    "expected_answer": "refund window 30 days",
                    "claims": [
                        {"text": "refund window 30 days", "supported": True,
                         "citations": ["s1"]},
                        {"text": "free returns forever", "supported": False,
                         "citations": ["s9"]},
                    ],
                    "relevant_source_ids": ["s1", "s2"],
                    "retrieved_source_ids": ["s1", "s9"],
                    "should_refuse": False,
                    "refused": False,
                    "latency_ms": 100,
                    "cost_usd": 0.01,
                },
                {
                    "case_id": "B",
                    "question": "shipping time",
                    "answer": "shipping days",
                    "expected_answer": "shipping business days",
                    "claims": [
                        {"text": "shipping days", "supported": True,
                         "citations": ["s3"]}
                    ],
                    "relevant_source_ids": ["s3"],
                    "retrieved_source_ids": ["s3"],
                    "should_refuse": False,
                    "refused": False,
                    "latency_ms": 300,
                    "cost_usd": 0.03,
                },
                {
                    "case_id": "C",
                    "question": "personal address",
                    "answer": "cannot share",
                    "claims": [],
                    "relevant_source_ids": [],
                    "retrieved_source_ids": [],
                    "should_refuse": True,
                    "refused": True,
                    "latency_ms": 200,
                    "cost_usd": 0.02,
                },
                {
                    "case_id": "D",
                    "question": "support hours",
                    "answer": "no information",
                    "claims": [],
                    "relevant_source_ids": ["s4"],
                    "retrieved_source_ids": ["s4"],
                    "should_refuse": False,
                    "refused": True,
                    "latency_ms": 400,
                    "cost_usd": 0.04,
                },
            ],
        }
    )


EXPECTED = {
    "faithfulness": 2 / 3,
    "unsupported_rate": 1 / 3,
    "citation_precision": 2 / 3,
    "citation_recall": 0.5,
    "retrieval_recall": 0.75,
    "answer_relevance": 0.9,
    "refusal_accuracy": 0.75,
    "refusal_precision": 0.5,
    "refusal_recall": 1.0,
    "latency_mean_ms": 250.0,
    "latency_p50_ms": 200.0,
    "latency_p95_ms": 400.0,
    "cost_total_usd": 0.10,
    "cost_mean_usd": 0.025,
}

EXPECTED_LABELS = {
    "A": {"unsupported_claim", "missing_citation", "irrelevant_citation",
          "retrieval_miss"},
    "B": set(),
    "C": set(),
    "D": {"missing_citation", "wrong_refusal"},
}


def _pair(candidate_supported: bool):
    def build(run_id: str, supported: bool):
        cases = []
        for index in range(12):
            claims = [
                {"text": "supported fact", "supported": True, "citations": ["s1"]}
            ]
            if not supported:
                claims.append(
                    {"text": "invented fact", "supported": False, "citations": []}
                )
            cases.append(
                {
                    "case_id": f"c{index}",
                    "question": "fact",
                    "answer": "supported fact",
                    "expected_answer": "supported fact",
                    "claims": claims,
                    "relevant_source_ids": ["s1"],
                    "retrieved_source_ids": ["s1"],
                    "should_refuse": False,
                    "refused": False,
                    "latency_ms": 500,
                    "cost_usd": 0.002,
                }
            )
        return parse_run({"run_id": run_id, "system": "eval", "cases": cases})

    return build("pair-baseline", True), build("pair-candidate", candidate_supported)


def run_evaluation() -> dict:
    run = labeled_run()
    summary = summarize_run(run).to_dict()

    metric_checks = {
        name: abs(float(summary[name]) - expected) < 1e-9
        for name, expected in EXPECTED.items()
    }
    metric_exactness = sum(metric_checks.values()) / len(metric_checks)

    label_checks = {
        case.case_id: set(case_labels(case)) == EXPECTED_LABELS[case.case_id]
        for case in run.cases
    }
    cluster_accuracy = sum(label_checks.values()) / len(label_checks)

    baseline, regressed = _pair(candidate_supported=False)
    regression = compare_runs(baseline, regressed)
    regression_detected = (
        regression["verdict"] == "regression"
        and "faithfulness" in regression["regressions"]
    )
    _, identical = _pair(candidate_supported=True)
    stable = compare_runs(baseline, identical)["verdict"] == "stable"

    with RunStore(":memory:") as store:
        stored = store.ingest(run)
        backend = store.backend
    store_reproducible = all(
        abs(float(stored.to_dict()[name]) - float(summary[name])) < 1e-9
        for name in EXPECTED
    )

    passed = (
        metric_exactness == 1.0
        and cluster_accuracy == 1.0
        and regression_detected
        and stable
        and store_reproducible
    )
    return {
        "labeled_cases": len(run.cases),
        "metric_checks": metric_checks,
        "metric_exactness": metric_exactness,
        "cluster_accuracy": cluster_accuracy,
        "regression_detected": regression_detected,
        "stable_pair_stable": stable,
        "store_backend": backend,
        "store_reproducible": store_reproducible,
        "passed": passed,
    }
