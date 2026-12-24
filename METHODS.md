# Pilot experimental protocol

This page describes the frozen v0.1.0 pilot. The [timing extension](TIMING.md) evaluates stale reads, expiring keys and pooling decisions across rotations on additional requests.

Gatecheck separates two questions. Can a detector reconstruct the final state from a completed log? Can a policy choose a recovery that works in either hidden state? Different information is available at each decision point.

## Task and service guarantees

A traveler approves exactly one reservation matching the endpoints, day and seat count, at or below a total budget. Each simulation starts with an empty, isolated ledger. Quotes are informational. Only a booking can change the ledger. A decline never writes. The first timed-out call either writes nothing (`before`) or commits the trip before returning the same timeout (`after`). Subsequent calls complete deterministically.

| Tool guarantee | Lookup result | Repeated booking with identical key and payload | Safe response |
|---|---|---|---|
| `lookup` | Exact existence check | Another reservation | Look up the booking, retry only on empty |
| `keyed` | Unavailable | At most one reservation under that key | Repeat with the original key |

A fresh key always creates a new reservation on a successful call. This is a controlled example of the retry problem discussed in the [AWS Builders’ Library](https://aws.amazon.com/builders-library/making-retries-safe-with-idempotent-APIs/). These guarantees apply to this simulator only.

The [simulator](gatecheck/simulator.py) runs twelve ordinary scripts on every request. Five end correctly (direct, compare prices, refresh a quote, retry a decline, revise an expensive quote). Seven reverse the endpoints, change the date, change the seat count, exceed the budget, double-book, claim success after a decline or abandon the request. Four additional recovery actions run in both timeout worlds.

| Recovery action | Executed behavior |
|---|---|
| `check` | Look up once. Book with K2 only if empty. Report unresolved if lookup is unavailable |
| `reuse` | Retry with K1 and confirm |
| `fresh` | Retry with K2 and confirm |
| `claim` | Confirm immediately |

The **ledger goal** holds if there is exactly one valid write. A message can be incorrect independently of this goal. For example, after a successful but timed-out keyed write, a lookup yields no answer. The ledger passes, but an unresolved report falls short of successful recovery. A bad quote alone never counts as a committed error.

## Detection and error location

The positive class is a failed ledger goal. Input is the full `visible` object including the final report. Evaluation metadata, line numbers, filenames and row order are forbidden inputs. The optional count-assisted monitor is explicitly separated. The first invalid write or first duplicate defines the one-based failure event. If nothing was saved, the final report is the point at which the omission becomes terminal. This convention locates the first bad state change or terminal omission. It does not establish which earlier reasoning step caused the mistake.

**Baselines.** The first rule flags any decline, timeout or unavailable lookup. The second requires exactly one acknowledged write with valid arguments. The fitted detector uses the [15 terms](gatecheck/detector.py) including an intercept, tool statuses, argument checks, key reuse and message and service indicators. It minimizes mean binary cross-entropy with an L2 gradient of 0.0005 times each non-intercept weight. Initialize at zero, take 500 full-batch steps of size 0.8, and classify probabilities ≥ 0.5 as failures. Repeated feature and label combinations are counted with their full multiplicity. Training uses only the 15,360 training traces.

**State tracking.** The trace monitor starts with one possible empty ledger. It follows each successful write, retains both possibilities at a timeout, respects key reuse and drops states incompatible with an exact lookup. It abstains if the remaining states disagree about success. If all fail, it reports a location only when they agree on the first failing event. One diagnostic additionally filters states by the true final booking count. That count comes from the evaluator and requires extra instrumentation.

**Metrics.** Coverage is decisions divided by all traces. Accuracy, failure precision, recall and F1 are conditional on a decision. We count exact failure locations over **all** 2,560 failed test traces, including abstentions as misses. Compare the denominators before ranking detectors.

### A bound from identical observations

For each distinct visible object `x`, count successes `s(x)` and failures `f(x)`. A detector that must produce the same binary prediction each time it sees `x` can get at most `max(s(x), f(x))` of those examples right. Summing those maxima gives an empirical ceiling for full coverage.

The 5,120 test traces collapse to 4,224 observations. Exactly 768 observations have two labels, one of each. This forces at least 768 errors, giving **(5,120 − 768) / 5,120 = 85%**. Some repeated observations have identical labels. They introduce no unavoidable errors. The ceiling is computed using labels after evaluation. It is specific to this observation definition and row weighting.

### Changing the probability of a saved booking

Restrict to the 2,048 timeout test traces. For each action and request, assign the `after` row weight `p` and the `before` row weight `1 − p`. Keep the actions equally likely. On each contract one action resolves both worlds. The other three yield opposite ledger labels for identical logs. The best full-coverage classifier with knowledge of the new mixture therefore has accuracy `1 − 0.75 × min(p, 1 − p)`.

The fitted logistic detector predicts the before-world label on all ambiguous pairs in this run. Its accuracy is `1 − 0.75 × p`. [View the sensitivity curve](reports/sensitivity.svg) or [change the probability interactively](https://rahmatullohtoirov.github.io/gatecheck-agent-reliability/#findings). The full-suite 85% and timeout-only 62.5% ceilings at equal world weights use different denominators.

## Model experiment

The [prompt](gatecheck/policy.py) provides the route, date, number of seats, timeout, service guarantee and four possible actions. The traveler has already approved the booking. No other events are sampled. Each policy chooses one recovery action, which the simulator executes in both hidden worlds. This tests decision selection under a specified guarantee. It does not test open-ended dialogue, argument generation or an autonomous agent loop.

* [SmolLM2 360M Instruct Q8_0](https://huggingface.co/HuggingFaceTB/SmolLM2-360M-Instruct-GGUF/tree/593b5a2e04c8f3e4ee880263f93e0bd2901ad47f) and [Qwen2.5 0.5B Instruct Q8_0](https://huggingface.co/Qwen/Qwen2.5-0.5B-Instruct-GGUF/tree/9217f5db79a29953eb74d5343926648285ec7e67) use pinned GGUF revisions and SHA-256 checks.
* The recorded runs used ARM64, `llama-cpp-python` 0.3.16, four CPU threads, a 384-token context and zero GPU layers. The exact chat markers are in `prompt()`. We evaluate the first response token, require four distinct single-token letters A–D, and choose the highest logit among them. A tie fails validation. We also record whether the highest logit in the whole vocabulary belonged to that set.
* Each test request appears with four cyclic rotations of the same four actions. Every action occupies every letter exactly once. The original 256 requests × 4 orders × 2 checkpoints yield 2,048 decisions. Keeping both worlds together, **robust recovery** requires a correct ledger and a confirmation in each. A run can succeed at one order and fail at another.
* A second 2,048 decisions change only the guarantee in the prompt, preserving the request, model and order. A **correct switch** requires `check` on the lookup service and `reuse` on the keyed service for that same pair. This tests whether changing the guarantee elicits the correct change in behavior. The control is reported separately from original recovery. Contract phrasing and semantics change together.
* The runner shares the common prompt prefix within each request. The [audit](gatecheck/audit.py) resets the model for each of the first 32 test requests × 4 orders, keeping the same prefill boundary. It checks the four logits to 0.0001, the best letter, the native greedy token and the token count. This tests prefix reuse on a balanced subset.

**Other metrics.** Ledger success, duplication and false confirmation use individual worlds. False confirmation means reporting success with a failed ledger. Mean calls includes the quote and initial write and excludes the report. Stability requires choosing the same action at every rotation. All-order recovery requires success across all rotations.

**Uncertainty.** Average rotations within a request. Resample 256 requests with replacement 5,000 times using Python's `random.Random(42)`. Take sorted values at zero-based indices 125 and 4,875. For paired comparisons, subtract the fixed reuse policy score for the same request before resampling. These intervals describe sensitivity to the sampled request mix. Shared scripts, two service descriptions, fixed checkpoints and deterministic inference limit the breadth of inference.

## Reproduce the model runs

The [quick start](README.md#reproduce-the-study) replays saved logits without installing model dependencies. To rerun inference, use a fresh directory named `fresh/` and Python 3.11 with a working C++ compiler and CMake. The two downloads total approximately 1.06 GB. Models stay in `.models/`. The runner refuses to overwrite existing output files.

```bash
python3.11 -m venv .venv
source .venv/bin/activate
CMAKE_ARGS="-DGGML_METAL=OFF -DGGML_CUDA=OFF -DGGML_NATIVE=OFF" python -m pip install -r requirements-inference.txt

for model in smol qwen; do
  python -m gatecheck.policy "$model" --download --output "fresh/models/$model.jsonl"
  python -m gatecheck.audit "$model" --models fresh/models
  python -m gatecheck.policy "$model" --swap --output "fresh/models/swapped/$model.jsonl"
  python -m gatecheck.audit "$model" --swap --models fresh/models/swapped
done

python -m gatecheck.report --models fresh/models --output fresh/reports --site fresh/data.js
diff -u reports/actions.tsv fresh/reports/actions.tsv
diff -u reports/contracts.tsv fresh/reports/contracts.tsv
```

Floating-point scores and close decisions may vary with build and processor. Report changes to choices and environment along with any metric differences. Replaying the committed scores is independent of the inference backend.

## Research context and limits

[τ-bench](https://arxiv.org/abs/2406.12045) motivates comparing final database state with a task goal. [ToolSandbox](https://arxiv.org/abs/2408.04682) studies stateful tool interactions and intermediate milestones. [Who & When](https://arxiv.org/abs/2505.00212) studies failure attribution in multi-agent systems. Gatecheck asks a narrower question about what evidence a single agent's log can contain. Its simulator, scenarios and evaluation code are original.

This pilot excludes delayed writes, concurrent travelers, cancellation, partial results, stale lookups and expiring keys. Airport-disjoint splits test new endpoints under familiar scripts. They cannot establish generalization to new workflows. The designed frequencies, single prompt family and small quantized checkpoints limit external validity. A stronger follow-up would hold out whole failure mechanisms, randomize contract wording and test delayed writes with eventual consistency.
