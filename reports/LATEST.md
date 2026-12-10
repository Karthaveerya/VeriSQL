# Full benchmark results

Run: https://github.com/Karthaveerya/VeriSQL/actions/runs/48491859803

Synthetic benchmark, 20 evaluation queries, five datasets per query. These are measured results, not published CrackSQL figures.

| Method | Executable | Consistent | Consistency | Model calls |
|---|---:|---:|---:|---:|
| rule | 16/20 | 10/20 | 50.0% | 0 |
| direct | 17/20 | 8/20 | 40.0% | 20 |
| hybrid | 18/20 | 12/20 | 60.0% | 10 |

Empirical agreement is not proof of equivalence. See metadata and per-query logs for limitations and reproducibility.

[Raw data and metadata](full/48491859803/README.md)
