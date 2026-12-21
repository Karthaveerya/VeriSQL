# SQLGlot on the first 20 queries

Six translations ran on all five datasets and still disagreed with MySQL at least once. This was the useful finding from the pilot. Checking only for execution errors would have counted those six as successes.

| Outcome in each run | Queries |
| --- | ---: |
| Matched MySQL on every dataset | 10 |
| Ran on every dataset but disagreed at least once | 6 |
| Failed to run on one or more datasets | 4 |

That puts the execution rate at 16/20 (80%) and the match rate at 10/20 (50%). The [comparator](../core.py) distinguishes dates from timestamps, for example. A mismatch merits a look at the values and their types before diagnosing a translation bug.

## Repeat runs

Both runs used SQLGlot alone and passed the 22 unit tests. The benchmark time covers just the query evaluation. The workflow duration includes setup and cleanup.

| GitHub Actions run | Workflow duration | Benchmark time |
| --- | ---: | ---: |
| [48490348549](https://github.com/Karthaveerya/VeriSQL/actions/runs/48490348549) | 55 s | 3.87 s |
| [48490894044](https://github.com/Karthaveerya/VeriSQL/actions/runs/48490894044) | 65 s | 4.15 s |

The [three-method pilot](full/48491859803/README.md) adds direct translation and selective repair to the same 20-query comparison. The [larger run](full/48496276862/README.md) uses 100 evaluation queries. Both suites use synthetic data. Neither run evaluates PARROT.
