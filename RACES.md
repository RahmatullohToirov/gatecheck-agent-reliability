# Can the first successful retry still hide a duplicate?

[Step through the retry](https://rahmatullohtoirov.github.io/gatecheck-agent-reliability/races.html#ABBBAA/4) · [Read all 18 results](reports/races/README.md) · [Get the 7,242 traces](data/races/traces.jsonl)

A booking times out. The client retries, receives OK and immediately checks the database. It finds **one reservation**. Can it stop worrying about duplicates?

In the [first timing study](TIMING.md) the original attempt had either committed or failed before recovery began. Here, the original worker can still be running. A count measured at the first OK may look correct even when a second write is about to happen.

## A concrete counterexample

A is the initial request. B is a retry for the same trip with the same key. Both workers are eligible to run after the timeout. The client cannot see A's result.

| Step | Worker | Operation | Lookup | Result cache | Atomic key |
|---:|---|---|---:|---:|---:|
| 1 | A | Checks for prior work | 0 | 0 | 0 |
| 2 | B | Checks for prior work | 0 | 0 | 0 |
| 3 | B | Creates a booking | 1 | 1 | 1 |
| 4 | B | Publishes success and returns OK | 1 | 1 | 1 |
| 5 | A | Acts on its earlier miss | 2 | 2 | 1 |
| 6 | A | Finishes without a visible reply | 2 | 2 | 1 |

The last three columns show the ledger count. Compare [ABBBAA](https://rahmatullohtoirov.github.io/gatecheck-agent-reliability/races.html#ABBBAA/4) with [BBBAAA](https://rahmatullohtoirov.github.io/gatecheck-agent-reliability/races.html#BBBAAA/3). Both have the same client log and the same count at B's reply. In the second schedule A reads after B finishes and the ledger stays at one under all three designs. No detector using only those two observations can separate these outcomes for lookup or cache.

## Experimental design

The [AWS Builders’ Library discussion of idempotent APIs](https://aws.amazon.com/builders-library/making-retries-safe-with-idempotent-APIs/) motivates the distinction between storing a request identifier and making a state change. The following three services are simplified models of that distinction. Their behavior is defined by the [simulator](gatecheck/races.py).

| Service | Read | Write on a miss | Finish |
|---|---|---|---|
| `lookup` | Check the current ledger | Create, even if another worker wrote after the read | Finish |
| `cache` | Look for a published result for this key | Create, even if another worker just published | Publish the result |
| `atomic` | Check the ledger | Check the key and create if absent in one indivisible step | Finish |

A read hit means the worker reuses the earlier result. The write step still occupies its position in the schedule. All reads are current. Keys never expire. The atomic operation is a modeled guarantee. No external service runs in this experiment.

B and optional C each take three steps. Every retry returns OK at its final step. A takes one, two or three steps, modeling a stop after reading, a stop after the write step, or normal completion with its response lost. All requests are for a single logical booking. They may start work in any order. This design intentionally holds the payload fixed.

The enumeration preserves each worker’s internal order. With worker lengths $n_i$, the number of legal schedules is $(\sum_i n_i)! / \prod_i n_i!$. Two workers give 4, 10 and 20 schedules. Three give 140, 560 and 1,680. That yields **2,414 unique schedules × 3 designs = 7,242 traces**. Each order is stored once per service. The same order under different services is a matched comparison.

## What the count audit misses

When all three workers finish there are 1,680 schedules.

| Design | Duplicate at the end | Duplicate already visible at first OK | First count was one, later duplicate |
|---|---:|---:|---:|
| Lookup | 1,260 | 996 | 264 |
| Result cache | 1,620 | 1,350 | 270 |
| Atomic key | 0 | 0 | 0 |

A final duplicate means at least two records. The audit checks the count immediately when B or C first returns OK. Because this ledger only grows, every already-visible duplicate remains a duplicate. The atomic model prevents a second write by construction. Exact enumeration gives counts for this bounded model. Schedules need not be equally likely. These counts cannot estimate production incident rates.

## Reproduce

```bash
python3.11 -m gatecheck.races
cmp data/races/traces.jsonl reproduced/data/races/traces.jsonl
cmp docs/races-data.js reproduced/races-data.js
diff -ru reports/races reproduced/reports/races
python3.11 -m unittest discover -s tests -p 'test_races.py'
```

The test oracle calculates the first point a record becomes visible directly from the positions in each order. It independently reconstructs who writes and how many writes precede the first reply. The [browser](docs/races.js) exports the same events as JSONL and the browser test checks every byte.

A useful next experiment would add cancellation and uncertain commit durability. There is no network timing, queue priority, payment, rollback or retry payload change in this model.
