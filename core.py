from collections import Counter
from decimal import Decimal
from datetime import date, datetime, timedelta
import random, re

DDL = [
    (
        'CREATE TABLE customers (id INTEGER PRIMARY KEY, '
        'name VARCHAR(80) NOT NULL, region VARCHAR(20))'
    ),
    (
        'CREATE TABLE orders (id INTEGER PRIMARY KEY, customer_id INTEGER NOT NULL, '
        'amount DECIMAL(12,2), qty INTEGER NOT NULL, order_date DATE NOT NULL, '
        'note VARCHAR(100), FOREIGN KEY (customer_id) REFERENCES customers(id))'
    ),
]
SCHEMA = '; '.join(DDL)


def fixture(seed):
    r = random.Random(seed)
    # Customer 5 has no orders, so an inner join can lose a customer on every seed.
    customers = [
        (1, 'Alice', 'north'),
        (2, 'Bob', None),
        (3, 'alice', 'south'),
        (4, 'Cara', 'north'),
        (5, 'No orders', 'west'),
    ]
    amounts = [
        None, Decimal('0.00'), Decimal('1.25'), Decimal('-1.25'),
        Decimal('999999.99'), Decimal('2.50'), Decimal('2.50'),
    ]
    notes = [None, '', 'a,b', ' A ', 'Alpha', 'beta', 'a_b']
    days = [
        date(2024, 2, 29), date(2023, 12, 31), date(2024, 1, 1),
        date(2024, 3, 31), date(2024, 12, 31),
    ]

    # Keep seven orders fixed across datasets, then vary the rows around them.
    orders = [
        (i + 1, 1 + i % 4, a, i % 3, days[i % 5], notes[i])
        for i, a in enumerate(amounts)
    ]
    orders += [
        (
            i,
            r.randint(1, 4),
            r.choice(amounts),
            r.randint(0, 5),
            r.choice(days) + timedelta(days=r.randint(-3, 3)),
            r.choice(notes),
        )
        for i in range(8, 32)
    ]
    validate_fixture(customers, orders)
    return customers, orders


def validate_fixture(customers, orders):
    ids = {x[0] for x in customers}
    if len(ids) != len(customers) or any(x[0] is None or x[1] is None for x in customers):
        raise ValueError('invalid customers')
    if len({x[0] for x in orders}) != len(orders):
        raise ValueError('duplicate order id')
    for oid, cid, amount, qty, day, note in orders:
        if oid is None or cid not in ids or qty is None or day is None:
            raise ValueError('invalid order constraints')


def normalize(v):
    # bool subclasses int and datetime subclasses date. Check the narrower type first.
    if v is None:
        return ('null', '')
    if isinstance(v, bool):
        return ('bool', str(v))
    if isinstance(v, (int, float, Decimal)):
        return ('number', Decimal(str(v)))
    if isinstance(v, datetime):
        return ('datetime', v.isoformat())
    if isinstance(v, date):
        return ('date', v.isoformat())
    if isinstance(v, bytes):
        return ('bytes', v.hex())
    return ('text', str(v))


def equivalent(a, b, ordered=False):
    aa = [tuple(map(normalize, row)) for row in a]
    bb = [tuple(map(normalize, row)) for row in b]
    # A set would hide a duplicate introduced by a join.
    return aa == bb if ordered else Counter(aa) == Counter(bb)


# A tie in keyword overlap keeps the order of these notes in the repair prompt.
NOTES = [
    (
        'ifnull coalesce null',
        'IFNULL(x,y) maps to COALESCE(x,y).',
    ),
    (
        'if conditional case',
        'IF(c,a,b) maps to CASE WHEN c THEN a ELSE b END.',
    ),
    (
        'date_format str_to_date',
        'DATE_FORMAT uses %Y/%m/%d; PostgreSQL TO_CHAR uses YYYY/MM/DD.',
    ),
    (
        'date_add date_sub datediff timestampdiff interval',
        'Use date arithmetic; DATEDIFF(a,b) on DATE equals a-b. Preserve date type and '
        'units.',
    ),
    (
        'year month day quarter extract',
        'Use EXTRACT(field FROM date).',
    ),
    (
        'group_concat string_agg separator',
        'Use STRING_AGG(value, delimiter ORDER BY sort_key). Preserve DISTINCT and NULL '
        'behavior.',
    ),
    (
        'concat concat_ws null',
        'MySQL CONCAT returns NULL if any argument is NULL; PostgreSQL CONCAT ignores '
        'NULLs. CONCAT_WS skips NULL value arguments.',
    ),
    (
        'div mod division',
        'MySQL / performs decimal division; PostgreSQL integer / truncates. DIV truncates '
        'toward zero.',
    ),
    (
        'locate instr position substring',
        'LOCATE(needle,haystack) maps to STRPOS(haystack,needle); account for collation '
        'and negative substring indices.',
    ),
    (
        'limit offset',
        'MySQL LIMIT offset,count maps to LIMIT count OFFSET offset.',
    ),
    (
        'null sort order order by',
        'MySQL sorts NULL first ascending and last descending; PostgreSQL defaults differ.',
    ),
    (
        'greatest least null',
        'MySQL GREATEST/LEAST return NULL if any argument is NULL; PostgreSQL ignores NULL '
        'arguments.',
    ),
    (
        'round truncate decimal',
        'MySQL TRUNCATE(x,n) maps to PostgreSQL TRUNC(x,n) for numeric values.',
    ),
]


def retrieve(sql, k=4):
    tokens = set(re.findall('[a-z_]+', sql.lower()))
    if '/' in sql:
        tokens.add('division')
    ranked = sorted(NOTES, key=lambda x: -len(tokens & set(x[0].split())))
    return '\n'.join(
        note for tags, note in ranked[:k] if tokens & set(tags.split())
    )
