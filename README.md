# VeriSQL

VeriSQL translates MySQL queries to PostgreSQL, runs both versions on the same data and compares the rows.

## A difference of 0.01

[Query q069](reports/full/48496276862/details.jsonl#L207) rounds the population standard deviation of each customer's order amounts.

```sql
SELECT customer_id, ROUND(STDDEV_POP(amount), 2)
FROM orders
GROUP BY customer_id
ORDER BY customer_id;
```

Both preliminary checks passed, so the model never saw this query. On four of the five evaluation datasets the translation also looked fine. On seed `307`, both databases returned four rows. For customer 3, MySQL returned **0.62** and PostgreSQL returned **0.63**.

A row count would have missed the difference. VeriSQL counts the query as a failure because it requires agreement on all five datasets.

To inspect the recorded mismatch from the repository root, all you need is Python.

```sh
python - <<'PY'
import json

with open("reports/full/48496276862/details.jsonl") as log:
    for line in log:
        row = json.loads(line)
        if row["id"] == "q069" and row["method"] == "hybrid":
            print(row["target_sql"])
            for check in row["checks"]:
                if not check["match"]:
                    print(check["seed"], check["error"])
PY
```

## When did a model call help?

[SQLGlot](https://github.com/tobymao/sqlglot) translates each query first. If it fails to translate, execute or match MySQL on either feedback dataset, the hybrid method gives [Qwen2.5-Coder 3B](https://github.com/QwenLM/Qwen2.5-Coder) the query, schema, candidate, relevant dialect notes and failure details. The recorded run allowed one repair attempt per query.

| Method | Ran on all five datasets | Matched on all five | Model calls |
| --- | ---: | ---: | ---: |
| SQLGlot | 84/100 | 67/100 | 0 |
| Qwen translating directly | 92/100 | 57/100 | 100 |
| SQLGlot with selective repair | 94/100 | 72/100 | 31 |

Five of the 31 repair attempts turned a failing translation into a full match. In [q14](reports/full/48496276862/details.jsonl#L40-L42), PostgreSQL rejected `TRUNCATE(amount, 0)`. The repair changed it to `TRUNC(amount, 0)`. Two other queries, [q069](reports/full/48496276862/details.jsonl#L207) and [q082](reports/full/48496276862/details.jsonl#L246), passed the feedback checks and never reached the model despite failing later.

The hybrid method used 69% fewer model calls. It still took about 555 seconds, including the extra database checks, compared with 457 for direct translation.

The [run summary](reports/full/48496276862/summary.csv) lists timing and token counts. To check one result, use the [per-query log](reports/full/48496276862/details.jsonl) and [run metadata](reports/full/48496276862/metadata.json). The [20-query pilot](reports/baseline.md) and the [latest full report](reports/LATEST.md) are separate runs.

## What counts as a match?

[The comparator](core.py) keeps duplicate rows and checks row order when the [test case](suite.json) requires it. It compares numbers exactly, keeps dates distinct from timestamps and treats `NULL` separately from zero. Failed translations stay in the denominator.

The suite has four development queries and 100 evaluation queries across eight categories. The evaluation combines 20 original cases with 80 AI-assisted cases. The two synthetic tables share fixed edge cases across seeds, including leap dates, missing amounts and a customer with no orders. Matching these examples cannot prove that two queries agree on every possible input.

## Run the benchmark

Use Python 3.11 and Docker Compose. Use disposable databases because [the runner](benchmark.py) drops and recreates `customers` and `orders` for each dataset.

```sh
python -m venv .venv
source .venv/bin/activate
python -m pip install -r requirements.txt
python -m pytest -q
docker compose up -d --wait
python benchmark.py --methods rule --out results/baseline
```

For all three methods, start [Ollama](https://ollama.com/library/qwen2.5-coder) locally on port 11434, then run

```sh
ollama pull qwen2.5-coder:3b
python benchmark.py --methods rule direct hybrid --out results/full
```

Use a fresh output directory for each run. When finished, `docker compose down -v` removes the benchmark containers and their volumes.

The [Actions workflow](.github/workflows/benchmark.yml) also offers `baseline` and `full`. Both consume runner time. A successful full run publishes its results to the repository.

This AI-assisted implementation draws on ideas from [CrackSQL](https://github.com/OpenDataBox/CrackSQL). The scores here come from VeriSQL’s own synthetic suite. For a separate benchmark, see [PARROT](https://github.com/OpenDataBox/PARROT).
