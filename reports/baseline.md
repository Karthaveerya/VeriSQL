# SQLGlot baseline — verified runs

Both independent rule-only runs evaluated 20 synthetic queries on five datasets each. Unit tests: 22/22. Execution accuracy: 16/20 (80%). Result consistency: 10/20 (50%). Of 16 executable queries, six returned nonmatching results under at least one seed. Four did not execute across all seeds. The result comparator is type-sensitive; discrepancies are not necessarily logical errors.

| Run | Runtime | Benchmark time |
|---|---:|---:|
| [48490348549](https://github.com/Karthaveerya/VeriSQL/actions/runs/48490348549) | 55 s | 3.87 s |
| [48490894044](https://github.com/Karthaveerya/VeriSQL/actions/runs/48490894044) | 65 s | 4.15 s |

No LLM calls in either run. No PARROT evaluation.
