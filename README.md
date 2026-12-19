# VeriSQL

VeriSQL translates MySQL queries to PostgreSQL and checks whether both databases return the same results. It starts with SQLGlot and asks a local language model to repair translations only when a comparison on feedback data fails.

## Results

On 100 synthetic queries, the hybrid pipeline matched the MySQL output on all five held-out datasets for **72 queries**. It used **31 model calls**, 69% fewer than direct LLM translation.

| Method | Executable on all five datasets | Matched on all five | Model calls |
| --- | ---: | ---: | ---: |
| SQLGlot | 84/100 | 67/100 | 0 |
| Direct Qwen2.5-Coder 3B | 92/100 | 57/100 | 100 |
| SQLGlot with selective repair | 94/100 | 72/100 | 31 |

[Full run and raw data](reports/full/48496276862/README.md) · [Latest report](reports/LATEST.md) · [Earlier 20-query pilot](reports/full/48491859803/README.md)

The fixtures use two tables and share fixed edge cases across seeds. Matching outputs on these inputs cannot prove semantic equivalence. Call counts measure requests only. Token usage and execution time can differ per request.

## Reproduce the benchmark

In GitHub Actions, select **VeriSQL benchmark → Run workflow**. Choose `baseline` for SQLGlot alone or `full` for all three methods. The workflow starts disposable databases and uses Ollama for local inference in full mode. No paid model API is required. Check your Actions budget before running. Download the results artifact after the run finishes.

### Local setup

Use Python 3.11 and Docker Compose with disposable databases. The sample credentials are for local testing only.

```bash
pip install -r requirements.txt
python -m pytest -q
docker compose up -d --wait
python benchmark.py --methods rule --out results/baseline
```

For a full comparison, start Ollama on localhost port 11434 and run

```bash
ollama pull qwen2.5-coder:3b
python benchmark.py --methods rule direct hybrid --out results/full
```

After saving results, use `docker compose down -v` to remove the benchmark containers and their volumes.

## Experiment
- Rule: SQLGlot MySQL-to-Postgres transpilation.
- Direct: Qwen2.5-Coder:3b via Ollama, using source SQL and schema.
- Hybrid: SQLGlot, execution comparison on two feedback seeds, lexical retrieval of dialect notes and at most one LLM repair call per failing query. Direct and hybrid are a system comparison, not an equal-compute ablation.
- 104 synthetic queries (4 development, 100 evaluation; 20 original diagnostic cases plus 80 AI-assisted curated cases across eight SQL categories), two tables, five distinct held-out fixture seeds; generated data contain NULLs, duplicate values, leap dates, negative and zero amounts, mixed-case text and unmatched join rows. Fixed edge rows recur; the seeds differ, not a blinded public benchmark. Schema constraints are checked before execution.
- Metric: query-level result consistency = queries matching source results across all five evaluation seeds / all 100 evaluation queries. Execution accuracy = queries executable across all five seeds / all 100. Failed translations remain in denominator. Unordered results are multisets; ordered queries compare sequences. Numeric comparison is exact; date and timestamp types differ. This is empirical testing, not a proof of equivalence.
- Artifacts: summary.csv, details.jsonl with SQL, feedback and per-seed results, metadata.json including model, benchmark hash, database and software versions, seeds. Model calls and token counts are included.

## Project background

This AI-assisted implementation draws on ideas from CrackSQL. The results above come from this repository's synthetic suite and are independent of published benchmark scores.

## References
- [CrackSQL](https://github.com/OpenDataBox/CrackSQL)
- [PARROT](https://github.com/OpenDataBox/PARROT)
- [SQLGlot](https://github.com/tobymao/sqlglot)
- [Qwen2.5-Coder](https://github.com/QwenLM/Qwen2.5-Coder)
- [Ollama](https://ollama.com/library/qwen2.5-coder)
