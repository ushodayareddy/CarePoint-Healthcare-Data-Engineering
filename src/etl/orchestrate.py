"""
CarePoint Healthcare Data Engineering
Mission D - Pipeline Orchestration
Developer: Ushodaya Namala
"""

import json
from contextlib import closing
from pathlib import Path
from uuid import uuid4

from config.database import get_connection
from src.etl.mission_d import run_source


def validate(condition, message):
    if not condition:
        raise RuntimeError(message)


def run_pipeline():

    config = json.loads(
        Path("config/mission_d.json").read_text()
    )

    root = Path(config["demo_root"])

    sources = {
        "department_master.csv": "department",
        "patient_master.csv": "patient"
    }

    stages = [
        ("FULL LOAD", "batch_001", (2, 0, 0, 0)),
        ("INCREMENTAL LOAD", "batch_002", (1, 1, 0, 0)),
        ("DUPLICATE REPLAY", "batch_002", (0, 0, 2, 0))
    ]

    pipeline_id = uuid4().hex
    prefix = "demo_" + pipeline_id[:12] + "_"

    print("=" * 65)
    print("CAREPOINT HEALTHCARE DATA ENGINEERING")
    print("MISSION D - PIPELINE ORCHESTRATION")
    print("=" * 65)
    print("Pipeline ID:", pipeline_id)
    print("Execution Mode: TEMPORARY TABLES")
    print("=" * 65)

    validate(
        config["sources"] == sources,
        "Unexpected source configuration"
    )

    validate(
        root == Path("tests/fixtures/mission_d"),
        "Expected synthetic fixture directory"
    )

    for batch in ["batch_001", "batch_002"]:
        for filename in sources:
            path = root / batch / filename

            validate(
                path.is_file() and path.stat().st_size > 0,
                f"Missing or empty input: {path}"
            )

    print("01. Configuration Validation       : PASS")
    print("02. Source File Validation         : PASS")

    with closing(get_connection()) as db:

        db.autocommit = True

        with closing(db.cursor()) as cursor:

            for table in [
                "department",
                "patient",
                "etl_run_control",
                "etl_watermark"
            ]:
                cursor.execute(
                    f"CREATE TEMPORARY TABLE "
                    f"{prefix}{table} LIKE {table}"
                )

        print("03. Temporary Table Creation       : PASS")

        def query(sql, params=()):
            with closing(db.cursor()) as cursor:
                cursor.execute(
                    sql.replace("@", prefix),
                    params
                )
                return cursor.fetchall()

        previous_state = None

        for number, (stage, batch, expected) in enumerate(
            stages, start=4
        ):

            run_id = uuid4().hex

            print("-" * 65)
            print(f"{number:02d}. {stage}")
            print("-" * 65)

            for filename, table in sources.items():

                result = run_source(
                    db,
                    config,
                    root,
                    batch,
                    filename,
                    table,
                    prefix,
                    run_id
                )

                validate(
                    result == expected,
                    f"Unexpected ETL counts: {table} {result}"
                )

            audit = query(
                """
                SELECT source_name, status, rows_read,
                       rows_inserted, rows_updated,
                       rows_skipped, rows_rejected
                FROM @etl_run_control
                WHERE run_id = %s
                AND batch_id = %s
                AND end_time >= start_time
                """,
                (run_id, batch)
            )

            expected_audit = sorted(
                (name, "SUCCESS", 2, *expected)
                for name in sources
            )

            validate(
                sorted(audit) == expected_audit,
                "Run-control validation failed"
            )

            state = [
                query(f"SELECT * FROM @{table} ORDER BY 1")
                for table in [
                    "department",
                    "patient",
                    "etl_watermark"
                ]
            ]

            expected_counts = (
                [2, 2, 2]
                if stage == "FULL LOAD"
                else [3, 3, 2]
            )

            validate(
                [len(rows) for rows in state] == expected_counts,
                "Incorrect target table counts"
            )

            if stage == "DUPLICATE REPLAY":

                validate(
                    state == previous_state,
                    "Replay changed data or watermarks"
                )

            else:

                marks = query(
                    """
                    SELECT source_name,
                           last_source_sequence,
                           last_batch_id,
                           last_successful_run_id
                    FROM @etl_watermark
                    """
                )

                expected_marks = sorted(
                    (name, int(batch[-3:]), batch, run_id)
                    for name in sources
                )

                validate(
                    sorted(marks) == expected_marks,
                    "Watermark validation failed"
                )

                previous_state = state

            print("Stage Status: PASS")
            print("Departments:", len(state[0]))
            print("Patients:", len(state[1]))
            print("Watermarks:", len(state[2]))

        validate(
            query(
                "SELECT city FROM @patient "
                "WHERE canonical_patient_id='C1'"
            ) == [("Chittoor",)],
            "Patient update failed"
        )

        validate(
            query(
                "SELECT active_flag FROM @department "
                "WHERE department_id='D01'"
            ) == [(0,)],
            "Department update failed"
        )

        validate(
            query(
                "SELECT COUNT(*) FROM @etl_run_control"
            ) == [(6,)],
            "Unexpected run-control count"
        )

        print("=" * 65)
        print("FINAL PIPELINE VALIDATION SUMMARY")
        print("=" * 65)
        print("Full Load                  : PASS")
        print("Incremental Load           : PASS")
        print("Duplicate Replay           : PASS")
        print("Idempotency                : PASS")
        print("Watermark Protection       : PASS")
        print("Run Control Validation     : PASS")
        print("Patient Update             : PASS")
        print("Department Update          : PASS")
        print("Total Source Runs          : 6")
        print("Final Patient Records      : 3")
        print("Final Department Records   : 3")
        print("Watermark Records          : 2")
        print("=" * 65)
        print("PIPELINE ORCHESTRATION COMPLETED SUCCESSFULLY")
        print("=" * 65)


if __name__ == "__main__":
    try:
        run_pipeline()
    except Exception as error:
        print("PIPELINE EXECUTION FAILED:", error)
        raise
