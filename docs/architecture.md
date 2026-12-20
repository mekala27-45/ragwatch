# Architecture

## Shape

```text
run JSON -> ingest (validate) -> Run / CaseResult / Claim
                                      |
              +-----------------------+------------------------+
              |                       |                        |
           metrics                 failures                regression
        exact ratios,          label clusters,         paired diffs,
        percentiles            co-occurrence           intervals, verdict
              |                       |                        |
              +----------- dashboard payload ------------------+
                                      |
                        Markdown / HTML / JSON export

run JSON -> store (DuckDB, sqlite3 fallback) -> summary rebuilt from rows
```

## Modules

| Module | Responsibility |
| --- | --- |
| models | Run, CaseResult, Claim dataclasses with count properties |
| ingest | JSON parsing and strict validation with clear errors |
| metrics | Exact formulas, per case rates, summary builder |
| store | DuckDB primary store, sqlite3 fallback, same schema |
| failures | Multi label failure clustering with examples |
| regression | Summary deltas, paired statistics, conservative verdict |
| report | One payload, three export formats |
| sample | Bundled baseline and candidate runs |
| evaluation | Hand computed labeled gates |
| cli | demo, eval, analyze, ingest, report, compare |

## Design decisions

Python with DuckDB fits this project because run history is an analytics
workload. Summaries scan case rows, compare runs, and trend over time.
Columnar storage keeps those scans cheap as history grows, while the
metric code itself stays plain Python with no engine dependency. The
sqlite3 fallback keeps the command line usable anywhere, with identical
schema and identical numbers.

One summary builder serves both paths. A fresh run flattens each case into
metric components, and a stored run reads the same components back. There
is no second implementation to drift.

Only metric components and a question hash enter the store. Raw text stays
in the source file, which keeps the history database safe to share and
small to scan. The trade is explicit: failure clusters need case labels,
so they run through analyze on the source file.

The verdict rules are conservative on purpose. Shipping decisions made on
eight cases and a point estimate are how quality quietly rots. A regression
needs both a material delta and paired interval support. Everything else
is watch, stable, or improvement, with cautions printed in the report.

## Security and privacy

- No network access anywhere in the package.
- HTML export escapes every interpolated value and ships no scripts.
- Question text is hashed before storage. Answer text is never stored.
- Run files are validated before use. Negative latency or cost, duplicate
  case ids, and non-boolean labels are rejected with the case id named.
