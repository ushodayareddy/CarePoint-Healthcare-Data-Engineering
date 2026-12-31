"""MySQL access for the read-only dashboard and report exports."""

import os
import re
from pathlib import Path
import argparse

import mysql.connector
import pandas as pd
from dotenv import load_dotenv

ROOT = Path(__file__).resolve().parents[2]
SQL = ROOT / "sql" / "analytics"
load_dotenv(ROOT / ".env")
REPORTS = {
    int(n): (name, query.strip())
    for n, name, query in re.findall(
        r"^-- (\d\d) ([^\n]+)\n([^;]+);", (SQL / "reports.sql").read_text(), re.M
    )
}


def connect(database=True):
    options = dict(
        host=os.getenv("DB_HOST", "localhost"),
        port=int(os.getenv("DB_PORT", "3306")),
        user=os.environ["DB_USER"],
        password=os.getenv("DB_PASSWORD", ""),
        connection_timeout=10,
    )
    if os.getenv("DB_SOCKET"):
        options["unix_socket"] = os.environ["DB_SOCKET"]
    if database:
        options["database"] = os.environ["DB_NAME"]
    return mysql.connector.connect(**options)


def script(db, sql):
    # Our installation files contain only simple statements and line comments.
    with db.cursor() as cur:
        for statement in re.sub(r"(?m)^\s*--.*$", "", sql).split(";"):
            if statement.strip():
                cur.execute(statement)


def frame(db, sql, args=()):
    with db.cursor() as cur:
        cur.execute(sql, args)
        return pd.DataFrame.from_records(
            cur.fetchall(), columns=cur.column_names, coerce_float=True
        )


def filters(db, start=None, end=None, department=None, hours=24):
    with db.cursor() as cur:
        cur.execute(
            "SET @from_day=%s,@to_day=%s,@dept=%s,@hours=%s",
            (start, end, department, hours),
        )


def report(db, number):
    return frame(db, REPORTS[number][1])


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument(
        "--install", action="store_true", help="Create or replace cp_ views"
    )
    parser.add_argument(
        "--export", type=Path, help="Write all twelve reports to a directory"
    )
    args = parser.parse_args()
    with connect() as db:
        if args.install:
            script(db, (SQL / "views.sql").read_text())
        filters(db)
        for n, (name, _) in REPORTS.items():
            data = report(db, n)
            print(f"{n:02}  {name:<32} {len(data):>6,} rows")
            if args.export:
                args.export.mkdir(exist_ok=True, parents=True)
                data.to_csv(args.export / f"{n:02}.csv", index=False)


if __name__ == "__main__":
    main()
