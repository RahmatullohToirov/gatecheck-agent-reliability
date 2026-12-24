# Can a second booking appear after a successful reply?

[Replay the schedules](https://rahmatullohtoirov.github.io/gatecheck-agent-reliability/races.html) · [Protocol](../../RACES.md) · [Trace JSONL](../../data/races/traces.jsonl) · [Counts](counts.tsv)

A is the original timed-out worker. B and optional C are retries. Every row enumerates all legal event orders for that worker count and stopping point. The last three columns count schedules. A triple also counts as a duplicate.

| Workers | A stops | Service | Orders | Final duplicates | Visible at first OK with count audit | Missed at first OK | Triples |
|---:|---|---|---:|---:|---:|---:|---:|
| 2 | after_read | atomic | 4 | 0 | 0 | 0 | 0 |
| 2 | after_read | cache | 4 | 0 | 0 | 0 | 0 |
| 2 | after_read | lookup | 4 | 0 | 0 | 0 | 0 |
| 2 | after_write | atomic | 10 | 0 | 0 | 0 | 0 |
| 2 | after_write | cache | 10 | 9 | 6 | 3 | 0 |
| 2 | after_write | lookup | 10 | 6 | 4 | 2 | 0 |
| 2 | finished | atomic | 20 | 0 | 0 | 0 | 0 |
| 2 | finished | cache | 20 | 18 | 15 | 3 | 0 |
| 2 | finished | lookup | 20 | 12 | 10 | 2 | 0 |
| 3 | after_read | atomic | 140 | 0 | 0 | 0 | 0 |
| 3 | after_read | cache | 140 | 126 | 84 | 42 | 0 |
| 3 | after_read | lookup | 140 | 84 | 56 | 28 | 0 |
| 3 | after_write | atomic | 560 | 0 | 0 | 0 | 0 |
| 3 | after_write | cache | 560 | 540 | 408 | 132 | 432 |
| 3 | after_write | lookup | 560 | 420 | 296 | 124 | 180 |
| 3 | finished | atomic | 1680 | 0 | 0 | 0 | 0 |
| 3 | finished | cache | 1680 | 1620 | 1350 | 270 | 1296 |
| 3 | finished | lookup | 1680 | 1260 | 996 | 264 | 540 |

The schedule counts describe this finite simulator. No probability model for real request timing is assumed.
