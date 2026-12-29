# When more successful attempts mean fewer reliable tasks

[Explore all 114 tasks](https://rahmatullohtoirov.github.io/gatecheck-agent-reliability/reliability.html) · [Compare all conditions](reports/reliability/README.md) · [Get the complete panel](https://github.com/RahmatullohToirov/gatecheck-agent-reliability/releases/download/v0.4.0/gatecheck-reliability.zip)

An agent that succeeds more often on average can still lose the ability to solve some tasks consistently. Consider o4-mini operating all tools with no supplied solution plan. In the [published τ²-bench runs](https://github.com/sierra-research/tau2-bench/tree/37199f36924c8896f5e048360691f8476cd89ba1/data/tau2/results/final), the workflow policy produced **22 more successful attempts** across the same tasks. It also produced **11 fewer tasks with four successes**.

| Outcome | Standard policy | Workflow policy | Paired change in percentage points | 95% interval |
|---|---:|---:|---:|---:|
| Successful attempts | 307 / 456 | 329 / 456 | +4.8 | +0.4 to +9.2 |
| Tasks solved at least once | 81 / 114 | 102 / 114 | +18.4 | +10.5 to +26.3 |
| Tasks solved every time | 69 / 114 | 58 / 114 | −9.6 | −17.5 to −2.6 |

Of the 69 perfect tasks under the standard policy, 53 kept that record and 16 lost it. Only five others became perfect. [Inspect one of the 16](https://rahmatullohtoirov.github.io/gatecheck-agent-reliability/reliability.html#o4-mini/solo/none/0b7fc8ca15077d94). It failed on the third workflow attempt. The data cannot tell us why.

[![Interactive comparison of per-attempt success, at least one success and four successes. The squares show how the record changed for each task.](docs/reliability.png)](https://rahmatullohtoirov.github.io/gatecheck-agent-reliability/reliability.html)

## Source and contribution

[Barres et al., Figure 4 and accompanying analysis](https://arxiv.org/html/2506.07982v1) introduced these conditions and reported the single-attempt policy comparison. Gatecheck reuses the original results, including the original rewards. It adds task-level transitions between policies, paired intervals for repeated success and interactions, and a test of whether a fixed failure detector transfers across these settings. The example above was selected after inspecting all eight comparisons. All results are exploratory.

Each of the 16 conditions has the same 114 telecom tasks and four trial indices per task. All task definitions, trial seeds and evaluator revisions agree across conditions. Equal recorded seeds do not guarantee identical model sampling.

| Axis | Values | What changes |
|---|---|---|
| Agent | GPT-4.1, o4-mini | April 2025 snapshots identified in the source filenames |
| Control | Shared, solo | With shared control, a simulated user operates some tools. In solo mode the agent gets a ticket and can operate all tools. The input and action space both change |
| Plan | None, oracle | The oracle supplies the intended sequence of tool calls. This is privileged information |
| Policy | Standard, workflow | General service policy or more detailed workflow guidance. A workflow describes how to handle a type of issue. The oracle supplies a plan for the particular task |

The [importer](gatecheck/coordination.py) checks file digests, configuration metadata and task alignment. It verifies both reference conditions against the [earlier projection](data/tau/) and saves only the [6,384 additional runs](data/coordination/). The combined comparison uses 7,296 runs. The union across the two external studies is **4,448 + 6,384 = 10,832 distinct simulations**. No model was queried for this reanalysis.

## Estimands

Let $s$ be the number of rewards equal to one for a task in four attempts. Select $k$ of the four attempts uniformly without replacement.

- **Every attempt succeeds** with probability $\binom{s}{k}/\binom{4}{k}$, often written pass^k.
- **At least one attempt succeeds** with probability $1-\binom{4-s}{k}/\binom{4}{k}$, often written pass@k.

A numerator is zero when there are too few eligible attempts. Average each probability over the 114 tasks. For example, with two successes out of four, two selected attempts both succeed in one of six possible pairs. At least one succeeds in five of six. At $k=1$ the two measures coincide. These are summaries of the observed trials. Four successes do not establish a population success probability of one.

**Paired policy comparison.** For each agent, control mode and plan, subtract each task's standard-policy score from its workflow score. Average those differences. The interaction subtracts the no-plan difference from the oracle-plan difference on each task. In shared control with GPT-4.1 the change in perfect records is +14.9 percentage points without a plan and −19.3 with one. The interaction is −34.2 points (95% interval −45.6 to −22.8). [All interactions and counts](reports/reliability/README.md#workflow-minus-standard-policy) include cases where intervals span zero.

**Uncertainty.** Resample 114 whole tasks with replacement 5,000 times using Python's `random.Random(2406).choices` on sorted task digests. Each draw keeps all models, policies, plans, controls and attempts together. Report the 126th and 4,875th ordered estimates. The intervals describe variation across tasks under this resampling scheme. Related templates may violate independence. Intervals exclude uncertainty from rerunning a model on a fixed task, and there is no multiple-comparison adjustment.

## Can the old detector flag failures here?

The [six-turn logistic model](EXTERNAL.md#models-and-splits) trains once on the same 2,577 airline and retail runs as the original cross-domain detector. It scores each telecom run reaching six assistant turns using only the first six. No telecom labels enter fitting. Tests compare all 912 reference outcomes for score availability and exact agreement with the earlier predictions.

For the o4-mini example, the AUROC was **0.378** on 434 eligible standard runs and **0.391** on 438 eligible workflow runs. In both groups the model tended to rank failures below successes. This is a warning against using that score unchanged to prioritize review. The eligible sets can differ across conditions. Some other groups have as few as five eligible failures. See [all denominators](reports/reliability/README.md#does-the-same-monitor-rank-failures-across-conditions).

## Reproduce and inspect

From the repository root with Python 3.11 or later, use the committed projections offline.

```bash
python3.11 -m gatecheck.coordination --export
(cd reproduced/coordination && shasum -a 256 -c ../../data/coordination/SHA256SUMS.txt)
python3.11 -m gatecheck.report
diff -rq reports/reliability reproduced/reports/reliability
cmp docs/reliability-data.js reproduced/reliability-data.js
python3.11 -m unittest discover -s tests -p 'test_reliability.py'
```

The [task table](reports/reliability/tasks.tsv) contains 1,824 rows and four binary trial columns. The [trial table](reports/reliability/trials.tsv) contains 7,296 rows with one reward each. `risk6` is blank for short runs. `turns` is the full length for auditing and would leak future information into a six-turn detector. Join using `agent, control, plan, policy, task` and add `trial` for individual attempts. Keep every occurrence of a task in one split.

To verify the worked example directly from the combined panel, run the following Python in the project root after exporting.

```python
import json
from collections import Counter, defaultdict

counts = defaultdict(Counter)
with open("reproduced/coordination/panel.jsonl", encoding="utf-8") as source:
    for row in map(json.loads, source):
        if (row["agent"], row["control"], row["plan"]) == ("o4-mini", "solo", "none"):
            counts[row["policy"]][row["task"]] += int(not row["failed"])

for policy, tasks in counts.items():
    print(policy, tasks.total(), sum(n > 0 for n in tasks.values()), sum(n == 4 for n in tasks.values()))
```

### Audit the exported rewards and curves

The [standalone check](checks/audit_reliability.py) reads both committed JSONL projections directly. It pairs standard and workflow rewards by task and trial within each agent, control and plan. It uses [EvalIntegrity](https://pypi.org/project/evalintegrity-audit/0.3.0/) to check those pairs against both TSV files, including the four individual trial columns in each task row. A swap between two attempts can preserve the task score and still fail this check.

For each task it enumerates the subsets of one, two, three and four attempts. It counts how many subsets have every attempt successful and how many have at least one success. This gives 128 point estimates across 16 conditions. The audit compares them to the eight-decimal values in `metrics.json` with absolute tolerance 0.000000005. It also checks each denominator against the expected number of subsets.

Run the optional checks in an isolated environment with Python 3.11 or newer.

```sh
python3.11 -m venv .work/reliability-check
.work/reliability-check/bin/python -m pip install --require-hashes --only-binary=:all: --no-deps -r checks/requirements.txt
.work/reliability-check/bin/python -m unittest discover -s checks -v
```

The tests use temporary files for six deliberately corrupted examples. The audit reads all 7,296 recorded rewards without importing the report generator. It shares the same source projections, so an upstream labeling error could affect both calculations. It does not check the confidence intervals, detector outputs or original transcripts. The main simulator and scoring tools still use the Python standard library.

### Optional source verification

This downloads about 382 MB from GitHub into `.sources/tau/` on a cold cache. Two files are shared with the [original rebuild](EXTERNAL.md#optional-upstream-rebuild). Use `--source /path/to/results/final` with an existing copy.

```bash
python3.11 -m gatecheck.coordination --download
cmp data/coordination/runs.jsonl reproduced/coordination/runs.jsonl
```

The [source manifest](data/coordination/sources.json) and [MIT notice](data/coordination/LICENSE) accompany the projection. Cite [τ²-bench](https://arxiv.org/abs/2506.07982) and [this release](CITATION.cff). A useful follow-up would repeat the comparison with more trials and a new set of tasks chosen before inspection.
