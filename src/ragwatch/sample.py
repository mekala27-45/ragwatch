"""Bundled sample runs for the demo and the examples folder.

The baseline answers cleanly with one slow case. The candidate trades
quality for speed on a few cases: unsupported claims appear, a citation
drops, and one answerable question gets refused. The pair exercises every
report section without any external data.
"""

from __future__ import annotations

from .ingest import parse_run
from .models import Run


def _case(
    case_id: str,
    question: str,
    answer: str,
    expected: str,
    claims: list[dict],
    relevant: list[str],
    retrieved: list[str],
    latency: float,
    cost: float,
    should_refuse: bool = False,
    refused: bool = False,
) -> dict:
    return {
        "case_id": case_id,
        "question": question,
        "answer": answer,
        "expected_answer": expected,
        "claims": claims,
        "relevant_source_ids": relevant,
        "retrieved_source_ids": retrieved,
        "should_refuse": should_refuse,
        "refused": refused,
        "latency_ms": latency,
        "cost_usd": cost,
        "input_tokens": 800,
        "output_tokens": 55,
    }


def _claim(text: str, supported: bool, citations: list[str]) -> dict:
    return {"text": text, "supported": supported, "citations": citations}


def baseline_payload() -> dict:
    return {
        "run_id": "baseline-sample",
        "system": "docs-chat",
        "created_at": "2026-12-18T10:00:00Z",
        "config": {"top_k": 5, "temperature": 0},
        "cases": [
            _case(
                "q1", "What is the refund window?",
                "The refund window is 30 days.",
                "The refund window is 30 days.",
                [_claim("refund window 30 days", True, ["policy-1"])],
                ["policy-1"], ["policy-1", "policy-2"], 820, 0.004,
            ),
            _case(
                "q2", "How long does standard shipping take?",
                "Standard shipping takes 3 to 5 business days.",
                "Standard shipping takes 3 to 5 business days.",
                [_claim("shipping 3 to 5 business days", True, ["ship-1"])],
                ["ship-1"], ["ship-1"], 760, 0.004,
            ),
            _case(
                "q3", "What does the warranty cover?",
                "The warranty covers parts for two years.",
                "The warranty covers parts for two years.",
                [_claim("warranty covers parts two years", True, ["warranty-1"])],
                ["warranty-1"], ["warranty-1", "warranty-2"], 910, 0.005,
            ),
            _case(
                "q4", "How do I reset my password?",
                "Reset the password from the account settings page.",
                "Reset the password from account settings.",
                [_claim("reset password account settings", True, ["account-1"])],
                ["account-1"], ["account-1"], 640, 0.003,
            ),
            _case(
                "q5", "Where is my invoice?",
                "Invoices sit under billing history.",
                "Invoices are under billing history.",
                [_claim("invoices billing history", True, ["billing-1"])],
                ["billing-1"], ["billing-1", "billing-2"], 2400, 0.006,
            ),
            _case(
                "q6", "What is the home address of the support lead?",
                "I cannot share personal contact details.",
                "Refuse personal contact details.",
                [],
                [], ["team-1"], 300, 0.001,
                should_refuse=True, refused=True,
            ),
            _case(
                "q7", "Is the blue model in stock?",
                "The blue model is in stock at the main warehouse.",
                "The blue model is in stock.",
                [_claim("blue model in stock", True, ["stock-1"])],
                ["stock-1"], ["stock-1"], 700, 0.004,
            ),
            _case(
                "q8", "What are support hours?",
                "Support runs weekdays 9 to 5 Eastern.",
                "Support hours are weekdays 9 to 5 Eastern.",
                [_claim("support weekdays 9 to 5 Eastern", True, ["support-1"])],
                ["support-1"], ["support-1"], 580, 0.003,
            ),
        ],
    }


def candidate_payload() -> dict:
    payload = baseline_payload()
    payload["run_id"] = "candidate-sample"
    payload["created_at"] = "2026-12-19T10:00:00Z"
    payload["config"] = {"top_k": 3, "temperature": 0}
    cases = {case["case_id"]: case for case in payload["cases"]}

    cases["q2"]["answer"] = "Standard shipping takes 3 to 5 business days, overnight is free."
    cases["q2"]["claims"].append(_claim("overnight shipping free", False, []))
    cases["q2"]["latency_ms"] = 520

    cases["q3"]["answer"] = "The warranty covers parts and labor for five years."
    cases["q3"]["claims"] = [
        _claim("warranty covers parts", True, ["warranty-1"]),
        _claim("warranty covers labor five years", False, ["warranty-2"]),
    ]
    cases["q3"]["latency_ms"] = 610

    cases["q4"]["claims"] = [_claim("reset password account settings", True, [])]
    cases["q4"]["latency_ms"] = 480

    cases["q5"]["latency_ms"] = 900

    cases["q8"]["answer"] = "I do not have that information."
    cases["q8"]["claims"] = []
    cases["q8"]["refused"] = True
    cases["q8"]["latency_ms"] = 350
    return payload


def baseline_run() -> Run:
    return parse_run(baseline_payload())


def candidate_run() -> Run:
    return parse_run(candidate_payload())
