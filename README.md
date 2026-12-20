# ragwatch

[Paired evaluation lab](https://mekala27-45.github.io/ragwatch/) · [Fixed scenarios](https://mekala27-45.github.io/ragwatch/scenarios.html)

In the lab, compare the sample runs and select a metric to see the paired
interval. Change the minimum effect size to see when the verdict changes.
Pick a failure type to inspect the affected cases. The sample comes from
the two example JSON files. The planted regression and identical runs come
from the Python evaluation fixtures. The separate fixed scenarios include
illustrative numbers and show how a magnitude filter differs from the verdict.

Run `PYTHONPATH=src python tools/build_demo.py` to regenerate the lab data.
The test suite compares all 50 threshold settings for each of three pairs
with the Python engine when Node.js is available.

Retrieval augmented generation evaluation dashboard in Python with DuckDB.
ragwatch ingests labeled evaluation runs, computes exact faithfulness,
citation, relevance, refusal, latency, and cost metrics, stores run history
in DuckDB, compares a candidate run against a baseline with paired
statistics, clusters failures by mode, and exports a dashboard report in
Markdown, HTML, or JSON.

The core idea is reproducibility. Every metric is a plain ratio of stored
counts, so any number on the dashboard can be rebuilt from the stored case
rows and checked by hand. Labels come from the run file. ragwatch never
re-judges whether a claim is supported or a source is relevant.

## Quick start

```bash
pip install duckdb
PYTHONPATH=src python -m ragwatch demo
PYTHONPATH=src python -m ragwatch eval
PYTHONPATH=src python -m ragwatch analyze examples/candidate_run.json \
  --baseline examples/baseline_run.json
```

Demo output covers the bundled sample pair: a clean baseline with one slow
case, and a faster candidate that trades quality away. The verdict lands on
watch rather than regression, because eight paired cases cannot yet
separate the faithfulness drop from noise. That caution is the point.

## Stored history

```bash
PYTHONPATH=src python -m ragwatch ingest examples/baseline_run.json --db runs.duckdb
PYTHONPATH=src python -m ragwatch ingest examples/candidate_run.json --db runs.duckdb
PYTHONPATH=src python -m ragwatch report --db runs.duckdb --run baseline-sample
PYTHONPATH=src python -m ragwatch compare --db runs.duckdb \
  --baseline baseline-sample --candidate candidate-sample
```

DuckDB is the primary store. When DuckDB is not installed, the store falls
back to sqlite3 with the identical schema and identical numbers. Only
metric components and a hash of each question are stored. Raw question and
answer text stays in the source run file.

## Run file format

```json
{
  "run_id": "baseline-2026-12-19",
  "system": "docs-chat",
  "created_at": "2026-12-19T10:00:00Z",
  "config": {"top_k": 5},
  "cases": [
    {
      "case_id": "q1",
      "question": "What is the refund window?",
      "answer": "The refund window is 30 days.",
      "expected_answer": "The refund window is 30 days.",
      "claims": [
        {"text": "refund window 30 days", "supported": true,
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
```

Citations may sit on claims, on the case as `cited_source_ids`, or both.
Unknown fields are ignored, so run files from other harnesses load without
a conversion step.

## Metrics

| Metric | Formula |
| --- | --- |
| Faithfulness | supported claims / total claims |
| Citation precision | relevant cited ids / total cited ids |
| Citation recall | relevant cited ids / total relevant ids |
| Retrieval recall | relevant retrieved ids / total relevant ids |
| Answer relevance | mean token F1 against the expected answer, non-refused cases |
| Refusal accuracy | cases where refused matches should_refuse / cases |
| Latency | mean, p50, p95, max, nearest rank |
| Cost | total and mean USD, token totals |

Full definitions, denominator rules, and a hand worked example live in
[docs/metrics.md](docs/metrics.md).

## Regression verdicts

A quality metric counts as a regression only when the summary delta clears
the threshold (default 0.02) and the paired 95 percent interval for the
per case difference sits fully below zero. A large delta with an interval
crossing zero is a watch item. Small paired samples always carry a caution
line. See [docs/architecture.md](docs/architecture.md).

## Failure clusters

Each case earns every label that applies: unsupported_claim,
missing_citation, irrelevant_citation, retrieval_miss, wrong_refusal,
missed_refusal, low_relevance, slow, expensive. Clusters report counts,
share of cases, example case ids, and label co-occurrence.

## Tests and evaluation

```bash
PYTHONPATH=src python -m unittest discover -s tests -v
PYTHONPATH=src python -m ragwatch eval
```

The evaluation harness checks metric exactness against hand computed
values, exact failure label sets, planted regression detection, stable pair
behavior, and store reproducibility. See
[docs/evaluation.md](docs/evaluation.md).

## Limits

- Labels are trusted as given. Bad labels produce exact metrics about bad
  labels.
- Answer relevance is token overlap, a cheap proxy. It rewards wording
  match, not meaning.
- The paired interval uses a normal approximation. Under roughly 30 shared
  cases it stays wide on purpose.
- Stored rows keep metric components only. Failure clusters need the source
  run file, through the analyze command.

## Roadmap

- Per slice metrics by question category and source collection.
- Bootstrap intervals beside the normal approximation.
- Trend export across stored run history.
- Claim level drill down in the HTML report.
