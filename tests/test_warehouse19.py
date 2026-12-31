"""Exercise all twelve business tables using isolated session-local copies."""
from contextlib import closing
from config.database import get_connection
from src.etl.warehouse19 import demo


def test_related_load_rollback_replay_and_balance():
    with closing(get_connection()) as db:
        demo(db)
