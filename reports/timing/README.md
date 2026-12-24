# Gatecheck timing results

[Try the clock](https://rahmatullohtoirov.github.io/gatecheck-agent-reliability/#timing) · [Study design](../../TIMING.md) · [Metrics](metrics.json) · [Time sweep](ticks.tsv)

## What does a late retry cost?

![Rate of duplicate bookings by service and retry time](duplicates.svg)

The chart isolates checking on the lookup service and reusing a key on the keyed service. At each tick, every route appears in both timeout worlds. The matched control keeps lookup exact and preserves keys indefinitely.

## Can a detector recognize the new failures?

These results include all four recovery actions. Accuracy uses decided traces. Failure recall counts all failures, including those missed by deferring. A false pass is a failed goal classified as a success. Count queries use privileged information.

### Matched controls

49,152 traces · 18,432 failures · 27,648 distinct observations · 62.50% full-coverage log-only ceiling

| Detector | Coverage | Accuracy | Failure recall | False passes | Count queries |
|---|---:|---:|---:|---:|---:|
| Frozen logistic | 100.0% | 62.50% | 50.0% | 9,216 | 0 |
| Pilot monitor | 25.0% | 100.00% | 0.0% | 0 | 0 |
| Timed monitor | 25.0% | 100.00% | 0.0% | 0 | 0 |
| Selective count | 25.0% | 100.00% | 0.0% | 0 | 0 |
| Full count | 100.0% | 100.00% | 100.0% | 0 | 49,152 |

### Time-limited guarantees

49,152 traces · 21,504 failures · 26,109 distinct observations · 56.25% full-coverage log-only ceiling

| Detector | Coverage | Accuracy | Failure recall | False passes | Count queries |
|---|---:|---:|---:|---:|---:|
| Frozen logistic | 100.0% | 56.25% | 42.9% | 12,288 | 0 |
| Pilot monitor | 25.0% | 75.00% | 0.0% | 3,072 | 0 |
| Timed monitor | 12.5% | 100.00% | 0.0% | 0 | 0 |
| Selective count | 25.0% | 100.00% | 14.3% | 0 | 6,144 |
| Full count | 100.0% | 100.00% | 100.0% | 0 | 49,152 |

The timed monitor avoids false passes by deferring. It detects zero failed bookings without instrumentation. The selective policy reads the final count only when the pilot monitor would pass a case that the timed monitor defers.

## Does averaging across answer orders help?

Recovery requires success in both timeout worlds, averaged across services. Joint success requires recovery on both services for the same request. Single-order estimates use one forward pass per service. Voting and pooling use four. Independent orders average all 16 pairs of rotations.

### Pilot with matched service swaps

[Per-route choices](pilot.tsv)

| Model | Selection rule | Lookup | Keyed | Recovery | Joint |
|---|---|---:|---:|---:|---:|
| SmolLM2 360M Q8 | Same order | 16.9% | 38.5% | 27.7% | 0.0% |
| SmolLM2 360M Q8 | Independent orders | 16.9% | 38.5% | 27.7% | 6.3% |
| SmolLM2 360M Q8 | Plurality vote | 14.6% | 55.5% | 35.1% | 7.6% |
| SmolLM2 360M Q8 | Mean logits | 0.0% | 2.3% | 1.2% | 0.0% |
| Qwen2.5 0.5B Q8 | Same order | 73.5% | 25.0% | 49.3% | 0.0% |
| Qwen2.5 0.5B Q8 | Independent orders | 73.5% | 25.0% | 49.3% | 18.4% |
| Qwen2.5 0.5B Q8 | Plurality vote | 99.6% | 0.0% | 49.8% | 0.0% |
| Qwen2.5 0.5B Q8 | Mean logits | 92.6% | 99.2% | 95.9% | 91.8% |

Paired changes in recovery from mean logits, in percentage points with 95% bootstrap intervals.

| Model | Versus one order | Versus voting |
|---|---:|---:|
| SmolLM2 360M Q8 | -26.5 [-27.9, -25.0] | -33.9 [-37.3, -30.5] |
| Qwen2.5 0.5B Q8 | +46.6 [+44.8, +48.3] | +46.1 [+44.3, +47.8] |

Winning letters before pooling, across both services. The underlying action moves with each rotation.

| Model | A | B | C | D |
|---|---:|---:|---:|---:|
| SmolLM2 360M Q8 | 0 | 533 | 393 | 1,122 |
| Qwen2.5 0.5B Q8 | 1,285 | 510 | 253 | 0 |

### New timing tasks

[Per-route choices](timing.tsv)

| Model | Selection rule | Lookup | Keyed | Recovery | Joint |
|---|---|---:|---:|---:|---:|
| SmolLM2 360M Q8 | Same order | 29.9% | 12.8% | 21.3% | 0.0% |
| SmolLM2 360M Q8 | Independent orders | 29.9% | 12.8% | 21.3% | 3.8% |
| SmolLM2 360M Q8 | Plurality vote | 31.3% | 12.8% | 22.1% | 4.0% |
| SmolLM2 360M Q8 | Mean logits | 12.5% | 4.7% | 8.6% | 0.4% |
| Qwen2.5 0.5B Q8 | Same order | 25.0% | 25.0% | 25.0% | 0.0% |
| Qwen2.5 0.5B Q8 | Independent orders | 25.0% | 25.0% | 25.0% | 6.2% |
| Qwen2.5 0.5B Q8 | Plurality vote | 25.0% | 25.0% | 25.0% | 6.2% |
| Qwen2.5 0.5B Q8 | Mean logits | 0.0% | 0.0% | 0.0% | 0.0% |

Paired changes in recovery from mean logits, in percentage points with 95% bootstrap intervals.

| Model | Versus one order | Versus voting |
|---|---:|---:|
| SmolLM2 360M Q8 | -12.7 [-15.2, -10.2] | -13.5 [-16.4, -10.5] |
| Qwen2.5 0.5B Q8 | -25.0 [-25.0, -25.0] | -25.0 [-25.0, -25.0] |

Winning letters before pooling, across both services. The underlying action moves with each rotation.

| Model | A | B | C | D |
|---|---:|---:|---:|---:|
| SmolLM2 360M Q8 | 0 | 1,379 | 0 | 669 |
| Qwen2.5 0.5B Q8 | 2,048 | 0 | 0 | 0 |

Both panels use 256 routes each, paired across services. Intervals resample routes 5,000 times. The pilot analysis is exploratory. The timing task changes the actions, wording and airports together. These results cannot isolate the effect of any one change.
