"""ragwatch: retrieval evaluation metrics, regression checks, and reports."""

from .failures import case_labels, cluster_failures
from .ingest import IngestError, load_run, parse_run
from .metrics import RunSummary, summarize_run
from .models import CaseResult, Claim, Run
from .regression import compare_runs
from .report import dashboard_payload, render_html, render_json, render_markdown
from .store import RunStore

__all__ = [
    "CaseResult",
    "Claim",
    "IngestError",
    "Run",
    "RunStore",
    "RunSummary",
    "case_labels",
    "cluster_failures",
    "compare_runs",
    "dashboard_payload",
    "load_run",
    "parse_run",
    "render_html",
    "render_json",
    "render_markdown",
    "summarize_run",
]

__version__ = "0.1.0"
