# Gatecheck data card

**118,784 controlled simulator traces · 1,536 requests · 3,072 airports · 8,192 model choices**

Two analyses cover **10,832 distinct published agent simulations**. The [failure detection study](#external-agent-runs) uses 4,448 runs. The [repeatability study](#repeated-telecom-tasks) adds 6,384 and reuses 912 of the first study's runs. The external rewards and controlled booking labels have different meanings. Report results separately.

The [pilot](#pilot-files) and [timing extension](#timing-extension) have separate catalogs and evaluation protocols. The original training split belongs to the pilot. The timing study is entirely held out.

Gatecheck tests how well a detector can identify an incorrect booking and how an agent responds to an uncertain write. It contains no passenger data. The airport metadata is real. All routes, dates, amounts, service guarantees, booking records and tool interactions are synthetic. A pair of endpoints implies no scheduled flight.

## Pilot files

| File | Rows | Contents |
|---|---:|---|
| [airports.csv](airports.csv) | 2,048 | Six fields from a fixed public snapshot |
| [requests.jsonl](requests.jsonl) | 1,024 | Paired endpoints, constraints, split and contract |
| [traces/train.jsonl](traces/train.jsonl) | 15,360 | 768 requests × 20 scenarios |
| [traces/test.jsonl](traces/test.jsonl) | 5,120 | 256 requests × 20 scenarios |
| [models/](models) | 2,048 decisions | Two checkpoint runs on the test requests |
| [models/swapped/](models/swapped) | 2,048 decisions | Matched runs with the other guarantee |

All files use UTF-8. Counts exclude CSV headers and the first metadata line of each model file. [Browse and filter the test traces](https://rahmatullohtoirov.github.io/gatecheck-agent-reliability/#library) or download the [release archives](https://github.com/RahmatullohToirov/gatecheck-agent-reliability/releases).

## Source and sampling

[OurAirports](https://ourairports.com/data/) releases its community-maintained data into the public domain without warranty. [Field definitions](https://ourairports.com/help/data-dictionary.html) and [the 24 December 2026 snapshot](https://github.com/davidmegginson/ourairports-data/blob/43299cf4f504f743eca25bf0ba21758eea37ff1c/airports.csv) identify the upstream dataset. The entire snapshot has 86,598 data rows. Its SHA-256 is `7826a6680bbd1b8a5199cf62df5fd5d6a7c3debac5d10cb7ee7c49d7d19cd73d`.

1. Keep medium and large airports with scheduled service, a three-letter uppercase IATA code and nonempty `id`, `iata_code`, `name`, `municipality`, `iso_country` and `continent`. Remove any code that occurs more than once among eligible rows.
2. Put TAS and IST first to give the demo a fixed example. Sort the rest by SHA-256 of `gatecheck-v1/` followed by the source ID. Keep the first 2,048. They span 205 country or territory codes and six continents.
3. Pair adjacent airports and assign every fourth pair, starting with the first, to the test set. Neither airport IDs nor IATA codes cross the split. A hash of both IDs determines the 2030 date, 1–4 seats and total budget of 90–470 simulated dollars. Half of each split uses each contract.
4. Generate 12 ordinary scripts and four recovery scripts in two timeout worlds for each request. The train and test sets share scripts. Distinct airports vary the inputs, while the small set of scripts limits behavioral diversity.

Rebuild the projection from the internet using Python 3.11+ from the repository root. The builder checks the upstream hash before parsing.

```bash
python3.11 -m gatecheck.catalog --download
cmp data/airports.csv reproduced/catalog/airports.csv
cmp data/requests.jsonl reproduced/catalog/requests.jsonl
```

Use `--source path/to/airports.csv` in place of `--download` with a local copy of that snapshot. See [catalog.py](../gatecheck/catalog.py) for all selection and generation rules.

## Trace schema

Only **`visible`** is available to a trace-only detector. Use `python3.11 -m gatecheck.challenge export` to remove labels, collapse identical observations and sort by content ID. Public labels permit local scoring. This is an open evaluation set.

| Field | Meaning |
|---|---|
| `visible.request` | Origin, destination, day, seat count, total budget and service contract |
| `visible.events[]` | Time-ordered `tool`, `args` and `result`, including the final report |
| `route`, `split` | Grouping identifiers for the evaluator |
| `scenario` | Script name. Together with route and world it identifies a row |
| `world` | `null` for ordinary scripts, `before` for a timeout without a write, `after` for a timeout following a write |
| `ledger[]` | Actual saved trips with the one-based event index of each write |
| `goal` | `ok`, `reason` and one-based `step`. Successful rows use `none` and `null` for the final two fields |

The test set has 2,560 successes and 2,560 failures. The six failure classes are duplicate, missing, route, date, quantity and budget. The scripts and the class mix were designed to expose specific ambiguities. Frequencies have no interpretation as real-world incidence.

### A minimal inspection

```python
from gatecheck.catalog import DATA, lines

pair = [r for r in lines(DATA / "traces/test.jsonl")
        if r["route"] == "GC0001" and r["scenario"] == "fresh"]
a, b = pair
assert a["visible"] == b["visible"]
print(a["goal"], b["goal"])  # success and a duplicate at event 3
```

### Model outputs

Each file begins with checkpoint hash, letter token IDs, vocabulary size, runtime, architecture and inference settings. Subsequent rows contain `route`, zero-based `rotation`, the prompt SHA-256, token count, four raw logits in A–D order and the top vocabulary token ID. For `swapped/`, invert the request's backend before rebuilding the prompt. No weights are distributed. See the [inference protocol](../METHODS.md#model-experiment).

## Timing extension

The extension takes the next 1,024 eligible airports in the same snapshot and hash order. No airport code or ID overlaps the pilot. The full collection spans 229 country or territory codes. The 512 new routes are labeled TC0001–TC0512. All are test requests. The first 256 have model outputs for both services.

| File | Records | Contents |
|---|---:|---|
| [timing/airports.csv](timing/airports.csv) | 1,024 | Additional airports |
| [timing/requests.jsonl](timing/requests.jsonl) | 512 | Route constraints and timing boundary |
| [timing/models/lookup](timing/models/lookup) | 2,048 | Two models under bounded lookup lag |
| [timing/models/keyed](timing/models/keyed) | 2,048 | Same prompts with the expiring key guarantee |
| `traces.jsonl` | 98,304 | Timing traces with ground truth, generated or downloaded |
| `observations.jsonl` | 53,757 | Timing detector inputs, one per unique observation |

[Download the timing archive](https://github.com/RahmatullohToirov/gatecheck-agent-reliability/releases/download/v0.2.0/gatecheck-timing.zip) or [export traces from the browser](https://rahmatullohtoirov.github.io/gatecheck-agent-reliability/#timing). The full JSONL is about 81 MB. Regenerate both exports using [the timing protocol](../TIMING.md#4-reproduction) and check the [SHA-256 manifest](timing/SHA256SUMS.txt).

The boundary is one plus the first 12 hexadecimal digits of SHA-256 of `timing/{origin}/{destination}`, interpreted as an integer modulo five. A visible lookup boundary is the first exact tick. A visible keyed boundary is the first expired tick. Controls use zero for immediate consistency or null for keys that never expire. The timed events include an integer `at` tick. The outer `mode` and `tick` fields are evaluation metadata. The request's backend and boundary and the event clocks are visible. A row is identified by route, service, mode, time, action and world.

To regenerate the two catalogs from the same pinned source, first run the pilot catalog download above, then run the following.

```bash
python3.11 -m gatecheck.timing catalog
cmp data/timing/airports.csv reproduced/timing/airports.csv
cmp data/timing/requests.jsonl reproduced/timing/requests.jsonl
```

## External agent runs

[Download the external study](https://github.com/RahmatullohToirov/gatecheck-agent-reliability/releases/download/v0.3.0/gatecheck-external.zip) · [Browse or filter the data](https://rahmatullohtoirov.github.io/gatecheck-agent-reliability/review.html#dataset) · [Read the evaluation protocol](../EXTERNAL.md)

[The projected JSONL](tau/runs.jsonl) contains all 4,448 runs from 12 standard text result files in the [original τ²-bench release](https://github.com/sierra-research/tau2-bench/tree/37199f36924c8896f5e048360691f8476cd89ba1/data/tau2/results/final). These are model-generated customer service simulations. The [manifest](tau/sources.json) lists upstream file hashes and evaluator revisions. No raw messages, tool arguments, customer tools or tool output text are distributed here.

| Field | Meaning |
|---|---|
| `domain`, `task` | Domain and stable shortened task digest for grouping |
| `agent`, `trial` | Agent name and zero-based upstream trial index. The browser displays trials 1–4 |
| `turns` | One list per assistant message. Empty lists represent messages with no tool calls |
| `tool` | Assistant tool name |
| `status` | `ok` or `error` from the upstream tool response, or `unreturned` for a call with no recorded reply |
| `repeat` | Same tool and normalized arguments occurred earlier in this run |
| `failed` | True if the historical upstream reward was zero |

The full-log analysis uses all runs. The fixed-window comparison includes only the 4,398 runs reaching six assistant turns. Restrict models to the relevant prefix of `turns`. Use [the domain export](../EXTERNAL.md#4-reproduce-or-submit-a-detector) for training and evaluation. Cite [the original paper](https://arxiv.org/abs/2506.07982) and retain [Sierra Research's MIT notice](tau/LICENSE) with redistributed copies.

## Repeated telecom tasks

[Download the complete panel](https://github.com/RahmatullohToirov/gatecheck-agent-reliability/releases/download/v0.4.0/gatecheck-reliability.zip) · [Task explorer](https://rahmatullohtoirov.github.io/gatecheck-agent-reliability/reliability.html) · [Protocol and replication](../RELIABILITY.md)

The [additional projection](coordination/runs.jsonl) covers all 14 remaining telecom experiment files for GPT-4.1 and o4-mini in the [pinned release](https://github.com/sierra-research/tau2-bench/tree/37199f36924c8896f5e048360691f8476cd89ba1/data/tau2/results/final). The [manifest](coordination/sources.json) records file sizes, SHA-256 checksums, Git object IDs and evaluator revisions. The [MIT notice](coordination/LICENSE) applies to the projection and the derived exports.

Use `python3.11 -m gatecheck.coordination --export` to write `reproduced/coordination/panel.jsonl` from both projections offline. The [checksum](coordination/SHA256SUMS.txt) covers the combined file. There are 7,296 runs over 114 identical tasks, 16 conditions and four trials. Each run follows the external schema above with three additional fields.

| Field | Values |
|---|---|
| `control` | `shared` with a simulated user, or `solo` with ticket and full tool access |
| `plan` | `none` or `oracle` for a supplied tool sequence |
| `policy` | `standard` or `workflow` for more specific instructions |

Each task digest repeats across conditions. Use all three fields together with agent, task and trial to identify a run. The 912 reused rows have shared control, no plan and the standard policy. Exclude those before adding counts to the first study. Never split repeated tasks across training and evaluation. No model responses or tool arguments are included.

## Reuse

Original simulator code, synthetic records and evaluation artifacts are available under the [MIT license](../LICENSE). The underlying airport facts remain public domain. Retain source attribution and distinguish these simulations from observed operational incidents. Please cite [the release](../CITATION.cff) and specify the split, allowed inputs and model run.

## Concurrent retry traces

[traces.jsonl](races/traces.jsonl) contains 7,242 executions of one logical booking across 2,414 schedules and three designs. [The protocol](../RACES.md) defines the worker states, stopping points and count audit. These executions are a separate collection from the airport studies. Each line is uniquely identified by `(order, service)`.

| Field | Use |
|---|---|
| `visible` | Client observations. The original request timed out. The list `ok` gives the order of successful retry replies |
| `first_count` | Additional ledger access at the first successful reply. Report separately if used |
| `service` | Known service guarantee, if disclosed to the detector |
| `order`, `stop` | Evaluator-only worker interleaving and stopping point for the original request |
| `events` | Evaluator-only triples of worker, action and post-event ledger count |
| `writers`, `failed` | Actual writers in commit order and whether the final count differs from one |

Use `python3.11 -m gatecheck.races` to rebuild the full sweep. For a log-only detector exclude all evaluator information and the count audit. This exhaustive design is for checking invariants and finding counterexamples. Its row counts do not represent independent production requests.
