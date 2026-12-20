"""Run ingestion from JSON with strict validation.

Accepted shape:

    {
      "run_id": "baseline-2026-12-19",
      "system": "docs-chat",
      "created_at": "2026-12-19T10:00:00Z",
      "config": {"top_k": 5},
      "cases": [
        {
          "case_id": "q1",
          "question": "What is the refund window?",
          "answer": "Refunds run for 30 days.",
          "expected_answer": "The refund window is 30 days.",
          "claims": [
            {"text": "Refunds run for 30 days", "supported": true,
             "citations": ["policy-1"]}
          ],
          "relevant_source_ids": ["policy-1"],
          "retrieved_source_ids": ["policy-1", "policy-2"],
          "should_refuse": false,
          "refused": false,
          "latency_ms": 820,
          "cost_usd": 0.004,
          "input_tokens": 900,
          "output_tokens": 60
        }
      ]
    }

Citations may sit on claims, on the case as "cited_source_ids", or both.
The case level cited set is the union. Unknown fields are ignored so run
files from other harnesses load without a conversion step.
"""

from __future__ import annotations

import json
from pathlib import Path
from typing import Any

from .models import CaseResult, Claim, Run


class IngestError(ValueError):
    """Raised when a run payload fails validation."""


def _require(condition: bool, message: str) -> None:
    if not condition:
        raise IngestError(message)


def _string_list(value: Any, field_name: str, case_id: str) -> tuple[str, ...]:
    if value is None:
        return ()
    _require(
        isinstance(value, list),
        f"case {case_id}: {field_name} must be a list",
    )
    items = []
    for item in value:
        _require(
            isinstance(item, str) and bool(item.strip()),
            f"case {case_id}: {field_name} entries must be non-empty strings",
        )
        items.append(item.strip())
    return tuple(items)


def _parse_claim(raw: Any, case_id: str) -> Claim:
    _require(isinstance(raw, dict), f"case {case_id}: each claim must be an object")
    text = raw.get("text", "")
    _require(isinstance(text, str), f"case {case_id}: claim text must be a string")
    supported = raw.get("supported")
    _require(
        isinstance(supported, bool),
        f"case {case_id}: claim supported must be true or false",
    )
    citations = _string_list(raw.get("citations"), "citations", case_id)
    return Claim(text=text, supported=supported, citations=citations)


def _parse_case(raw: Any) -> CaseResult:
    _require(isinstance(raw, dict), "each case must be an object")
    case_id = raw.get("case_id")
    _require(
        isinstance(case_id, str) and bool(case_id.strip()),
        "each case needs a non-empty case_id",
    )
    case_id = case_id.strip()

    claims_raw = raw.get("claims", [])
    _require(isinstance(claims_raw, list), f"case {case_id}: claims must be a list")
    claims = tuple(_parse_claim(item, case_id) for item in claims_raw)

    cited = set(_string_list(raw.get("cited_source_ids"), "cited_source_ids", case_id))
    for claim in claims:
        cited.update(claim.citations)

    latency = raw.get("latency_ms", 0)
    cost = raw.get("cost_usd", 0)
    _require(
        isinstance(latency, (int, float)) and not isinstance(latency, bool),
        f"case {case_id}: latency_ms must be a number",
    )
    _require(
        isinstance(cost, (int, float)) and not isinstance(cost, bool),
        f"case {case_id}: cost_usd must be a number",
    )
    _require(latency >= 0, f"case {case_id}: latency_ms cannot be negative")
    _require(cost >= 0, f"case {case_id}: cost_usd cannot be negative")

    for name in ("should_refuse", "refused"):
        _require(
            isinstance(raw.get(name, False), bool),
            f"case {case_id}: {name} must be true or false",
        )

    return CaseResult(
        case_id=case_id,
        question=str(raw.get("question", "")),
        answer=str(raw.get("answer", "")),
        claims=claims,
        cited_source_ids=tuple(sorted(cited)),
        relevant_source_ids=_string_list(
            raw.get("relevant_source_ids"), "relevant_source_ids", case_id
        ),
        retrieved_source_ids=_string_list(
            raw.get("retrieved_source_ids"), "retrieved_source_ids", case_id
        ),
        should_refuse=bool(raw.get("should_refuse", False)),
        refused=bool(raw.get("refused", False)),
        latency_ms=float(latency),
        cost_usd=float(cost),
        input_tokens=int(raw.get("input_tokens", 0) or 0),
        output_tokens=int(raw.get("output_tokens", 0) or 0),
        expected_answer=str(raw.get("expected_answer", "")),
    )


def parse_run(payload: Any) -> Run:
    """Validate a decoded JSON payload and return a Run."""
    _require(isinstance(payload, dict), "run payload must be an object")
    run_id = payload.get("run_id")
    _require(
        isinstance(run_id, str) and bool(run_id.strip()),
        "run needs a non-empty run_id",
    )
    cases_raw = payload.get("cases")
    _require(isinstance(cases_raw, list), "run cases must be a list")
    _require(len(cases_raw) > 0, "run needs at least one case")
    cases = tuple(_parse_case(item) for item in cases_raw)
    seen: set[str] = set()
    for case in cases:
        _require(case.case_id not in seen, f"duplicate case_id: {case.case_id}")
        seen.add(case.case_id)
    config = payload.get("config", {})
    _require(isinstance(config, dict), "run config must be an object")
    return Run(
        run_id=run_id.strip(),
        system=str(payload.get("system", "unknown")),
        created_at=str(payload.get("created_at", "")),
        cases=cases,
        config=dict(config),
    )


def load_run(path: str | Path) -> Run:
    """Load and validate one run JSON file."""
    text = Path(path).read_text(encoding="utf-8")
    try:
        payload = json.loads(text)
    except json.JSONDecodeError as error:
        raise IngestError(f"invalid JSON in {path}: {error}") from error
    return parse_run(payload)
