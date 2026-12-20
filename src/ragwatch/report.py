"""Dashboard report export in Markdown, HTML, and JSON.

One payload dict feeds all three formats, so the numbers on the page and
the numbers in the JSON export cannot drift apart. HTML output escapes
every interpolated value and carries no scripts or external assets.
"""

from __future__ import annotations

import html
import json

from .failures import cluster_failures
from .metrics import RunSummary, summarize_run
from .models import Run
from .regression import compare_runs

_METRIC_ROWS = [
    ("faithfulness", "Faithfulness", "{:.3f}"),
    ("unsupported_rate", "Unsupported claim rate", "{:.3f}"),
    ("citation_precision", "Citation precision", "{:.3f}"),
    ("citation_recall", "Citation recall", "{:.3f}"),
    ("retrieval_recall", "Retrieval recall", "{:.3f}"),
    ("answer_relevance", "Answer relevance", "{:.3f}"),
    ("refusal_accuracy", "Refusal accuracy", "{:.3f}"),
    ("latency_mean_ms", "Latency mean ms", "{:.0f}"),
    ("latency_p50_ms", "Latency p50 ms", "{:.0f}"),
    ("latency_p95_ms", "Latency p95 ms", "{:.0f}"),
    ("cost_total_usd", "Cost total USD", "{:.4f}"),
    ("cost_mean_usd", "Cost mean USD", "{:.4f}"),
]


def dashboard_payload(
    run: Run,
    baseline: Run | None = None,
    summary: RunSummary | None = None,
) -> dict:
    """Assemble the full dashboard payload for one run."""
    resolved = summary or summarize_run(run)
    payload: dict = {
        "run_id": run.run_id,
        "system": run.system,
        "created_at": run.created_at,
        "config": run.config,
        "summary": resolved.to_dict(),
        "failures": cluster_failures(run),
    }
    if baseline is not None:
        payload["comparison"] = compare_runs(baseline, run)
        payload["baseline_summary"] = summarize_run(baseline).to_dict()
    return payload


def render_json(payload: dict) -> str:
    return json.dumps(payload, indent=2, sort_keys=True)


def render_markdown(payload: dict) -> str:
    summary = payload["summary"]
    lines = [
        f"# ragwatch report: {payload['run_id']}",
        "",
        f"System: {payload['system']}  ",
        f"Cases: {summary['case_count']}  ",
        f"Claims: {summary['claims_supported']} supported of "
        f"{summary['claims_total']}  ",
        f"Citations: {summary['citations_relevant']} relevant of "
        f"{summary['citations_total']} cited, {summary['relevant_total']} relevant",
        "",
        "## Metrics",
        "",
        "| Metric | Value |",
        "| --- | ---: |",
    ]
    for key, label, pattern in _METRIC_ROWS:
        lines.append(f"| {label} | {pattern.format(summary[key])} |")

    failures = payload["failures"]
    lines += [
        "",
        "## Failure clusters",
        "",
        f"Failing cases: {failures['failing_cases']} of "
        f"{failures['case_count']}",
        "",
    ]
    if failures["clusters"]:
        lines += ["| Cluster | Cases | Share | Examples |", "| --- | ---: | ---: | --- |"]
        for cluster in failures["clusters"]:
            lines.append(
                f"| {cluster['label']} | {cluster['count']} | "
                f"{cluster['share']:.3f} | {', '.join(cluster['examples'])} |"
            )
    else:
        lines.append("No failure clusters.")

    comparison = payload.get("comparison")
    if comparison:
        lines += [
            "",
            f"## Regression check against {comparison['baseline_run_id']}",
            "",
            f"Verdict: {comparison['verdict']}  ",
            f"Shared cases: {comparison['shared_cases']}  ",
            f"Regressions: {', '.join(comparison['regressions']) or 'none'}  ",
            f"Watch: {', '.join(comparison['watch']) or 'none'}  ",
            f"Improvements: {', '.join(comparison['improvements']) or 'none'}",
            "",
            "| Metric | Baseline | Candidate | Delta | Paired mean diff | 95 percent interval |",
            "| --- | ---: | ---: | ---: | ---: | --- |",
        ]
        for name, delta in comparison["deltas"].items():
            paired = comparison["paired"].get(name)
            if paired:
                paired_text = f"{paired['mean_diff']:.3f}"
                interval = f"[{paired['ci95_low']:.3f}, {paired['ci95_high']:.3f}]"
            else:
                paired_text = "n/a"
                interval = "n/a"
            lines.append(
                f"| {name} | {delta['baseline']:.3f} | {delta['candidate']:.3f} "
                f"| {delta['delta']:+.3f} | {paired_text} | {interval} |"
            )
        for caution in comparison["cautions"]:
            lines.append(f"\nCaution: {caution}.")
    lines.append("")
    return "\n".join(lines)


def render_html(payload: dict) -> str:
    summary = payload["summary"]
    metric_rows = "\n".join(
        f"<tr><td>{html.escape(label)}</td>"
        f"<td>{pattern.format(summary[key])}</td></tr>"
        for key, label, pattern in _METRIC_ROWS
    )
    failures = payload["failures"]
    if failures["clusters"]:
        cluster_rows = "\n".join(
            "<tr>"
            f"<td>{html.escape(cluster['label'])}</td>"
            f"<td>{cluster['count']}</td>"
            f"<td>{cluster['share']:.3f}</td>"
            f"<td>{html.escape(', '.join(cluster['examples']))}</td>"
            "</tr>"
            for cluster in failures["clusters"]
        )
    else:
        cluster_rows = '<tr><td colspan="4">No failure clusters.</td></tr>'

    comparison_html = ""
    comparison = payload.get("comparison")
    if comparison:
        comparison_html = (
            "<h2>Regression check against "
            f"{html.escape(comparison['baseline_run_id'])}</h2>"
            f"<p>Verdict: <strong>{html.escape(comparison['verdict'])}</strong></p>"
            f"<p>Regressions: "
            f"{html.escape(', '.join(comparison['regressions']) or 'none')}</p>"
            f"<p>Watch: {html.escape(', '.join(comparison['watch']) or 'none')}</p>"
        )

    return f"""<!DOCTYPE html>
<html lang="en">
<head>
<meta charset="utf-8">
<title>ragwatch report: {html.escape(payload['run_id'])}</title>
<style>
body {{ font-family: system-ui, sans-serif; margin: 2rem; color: #1a1a1a; }}
table {{ border-collapse: collapse; margin: 1rem 0; }}
th, td {{ border: 1px solid #ccc; padding: 0.4rem 0.8rem; text-align: left; }}
th {{ background: #f2f2f2; }}
</style>
</head>
<body>
<h1>ragwatch report: {html.escape(payload['run_id'])}</h1>
<p>System: {html.escape(payload['system'])}<br>
Cases: {summary['case_count']}<br>
Claims: {summary['claims_supported']} supported of {summary['claims_total']}</p>
<h2>Metrics</h2>
<table>
<tr><th>Metric</th><th>Value</th></tr>
{metric_rows}
</table>
<h2>Failure clusters</h2>
<p>Failing cases: {failures['failing_cases']} of {failures['case_count']}</p>
<table>
<tr><th>Cluster</th><th>Cases</th><th>Share</th><th>Examples</th></tr>
{cluster_rows}
</table>
{comparison_html}
</body>
</html>
"""
