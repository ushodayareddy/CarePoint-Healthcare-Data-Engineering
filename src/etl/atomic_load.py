"""One MySQL transaction per batch. Use a fresh connection and InnoDB DML only."""
from contextlib import contextmanager, closing


@contextmanager
def atomic_load(connection):
    """Caller owns the connection. No DDL, nested transactions or manual commits."""
    if connection.in_transaction:
        raise RuntimeError("Use a connection without an active transaction")
    connection.start_transaction()
    try:
        with closing(connection.cursor()) as cursor:
            yield cursor
        connection.commit()
    except BaseException:
        connection.rollback()
        raise
