# Evaluation

`python -m ragwatch eval` runs five gates and exits nonzero on any miss.

1. Metric exactness. A four case labeled run with hand computed
   expectations for fourteen metrics. Every value must match to 1e-9.
   The arithmetic is written out in metrics.md.
2. Cluster accuracy. Expected failure label sets per labeled case,
   asserted as exact set equality, including two clean cases.
3. Regression detection. A twelve case pair where candidate faithfulness
   drops from 1.0 to 0.5 on every shared case. The verdict must be
   regression with faithfulness named.
4. Stable pair. Identical baseline and candidate must stay stable, which
   guards against a verdict that fires on noise alone.
5. Store reproducibility. The labeled run is ingested into the store and
   the rebuilt summary must equal the direct summary on every checked
   metric. This runs on DuckDB when installed and sqlite3 otherwise.

The sample pair in the demo covers the middle ground the gates avoid: a
real quality drop on eight cases that the paired intervals cannot yet
confirm, reported as watch with a caution line.
