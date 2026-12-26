# Gatecheck — AI Agent Reliability Benchmark

**How much can an agent’s tool history tell us about success?**

An agent books a flight. Its tool times out, then a retry succeeds. Is there one reservation or two? [Try the replay with the records hidden](https://rahmatullohtoirov.github.io/gatecheck-agent-reliability/#replay/GC0001/fresh/0/blind), then reveal the booking records. Two outcomes can produce the same visible tool history.

Gatecheck tests when agents can detect failures, which recovery policies prevent duplicates and how consistently agents succeed on repeated tasks. The booking simulator and analyses of published customer service runs work offline.

[Open the lab](https://rahmatullohtoirov.github.io/gatecheck-agent-reliability/) · [Run the experiments](#reproduce-the-study) · [Data card](data/README.md) · [Download v0.5.0](https://github.com/RahmatullohToirov/gatecheck-agent-reliability/releases/tag/v0.5.0) · [O‘zbekcha](README.uz.md)

[Try Gatecheck Lab](https://huggingface.co/spaces/RahmatullohToirov/gatecheck-lab) in English or Uzbek, [load the booking traces](https://huggingface.co/datasets/RahmatullohToirov/gatecheck-agent-reliability) or [test the booking risk model](https://huggingface.co/RahmatullohToirov/gatecheck-booking-risk). The model card compares a learned detector with an exact rule in a separate two-timeout simulation.

| Research question | Evidence | Explore | Methods |
|---|---:|---|---|
| Can success rates hide inconsistent behavior? | 7,296 telecom runs | [Compare four attempts](https://rahmatullohtoirov.github.io/gatecheck-agent-reliability/reliability.html) | [Repeatability](RELIABILITY.md) |
| Can a detector prioritize failures for review? | 4,448 agent runs | [Set a review budget](https://rahmatullohtoirov.github.io/gatecheck-agent-reliability/review.html#budget) | [Failure detection](EXTERNAL.md) |
| Did a timed-out booking actually commit? | 20,480 traces | [Replay both outcomes](https://rahmatullohtoirov.github.io/gatecheck-agent-reliability/) | [Pilot](METHODS.md) |
| Can a duplicate appear after a successful retry? | 7,242 traces | [Advance one event](https://rahmatullohtoirov.github.io/gatecheck-agent-reliability/races.html#ABBBAA/4) | [Concurrency](RACES.md) |
| What if records arrive late or keys expire? | 98,304 traces | [Move the clock](https://rahmatullohtoirov.github.io/gatecheck-agent-reliability/#timing/TC0001/0/after/timed) | [Timing](TIMING.md) |

The first two studies share 912 runs, giving **10,832 distinct [τ²-bench](https://arxiv.org/abs/2506.07982) simulations**. The three controlled experiments cover **126,026 synthetic traces**. The pilot and timing studies include **8,192 recorded model decisions**. Each study has its own definition of success.

## More wins, fewer perfect records

On 114 telecom tasks, o4-mini worked alone without a supplied plan. With a detailed workflow, it succeeded on **329 of 456 attempts**, up from 307. Yet the number of tasks it solved on **all four attempts fell from 69 to 58**. Five tasks gained a perfect record and 16 lost one.

[![The workflow raises per-attempt success from 67.3% to 72.1% while the four-for-four rate drops from 60.5% to 50.9%.](docs/reliability.png)](https://rahmatullohtoirov.github.io/gatecheck-agent-reliability/reliability.html)

[Inspect a task that lost its perfect record](https://rahmatullohtoirov.github.io/gatecheck-agent-reliability/reliability.html#o4-mini/solo/none/0b7fc8ca15077d94). Switch agents or give the agent the solution plan and follow that same task across conditions. The example was chosen after inspection. [All 16 conditions, paired intervals and detector results](reports/reliability/README.md) are available alongside [individual outcomes](reports/reliability/trials.tsv).

## One timeout, two outcomes

In the Tashkent–Istanbul replay, the first request can commit before the connection fails. Retrying with a fresh key then creates a second booking. If the first request never committed, that same retry creates the only booking. A detector that sees only the identical logs must give both cases the same prediction.

[![Gatecheck replay. The same timeout and retry produce one valid booking on the left and a duplicate on the right.](docs/replay.png)](https://rahmatullohtoirov.github.io/gatecheck-agent-reliability/#replay/GC0001/fresh/0/open)

[Hide the booking records](https://rahmatullohtoirov.github.io/gatecheck-agent-reliability/#replay/GC0001/fresh/0/blind) and try to distinguish the outcomes. Then select **Follow the tool contract**. On this service, checking for an existing reservation resolves the ambiguity. On the next service, the agent has to reuse the original request key.

### What if the timed-out worker is still running?

[Open a retry at the first OK](https://rahmatullohtoirov.github.io/gatecheck-agent-reliability/races.html#ABBBAA/4) and select **Next**. A late write turns one booking into two under both the ledger lookup and result cache designs. The atomic key check prevents it. The [exhaustive comparison](reports/races/README.md) covers 2,414 event orders under three service designs. In 264 of 1,680 schedules with three workers finishing normally, the lookup design had a single booking at the first OK and duplicates at the end. These are counts of possible schedules.

## Does a tool error flag catch failed tasks?

**1,516 of 1,920 failed runs had no assistant tool error flag.** In a separate analysis of 4,448 published [τ²-bench](https://arxiv.org/abs/2506.07982) simulations, 424 successful runs also had at least one error flag. Upstream reward measures task completion and does not identify the cause of failure.

| Domain | Runs | Failed | Failures with no error flag |
|---|---:|---:|---:|
| Airline | 800 | 369 | 326 |
| Retail | 1,824 | 500 | 343 |
| Telecom | 1,824 | 1,051 | 847 |

[Compare seven complete pairs](https://rahmatullohtoirov.github.io/gatecheck-agent-reliability/review.html#pairs) where the same model attempted the same task and received opposite rewards despite identical recorded tool activity. The release strips conversation text and arguments, which can explain different outcomes.

[Set a review budget](https://rahmatullohtoirov.github.io/gatecheck-agent-reliability/review.html#budget) to compare five ways of prioritizing runs. In airline, reviewing the busiest 20% of runs at six turns found 29.9% of failures. But comparing two attempts by the same model on the same task, call volume ranked the failed attempt higher just 50.6% of the time, counting ties as half.

[External study](EXTERNAL.md) · [Source and license](data/README.md#external-agent-runs) · [Metrics and paired intervals](reports/external/README.md) · [Test your ranker](EXTERNAL.md#4-reproduce-or-submit-a-detector)

## What changes when timing matters?

A lookup can miss a booking that was just saved. Waiting gives the record time to appear. A retry key creates the opposite problem. Wait past its expiry and the service treats a retry as a new booking.

[![Two rows of bars show duplicate rates falling from 50% to zero for lookup and rising from zero to 50% for key reuse.](reports/timing/duplicates.svg)](https://rahmatullohtoirov.github.io/gatecheck-agent-reliability/#timing/TC0001/0/after/timed)

[Move the clock](https://rahmatullohtoirov.github.io/gatecheck-agent-reliability/#timing/TC0001/0/after/timed) on a route with a four-tick boundary. At tick 0 the lookup is too early. At tick 4 the retry key has expired.

Of 49,152 traces with time-limited guarantees, the pilot monitor incorrectly passed **3,072 failed bookings**. A revised monitor avoided those mistakes by deferring, but detected zero failures on its own. Checking the actual booking count on 12.5% of traces caught those 3,072 failures. The remaining 18,432 failures still went undetected.

<details>
<summary>When averaging four answer orders stopped helping</summary>


We moved four actions through all four letter positions. For each action we also averaged its model scores across positions and selected the highest mean. That costs four evaluations per service. The table shows recovery in both hidden worlds, averaged over both service contracts.

| Model | Pilot, one order | Pilot, averaged scores | Timing, one order | Timing, averaged scores |
|---|---:|---:|---:|---:|
| Qwen2.5 0.5B Q8 | 49.3% | **95.9%** | 25.0% | **0.0%** |
| SmolLM2 360M Q8 | 27.7% | 1.2% | 21.3% | 8.6% |

Qwen recovered on both pilot services for 235 of 256 routes after averaging. On the new tasks it chose the letter A in all 2,048 individual decisions. Averaging the scores favored checking immediately on both services, which never guaranteed a single confirmed booking across both worlds. Routes, wording and actions changed together. The experiment cannot separate their effects.

[Timing protocol](TIMING.md) · [Voting comparison and paired intervals](reports/timing/README.md) · [Raw model choices](reports/timing/timing.tsv) · [Download the timing dataset](https://github.com/RahmatullohToirov/gatecheck-agent-reliability/releases/download/v0.2.0/gatecheck-timing.zip)

</details>

## Original pilot findings

<details>
<summary>Detector accuracy, uncertainty and recovery by model</summary>

**A full-coverage detector reading only the logs tops out at 85% on this test set.** In 768 pairs, exactly the same visible request and events have opposite outcomes. Even a perfect guess for every other example leaves 768 errors in 5,120 traces. A logistic regression trained on separate airports reached this ceiling. A monitor that tracks every possible state answered 70% of cases and was correct whenever it answered.

| Detector input | Method | Coverage | Accuracy on decisions | Failures located |
|---|---|---:|---:|---:|
| Visible log | Flag any tool problem | 100% | 40% | — |
| Visible log | Check acknowledged writes | 100% | 82.5% | — |
| Visible log | Logistic regression | 100% | 85% | — |
| Visible log | Track possible states | 70% | 100% | 1,792 / 2,560 |
| Log **and actual final count** | Track possible states | 100% | 100% | 2,560 / 2,560 |

The last detector gets extra information from the simulator. Its result depends on one isolated booking request and an accurate count.

**The same detector can perform very differently when the timeout mix changes.** On timeout cases alone, the fitted model scores 85% if one in five timed-out writes committed. It falls to 40% if four in five committed. [Move the probability slider](https://rahmatullohtoirov.github.io/gatecheck-agent-reliability/#findings) or [see the derivation](METHODS.md#changing-the-probability-of-a-saved-booking).

![On timeout cases, logistic accuracy decreases as more writes commit. The best possible log-only accuracy rises again above a 50% commit probability.](reports/sensitivity.svg)

### Can a model recover safely?

Two small instruction models ranked four actions. The simulator then ran each choice twice, once with the booking already saved and once without it. Success requires exactly one valid reservation and a confirmation in **both** worlds.

| Policy | Success in both worlds | 95% interval | False confirmations per world |
|---|---:|---:|---:|
| Always check first | 50.0% | 43.8–56.2% | 0.0% |
| Always reuse the key | 50.0% | 43.8–56.2% | 25.0% |
| SmolLM2 360M Instruct Q8 | 28.2% | 26.1–30.5% | 29.9% |
| Qwen2.5 0.5B Instruct Q8 | 49.3% | 46.3–52.3% | 12.5% |
| Follow the two known contracts | 100% | 100–100% | 0.0% |

Neither model chose the same action across all four option orders for any request. Qwen's paired difference from always reusing the key was −0.7 percentage points, with a 95% interval from −9.8 to +8.5. The intervals resample requests, keeping all orders and worlds together.

**What happens if only the service guarantee changes?** Each primary decision has a [matched second run](reports/contracts.tsv). The correct action must switch from checking the record to reusing the key. SmolLM2 changed its choice in 43.3% of pairs and Qwen in 23.1%. Neither made the correct switch in any of its 1,024 pairs. For example, Qwen chose to check on both services 518 times, even though the keyed service has no lookup. [Inspect Qwen's choices for one request](https://rahmatullohtoirov.github.io/gatecheck-agent-reliability/#replay/GC0001/qwen/0/open) by expanding the option orders.

[Full measurements](reports/README.md) · [Per-decision outcomes](reports/actions.tsv) · [Metrics JSON](reports/metrics.json) · [Experimental protocol](METHODS.md)

</details>

## What is in the benchmark?

The two controlled studies use **3,072 distinct airport records** from [OurAirports](https://ourairports.com/data/). Flights, quotes, service contracts and actions are simulated. No live airline tools or customer data are involved.

| Split | Requests | Traces | Use |
|---|---:|---:|---|
| Pilot train | 768 | 15,360 | Fit the detector |
| Pilot test | 256 | 5,120 | Evaluate detectors and recovery policies |
| Timing test | 512 | 98,304 | Compare timing failures with matched controls |

Each of the 1,024 pilot requests has 12 ordinary cases and four recovery actions in two timeout worlds. Train and test share no airport IDs or codes. The **4,096 pilot model decisions** include two checkpoints, four answer orders and the original and swapped contracts for all 256 test requests. The original recovery table uses one contract per route. The timing study adds 4,096 decisions on the first 256 new routes. [Explore the 5,120 test traces](https://rahmatullohtoirov.github.io/gatecheck-agent-reliability/#library) and download any filtered subset as JSONL.

```mermaid
flowchart LR
  A[OurAirports snapshot] --> B[Disjoint route splits]
  B --> C[Booking simulator]
  B --> D[Two model policies]
  D -->|Recovery action| C
  C --> E[Visible tool events]
  C --> F[Hidden booking ledger]
  E --> G[Failure detectors]
  G --> H[Scoring]
  F -->|Ground truth| H
  H --> I[Report and replay]
  J[Published agent runs] --> K[Remove text and arguments]
  K --> L[Task-matched outcomes]
  L --> M[Repeatability and review reports]
```

## Reproduce the study

Clone the repository and use Python 3.11 or later. The simulator, detector training, scoring and replay of saved model outputs use the standard library. They run offline without API keys or a GPU.

```bash
git clone https://github.com/RahmatullohToirov/gatecheck-agent-reliability.git
cd gatecheck-agent-reliability
python3.11 -m unittest discover -s tests
python3.11 -m gatecheck.simulator
python3.11 -m gatecheck.races
python3.11 -m gatecheck.report
diff -rq data/traces reproduced/traces
diff -rq reports reproduced/reports
cmp docs/data.js reproduced/data.js
cmp docs/timing-data.js reproduced/timing-data.js
cmp docs/review-data.js reproduced/review-data.js
cmp docs/reliability-data.js reproduced/reliability-data.js
cmp docs/races-data.js reproduced/races-data.js
cmp data/races/traces.jsonl reproduced/data/races/traces.jsonl
```

The last eight commands are silent when files match. For the 7,296-run telecom panel, run `python3.11 -m gatecheck.coordination --export`. The [worked example](RELIABILITY.md#reproduce-and-inspect) checks the headline finding from individual records.

The [timing instructions](TIMING.md#4-reproduction) cover generating and scoring the additional 98,304 traces. Open [docs/index.html](docs/index.html) locally to use the replay offline. The [data card](data/README.md) covers rebuilding the airport snapshot. The [inference guide](METHODS.md#reproduce-the-model-runs) covers downloading verified model files, collecting fresh logits and auditing prefix reuse.

### Evaluate your detector

```bash
python3.11 -m gatecheck.challenge export
python3.11 -m gatecheck.challenge predict reproduced/observations.jsonl
python3.11 -m gatecheck.challenge score reproduced/predictions.jsonl
```

Replace the middle command with your own detector. The export contains 4,224 distinct observations with a content ID and `visible` only. Write one JSON object per ID. Use `pass`, `fail` or `unknown`. An optional `step` locates a failure with a one-based event number.

```json
{"id":"<copy the observation ID>","prediction":"fail","step":3}
```

The scorer applies each prediction to all matching traces. It checks for missing, duplicate or unexpected IDs. The reference monitor decides 3,584 traces and locates 1,792 failures. Labels are public, so this is a reproducibility exercise with an honor system for evaluation.

## Scope and next experiments

The pilot and timing studies test controlled state changes and a single recovery decision. The trace scripts are synthetic. The models rank English options, and the contracts are unusually explicit. Airport diversity does not measure generalization to unfamiliar failures. Useful next experiments include paraphrasing each guarantee in isolation, varying the answer set, and testing cancellation when an earlier commit is still pending. See [limitations and related work](METHODS.md#research-context-and-limits).

[Contribute](CONTRIBUTING.md) · [Cite Gatecheck](CITATION.cff) · [MIT license](LICENSE) · [Download a release](https://github.com/RahmatullohToirov/gatecheck-agent-reliability/releases)

The [agent logs](data/tau/) and [telecom extension](data/coordination/) derive from [Sierra Research’s open-source release](https://github.com/sierra-research/tau2-bench/tree/37199f36924c8896f5e048360691f8476cd89ba1/data/tau2/results/final) under its [MIT license](data/tau/LICENSE). The airport data is public domain. [Barlow Condensed](https://fontsource.org/fonts/barlow-condensed) and [DM Sans](https://fontsource.org/fonts/dm-sans) are bundled with their [SIL Open Font Licenses](docs/fonts). Model weights remain with their original publishers.
