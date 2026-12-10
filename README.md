# VeriSQL

AI-assisted MySQL → PostgreSQL migration, execution-guided repair and differential validation. This is an AI-assisted starter implementation inspired by [CrackSQL](https://github.com/OpenDataBox/CrackSQL), not a reproduction of its reported results. No API keys or paid LLM services are used.

## Run in GitHub Actions
1. For this private repository check your included Actions minutes/storage and set a spending budget that stops usage at $0 before running. Standard hosted runners in public repositories are free, but do not make a repository public without reviewing it.
2. Open **Actions → VeriSQL benchmark → Run workflow**. The default `full` runs all three methods; select `baseline` only for a small rule-only run. A one-time push marker initiates the requested full experiment. Subsequent ordinary commits do not trigger it. Ubuntu runner launches disposable MySQL, PostgreSQL and, for full runs, Ollama with Qwen2.5-Coder 3B. No local downloads or credentials needed.
3. Read the job summary and download the results artifact (retained 3 days). Only complete runs with metadata and the expected query counts are reportable. A failed/timeout run is not a completed evaluation.

## Experiment
- Rule: SQLGlot MySQL-to-Postgres transpilation.
- Direct: Qwen2.5-Coder:3b via Ollama, using source SQL and schema.
- Hybrid: SQLGlot, execution comparison on two feedback seeds, lexical retrieval of dialect notes and at most one LLM repair call per failing query. Direct and hybrid are a system comparison, not an equal-compute ablation.
- 104 synthetic queries (4 development, 100 evaluation; 20 original diagnostic cases plus 80 AI-assisted curated cases across eight SQL categories), two tables, five distinct held-out fixture seeds; generated data contain NULLs, duplicate values, leap dates, negative and zero amounts, mixed-case text and unmatched join rows. Fixed edge rows recur; the seeds differ, not a blinded public benchmark. Schema constraints are checked before execution.
- Metric: query-level result consistency = queries matching source results across all five evaluation seeds / all 100 evaluation queries. Execution accuracy = queries executable across all five seeds / all 100. Failed translations remain in denominator. Unordered results are multisets; ordered queries compare sequences. Numeric comparison is exact; date and timestamp types differ. This is empirical testing, not a proof of equivalence.
- Artifacts: summary.csv, details.jsonl with SQL, feedback and per-seed results, metadata.json including model, benchmark hash, database and software versions, seeds. Model calls and token counts are included.

## Results
The original 20-query benchmark completed December 10, 2026: SQLGlot 10/20 consistent, direct LLM 8/20, hybrid 12/20; model calls 0, 20, 10 respectively. [Archived measured report](reports/full/48491859803/README.md). The expanded 100-query synthetic suite retains the original queries and adds 80 distinct cases; expanded results are pending until a successful verified run. [Latest completed report](reports/LATEST.md) may still describe the 20-query suite. The comparison is at query level (all five held-out datasets must match), with two separate feedback seeds. Model call counts are not equivalent to token counts or elapsed time. These are synthetic cases on two tables, not a recognized public benchmark or proof of equivalence. The extension is AI-assisted; review the implementation and results before representing personal contributions.

## Local optional
Python 3.11, Docker Compose, `pip install -r requirements.txt`. Run `python -m pytest -q`, `docker compose up -d --wait`, then `python benchmark.py --methods rule --out results/baseline`. For full run, start Ollama on localhost:11434 and pull qwen2.5-coder:3b, then `python benchmark.py --methods rule direct hybrid --out results/full`. Use disposable databases only. `docker compose down -v` cleans up.

## References
- [CrackSQL](https://github.com/OpenDataBox/CrackSQL)
- [PARROT](https://github.com/OpenDataBox/PARROT)
- [SQLGlot](https://github.com/tobymao/sqlglot)
- [Qwen2.5-Coder](https://github.com/QwenLM/Qwen2.5-Coder)
- [Ollama](https://ollama.com/library/qwen2.5-coder)
