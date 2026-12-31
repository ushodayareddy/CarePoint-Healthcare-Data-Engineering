"""MySQL integration tests. Only session-local temporary tables are written."""
from contextlib import closing
from uuid import uuid4

import pytest

from config.database import get_connection
from src.etl.atomic_load import atomic_load


@pytest.fixture
def targets():
    suffix = uuid4().hex
    names = (f"cp_target_{suffix}", f"cp_checkpoint_{suffix}")
    with closing(get_connection()) as db:
        db.autocommit = True
        with closing(db.cursor()) as cur:
            for name in names:
                cur.execute(f"CREATE TEMPORARY TABLE {name} (id INT PRIMARY KEY) ENGINE=InnoDB")
        yield db, *names


def values(db, name):
    with closing(db.cursor()) as cur:
        cur.execute(f"SELECT id FROM {name} ORDER BY id")
        return [row[0] for row in cur.fetchall()]


def write_batch(db, target, checkpoint, number, fail=False):
    with atomic_load(db) as cur:
        cur.execute(f"INSERT INTO {target} VALUES ({number})")
        cur.execute(f"INSERT INTO {checkpoint} VALUES ({number})")
        if fail:
            cur.execute(f"INSERT INTO {target} VALUES ({number})")


def test_commit_both_tables(targets):
    db, target, checkpoint = targets
    write_batch(*targets, 1)
    assert not db.in_transaction
    assert values(db, target) == values(db, checkpoint) == [1]


def test_duplicate_rolls_back_both_and_preserves_previous_batch(targets):
    db, target, checkpoint = targets
    write_batch(*targets, 1)
    with pytest.raises(Exception) as error:
        write_batch(*targets, 2, fail=True)
    assert getattr(error.value, 'errno', None) == 1062, str(error.value)
    assert not db.in_transaction
    assert values(db, target) == values(db, checkpoint) == [1]
    write_batch(*targets, 2)
    assert values(db, target) == values(db, checkpoint) == [1, 2]


def test_active_transaction_is_preserved(targets):
    db, target, _ = targets
    db.start_transaction()
    try:
        with pytest.raises(RuntimeError, match="active transaction"):
            with atomic_load(db):
                pytest.fail("Nested load was allowed")
        assert db.in_transaction
    finally:
        db.rollback()
