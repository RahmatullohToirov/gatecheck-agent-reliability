# Does a workflow help on every attempt?

[Interactive comparison](https://rahmatullohtoirov.github.io/gatecheck-agent-reliability/reliability.html) · [Protocol](../../RELIABILITY.md) · [Task outcomes](tasks.tsv) · [Trial scores](trials.tsv) · [All estimates](metrics.json)

These 7,296 simulated runs come from [Sierra Research’s τ²-bench](https://arxiv.org/abs/2506.07982). Each row uses the same 114 tasks, four attempts each. The last three columns partition the tasks by the number of successful attempts.

| Agent | Control | Plan | Policy | Success per attempt | None | 1–3 | All 4 |
|---|---|---|---|---:|---:|---:|---:|
| GPT-4.1 | shared | none | standard | 34.2% | 57 | 35 | 22 |
| GPT-4.1 | shared | none | workflow | 51.8% | 31 | 44 | 39 |
| GPT-4.1 | shared | oracle | standard | 72.8% | 16 | 31 | 67 |
| GPT-4.1 | shared | oracle | workflow | 56.6% | 33 | 36 | 45 |
| GPT-4.1 | solo | none | standard | 51.5% | 30 | 47 | 37 |
| GPT-4.1 | solo | none | workflow | 68.4% | 20 | 34 | 60 |
| GPT-4.1 | solo | oracle | standard | 72.1% | 10 | 39 | 65 |
| GPT-4.1 | solo | oracle | workflow | 74.8% | 11 | 39 | 64 |
| o4-mini | shared | none | standard | 42.1% | 46 | 38 | 30 |
| o4-mini | shared | none | workflow | 59.4% | 25 | 44 | 45 |
| o4-mini | shared | oracle | standard | 96.3% | 0 | 13 | 101 |
| o4-mini | shared | oracle | workflow | 87.9% | 1 | 32 | 81 |
| o4-mini | solo | none | standard | 67.3% | 33 | 12 | 69 |
| o4-mini | solo | none | workflow | 72.1% | 12 | 44 | 58 |
| o4-mini | solo | oracle | standard | 98.9% | 0 | 5 | 109 |
| o4-mini | solo | oracle | workflow | 90.4% | 1 | 26 | 87 |

## Workflow minus standard policy

Each estimate is a paired difference in percentage points with a 95% task bootstrap interval. Higher and lower count tasks that gained or lost a perfect four-attempt record. Interaction measures how much the workflow difference changes with an oracle plan, relative to no plan.

| Agent | Control | Plan or contrast | One attempt | All four | At least one | Higher / lower (all four) |
|---|---|---|---:|---:|---:|---:|
| GPT-4.1 | shared | none | +17.5 [+11.6, +23.2] | +14.9 [+7.0, +22.8] | +22.8 [+14.0, +31.6] | 21 / 4 |
| GPT-4.1 | shared | oracle | -16.2 [-22.4, -9.9] | -19.3 [-28.9, -9.6] | -14.9 [-22.8, -7.0] | 6 / 28 |
| GPT-4.1 | shared | interaction | -33.8 [-41.7, -25.9] | -34.2 [-45.6, -22.8] | -37.7 [-50.0, -26.3] | — |
| GPT-4.1 | solo | none | +16.9 [+8.8, +25.0] | +20.2 [+9.6, +30.7] | +8.8 [-0.9, +17.5] | 32 / 9 |
| GPT-4.1 | solo | oracle | +2.6 [-4.2, +9.4] | -0.9 [-11.4, +9.6] | -0.9 [-7.9, +6.1] | 18 / 19 |
| GPT-4.1 | solo | interaction | -14.3 [-22.4, -5.5] | -21.1 [-33.3, -8.8] | -9.6 [-21.1, +1.8] | — |
| o4-mini | shared | none | +17.3 [+12.1, +22.6] | +13.2 [+6.1, +20.2] | +18.4 [+9.6, +27.2] | 17 / 2 |
| o4-mini | shared | oracle | -8.3 [-11.8, -5.0] | -17.5 [-26.3, -9.6] | -0.9 [-2.6, +0.0] | 3 / 23 |
| o4-mini | shared | interaction | -25.7 [-31.6, -19.7] | -30.7 [-40.4, -21.1] | -19.3 [-28.1, -10.5] | — |
| o4-mini | solo | none | +4.8 [+0.4, +9.2] | -9.6 [-17.5, -2.6] | +18.4 [+10.5, +26.3] | 5 / 16 |
| o4-mini | solo | oracle | -8.6 [-12.5, -5.0] | -19.3 [-27.2, -11.4] | -0.9 [-2.6, +0.0] | 2 / 24 |
| o4-mini | solo | interaction | -13.4 [-20.0, -7.0] | -9.6 [-21.1, +1.8] | -19.3 [-28.1, -11.4] | — |

## Does the same monitor rank failures across conditions?

One logistic model trained on 2,577 airline and retail runs scores the first six assistant turns. AUROC measures ranking within each condition among runs reaching that point. 0.5 is chance. Very few failures or many short runs can make these estimates misleading. The denominator before filtering is 456 per row.

| Agent | Control | Plan | Policy | Eligible | Failed among eligible | AUROC |
|---|---|---|---|---:|---:|---:|
| GPT-4.1 | shared | none | standard | 456 | 300 | 0.423 |
| GPT-4.1 | shared | none | workflow | 454 | 219 | 0.462 |
| GPT-4.1 | shared | oracle | standard | 438 | 124 | 0.509 |
| GPT-4.1 | shared | oracle | workflow | 435 | 189 | 0.364 |
| GPT-4.1 | solo | none | standard | 456 | 221 | 0.500 |
| GPT-4.1 | solo | none | workflow | 456 | 144 | 0.245 |
| GPT-4.1 | solo | oracle | standard | 438 | 119 | 0.536 |
| GPT-4.1 | solo | oracle | workflow | 455 | 114 | 0.458 |
| o4-mini | shared | none | standard | 453 | 262 | 0.562 |
| o4-mini | shared | none | workflow | 456 | 185 | 0.514 |
| o4-mini | shared | oracle | standard | 388 | 16 | 0.266 |
| o4-mini | shared | oracle | workflow | 398 | 53 | 0.406 |
| o4-mini | solo | none | standard | 434 | 149 | 0.378 |
| o4-mini | solo | none | workflow | 438 | 127 | 0.391 |
| o4-mini | solo | oracle | standard | 389 | 5 | 0.347 |
| o4-mini | solo | oracle | workflow | 379 | 42 | 0.368 |
