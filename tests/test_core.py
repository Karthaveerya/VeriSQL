import json, sqlite3
from decimal import Decimal
from datetime import date
from pathlib import Path

import pytest

from core import DDL, fixture, equivalent, validate_fixture, retrieve


@pytest.mark.parametrize('seed', [11, 29, 101, 203, 307, 409, 503])
def test_fixture(seed):
    customers, orders = fixture(seed)
    assert fixture(seed) == (customers, orders)
    assert len(customers) == 5 and len(orders) == 31
    assert any(o[2] is None for o in orders)
    assert any(o[2] == Decimal('-1.25') for o in orders)
    assert any(o[4] == date(2024, 2, 29) for o in orders)

    with sqlite3.connect(':memory:') as db:
        db.execute('PRAGMA foreign_keys=ON')
        for stmt in DDL:
            db.execute(stmt)
        db.executemany('INSERT INTO customers VALUES (?,?,?)', customers)
        db.executemany(
            'INSERT INTO orders VALUES (?,?,?,?,?,?)',
            [
                (a, b, str(c) if c is not None else None, d, e.isoformat(), f)
                for a, b, c, d, e, f in orders
            ],
        )
        assert db.execute('SELECT COUNT(*) FROM orders').fetchone() == (31,)


def test_unseen_data_differs():
    assert fixture(11) != fixture(101)


@pytest.mark.parametrize(
    'bad',
    [
        (99, 999, None, 1, date(2024, 1, 1), None),
        (99, 1, None, None, date(2024, 1, 1), None),
        (99, 1, None, 1, None, None),
    ],
)
def test_reject_bad_rows(bad):
    c, o = fixture(11)
    with pytest.raises(ValueError):
        validate_fixture(c, o + [bad])


def test_duplicate_id():
    c, o = fixture(11)
    with pytest.raises(ValueError):
        validate_fixture(c, o + [o[0]])


@pytest.mark.parametrize(
    'a,b,ordered,expected',
    [
        ([(1,), (2,)], [(2,), (1,)], False, True),
        ([(1,), (2,)], [(2,), (1,)], True, False),
        ([(1,), (1,)], [(1,)], False, False),
        ([(None,)], [(0,)], False, False),
        ([(Decimal('2.00'),)], [(2,)], False, True),
        ([(Decimal('2.01'),)], [(2,)], False, False),
        ([(date(2024, 1, 1),)], [('2024-01-01',)], False, False),
        ([(True,)], [(1,)], False, False),
    ],
)
def test_result_comparison(a, b, ordered, expected):
    assert equivalent(a, b, ordered) == expected


def test_retrieval():
    assert 'NULL' in retrieve("SELECT CONCAT(note,'x') FROM orders")
    assert 'truncates' in retrieve('SELECT qty / 2 FROM orders')


def test_suite():
    cases = json.loads((Path(__file__).resolve().parents[1] / 'suite.json').read_text())
    assert len(cases) == 104 and len({c['id'] for c in cases}) == 104
    assert len({c['sql'] for c in cases}) == 104
    assert sum(c['split'] == 'test' for c in cases) == 100
    assert all(c['sql'].startswith('SELECT') for c in cases)
