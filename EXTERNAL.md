# Failure without a flag

[Open the reviewer](https://rahmatullohtoirov.github.io/gatecheck-agent-reliability/review.html) · [Read the measurements](reports/external/README.md) · [Download the study](https://github.com/RahmatullohToirov/gatecheck-agent-reliability/releases/download/v0.3.0/gatecheck-external.zip)

**How much can a reviewer learn from tool activity alone?** The [pilot](METHODS.md) and [timing experiment](TIMING.md) control the hidden state of a booking service. This study uses an independent benchmark with published outcomes. Its unit is a complete customer service simulation. The assistant, environment and user simulator can all influence the final score.

[![Two Claude 3.7 Sonnet trials for the same airline task have identical projected tool activity and opposite rewards.](docs/review.png)](https://rahmatullohtoirov.github.io/gatecheck-agent-reliability/review.html#pairs)

The [repeatability study](RELIABILITY.md) applies this study's six-turn transfer detector to 16 telecom conditions. It reuses 912 of these runs and adds 6,384.

## 1. Source and sampling

Sierra Research released [τ²-bench](https://arxiv.org/abs/2506.07982) to study conversations in which agents and simulated users can act on their environment. We use the [June 10, 2025 baseline result files](https://github.com/sierra-research/tau2-bench/tree/37199f36924c8896f5e048360691f8476cd89ba1/data/tau2/results/final). This is a secondary analysis of their model runs. Gatecheck performs no new inference for this study.

The 12 files cross three domains with Claude 3.7 Sonnet, GPT-4.1, GPT-4.1 mini and o4-mini. Each configuration has four trials per task, with GPT-4.1 as the user simulator. We include the standard airline, retail and telecom runs. The GPT-4.1 mini files carry the upstream split name `base`. The other files use `default`. We verify identical task definitions across all four configurations within each domain and exclude telecom workflow and user ablations.

| Domain | Tasks | Runs | Zero rewards | Failed without error flags |
|---|---:|---:|---:|---:|
| Airline | 50 | 800 | 369 | 326 |
| Retail | 114 | 1,824 | 500 | 343 |
| Telecom | 114 | 1,824 | 1,051 | 847 |
| Total | 278 | 4,448 | 1,920 | 1,516 |

The [source manifest](data/tau/sources.json) records the filename, size, SHA-256, Git blob and evaluator revision. Several evaluator revisions appear. Treat these as the historical outcomes provided by the authors. They should not be used to rank present-day systems. See the upstream [MIT license](data/tau/LICENSE).

## 2. What the detector sees

The [importer](gatecheck/tau.py) joins each assistant call to its tool response by ID. A turn is one assistant message, including the opening message. We keep the ordered tool names, each returned error flag and whether the same tool and JSON arguments occurred in an earlier call. A turn with no call becomes an empty list. Multiple calls in a turn keep their order.

The 73,540 assistant turns contain 38,235 calls. For 35 calls without a recorded reply we keep a distinct `unreturned` status. None occurs within the first six assistant turns of the evaluation cohort. The baseline alarm fires only when the upstream assistant tool response explicitly sets `error` to true.

The release excludes raw arguments, tool results, chat text, customer-side tools, costs, timestamps, termination reasons, private reasoning and provider payloads. The task token is the first 16 hex digits of SHA-256 of the domain, a slash and the original task ID. It is a grouping key. Domain, task, agent, trial and outcome are evaluation metadata. Only the ordered turn records enter the detector.

The label `failed` is true for an upstream reward of 0 and false for 1. This measures completion under the original benchmark. It cannot identify who was at fault, whether an error flag caused the failure or whether the agent behaved safely.

## 3. Three comparisons

**Error flag on the full log.** Use all 4,448 runs. Flagging any tool error caught 404 of 1,920 failures and also flagged 424 successful runs. The observed recall was 21.0% and precision 48.8%.

**Matching opposite outcomes.** Restrict to 4,398 runs with at least six assistant turns and compare opposite labels within the same domain, task and agent. A window matches only if turn boundaries, tool order, names, statuses and repeat indicators agree. We count every success–failure pair. A run can occur in multiple pairs. There are 1,168 pairs at three turns, 491 at six turns and seven at completion. The seven complete matches are one airline and six retail pairs. Their original conversations and arguments can still differ. This is evidence about the chosen projection only.

**Ranking a review queue.** Keep the same 4,398-run cohort for each window. Train separate models on the first three turns, first six turns and full histories. Only the first two are early signals. Each prefix includes results for its calls. The cohort rule conditions on reaching six turns, which limits how the three-turn estimate can transfer to live traffic. Fifty short runs remain in the full-log alarm analysis and data download.

### Models and splits

The [reference implementation](gatecheck/triage.py) compares the binary error flag, total calls, exact repeated calls and two logistic regression schemes.

* Cross-domain training excludes the target domain. Each model sees only the other two domains.
* Within-domain training assigns sorted task tokens to five folds by index modulo five. Every trial and model for one task stays in the same fold. Training uses the remaining four folds of that domain. Predictions from the held-out folds are pooled.

The inputs are eight counts transformed by `log(1 + count)`, two binary indicators and an intercept. Counts cover calls, distinct tool names, repeated argument sets for the same tool, maximum call count for one tool, error flags, no-call turns, multi-call turns and the longest streak of turns with calls. The last two indicators mark any call and any tool error in the final observed turn.

We minimize mean binary cross-entropy with an L2 penalty of `0.01 × ||w||² / 2` excluding the intercept. Newton steps start at zero and stop below a maximum absolute update of 1e-8. A 25-step limit rejects non-convergent fits. Training frequencies retain all repeated observations. No threshold or hyperparameter is selected on a held-out score. [Coefficients and fit sizes](reports/external/models.json) and [individual scores](reports/external/predictions.tsv) are available.

### Metrics and uncertainty

* **AUROC** is the probability a randomly selected failure ranks above a randomly selected success, counting a tie as half. Scores are rounded to eight decimals before ranking.
* **Matched comparison** uses every opposite-outcome pair within an agent and task, even when the tool activity differs. At six turns the 1,444 pairs show whether a ranking can distinguish attempts on the same task. In airline, call volume scores 0.651 across the domain and 0.506 on 243 matched comparisons. Differences in task complexity or agent behavior can influence the first metric.
* **Budgeted review** takes the ceiling of the requested share times the domain's run count. At a tie it credits the expected number of failures under uniform selection of the remaining slots. Recall divides expected failures found by all failures. Precision divides by the number reviewed. Random review has expected recall equal to the actual share reviewed.
* **Paired intervals** at six turns resample the target domain's tasks with replacement 2,000 times, carrying all trials and agents together. We use seed 42 and the 2.5th and 97.5th percentile order statistics of cross-domain AUROC minus error-flag AUROC. Models are held fixed. Replicates missing a class are excluded and the retained count is recorded. Intervals describe target-task sampling uncertainty only.

At six turns, the cross-domain improvement interval includes zero for airline and retail and is below zero for telecom. The pooled and matched results point to weak early discrimination. No single method wins across the three domains. These exploratory comparisons have no adjustment for multiple testing.

## 4. Reproduce or submit a detector

Python 3.11+ suffices for the offline study. From the repository root, run the following.

```bash
python3.11 -m gatecheck.report
diff -rq reports/external reproduced/reports/external
cmp docs/review-data.js reproduced/review-data.js
python3.11 -m gatecheck.review export --domain airline --window six
python3.11 -m gatecheck.review predict --domain airline --window six
python3.11 -m gatecheck.review score --domain airline --window six
```

Replace `airline` with `retail` or `telecom` and `six` with `three` or `end`. The selected directory under `reproduced/review/` holds labeled `train.jsonl` for the other two domains and unlabeled `observations.jsonl` for the target. The scorer collapses repeated test observations by content ID during export, then restores their full multiplicity when evaluating. The six-turn airline export has 210 distinct views over 760 runs.

To use your own ranker, replace the prediction command. Emit one JSON object for each observation ID with a finite risk from 0 to 1. Higher risk means greater likelihood of zero reward.

```json
{"id":"<copy the observation ID>","risk":0.78}
```

```bash
python3.11 -m gatecheck.review score --domain airline --window six --predictions my-scores.jsonl
```

The test labels are public. Restrict fitting to the exported training data. A future evaluation should validate on newer independent runs, separate agent families and investigate which additional observable signals help at a fixed review budget.

### Optional upstream rebuild

This step downloads about 296 MB of JSON into an ignored source cache. The [data card](data/README.md#external-agent-runs) explains the derived fields. The builder verifies all source digests and checks that task definitions agree before producing a fresh projection.

```bash
python3.11 -m gatecheck.tau --download
cmp data/tau/runs.jsonl reproduced/tau/runs.jsonl
```

For an existing local copy, use `--source /path/to/results/final` in place of `--download`. Cite [Barres et al.](https://arxiv.org/abs/2506.07982), the pinned release and [Gatecheck](CITATION.cff) when reporting results.
