# Full benchmark results

Run: https://github.com/Karthaveerya/VeriSQL/actions/runs/48496276862

Synthetic benchmark, 100 evaluation queries, five datasets per query. These are measured results, not published CrackSQL figures.

| Method | Executable | Consistent | Consistency | Model calls |
|---|---:|---:|---:|---:|
| rule | 84/100 | 67/100 | 67.0% | 0 |
| direct | 92/100 | 57/100 | 57.0% | 100 |
| hybrid | 94/100 | 72/100 | 72.0% | 31 |

Empirical agreement is not proof of equivalence. See metadata and per-query logs for limitations and reproducibility.

[Raw data and metadata](full/48496276862/README.md)
