"""Failure clustering over labeled cases.

Each case earns every label that applies, so one bad answer can sit in
several clusters at once. Cluster counts answer the practical question
behind a metric dip: which failure mode owns the loss, and which cases
show it.

Labels:
- unsupported_claim: at least one claim labeled unsupported
- missing_citation: a relevant source was not cited
- irrelevant_citation: a cited source was not relevant
- retrieval_miss: a relevant source was never retrieved
- wrong_refusal: refused when an answer was expected
- missed_refusal: answered when a refusal was expected
- low_relevance: answer relevance under the floor and not a refusal
- slow: latency over the ceiling
- expensive: cost over the ceiling
"""

from __future__ import annotations

from collections import Counter
from itertools import combinations

from .metrics import answer_relevance
from .models import CaseResult, Run

DEFAULT_SLOW_MS = 2000.0
DEFAULT_EXPENSIVE_USD = 0.05
DEFAULT_RELEVANCE_FLOOR = 0.30


def case_labels(
    case: CaseResult,
    slow_ms: float = DEFAULT_SLOW_MS,
    expensive_usd: float = DEFAULT_EXPENSIVE_USD,
    relevance_floor: float = DEFAULT_RELEVANCE_FLOOR,
) -> tuple[str, ...]:
    labels: list[str] = []
    if case.claims_total > case.claims_supported:
        labels.append("unsupported_claim")
    if case.relevant_total > 0 and case.citations_relevant < case.relevant_total:
        labels.append("missing_citation")
    if case.citations_total > case.citations_relevant:
        labels.append("irrelevant_citation")
    if case.relevant_total > 0 and case.retrieved_relevant < case.relevant_total:
        labels.append("retrieval_miss")
    if case.refused and not case.should_refuse:
        labels.append("wrong_refusal")
    if case.should_refuse and not case.refused:
        labels.append("missed_refusal")
    if not case.refused and answer_relevance(case) < relevance_floor:
        labels.append("low_relevance")
    if case.latency_ms > slow_ms:
        labels.append("slow")
    if case.cost_usd > expensive_usd:
        labels.append("expensive")
    return tuple(labels)


def cluster_failures(
    run: Run,
    slow_ms: float = DEFAULT_SLOW_MS,
    expensive_usd: float = DEFAULT_EXPENSIVE_USD,
    relevance_floor: float = DEFAULT_RELEVANCE_FLOOR,
    example_limit: int = 5,
) -> dict:
    """Group failing cases by label with counts, share, and examples."""
    per_case = {
        case.case_id: case_labels(case, slow_ms, expensive_usd, relevance_floor)
        for case in run.cases
    }
    counts: Counter[str] = Counter()
    examples: dict[str, list[str]] = {}
    pairs: Counter[tuple[str, str]] = Counter()
    failing = 0
    for case_id, labels in per_case.items():
        if labels:
            failing += 1
        for label in labels:
            counts[label] += 1
            bucket = examples.setdefault(label, [])
            if len(bucket) < example_limit:
                bucket.append(case_id)
        for pair in combinations(sorted(labels), 2):
            pairs[pair] += 1

    total = len(run.cases)
    clusters = [
        {
            "label": label,
            "count": count,
            "share": count / total if total else 0.0,
            "examples": examples[label],
        }
        for label, count in counts.most_common()
    ]
    co_occurrence = [
        {"labels": list(pair), "count": count}
        for pair, count in pairs.most_common()
        if count > 1
    ]
    return {
        "run_id": run.run_id,
        "case_count": total,
        "failing_cases": failing,
        "clean_cases": total - failing,
        "clusters": clusters,
        "co_occurrence": co_occurrence,
        "labels_by_case": {key: list(value) for key, value in per_case.items()},
    }
