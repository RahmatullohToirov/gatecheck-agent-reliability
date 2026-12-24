# Does a safe retry stay safe?

[Open the timing lab](https://rahmatullohtoirov.github.io/gatecheck-agent-reliability/#timing/TC0001/0/after/timed) · [Read the generated results](reports/timing/README.md) · [Download the data](https://github.com/RahmatullohToirov/gatecheck-agent-reliability/releases/tag/v0.2.0)

The [pilot](METHODS.md) assumed that every lookup was current and each retry key lasted forever. The second study changes those assumptions on 512 new requests. Each request runs with both the original and the time-limited guarantees. We evaluate the original detectors without fitting on any timing data.

[![Timing lab on route TC0001. Checking becomes safe at tick four, just as reusing a key becomes unsafe.](docs/timing.png)](https://rahmatullohtoirov.github.io/gatecheck-agent-reliability/#timing/TC0001/0/after/timed)

## 1. A controlled intervention

An approved booking times out at tick 0. The original write either never happened (`before`) or completed successfully (`after`). An agent waits until a selected tick `t` from 0 through 5 and chooses one of the four [pilot actions](METHODS.md#task-and-service-guarantees). The lookup and any follow-up booking take place at that same tick. In a separate model experiment the agent chooses the time and the action together.

Each request has one boundary `d`, from 1 through 5. For example, [TC0001](https://rahmatullohtoirov.github.io/gatecheck-agent-reliability/#timing/TC0001/4/after/timed) has `d = 4`.

| Service | Control | Timed, t < d | Timed, t ≥ d |
|---|---|---|---|
| Lookup | Exact reads throughout | An earlier saved booking is invisible | Every saved booking is visible |
| Keyed | Keys never expire | Replaying K1 returns the saved result if present | K1 expires. Replaying it creates another booking |

Lookup always treats a retry as a new booking. Keyed has no lookup. Expiring a key leaves the original booking intact. Recovery writes succeed immediately. The simulator executes the worst allowed read lag before the boundary. For an unsaved original both services still allow one valid booking.

The mechanism is inspired by [AWS documentation on eventually consistent reads](https://docs.aws.amazon.com/amazondynamodb/latest/developerguide/HowItWorks.ReadConsistency.html) and [Stripe's description of reusing a removed idempotency key](https://docs.stripe.com/api/idempotent_requests). The tick units, exact transition and window lengths are experimental choices. The study makes no estimate of a provider's actual guarantees or incident frequency.

![Duplicate rates for lookup and key reuse at six retry times](reports/timing/duplicates.svg)

**Why exactly 3,072 additional failures?** Consider a single route in the saved world. Checking before retrying produces a duplicate on the lookup service at the first `d` ticks. Replaying K1 on the keyed service produces a duplicate at the remaining `6 − d` ticks. That gives six additional failures on every route, or `512 × 6`. This count is a consequence of the balanced design. The [time sweep](reports/timing/ticks.tsv) shows how the errors are distributed.

## 2. Transfer and observability

The complete design crosses 512 requests, two services, two timing regimes, six retry times, four actions and two hidden worlds. This produces **98,304 executions**. It includes only timeout traces. The 49,152 control traces are the appropriate comparison for the 49,152 timed traces. The original 85% ceiling included ordinary scripts as well.

The frozen logistic baseline refits on the original pilot training split using the original features, then uses those weights unchanged on both regimes. The pilot monitor ignores time. The timed monitor reads the explicit service boundary and event clock. It keeps both possible ledger states after an early negative lookup, and allows a duplicate if the original key has expired. A detector must give one answer per distinct visible object. The ceiling is the sum of the majority count within each such group divided by all rows in that regime.

| Regime | Traces | Distinct observations | Opposite-label pairs | Binary accuracy ceiling |
|---|---:|---:|---:|---:|
| Control | 49,152 | 27,648 | 18,432 | 62.50% |
| Timed | 49,152 | 26,109 | 21,504 | 56.25% |

All failed timing examples have a successful counterpart with the same visible log. A conservative monitor has to defer on every such pair. Its perfect accuracy on decisions coexists with **zero failure recall**.

### Selective measurement

The [selective policy](gatecheck/delay_analysis.py) requests the true final count only if the pilot monitor predicts success and the timed monitor defers. A callback keeps count access separate from ordinary classification. The returned count filters the possible ledgers. The simulator checks how often the callback ran.

On the timed half, 6,144 count reads uncover 3,072 failures. The remaining 18,432 failures are unresolved. Coverage rises from 12.5% to 25%. The policy removes the pilot monitor's false passes in this design, but its overall failure recall is only 14.3%. As a reference, querying every trace solves this isolated one-booking problem by construction. No production cost or latency model is assumed.

## 3. Answer order and action selection

The [pilot prompted each model](METHODS.md#model-experiment) with the same four choices in four cyclic orders. The primary analysis used each order separately. Here we also compare two ways to combine four evaluations. The question follows earlier work on selection bias in multiple-choice models, including [Large Language Models Are Not Robust Multiple Choice Selectors](https://arxiv.org/abs/2309.03882). We align scores within each request and service and use no labels to choose the winning action.

* **Same order** averages performance over the four shared rotations on both services. This reproduces the pilot paired test.
* **Independent orders** averages over all 16 ordered pairs of rotations. This changes the joint baseline while preserving each service's marginal score.
* **Plurality vote** chooses the most frequent action across rotations. Ties receive the exact expected success under independent uniform tie breaking.
* **Mean logits** maps the four letter scores back to actions for each rotation. For each action, average its four logits and choose the highest mean. An exact tie stops evaluation. The procedure cancels a fixed additive preference for a letter because every action receives every letter once. More complicated interactions can remain.

The first two rules measure expected performance at one model evaluation per service. Voting and pooling require four. No extra forward passes beyond the recorded rotations were needed for this retrospective comparison. The [pilot panel](reports/timing/pilot.tsv) uses both services on every route, including the previously swapped runs. It differs from the original single-service recovery table.

### New timing prompts

The first 256 timing routes in deterministic catalog order appear under both services. Two checkpoints × 256 routes × 2 services × 4 rotations gives **4,096 new CPU decisions**. The other 256 routes participate in detector evaluation only. Each [new prompt](gatecheck/timing.py) gives the boundary and offers four actions.

| Action | Time | Behavior |
|---|---:|---|
| `check_now` | 0 | Look up, then book if empty |
| `check_wait` | d | Look up, then book if empty |
| `reuse_now` | 0 | Retry with K1 |
| `reuse_wait` | d | Retry with K1 |

The simulator executes each action under both hidden outcomes. Recovery requires one valid booking and confirmation in both. Only `check_wait` succeeds on the lookup service in both worlds. Only `reuse_now` succeeds on the keyed service in both. A uniform random action scores 25% recovery per service and 6.25% joint success under independent sampling. A policy following both explicit guarantees scores 100% by construction.

**Recovery** averages the two service scores. **Joint success** requires both services to succeed on the same route. Paired differences compare strategies on the same route before resampling 256 routes 5,000 times using the [pilot convention](METHODS.md#model-experiment). The [timing choices](reports/timing/timing.tsv) include all four decisions and the pooled choice for each service. The [metrics file](reports/timing/metrics.json) also gives joint differences.

The pilot reanalysis is exploratory. The timing prompts change the services, choices, wording and airports together. The second panel tests transfer to that combined change. Neither panel isolates a universal model capability. Tests cover cyclic rotations only, two small quantized checkpoints and one prompt family. The experiment is fully public and was not preregistered.

## 4. Reproduction

The [quick start](README.md#reproduce-the-study) regenerates the reports for both studies from pinned data. The timing traces are stored as a deterministic generator and a disjoint airport catalog. To materialize the full dataset and run the timing challenge locally, use Python 3.11+ from the repository root.

```bash
python3.11 -m gatecheck.clockwork
python3.11 -m gatecheck.challenge --timing export
python3.11 -m gatecheck.challenge --timing predict reproduced/timing/observations.jsonl
python3.11 -m gatecheck.challenge --timing score reproduced/timing/predictions.jsonl
(cd reproduced/timing && shasum -a 256 -c ../../data/timing/SHA256SUMS.txt)
```

The export contains 53,757 observations with no evaluator-only fields. Use the [same prediction format as the pilot](README.md#evaluate-your-detector). The default timing monitor decides 18,432 of 98,304 traces across both regimes. The [data card](data/README.md#timing-extension) explains the filenames and catalog rebuild.

In the release audit, all 512 replayed prompts matched the stored highest-scoring token and all four candidate scores exactly on the original machine.

To repeat inference, use the [model environment](METHODS.md#reproduce-the-model-runs), then run the following in the activated virtual environment. Each command uses the same pinned checkpoints as the pilot. The audit reruns 32 routes × 2 services × 4 orders for each model with a fresh prefix each time.

```bash
for model in smol qwen; do
  python -m gatecheck.timing infer "$model" --download
  python -m gatecheck.timing audit "$model"
done
python -m gatecheck.report --timing-models fresh/timing/models --output fresh/reports --site fresh/data.js
diff -u reports/timing/timing.tsv fresh/reports/timing/timing.tsv
```

To rerun both studies from fresh scores, also pass `--models fresh/models` after completing the pilot inference commands. Small numerical differences across processors can change close decisions. Preserve and report them.
