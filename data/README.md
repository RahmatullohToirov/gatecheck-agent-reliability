# Gatecheck data card

**20,480 simulator traces · 1,024 requests · 2,048 airports · 4,096 model choices**

Gatecheck tests how well a detector can identify an incorrect booking and how an agent responds to an uncertain write. It contains no passenger data. The airport metadata is real. All routes, dates, amounts, service guarantees, booking records and tool interactions are synthetic. A pair of endpoints implies no scheduled flight.

## Files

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

## Reuse

Original simulator code, synthetic records and evaluation artifacts are available under the [MIT license](../LICENSE). The underlying airport facts remain public domain. Retain source attribution and distinguish these simulations from observed operational incidents. Please cite [the release](../CITATION.cff) and specify the split, allowed inputs and model run.
