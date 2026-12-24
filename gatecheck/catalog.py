"""Build the benchmark's immutable airport projection and disjoint route splits."""

import argparse
import csv
import hashlib
import json
import re
import urllib.request
from collections import Counter
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
DATA = ROOT / "data"
SOURCE = "https://raw.githubusercontent.com/davidmegginson/ourairports-data/43299cf4f504f743eca25bf0ba21758eea37ff1c/airports.csv"
SHA = "7826a6680bbd1b8a5199cf62df5fd5d6a7c3debac5d10cb7ee7c49d7d19cd73d"
FIELDS = ["id", "iata_code", "name", "municipality", "iso_country", "continent"]
COUNT = 1024


def digest(value):
    return hashlib.sha256(value.encode()).hexdigest()


def dump(rows, path):
    path.parent.mkdir(parents=True, exist_ok=True)
    with path.open("w", encoding="utf-8") as out:
        for row in rows:
            out.write(json.dumps(row, ensure_ascii=False, separators=(",", ":")) + "\n")


def lines(path):
    with path.open(encoding="utf-8") as src:
        for line in src:
            yield json.loads(line)


def project(source, count=COUNT):
    if hashlib.sha256(source.read_bytes()).hexdigest() != SHA:
        raise ValueError("Source snapshot checksum mismatch")
    with source.open(encoding="utf-8", newline="") as src:
        eligible = [
            {k: row[k] for k in FIELDS}
            for row in csv.DictReader(src)
            if row["scheduled_service"] == "yes"
            and row["type"] in ("large_airport", "medium_airport")
            and re.fullmatch("[A-Z]{3}", row["iata_code"])
            and all(row[k].strip() for k in FIELDS)
        ]
    counts = Counter(a["iata_code"] for a in eligible)
    unique = [a for a in eligible if counts[a["iata_code"]] == 1]
    # Keep a recognizable local example in the test set. All others have fixed hash order.
    example = ("TAS", "IST")

    def rank(a):
        code = a["iata_code"]
        if code in example:
            return (example.index(code), "")
        return (2, digest("gatecheck-v1/" + a["id"]))

    subset = sorted(unique, key=rank)[: count * 2]
    if len(subset) != 2 * count or tuple(a["iata_code"] for a in subset[:2]) != example:
        raise ValueError("Snapshot lacks required coverage")
    return subset


def requests(airports, count=COUNT):
    if len(airports) != 2 * count or any(
        len({r[k] for r in airports}) != 2 * count for k in ("id", "iata_code")
    ):
        raise ValueError(f"Expected {2 * count:,} distinct airport IDs and IATA codes")
    for i in range(count):
        a, b = airports[2 * i : 2 * i + 2]
        seed = int(digest(a["id"] + "/" + b["id"])[:12], 16)
        yield dict(
            route=f"GC{i + 1:04d}",
            split="test" if i % 4 == 0 else "train",
            origin=a["iata_code"],
            destination=b["iata_code"],
            day=f"2030-{seed % 12 + 1:02d}-{seed // 12 % 28 + 1:02d}",
            seats=1 + (seed // 336) % 4,
            budget=90 + (seed // 1344) % 381,
            backend="lookup" if (i // 4 + i % 4) % 2 == 0 else "keyed",
        )


def airports(folder=DATA):
    with (folder / "airports.csv").open(encoding="utf-8", newline="") as src:
        return list(csv.DictReader(src))


def routes(folder=DATA):
    items = list(lines(folder / "requests.jsonl"))
    if items != list(requests(airports(folder))):
        raise ValueError("Requests differ from the catalog projection")
    return items


def build(source, folder):
    subset = project(source)
    save_catalog(subset, requests(subset), folder)


def save_catalog(subset, items, folder):
    folder.mkdir(parents=True, exist_ok=True)
    with (folder / "airports.csv").open("w", encoding="utf-8", newline="") as out:
        writer = csv.DictWriter(out, FIELDS, lineterminator="\n")
        writer.writeheader()
        writer.writerows(subset)
    dump(items, folder / "requests.jsonl")


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--source", type=Path, default=ROOT / ".sources/airports.csv")
    parser.add_argument("--download", action="store_true")
    parser.add_argument("--output", type=Path, default=ROOT / "reproduced/catalog")
    args = parser.parse_args()
    if args.download:
        args.source.parent.mkdir(exist_ok=True, parents=True)
        with urllib.request.urlopen(SOURCE, timeout=90) as response:
            payload = response.read()
        if hashlib.sha256(payload).hexdigest() != SHA:
            raise ValueError("Unexpected download")
        args.source.write_bytes(payload)
    build(args.source, args.output)
