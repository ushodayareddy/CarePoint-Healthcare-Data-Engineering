"""
CarePoint Healthcare Data Engineering
Reusable SQL execution module
Developer: Ushodaya Namala
"""

import sys
from pathlib import Path
from config.database import get_connection


def execute_sql_file(file_path):

    path = Path(file_path)

    if not path.is_file():
        raise FileNotFoundError(f"SQL file not found: {path}")

    sql_script = path.read_text(encoding="utf-8")

    connection = get_connection()
    cursor = connection.cursor()

    try:
        print("=" * 65)
        print("CAREPOINT HEALTHCARE DATA ENGINEERING")
        print("MISSION C - SQL EXECUTION")
        print("=" * 65)
        print(f"SQL File: {path}")

        cursor.execute(sql_script)

        while True:

            if cursor.with_rows:
                for row in cursor.fetchall():
                    print(row)

            if not cursor.nextset():
                break

        connection.commit()

        print("SQL Execution: SUCCESS")

        cursor.execute("SHOW TABLES")
        tables = cursor.fetchall()

        print("-" * 65)
        print("CURRENT WAREHOUSE TABLES")
        print("-" * 65)

        for number, table in enumerate(tables, start=1):
            print(f"{number:02d}. {table[0]}")

        print("-" * 65)
        print(f"Total Tables: {len(tables)}")
        print("DATABASE EXECUTION COMPLETED SUCCESSFULLY")
        print("=" * 65)

    except Exception as error:

        connection.rollback()
        print(f"SQL EXECUTION FAILED: {error}")
        raise

    finally:

        cursor.close()
        connection.close()


if __name__ == "__main__":

    if len(sys.argv) != 2:
        raise SystemExit(
            "Usage: python -m src.etl.execute_sql <sql_file>"
        )

    execute_sql_file(sys.argv[1])
