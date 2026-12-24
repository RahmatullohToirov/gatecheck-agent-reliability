"""Recompute an evenly stratified subset without reusing a previous prompt."""

import argparse
from contextlib import closing
from pathlib import Path

from .catalog import DATA, ROOT, lines, routes
from .policy import (
    MODELS,
    CONTEXT,
    THREADS,
    LETTERS,
    model_file,
    order,
    prompt,
    swap_contract,
)


def subset(requests):
    # The pilot alternates contracts. Timing runs evaluate both on these same routes.
    return [r for r in requests if r["split"] == "test"][:32]


def audit(
    name, path, folder, swap=False, *, items=None, template=prompt, ordering=order
):
    from llama_cpp import Llama
    from .analysis import choices

    if items is None:
        items = [
            swap_contract(r) if swap else r for r in routes() if r["split"] == "test"
        ]
    choices(name, items, folder, template=template, ordering=ordering)
    stream = lines(folder / f"{name}.jsonl")
    metadata = next(stream)
    table = {(d["route"], d["rotation"]): d for d in stream}
    count = 0
    worst = 0
    with closing(
        Llama(
            model_path=str(path),
            n_ctx=CONTEXT,
            n_batch=CONTEXT,
            n_threads=THREADS,
            n_threads_batch=THREADS,
            n_gpu_layers=0,
            offload_kqv=False,
            seed=42,
            verbose=False,
        )
    ) as model:
        tokens = [model.tokenize(c.encode(), add_bos=False) for c in LETTERS]
        if tokens != [[t] for t in metadata["letter_ids"]]:
            raise ValueError("Letter vocabulary changed")
        for r in subset(items):
            sequences = [
                model.tokenize(template(r, i).encode(), special=True, add_bos=False)
                for i in range(4)
            ]
            p = next(i for i, col in enumerate(zip(*sequences)) if len(set(col)) > 1)
            for i, seq in enumerate(sequences):
                row = table[r["route"], i]
                model.reset()
                model.eval(seq[:p])
                model.eval(seq[p:])
                observed = [
                    float(model._ctx.get_logits()[k]) for k in metadata["letter_ids"]
                ]
                delta = max(
                    abs(a - b) for a, b in zip(row["logits"], observed, strict=True)
                )
                if (
                    not delta <= 1e-4
                    or model.sample(temp=0.0, repeat_penalty=1.0) != row["top"]
                    or len(seq) != row["tokens"]
                    or observed.index(max(observed))
                    != row["logits"].index(max(row["logits"]))
                ):
                    raise ValueError(f"Cached scores changed on {r['route']} order {i}")
                count += 1
                worst = max(worst, delta)
    print(
        f"{name}: {count} prompts verified, maximum absolute logit difference {worst:.8g}"
    )


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("model", choices=MODELS)
    parser.add_argument("--weights", type=Path, default=ROOT / ".models")
    parser.add_argument("--models", type=Path, default=DATA / "models")
    parser.add_argument("--swap", action="store_true")
    args = parser.parse_args()
    audit(
        args.model,
        model_file(args.model, args.weights, False),
        args.models,
        swap=args.swap,
    )
