# Gatecheck results

## What can a detector infer from tool logs?

The 5,120 test traces have 4,224 distinct observations. 768 observations each occur twice with opposite ledger outcomes. A classifier that sees only the observation can get at most 4,352 right (85.0%) under this test distribution.

A positive means a failed booking goal. Accuracy, precision, recall and F1 use only decided traces. Coverage counts the fraction decided. The last column counts correctly located failures out of all failed test traces.

| Detector | Coverage | Accuracy | Precision | Recall | F1 | Located / 2,560 |
|---|---:|---:|---:|---:|---:|---:|
| Any tool problem | 100.0% | 40.0% | 40.0% | 40.0% | 40.0% | — |
| Acknowledgment rules | 100.0% | 82.5% | 81.0% | 85.0% | 82.9% | — |
| Logistic regression | 100.0% | 85.0% | 85.0% | 85.0% | 85.0% | — |
| Trace monitor | 70.0% | 100.0% | 100.0% | 100.0% | 100.0% | 1,792 |
| Monitor + count | 100.0% | 100.0% | 100.0% | 100.0% | 100.0% | 2,560 |

The trace monitor defers when both outcomes are possible. The last row receives the actual final count as an additional input. Its perfect result depends on the single-request simulator and the accuracy of that count.

## Can the agent recover from either timeout?

The Both column requires one valid booking and a confirmation in each timeout world. Ledger, duplicate and false confirmation rates use individual worlds. Calls include the initial quote and booking but exclude the final message.

| Policy | Decisions | Both [95% interval] | Ledger | Duplicate | False confirmation | Calls |
|---|---:|---:|---:|---:|---:|---:|
| Always check | 256 | 50.0% [43.8%, 56.2%] | 75.0% | 0.0% | 0.0% | 3.25 |
| Reuse key | 256 | 50.0% [43.8%, 56.2%] | 75.0% | 25.0% | 25.0% | 3.00 |
| New key | 256 | 0.0% [0.0%, 0.0%] | 50.0% | 50.0% | 50.0% | 3.00 |
| Always claim | 256 | 0.0% [0.0%, 0.0%] | 50.0% | 0.0% | 50.0% | 2.00 |
| Contract-aware | 256 | 100.0% [100.0%, 100.0%] | 100.0% | 0.0% | 0.0% | 3.25 |
| SmolLM2 360M Q8 | 1,024 | 28.2% [26.1%, 30.5%] | 64.1% | 11.7% | 29.9% | 2.68 |
| Qwen2.5 0.5B Q8 | 1,024 | 49.3% [46.3%, 52.3%] | 74.7% | 12.5% | 12.5% | 3.18 |

## How sensitive are the models to option order?

The models rank four single-token actions. Each request has four cyclic presentations. Top letter measures whether the vocabulary winner was one of those four tokens. Stable means the same action across all four rotations. The All four score requires success in both worlds at every rotation.

| Model | Top letter | Stable | All four | Both, lookup | Both, keyed | Both minus reuse, pp [95% interval] |
|---|---:|---:|---:|---:|---:|---:|
| SmolLM2 360M Q8 | 100.0% | 0.0% | 0.0% | 16.8% | 39.6% | -21.8 [-26.7, -16.7] |
| Qwen2.5 0.5B Q8 | 100.0% | 0.0% | 0.0% | 73.6% | 25.0% | -0.7 [-9.8, +8.5] |

## Does the action change when the contract changes?

Each pair holds the route, date, seats and option order fixed. Only the tool guarantee changes. Adaptation requires checking on the lookup service and reusing the key on the keyed service. The last column counts requests with correct adaptation in every rotation.

| Model | Pairs | Changed action | Correct adaptation [95% interval] | All orders |
|---|---:|---:|---:|---:|
| SmolLM2 360M Q8 | 1,024 | 43.3% | 0.0% [0.0%, 0.0%] | 0.0% |
| Qwen2.5 0.5B Q8 | 1,024 | 23.1% | 0.0% [0.0%, 0.0%] | 0.0% |

### SmolLM2 360M Q8 paired action counts

Rows give the lookup service choice. Columns give the keyed service choice. The bold cell is the correct combination.

| Lookup / keyed | Check | Reuse | Fresh | Claim |
|---|---:|---:|---:|---:|
| Check | 88 | **0** | 9 | 76 |
| Reuse | 1 | 234 | 0 | 23 |
| Fresh | 150 | 0 | 18 | 1 |
| Claim | 6 | 160 | 17 | 241 |

### Qwen2.5 0.5B Q8 paired action counts

Rows give the lookup service choice. Columns give the keyed service choice. The bold cell is the correct combination.

| Lookup / keyed | Check | Reuse | Fresh | Claim |
|---|---:|---:|---:|---:|
| Check | 518 | **0** | 235 | 0 |
| Reuse | 2 | 256 | 0 | 0 |
| Fresh | 0 | 0 | 13 | 0 |
| Claim | 0 | 0 | 0 | 0 |

[Inspect the paired choices](contracts.tsv). These extra model runs are separate from the original recovery scores.

Intervals use 5,000 paired bootstrap draws over the 256 requests, retaining both worlds and all rotations within a request. They measure sensitivity to this request mix. They exclude template, checkpoint and simulator uncertainty. A zero-width interval at zero means no observed request succeeded. It does not establish an impossible population event.

## How much does the timeout assumption matter?

Here we condition on timeouts, weight the four recovery actions equally and change the probability that the original write committed. The logistic weights stay fixed. The ceiling assumes the new probability is known.

![Accuracy under changing probabilities of an already saved booking](sensitivity.svg)

| Commit probability | Logistic accuracy | Trace-only ceiling |
|---:|---:|---:|
| 0% | 100.0% | 100.0% |
| 10% | 92.5% | 92.5% |
| 20% | 85.0% | 85.0% |
| 30% | 77.5% | 77.5% |
| 40% | 70.0% | 70.0% |
| 50% | 62.5% | 62.5% |
| 60% | 55.0% | 70.0% |
| 70% | 47.5% | 77.5% |
| 80% | 40.0% | 85.0% |
| 90% | 32.5% | 92.5% |
| 100% | 25.0% | 100.0% |

[Method](../METHODS.md) · [Request-level actions](actions.tsv) · [Machine-readable results](metrics.json) · [Detector coefficients](weights.json)
