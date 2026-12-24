# Failure detection on external runs

[Interactive review](https://rahmatullohtoirov.github.io/gatecheck-agent-reliability/review.html) · [Protocol](../../EXTERNAL.md) · [Per-run scores](predictions.tsv) · [Metrics](metrics.json) · [Coefficients](models.json) · [Pairs](pairs.tsv)

The June 2025 [τ²-bench release](https://github.com/sierra-research/tau2-bench/tree/37199f36924c8896f5e048360691f8476cd89ba1/data/tau2/results/final) supplied all runs and outcomes. Failure means zero upstream reward. The simulations include model-generated customers.

## Does an error flag identify a failed task?

Of 1,920 unsuccessful runs, **1,516 (79.0%)** had no assistant tool error flag. Another 424 successful runs had at least one. This comparison uses complete runs.

| Domain | Runs | Failed | Detected | Missed | False alarms | Recall | Precision |
|---|---:|---:|---:|---:|---:|---:|
| Airline | 800 | 369 | 43 | 326 | 31 | 11.7% | 58.1% |
| Retail | 1,824 | 500 | 157 | 343 | 289 | 31.4% | 35.2% |
| Telecom | 1,824 | 1,051 | 204 | 847 | 104 | 19.4% | 66.2% |
| All | 4,448 | 1,920 | 404 | 1,516 | 424 | 21.0% | 48.8% |

## When do opposite outcomes look the same?

We match trials within a task and model using only the ordered assistant calls, return flags, argument-repeat indicators and empty turns. Each pair joins a success and a failure. A run can be in several pairs. Different text, arguments or customer actions can explain different rewards.

| Observation window | Pairs | Distinct runs in pairs |
|---|---:|---:|
| 3 turns | 1,168 | 1,502 |
| 6 turns | 491 | 730 |
| Full run | 7 | 14 |

## Review at a fixed budget

The following panels use the same 4,398 runs reaching six assistant messages. Recall is the expected share of failures found when reviewing the top 20% within each domain. Ties are resolved uniformly in expectation. Random review recovers approximately 20%. Higher AUROC means better ranking. A score of 0.5 indicates chance ranking.

### Six assistant turns

| Domain | Runs | Failures | Ranking | AUROC | Recall at 20% | Precision at 20% |
|---|---:|---:|---|---:|---:|---:|
| Airline | 760 | 363 | Any tool error | 0.495 | 19.6% | 46.8% |
| Airline | 760 | 363 | Call volume | 0.651 | 29.9% | 71.3% |
| Airline | 760 | 363 | Repeated calls | 0.496 | 19.6% | 46.9% |
| Airline | 760 | 363 | Cross-domain | 0.567 | 25.7% | 61.5% |
| Airline | 760 | 363 | Within-domain | 0.607 | 26.3% | 62.9% |
| Retail | 1,817 | 498 | Any tool error | 0.499 | 19.8% | 27.1% |
| Retail | 1,817 | 498 | Call volume | 0.521 | 23.4% | 32.0% |
| Retail | 1,817 | 498 | Repeated calls | 0.500 | 20.1% | 27.4% |
| Retail | 1,817 | 498 | Cross-domain | 0.517 | 20.3% | 27.8% |
| Retail | 1,817 | 498 | Within-domain | 0.450 | 15.2% | 20.8% |
| Telecom | 1,821 | 1,049 | Any tool error | 0.515 | 21.1% | 60.7% |
| Telecom | 1,821 | 1,049 | Call volume | 0.436 | 20.3% | 58.3% |
| Telecom | 1,821 | 1,049 | Repeated calls | 0.502 | 20.2% | 58.0% |
| Telecom | 1,821 | 1,049 | Cross-domain | 0.483 | 21.3% | 61.3% |
| Telecom | 1,821 | 1,049 | Within-domain | 0.608 | 25.6% | 73.5% |

**Holding the task and model fixed.** Among all opposite-outcome trial pairs for each task and agent, how often did the failed attempt receive a higher risk score? Each tied score contributes half a win. This comparison allows different tool histories.

| Domain | Pairs | Error flag | Volume | Repeat | Cross-domain | Within-domain |
|---|---:|---:|---:|---:|---:|---:|
| Airline | 243 | 0.490 | 0.506 | 0.506 | 0.535 | 0.514 |
| Retail | 607 | 0.514 | 0.489 | 0.501 | 0.511 | 0.461 |
| Telecom | 594 | 0.518 | 0.492 | 0.493 | 0.490 | 0.497 |

Difference in AUROC between the cross-domain detector and the error flag. The 95% intervals use 2,000 paired resamples of target tasks, holding fitted models fixed.

| Domain | Difference | 95% interval |
|---|---:|---:|
| Airline | +0.072 | [-0.012, +0.150] |
| Retail | +0.019 | [-0.016, +0.053] |
| Telecom | -0.032 | [-0.060, -0.002] |

### Three assistant turns

| Domain | Runs | Failures | Ranking | AUROC | Recall at 20% | Precision at 20% |
|---|---:|---:|---|---:|---:|---:|
| Airline | 760 | 363 | Any tool error | 0.499 | 19.9% | 47.5% |
| Airline | 760 | 363 | Call volume | 0.519 | 21.3% | 50.9% |
| Airline | 760 | 363 | Repeated calls | 0.500 | 20.0% | 47.8% |
| Airline | 760 | 363 | Cross-domain | 0.519 | 21.3% | 51.0% |
| Airline | 760 | 363 | Within-domain | 0.410 | 15.8% | 37.8% |
| Retail | 1,817 | 498 | Any tool error | 0.489 | 18.6% | 25.5% |
| Retail | 1,817 | 498 | Call volume | 0.506 | 19.9% | 27.2% |
| Retail | 1,817 | 498 | Repeated calls | 0.500 | 20.0% | 27.4% |
| Retail | 1,817 | 498 | Cross-domain | 0.497 | 18.1% | 24.8% |
| Retail | 1,817 | 498 | Within-domain | 0.434 | 15.2% | 20.8% |
| Telecom | 1,821 | 1,049 | Any tool error | 0.502 | 20.2% | 58.0% |
| Telecom | 1,821 | 1,049 | Call volume | 0.494 | 19.6% | 56.3% |
| Telecom | 1,821 | 1,049 | Repeated calls | 0.491 | 19.4% | 55.8% |
| Telecom | 1,821 | 1,049 | Cross-domain | 0.491 | 19.6% | 56.3% |
| Telecom | 1,821 | 1,049 | Within-domain | 0.473 | 18.5% | 53.3% |

### Completed runs, retrospective only

| Domain | Runs | Failures | Ranking | AUROC | Recall at 20% | Precision at 20% |
|---|---:|---:|---|---:|---:|---:|
| Airline | 760 | 363 | Any tool error | 0.520 | 21.9% | 52.2% |
| Airline | 760 | 363 | Call volume | 0.680 | 29.2% | 69.7% |
| Airline | 760 | 363 | Repeated calls | 0.514 | 21.4% | 51.0% |
| Airline | 760 | 363 | Cross-domain | 0.522 | 22.3% | 53.3% |
| Airline | 760 | 363 | Within-domain | 0.633 | 24.5% | 58.6% |
| Retail | 1,817 | 498 | Any tool error | 0.548 | 25.7% | 35.2% |
| Retail | 1,817 | 498 | Call volume | 0.554 | 26.0% | 35.5% |
| Retail | 1,817 | 498 | Repeated calls | 0.522 | 22.8% | 31.1% |
| Retail | 1,817 | 498 | Cross-domain | 0.545 | 22.7% | 31.0% |
| Retail | 1,817 | 498 | Within-domain | 0.517 | 24.5% | 33.5% |
| Telecom | 1,821 | 1,049 | Any tool error | 0.530 | 22.5% | 64.6% |
| Telecom | 1,821 | 1,049 | Call volume | 0.574 | 24.9% | 71.6% |
| Telecom | 1,821 | 1,049 | Repeated calls | 0.566 | 24.9% | 71.5% |
| Telecom | 1,821 | 1,049 | Cross-domain | 0.552 | 24.8% | 71.2% |
| Telecom | 1,821 | 1,049 | Within-domain | 0.707 | 28.4% | 81.6% |

The cross-domain detector trains only on the other two domains. Within-domain predictions use five held-out task folds. These are separate post hoc risk models fitted to the published benchmark. They use no agent identity, conversation content, clock, cost or evaluator fields.
