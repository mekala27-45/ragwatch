# Metric definitions

Every rate is a ratio of counts. Micro means counts are summed across
cases first, then divided. Macro means a per case score is averaged.

| Metric | Formula | Kind |
| --- | --- | --- |
| faithfulness | supported claims / total claims | micro |
| unsupported_rate | unsupported claims / total claims | micro |
| citation_precision | relevant cited ids / total cited ids | micro |
| citation_recall | relevant cited ids / total relevant ids | micro |
| retrieval_recall | relevant retrieved ids / total relevant ids | micro |
| answer_relevance | token F1 against expected answer, averaged over non-refused cases | macro |
| refusal_accuracy | refused equals should_refuse / cases | macro |
| refusal_precision | true refusals / predicted refusals | micro |
| refusal_recall | true refusals / expected refusals | micro |
| latency | mean, p50, p95, max in milliseconds, nearest rank | - |
| cost | total and mean USD, input and output token totals | - |

Cited ids are deduplicated per case before counting. Relevance tokenizes
to lowercase alphanumeric tokens, drops a small stopword list, and scores
set overlap F1 against the expected answer, or against the question when
no expected answer is labeled.

## Denominator rules

- No claims: faithfulness is 1.0 and unsupported rate is 0.0.
- No citations: citation precision is 1.0.
- No relevant sources: citation recall and retrieval recall are 1.0 at
  summary level. Per case, citation recall is 0.0 when a case cites
  sources while none are relevant.
- No refusals predicted or expected: refusal precision and recall are 1.0.

Counts always ride along in the summary, so a perfect score on an empty
denominator is visible as such.

## Hand worked example

The labeled evaluation run has four cases. Claims: 2 supported of 3, so
faithfulness is 0.667. Citations: 2 relevant of 3 cited, precision 0.667.
Relevant sources total 4 with 2 cited, citation recall 0.5. Retrieval
found 3 of 4 relevant, recall 0.75. Relevance over the two answered cases
is (1.0 + 0.8) / 2 = 0.9. Refusal accuracy is 3 of 4. Latencies 100, 200,
300, 400 give mean 250, p50 200 by nearest rank, p95 400. Costs sum to
0.10 USD. The evaluation harness asserts each value exactly.
