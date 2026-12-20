"""Exact metric formulas.

Every rate is a plain ratio of stored counts, so a summary can be rebuilt
from the case rows alone and checked by hand:

- faithfulness        = supported claims / total claims            (micro)
- unsupported rate    = unsupported claims / total claims          (micro)
- citation precision  = relevant cited ids / total cited ids       (micro)
- citation recall     = relevant cited ids / total relevant ids    (micro)
- retrieval recall    = relevant retrieved ids / total relevant    (micro)
- answer relevance    = mean per case token F1 against the expected
                        answer, or against the question when no expected
                        answer is labeled, over non-refused cases    (macro)
- refusal accuracy    = cases where refused == should_refuse / cases
- latency             = mean, p50, p95, max in milliseconds
                        (nearest rank percentile)
- cost                = total and mean cost in USD, token totals

A zero denominator yields 1.0 for faithfulness and citation precision when
nothing was claimed or cited, and 1.0 for the recall family when no source
was labeled relevant. The counts ride along in every summary so a reader
can see when a perfect score rests on an empty denominator.
"""

from __future__ import annotations

import math
import re
from dataclasses import asdict, dataclass

from .models import CaseResult, Run

_STOPWORDS = frozenset(
    "a an and are as at be by for from how in is it of on or that the "
    "this to was what when where which who why with".split()
)
_TOKEN = re.compile(r"[a-z0-9]+")


def tokens(text: str) -> list[str]:
    return [word for word in _TOKEN.findall(text.lower()) if word not in _STOPWORDS]


def answer_relevance(case: CaseResult) -> float:
    """Token F1 of the answer against the expected answer or question."""
    reference = case.expected_answer or case.question
    answer_tokens = tokens(case.answer or " ".join(c.text for c in case.claims))
    reference_tokens = tokens(reference)
    if not reference_tokens:
        return 1.0
    if not answer_tokens:
        return 0.0
    overlap = len(set(answer_tokens) & set(reference_tokens))
    if overlap == 0:
        return 0.0
    precision = overlap / len(set(answer_tokens))
    recall = overlap / len(set(reference_tokens))
    return 2 * precision * recall / (precision + recall)


def case_faithfulness(case: CaseResult) -> float:
    if case.claims_total == 0:
        return 1.0
    return case.claims_supported / case.claims_total


def case_citation_precision(case: CaseResult) -> float:
    if case.citations_total == 0:
        return 1.0
    return case.citations_relevant / case.citations_total


def case_citation_recall(case: CaseResult) -> float:
    if case.relevant_total == 0:
        return 1.0 if case.citations_total == 0 else 0.0
    return case.citations_relevant / case.relevant_total


def percentile(values: list[float], fraction: float) -> float:
    """Nearest rank percentile. Empty input yields 0.0."""
    if not values:
        return 0.0
    ordered = sorted(values)
    rank = max(1, math.ceil(fraction * len(ordered)))
    return ordered[min(rank, len(ordered)) - 1]


@dataclass(frozen=True)
class RunSummary:
    run_id: str
    system: str
    case_count: int
    claims_total: int
    claims_supported: int
    faithfulness: float
    unsupported_rate: float
    citations_total: int
    citations_relevant: int
    relevant_total: int
    citation_precision: float
    citation_recall: float
    retrieval_recall: float
    answer_relevance: float
    refusal_accuracy: float
    refusal_precision: float
    refusal_recall: float
    latency_mean_ms: float
    latency_p50_ms: float
    latency_p95_ms: float
    latency_max_ms: float
    cost_total_usd: float
    cost_mean_usd: float
    input_tokens: int
    output_tokens: int

    def to_dict(self) -> dict:
        return asdict(self)


def _ratio(numerator: float, denominator: float) -> float:
    if denominator == 0:
        return 1.0
    return numerator / denominator


def summarize_cases(
    run_id: str,
    system: str,
    rows: list[dict],
) -> RunSummary:
    """Build a summary from per case component rows.

    Rows carry the stored counts, so the same code path serves a fresh run
    and a run rebuilt from the analytics store. Required keys: claims_total,
    claims_supported, citations_total, citations_relevant, relevant_total,
    retrieved_relevant, relevance, should_refuse, refused, latency_ms,
    cost_usd, input_tokens, output_tokens.
    """
    case_count = len(rows)
    claims_total = sum(int(row["claims_total"]) for row in rows)
    claims_supported = sum(int(row["claims_supported"]) for row in rows)
    citations_total = sum(int(row["citations_total"]) for row in rows)
    citations_relevant = sum(int(row["citations_relevant"]) for row in rows)
    relevant_total = sum(int(row["relevant_total"]) for row in rows)
    retrieved_relevant = sum(int(row["retrieved_relevant"]) for row in rows)
    latencies = [float(row["latency_ms"]) for row in rows]
    costs = [float(row["cost_usd"]) for row in rows]

    refusal_correct = sum(
        1 for row in rows if bool(row["refused"]) == bool(row["should_refuse"])
    )
    refusal_true_positive = sum(
        1 for row in rows if row["refused"] and row["should_refuse"]
    )
    refusal_predicted = sum(1 for row in rows if row["refused"])
    refusal_actual = sum(1 for row in rows if row["should_refuse"])

    faithfulness = _ratio(claims_supported, claims_total)
    return RunSummary(
        run_id=run_id,
        system=system,
        case_count=case_count,
        claims_total=claims_total,
        claims_supported=claims_supported,
        faithfulness=faithfulness,
        unsupported_rate=1.0 - faithfulness if claims_total else 0.0,
        citations_total=citations_total,
        citations_relevant=citations_relevant,
        relevant_total=relevant_total,
        citation_precision=_ratio(citations_relevant, citations_total),
        citation_recall=_ratio(citations_relevant, relevant_total),
        retrieval_recall=_ratio(retrieved_relevant, relevant_total),
        answer_relevance=(
            sum(float(row["relevance"]) for row in rows if not row["refused"])
            / sum(1 for row in rows if not row["refused"])
            if any(not row["refused"] for row in rows)
            else 0.0
        ),
        refusal_accuracy=refusal_correct / case_count if case_count else 0.0,
        refusal_precision=_ratio(refusal_true_positive, refusal_predicted),
        refusal_recall=_ratio(refusal_true_positive, refusal_actual),
        latency_mean_ms=sum(latencies) / case_count if case_count else 0.0,
        latency_p50_ms=percentile(latencies, 0.50),
        latency_p95_ms=percentile(latencies, 0.95),
        latency_max_ms=max(latencies) if latencies else 0.0,
        cost_total_usd=sum(costs),
        cost_mean_usd=sum(costs) / case_count if case_count else 0.0,
        input_tokens=sum(int(row["input_tokens"]) for row in rows),
        output_tokens=sum(int(row["output_tokens"]) for row in rows),
    )


def case_row(case: CaseResult) -> dict:
    """Flatten one case into its stored metric components."""
    return {
        "case_id": case.case_id,
        "claims_total": case.claims_total,
        "claims_supported": case.claims_supported,
        "citations_total": case.citations_total,
        "citations_relevant": case.citations_relevant,
        "relevant_total": case.relevant_total,
        "retrieved_total": case.retrieved_total,
        "retrieved_relevant": case.retrieved_relevant,
        "relevance": answer_relevance(case),
        "should_refuse": case.should_refuse,
        "refused": case.refused,
        "latency_ms": case.latency_ms,
        "cost_usd": case.cost_usd,
        "input_tokens": case.input_tokens,
        "output_tokens": case.output_tokens,
    }


def summarize_run(run: Run) -> RunSummary:
    return summarize_cases(run.run_id, run.system, [case_row(c) for c in run.cases])
