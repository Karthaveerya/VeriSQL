import argparse, csv, hashlib, json, platform, time, urllib.request
from pathlib import Path
from contextlib import contextmanager
from importlib.metadata import version

from core import DDL, SCHEMA, fixture, equivalent, retrieve

ROOT = Path(__file__).resolve().parent

# Only TUNE failures can enter a repair prompt. TEST is reserved for scoring.
TUNE = (11, 29)
TEST = (101, 203, 307, 409, 503)


@contextmanager
def connections():
    import pymysql, psycopg

    my = pymysql.connect(
        host='127.0.0.1',
        port=13306,
        user='verisql',
        password='localbench',
        database='verisql',
        connect_timeout=10,
        read_timeout=15,
        write_timeout=15,
        autocommit=True,
    )
    try:
        pg = psycopg.connect(
            host='127.0.0.1',
            port=15432,
            user='verisql',
            password='localbench',
            dbname='verisql',
            connect_timeout=10,
            autocommit=True,
        )
        try:
            with pg.cursor() as c:
                c.execute("SET statement_timeout='5s'")
            with my.cursor() as c:
                c.execute('SET SESSION MAX_EXECUTION_TIME=5000')
            yield my, pg
        finally:
            pg.close()
    finally:
        my.close()


def load(conn, seed):
    customers, orders = fixture(seed)
    with conn.cursor() as c:
        c.execute('DROP TABLE IF EXISTS orders')
        c.execute('DROP TABLE IF EXISTS customers')
        for stmt in DDL:
            c.execute(stmt)
        c.executemany('INSERT INTO customers VALUES (%s,%s,%s)', customers)
        c.executemany('INSERT INTO orders VALUES (%s,%s,%s,%s,%s,%s)', orders)


def query(conn, sql, dialect):
    import sqlglot
    from sqlglot import exp

    nodes = sqlglot.parse(sql, read=dialect)
    if len(nodes) != 1 or not isinstance(nodes[0], exp.Query):
        raise ValueError('Only single read queries allowed')
    if any(
        nodes[0].find(kind)
        for kind in (
            exp.Insert, exp.Update, exp.Delete, exp.Create, exp.Drop, exp.Command, exp.Into
        )
    ):
        raise ValueError('Unsafe query')

    with conn.cursor() as c:
        c.execute('START TRANSACTION READ ONLY')
        try:
            c.execute(sql)
            # Read one extra row so the cap cannot silently truncate a comparison.
            rows = c.fetchmany(10001)
            if len(rows) > 10000:
                raise ValueError('row limit exceeded')
            return rows
        finally:
            c.execute('ROLLBACK')


def rule(sql):
    import sqlglot
    from sqlglot import ErrorLevel

    return sqlglot.transpile(
        sql, read='mysql', write='postgres', unsupported_level=ErrorLevel.RAISE
    )[0]


def ollama(path, payload=None):
    data = json.dumps(payload).encode() if payload is not None else None
    req = urllib.request.Request(
        'http://127.0.0.1:11434/api/' + path,
        data=data,
        headers={'Content-Type': 'application/json'},
    )
    with urllib.request.urlopen(req, timeout=180) as response:
        return json.load(response)


class Model:
    def __init__(self, name):
        self.name = name
        self.calls = 0
        self.tokens = 0
        self.server = ollama('version')
        self.tags = ollama('tags')
        self.digest = next(
            (x.get('digest') for x in self.tags['models'] if x['name'] == name),
            None,
        )
        if not self.digest:
            raise RuntimeError('Requested model not installed')

    def ask(self, sql, candidate=None, feedback=None):
        prompt = (
            'Translate this MySQL SELECT to PostgreSQL 16. Preserve values, types, '
            'duplicates, NULL behavior and explicit order. Return only one SELECT SQL '
            f'statement. Schema: {SCHEMA}\nSource SQL: {sql}'
        )
        if candidate is not None:
            prompt += (
                f'\nCandidate: {candidate}'
                f'\nRelevant dialect notes: {retrieve(sql)}'
                f'\nValidation feedback: {feedback}'
            )

        self.calls += 1
        result = ollama('chat', {
            'model': self.name,
            'messages': [
                {
                    'role': 'system',
                    'content': 'You are a SQL migration engineer. Output SQL only.',
                },
                {'role': 'user', 'content': prompt},
            ],
            'stream': False,
            'options': {
                'temperature': 0,
                'seed': 42,
                'num_predict': 256,
                'num_ctx': 2048,
                'num_thread': 2,
            },
        })
        self.tokens += result.get('prompt_eval_count', 0) + result.get('eval_count', 0)
        out = result['message']['content'].strip()
        if out.startswith('```'):
            out = '\n'.join(out.splitlines()[1:-1]).strip()
        return out


def check(my, pg, case, target, seeds):
    details = []
    for seed in seeds:
        load(my, seed)
        load(pg, seed)
        expected = query(my, case['sql'], 'mysql')
        if not target:
            details.append(
                dict(seed=seed, executed=False, match=False, error='no translation')
            )
            continue

        try:
            actual = query(pg, target, 'postgres')
            match = equivalent(expected, actual, case['ordered'])
            details.append(
                dict(
                    seed=seed,
                    executed=True,
                    match=match,
                    error=None if match else (
                        f'mismatch: expected {len(expected)} rows, got {len(actual)}; '
                        f'expected sample {expected[:8]!r}; actual sample {actual[:8]!r}'
                    ),
                )
            )
        except Exception as e:
            details.append(
                dict(seed=seed, executed=False, match=False, error=str(e)[:800])
            )
    return details


def main():
    p = argparse.ArgumentParser()
    p.add_argument(
        '--methods',
        nargs='+',
        choices=['rule', 'direct', 'hybrid'],
        default=['rule', 'direct', 'hybrid'],
    )
    p.add_argument('--model', default='qwen2.5-coder:3b')
    p.add_argument('--split', choices=['dev', 'test'], default='test')
    p.add_argument('--out', default='results/local_run')
    p.add_argument('--retries', type=int, choices=[0, 1, 2], default=1)
    a = p.parse_args()
    if len(set(a.methods)) != len(a.methods):
        p.error('duplicate methods')

    model = Model(a.model) if set(a.methods) & {'direct', 'hybrid'} else None
    raw = (ROOT / 'suite.json').read_bytes()
    cases = [c for c in json.loads(raw) if c['split'] == a.split]
    out = Path(a.out)
    out.mkdir(parents=True, exist_ok=True)
    if (out / 'details.jsonl').exists():
        p.error('choose fresh output directory')

    records = []
    assert (
        len({c['id'] for c in cases}) == len(cases)
        and len({c['sql'] for c in cases}) == len(cases)
    )

    with connections() as (my, pg), (out / 'details.jsonl').open('w') as log:
        with my.cursor() as c:
            c.execute('SELECT VERSION()')
            mysql_version = c.fetchone()[0]
        with pg.cursor() as c:
            c.execute('SELECT VERSION()')
            postgres_version = c.fetchone()[0]

        # Fail early on an invalid source query. Discard its rows before inference.
        for seed in (*TUNE, *TEST):
            load(my, seed)
            for case in cases:
                try:
                    query(my, case['sql'], 'mysql')
                except Exception as e:
                    raise RuntimeError(
                        f"Source preflight failed: {case['id']} seed={seed}: {e}"
                    ) from e

        for case in cases:
            for method in a.methods:
                start = time.monotonic()
                calls = model.calls if model else 0
                tokens = model.tokens if model else 0
                candidate = None
                errors = []
                history = []

                if method in ('rule', 'hybrid'):
                    try:
                        candidate = rule(case['sql'])
                    except Exception as e:
                        errors.append(str(e))
                if method == 'direct':
                    candidate = model.ask(case['sql'])

                if method == 'hybrid':
                    # One retry allows two checks if the original fails.
                    for i in range(a.retries + 1):
                        trial = check(my, pg, case, candidate, TUNE)
                        history.append(dict(candidate=candidate, checks=trial))
                        if all(x['match'] for x in trial) or i == a.retries:
                            break
                        candidate = model.ask(
                            case['sql'],
                            candidate or '(no candidate)',
                            str([x for x in trial if not x['match']])[:1500],
                        )

                # Evaluate the final translation even if the last feedback check failed.
                checks = check(my, pg, case, candidate, TEST)
                rec = dict(
                    id=case['id'],
                    method=method,
                    source_sql=case['sql'],
                    target_sql=candidate,
                    executed_all=all(x['executed'] for x in checks),
                    match_all=all(x['match'] for x in checks),
                    checks=checks,
                    repair_history=history,
                    translation_errors=errors,
                    model_calls=model.calls - calls if model else 0,
                    tokens=model.tokens - tokens if model else 0,
                    seconds=round(time.monotonic() - start, 3),
                )
                records.append(rec)
                log.write(json.dumps(rec, default=str) + '\n')
                log.flush()
                print(case['id'], method, rec['match_all'], flush=True)

    summary = []
    for method in a.methods:
        rows = [r for r in records if r['method'] == method]
        n = len(rows)
        ex = sum(r['executed_all'] for r in rows)
        matches = sum(r['match_all'] for r in rows)
        summary.append(
            dict(
                method=method,
                queries=n,
                executed_all=ex,
                matched_all=matches,
                execution_pct=round(100 * ex / n, 2),
                match_pct=round(100 * matches / n, 2),
                model_calls=sum(r['model_calls'] for r in rows),
                tokens=sum(r['tokens'] for r in rows),
                seconds=round(sum(r['seconds'] for r in rows), 2),
            )
        )

    with (out / 'summary.csv').open('w', newline='') as f:
        w = csv.DictWriter(f, fieldnames=list(summary[0]))
        w.writeheader()
        w.writerows(summary)

    meta = dict(
        benchmark='VeriSQL synthetic v2 (100 evaluation queries; not PARROT)',
        benchmark_sha256=hashlib.sha256(raw).hexdigest(),
        split=a.split,
        tune_seeds=TUNE,
        test_seeds=TEST,
        model=a.model if model else None,
        model_digest=model.digest if model else None,
        ollama_version=model.server if model else None,
        repair_budget=a.retries,
        python=platform.python_version(),
        versions={m: version(m) for m in ['sqlglot', 'PyMySQL', 'psycopg']},
        mysql_version=mysql_version,
        postgres_version=postgres_version,
        complete=True,
    )
    (out / 'metadata.json').write_text(json.dumps(meta, indent=2))
    print(json.dumps(summary, indent=2))


if __name__ == '__main__':
    main()
