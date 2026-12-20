"""Command line entry points.

    ragwatch demo
    ragwatch eval
    ragwatch analyze examples/candidate_run.json --baseline examples/baseline_run.json
    ragwatch ingest examples/baseline_run.json --db runs.duckdb
    ragwatch report --db runs.duckdb --run baseline-sample --format markdown
    ragwatch compare --db runs.duckdb --baseline baseline-sample --candidate candidate-sample

Report formats: markdown, html, json. The analyze command runs the full
dashboard on files without touching a store. Ingest plus report covers
the stored history path, where summaries rebuild from stored rows.
"""

from __future__ import annotations

import argparse
import json
import sys

from .evaluation import run_evaluation
from .failures import cluster_failures
from .ingest import IngestError, load_run
from .metrics import summarize_run
from .regression import compare_runs
from .report import dashboard_payload, render_html, render_json, render_markdown
from .sample import baseline_run, candidate_run
from .store import RunStore

_RENDERERS = {
    "markdown": render_markdown,
    "html": render_html,
    "json": render_json,
}


def _print_summary(label: str, summary) -> None:
    print(
        f"{label}: faithfulness {summary.faithfulness:.3f}, "
        f"citation precision {summary.citation_precision:.3f}, "
        f"citation recall {summary.citation_recall:.3f}, "
        f"relevance {summary.answer_relevance:.3f}, "
        f"refusal accuracy {summary.refusal_accuracy:.3f}, "
        f"latency p95 {summary.latency_p95_ms:.0f} ms, "
        f"cost total {summary.cost_total_usd:.4f} USD"
    )


def cmd_demo(_args: argparse.Namespace) -> int:
    baseline = baseline_run()
    candidate = candidate_run()
    with RunStore(":memory:") as store:
        base_summary = store.ingest(baseline)
        cand_summary = store.ingest(candidate)
        backend = store.backend
    print(f"store backend: {backend}")
    _print_summary("baseline-sample", base_summary)
    _print_summary("candidate-sample", cand_summary)

    comparison = compare_runs(baseline, candidate)
    print(f"verdict: {comparison['verdict']}")
    print(f"regressions: {', '.join(comparison['regressions']) or 'none'}")
    print(f"watch: {', '.join(comparison['watch']) or 'none'}")
    for caution in comparison["cautions"]:
        print(f"caution: {caution}")

    failures = cluster_failures(candidate)
    print(
        f"candidate failing cases: {failures['failing_cases']} of "
        f"{failures['case_count']}"
    )
    for cluster in failures["clusters"]:
        print(
            f"cluster {cluster['label']}: {cluster['count']} cases, "
            f"examples {', '.join(cluster['examples'])}"
        )

    payload = dashboard_payload(candidate, baseline=baseline)
    print(f"markdown report bytes: {len(render_markdown(payload).encode())}")
    print(f"html report bytes: {len(render_html(payload).encode())}")
    print(f"json report bytes: {len(render_json(payload).encode())}")
    return 0


def cmd_eval(_args: argparse.Namespace) -> int:
    result = run_evaluation()
    print(f"labeled cases: {result['labeled_cases']}")
    print(f"metric exactness: {result['metric_exactness']:.3f}")
    print(f"cluster accuracy: {result['cluster_accuracy']:.3f}")
    print(f"regression detected: {result['regression_detected']}")
    print(f"stable pair stable: {result['stable_pair_stable']}")
    print(f"store backend: {result['store_backend']}")
    print(f"store reproducible: {result['store_reproducible']}")
    print(f"passed: {result['passed']}")
    return 0 if result["passed"] else 1


def cmd_analyze(args: argparse.Namespace) -> int:
    run = load_run(args.run_file)
    baseline = load_run(args.baseline) if args.baseline else None
    payload = dashboard_payload(run, baseline=baseline)
    print(_RENDERERS[args.format](payload))
    return 0


def cmd_ingest(args: argparse.Namespace) -> int:
    run = load_run(args.run_file)
    with RunStore(args.db) as store:
        summary = store.ingest(run)
        backend = store.backend
    print(f"stored run {run.run_id} in {args.db} via {backend}")
    _print_summary(run.run_id, summary)
    return 0


def cmd_report(args: argparse.Namespace) -> int:
    # Stored rows hold metric components, not raw text, so a stored report
    # renders from the rebuilt summary. Failure clusters need case labels
    # and come from the analyze path on the source file.
    with RunStore(args.db) as store:
        summary = store.summary(args.run)
        rows = store.case_rows(args.run)
    if args.format == "json":
        print(json.dumps(
            {"summary": summary.to_dict(), "cases": rows}, indent=2, sort_keys=True
        ))
    else:
        _print_summary(args.run, summary)
        print(f"stored cases: {len(rows)}")
    return 0


def cmd_compare(args: argparse.Namespace) -> int:
    with RunStore(args.db) as store:
        base_summary = store.summary(args.baseline)
        cand_summary = store.summary(args.candidate)
    print(f"baseline {args.baseline}")
    _print_summary("baseline", base_summary)
    print(f"candidate {args.candidate}")
    _print_summary("candidate", cand_summary)
    print(
        "faithfulness delta: "
        f"{cand_summary.faithfulness - base_summary.faithfulness:+.3f}"
    )
    print(
        "citation precision delta: "
        f"{cand_summary.citation_precision - base_summary.citation_precision:+.3f}"
    )
    print(
        "latency mean delta ms: "
        f"{cand_summary.latency_mean_ms - base_summary.latency_mean_ms:+.0f}"
    )
    return 0


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(prog="ragwatch")
    sub = parser.add_subparsers(dest="command", required=True)

    sub.add_parser("demo", help="run the bundled sample pair end to end")
    sub.add_parser("eval", help="run the labeled evaluation gates")

    analyze = sub.add_parser("analyze", help="dashboard report from run files")
    analyze.add_argument("run_file")
    analyze.add_argument("--baseline")
    analyze.add_argument("--format", choices=sorted(_RENDERERS), default="markdown")

    ingest = sub.add_parser("ingest", help="store one run file")
    ingest.add_argument("run_file")
    ingest.add_argument("--db", default="ragwatch.duckdb")

    report = sub.add_parser("report", help="summary from stored rows")
    report.add_argument("--db", default="ragwatch.duckdb")
    report.add_argument("--run", required=True)
    report.add_argument("--format", choices=["text", "json"], default="text")

    compare = sub.add_parser("compare", help="stored summary deltas")
    compare.add_argument("--db", default="ragwatch.duckdb")
    compare.add_argument("--baseline", required=True)
    compare.add_argument("--candidate", required=True)
    return parser


_COMMANDS = {
    "demo": cmd_demo,
    "eval": cmd_eval,
    "analyze": cmd_analyze,
    "ingest": cmd_ingest,
    "report": cmd_report,
    "compare": cmd_compare,
}


def main(argv: list[str] | None = None) -> int:
    args = build_parser().parse_args(argv)
    try:
        return _COMMANDS[args.command](args)
    except (IngestError, KeyError, FileNotFoundError) as error:
        print(f"error: {error}", file=sys.stderr)
        return 2


if __name__ == "__main__":
    raise SystemExit(main())
