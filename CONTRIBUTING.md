# Contributing to Gatecheck

A good first contribution is a failing test for a specific trace or a detector that reports its accuracy alongside coverage. For a new failure mechanism, explain what the agent can observe, which writes occur and when a mistake becomes identifiable. Include a successful recovery on the same request.

## Run checks locally

Use Python 3.11 or newer from the project root. The core suite runs offline.

```bash
python3.11 -m unittest discover -s tests -v
python3.11 -m gatecheck.simulator
python3.11 -m gatecheck.races
cmp data/races/traces.jsonl reproduced/data/races/traces.jsonl
cmp docs/races-data.js reproduced/races-data.js
python3.11 -m gatecheck.report
diff -rq data/traces reproduced/traces
diff -rq reports reproduced/reports
cmp docs/data.js reproduced/data.js
cmp docs/timing-data.js reproduced/timing-data.js
cmp docs/review-data.js reproduced/review-data.js
cmp docs/reliability-data.js reproduced/reliability-data.js
python3.11 -m gatecheck.coordination --export
(cd reproduced/coordination && shasum -a 256 -c ../../data/coordination/SHA256SUMS.txt)
```

For edits to the reliability exports, also run the [separate reward and curve checks](RELIABILITY.md#audit-the-exported-rewards-and-curves).

For timing changes, run the [timing export and score checks](TIMING.md#4-reproduction) too. The complete browser export must agree byte for byte with the Python generator.

The style and browser checks use optional development tools. Install them in a virtual environment.

```bash
python3.11 -m venv .venv
source .venv/bin/activate
python -m pip install ruff==0.14.10 playwright==1.50.0
python -m playwright install chromium --only-shell
ruff format --check gatecheck tests
ruff check gatecheck tests
python tests/browser.py
```

## Evaluation rules

- Fit on training requests only. Keep all worlds for each request in one split. Use [the observation export](README.md#evaluate-your-detector) for test predictions.
- For external runs, split by task or domain before training. Keep message text and argument values out of the derived dataset. Rebuild against the [pinned sources](EXTERNAL.md#optional-upstream-rebuild) and [telecom variants](RELIABILITY.md#optional-source-verification) if the importer changes.
- Declare any extra inputs, including a live ledger count. Keep results with additional inputs in a separate row.
- For new model runs, record the exact prompt, weight revision, runtime and preprocessing. Keep checkpoint files out of Git.
- Keep the simulator local. Use synthetic requests and properly licensed metadata. Exclude passenger information, credentials and live booking connections.
- Update the data card, protocol and generated tables together if the distribution or metric changes. Existing releases provide a fixed comparison point.

For a report or UI change, inspect the regenerated files first. Once the change is intentional, run `python3.11 -m gatecheck.report --output reports --site docs/data.js` and rerun the checks. Include the relevant test output and explain any changed measurements in the pull request.
