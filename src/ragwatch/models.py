"""Core data model for one evaluated retrieval run.

A run is a set of cases. Each case carries the labels a reviewer or a
labeling pass already assigned: which answer claims are supported, which
sources are relevant, and whether the system should have refused. ragwatch
never re-judges those labels. It turns them into exact, reproducible metrics.
"""

from __future__ import annotations

from dataclasses import dataclass, field
from typing import Any


@dataclass(frozen=True)
class Claim:
    """One answer claim with its support label and cited source ids."""

    text: str
    supported: bool
    citations: tuple[str, ...] = ()


@dataclass(frozen=True)
class CaseResult:
    """One evaluated question inside a run."""

    case_id: str
    question: str
    answer: str
    claims: tuple[Claim, ...]
    cited_source_ids: tuple[str, ...]
    relevant_source_ids: tuple[str, ...]
    retrieved_source_ids: tuple[str, ...]
    should_refuse: bool
    refused: bool
    latency_ms: float
    cost_usd: float
    input_tokens: int = 0
    output_tokens: int = 0
    expected_answer: str = ""

    @property
    def claims_total(self) -> int:
        return len(self.claims)

    @property
    def claims_supported(self) -> int:
        return sum(1 for claim in self.claims if claim.supported)

    @property
    def citations_total(self) -> int:
        return len(set(self.cited_source_ids))

    @property
    def citations_relevant(self) -> int:
        relevant = set(self.relevant_source_ids)
        return len(set(self.cited_source_ids) & relevant)

    @property
    def relevant_total(self) -> int:
        return len(set(self.relevant_source_ids))

    @property
    def retrieved_total(self) -> int:
        return len(set(self.retrieved_source_ids))

    @property
    def retrieved_relevant(self) -> int:
        relevant = set(self.relevant_source_ids)
        return len(set(self.retrieved_source_ids) & relevant)


@dataclass(frozen=True)
class Run:
    """A named evaluation run with its cases and configuration."""

    run_id: str
    system: str
    created_at: str
    cases: tuple[CaseResult, ...]
    config: dict[str, Any] = field(default_factory=dict)

    def case_by_id(self) -> dict[str, CaseResult]:
        return {case.case_id: case for case in self.cases}
