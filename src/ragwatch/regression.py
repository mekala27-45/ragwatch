"""Baseline against candidate regression comparison.

Two views ride together:

1. Summary deltas for every headline metric, with direction noted.
2. Paired per case differences on shared case ids, with a mean, a sample
   standard deviation, and a normal approximation 95 percent confidence
   interval for the mean difference. Pairing removes case difficulty from
   the comparison, which is where most run to run noise lives.

Verdict rules stay conservative. A quality metric counts as a regression
only when the summary delta clears the threshold and the paired interval
sits fully below zero. A threshold clearing delta whose interval crosses
zero is reported as a watch item, not a regression, because the paired
evidence cannot yet separate signal from noise. Small paired samples get
an explicit caution line in every report.
"""

from __future__ import annotations

import math
import statistics

from .metrics import (
    answer_relevance,
    case_citation_precision,
    case_citation_recall,
    case_faithfulness,
    summarize_run,
)
from .models import Run

QUALITY_METRICS = (
    "faithfulness",
    "citation_precision",
    "citation_recall",
    "retrieval_recall",
    "answer_relevance",
    "refusal_accuracy",
)
COST_METRICS = ("latency_mean_ms", "latency_p95_ms", "cost_mean_usd")

_PAIRED = {
    "faithfulness": case_faithfulness,
    "citation_precision": case_citation_precision,
    "citation_recall": case_citation_recall,
    "answer_relevance": answer_relevance,
    "refusal_correct": lambda case: 1.0 if case.refused == case.should_refuse else 0.0,
    "latency_ms": lambda case: case.latency_ms,
    "cost_usd": lambda case: case.cost_usd,
}


def _paired_stats(differences: list[float]) -> dict:
    n = len(differences)
    if n == 0:
        return {
            "n": 0,
            "mean_diff": 0.0,
            "sd_diff": 0.0,
            "ci95_low": 0.0,
            "ci95_high": 0.0,
            "wins": 0,
            "losses": 0,
            "ties": 0,
        }
    mean = sum(differences) / n
    sd = statistics.stdev(differences) if n > 1 else 0.0
    margin = 1.96 * sd / math.sqrt(n) if n > 1 else 0.0
    return {
        "n": n,
        "mean_diff": mean,
        "sd_diff": sd,
        "ci95_low": mean - margin,
        "ci95_high": mean + margin,
        "wins": sum(1 for diff in differences if diff > 0),
        "losses": sum(1 for diff in differences if diff < 0),
        "ties": sum(1 for diff in differences if diff == 0),
    }


def compare_runs(
    baseline: Run,
    candidate: Run,
    quality_threshold: float = 0.02,
    latency_threshold: float = 0.20,
) -> dict:
    """Compare a candidate run against a baseline run."""
    base_summary = summarize_run(baseline).to_dict()
    cand_summary = summarize_run(candidate).to_dict()

    deltas: dict[str, dict] = {}
    for name in QUALITY_METRICS + COST_METRICS + ("unsupported_rate",):
        base_value = float(base_summary[name])
        cand_value = float(cand_summary[name])
        deltas[name] = {
            "baseline": base_value,
            "candidate": cand_value,
            "delta": cand_value - base_value,
            "relative_delta": (
                (cand_value - base_value) / base_value if base_value else 0.0
            ),
        }

    base_cases = baseline.case_by_id()
    cand_cases = candidate.case_by_id()
    shared = sorted(set(base_cases) & set(cand_cases))
    paired: dict[str, dict] = {}
    for name, scorer in _PAIRED.items():
        differences = [
            scorer(cand_cases[case_id]) - scorer(base_cases[case_id])
            for case_id in shared
        ]
        paired[name] = _paired_stats(differences)

    regressions: list[str] = []
    watch: list[str] = []
    improvements: list[str] = []
    for name in QUALITY_METRICS:
        delta = deltas[name]["delta"]
        stats = paired.get(name) or paired.get("refusal_correct")
        if delta <= -quality_threshold:
            if stats and stats["ci95_high"] < 0:
                regressions.append(name)
            else:
                watch.append(name)
        elif delta >= quality_threshold:
            if stats and stats["ci95_low"] > 0:
                improvements.append(name)
            else:
                watch.append(name)

    latency_delta = deltas["latency_mean_ms"]["relative_delta"]
    latency_stats = paired["latency_ms"]
    if latency_delta >= latency_threshold and latency_stats["ci95_low"] > 0:
        regressions.append("latency_mean_ms")
    elif latency_delta >= latency_threshold:
        watch.append("latency_mean_ms")

    if regressions:
        verdict = "regression"
    elif watch:
        verdict = "watch"
    elif improvements:
        verdict = "improvement"
    else:
        verdict = "stable"

    cautions = []
    if len(shared) < 30:
        cautions.append(
            f"paired sample is {len(shared)} cases; intervals use a normal "
            "approximation and stay wide at this size"
        )
    if len(shared) < min(len(baseline.cases), len(candidate.cases)):
        cautions.append(
            "some cases exist in only one run and sit outside the paired view"
        )

    return {
        "baseline_run_id": baseline.run_id,
        "candidate_run_id": candidate.run_id,
        "shared_cases": len(shared),
        "deltas": deltas,
        "paired": paired,
        "regressions": regressions,
        "watch": sorted(set(watch)),
        "improvements": improvements,
        "verdict": verdict,
        "cautions": cautions,
    }
