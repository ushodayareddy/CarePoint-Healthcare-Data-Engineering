"""
CarePoint Healthcare Data Engineering
Failure Recovery and Restart Simulation
Developer: Ushodaya Namala
"""

import json
from pathlib import Path
from uuid import uuid4
from contextlib import closing
from unittest.mock import patch

from config.database import get_connection
from src.etl import mission_d
from src.etl.atomic_load import atomic_load


class SimulatedFailure(RuntimeError):
    pass


def validate(condition, message):
    if not condition:
        raise RuntimeError(message)


def run_recovery():

    config = json.loads(
        Path("config/mission_d.json").read_text()
    )

    root = Path(config["demo_root"])

    validate(
        root == Path("tests/fixtures/mission_d"),
        "Expected synthetic fixture directory"
    )

    prefix = "recovery_" + uuid4().hex[:10] + "_"

    source = "department_master.csv"
    table = "department"

    initial_run = uuid4().hex
    failed_run = uuid4().hex
    restart_run = uuid4().hex
    replay_run = uuid4().hex
    recovery_id = uuid4().hex

    print("=" * 65)
    print("CAREPOINT HEALTHCARE DATA ENGINEERING")
    print("FAILURE RECOVERY AND RESTART SIMULATION")
    print("=" * 65)
    print("Execution Mode: TEMPORARY TABLES")
    print("Recovery ID:", recovery_id)

    with closing(get_connection()) as db:

        db.autocommit = True

        with closing(db.cursor()) as cursor:

            for name in [
                "department",
                "etl_run_control",
                "etl_watermark",
                "recovery_log"
            ]:
                cursor.execute(
                    f"CREATE TEMPORARY TABLE "
                    f"{prefix}{name} LIKE {name}"
                )

        def query(sql, params=()):
            with closing(db.cursor()) as cursor:
                cursor.execute(
                    sql.replace("@", prefix),
                    params
                )
                return cursor.fetchall()

        def execute(sql, params=()):
            with atomic_load(db) as cursor:
                cursor.execute(
                    sql.replace("@", prefix),
                    params
                )

        def departments():
            return query(
                """
                SELECT department_id,
                       department_name,
                       department_type,
                       active_flag,
                       batch_id
                FROM @department
                ORDER BY department_id
                """
            )

        def watermark():
            return query(
                """
                SELECT last_source_sequence,
                       last_batch_id,
                       last_successful_run_id
                FROM @etl_watermark
                WHERE source_name = %s
                """,
                (source,)
            )

        def run_batch(batch, run_id):
            return mission_d.run_source(
                db,
                config,
                root,
                batch,
                source,
                table,
                prefix,
                run_id
            )

        print("-" * 65)
        print("01. INITIAL FULL LOAD")
        print("-" * 65)

        result = run_batch("batch_001", initial_run)

        validate(
            result == (2, 0, 0, 0),
            "Initial load failed"
        )

        original_data = departments()
        original_watermark = watermark()

        validate(
            len(original_data) == 2,
            "Incorrect baseline record count"
        )

        validate(
            original_watermark ==
            [(1, "batch_001", initial_run)],
            "Incorrect initial watermark"
        )

        print("Initial Records:", len(original_data))
        print("Initial Watermark: 1")
        print("Initial Load: PASS")

        print("-" * 65)
        print("02. CONTROLLED FAILURE INJECTION")
        print("-" * 65)

        original_loader = mission_d.load
        processed = 0

        def failing_loader(*args, **kwargs):

            nonlocal processed

            result = original_loader(
                *args,
                **kwargs
            )

            processed += 1

            if processed == 2:
                raise SimulatedFailure(
                    "Simulated interruption during incremental load"
                )

            return result

        try:

            with patch.object(
                mission_d,
                "load",
                side_effect=failing_loader
            ):
                run_batch("batch_002", failed_run)

        except SimulatedFailure as error:

            print("Expected Failure:", error)
            print("Records Processed Before Failure:", processed)
            print("Failure Injection: PASS")

        else:
            raise RuntimeError(
                "Expected failure did not occur"
            )

        print("-" * 65)
        print("03. AUTOMATIC ROLLBACK VALIDATION")
        print("-" * 65)

        validate(
            departments() == original_data,
            "Previous records were modified"
        )

        validate(
            watermark() == original_watermark,
            "Watermark advanced after failure"
        )

        failed_status = query(
            """
            SELECT status, rows_inserted,
                   rows_updated, error_summary
            FROM @etl_run_control
            WHERE run_id = %s
            """,
            (failed_run,)
        )

        validate(
            len(failed_status) == 1
            and failed_status[0][:3] == ("FAILED", 0, 0)
            and failed_status[0][3],
            "Failed run was not correctly logged"
        )

        print("Transaction Rollback: PASS")
        print("Previous Records Preserved: PASS")
        print("Watermark Protection: PASS")
        print("Failure Logging: PASS")
        print("Records After Failure:", len(departments()))

        print("-" * 65)
        print("04. RECOVERY LOG INITIALIZATION")
        print("-" * 65)

        execute(
            """
            INSERT INTO @recovery_log
            (
                recovery_id,
                original_run_id,
                recovery_run_id,
                batch_id,
                source_name,
                incident_id,
                failure_reason,
                recovery_action,
                recovery_status,
                rows_before,
                executed_by
            )
            VALUES (
                %s, %s, %s, %s, %s,
                %s, %s, %s, 'IN_PROGRESS', %s, %s
            )
            """,
            (
                recovery_id,
                failed_run,
                restart_run,
                "batch_002",
                source,
                "INC-001",
                "Simulated mid-load interruption",
                "Restart from last successful watermark",
                len(original_data),
                "Ushodaya Namala"
            )
        )

        print("Incident ID: INC-001")
        print("Recovery Status: IN_PROGRESS")

        try:

            print("-" * 65)
            print("05. FAILED BATCH RESTART")
            print("-" * 65)

            result = run_batch(
                "batch_002",
                restart_run
            )

            validate(
                result == (1, 1, 0, 0),
                "Incorrect recovery load counts"
            )

            recovered_data = departments()
            recovered_watermark = watermark()

            validate(
                len(recovered_data) == 3,
                "Recovery record count mismatch"
            )

            validate(
                recovered_watermark ==
                [(2, "batch_002", restart_run)],
                "Recovery watermark mismatch"
            )

            expected = [
                ("D01", 0),
                ("D02", 1),
                ("D03", 1)
            ]

            actual = query(
                """
                SELECT department_id, active_flag
                FROM @department
                ORDER BY department_id
                """
            )

            validate(
                actual == expected,
                "Recovered business values mismatch"
            )

            print("Inserted Records: 1")
            print("Updated Records: 1")
            print("Final Records: 3")
            print("Updated Watermark: 2")
            print("Batch Restart: PASS")

            print("-" * 65)
            print("06. IDEMPOTENT REPLAY VALIDATION")
            print("-" * 65)

            replay = run_batch(
                "batch_002",
                replay_run
            )

            validate(
                replay == (0, 0, 2, 0),
                "Replay counts mismatch"
            )

            validate(
                departments() == recovered_data,
                "Replay changed recovered records"
            )

            validate(
                watermark() == recovered_watermark,
                "Replay changed recovered watermark"
            )

            duplicates = query(
                """
                SELECT department_id
                FROM @department
                GROUP BY department_id
                HAVING COUNT(*) > 1
                """
            )

            validate(
                not duplicates,
                "Duplicate records detected"
            )

            print("Duplicate Records: 0")
            print("Skipped Records: 2")
            print("Idempotent Replay: PASS")

            print("-" * 65)
            print("07. FINAL RECONCILIATION")
            print("-" * 65)

            run_summary = query(
                """
                SELECT status, COUNT(*)
                FROM @etl_run_control
                GROUP BY status
                """
            )

            validate(
                dict(run_summary) ==
                {"SUCCESS": 3, "FAILED": 1},
                "Run-control reconciliation failed"
            )

            execute(
                """
                UPDATE @recovery_log
                SET recovery_status = 'SUCCESS',
                    rows_after = %s,
                    recovery_end = NOW(6),
                    validation_result = %s
                WHERE recovery_id = %s
                """,
                (
                    len(recovered_data),
                    "Rollback, restart and replay validated",
                    recovery_id
                )
            )

            recovery_result = query(
                """
                SELECT recovery_status,
                       rows_before,
                       rows_after
                FROM @recovery_log
                WHERE recovery_id = %s
                AND recovery_end >= recovery_start
                """,
                (recovery_id,)
            )

            validate(
                recovery_result == [("SUCCESS", 2, 3)],
                "Recovery log validation failed"
            )

        except Exception as error:

            execute(
                """
                UPDATE @recovery_log
                SET recovery_status = 'FAILED',
                    recovery_end = NOW(6),
                    validation_result = %s
                WHERE recovery_id = %s
                """,
                (str(error), recovery_id)
            )

            raise

        print("=" * 65)
        print("FINAL FAILURE RECOVERY SUMMARY")
        print("=" * 65)
        print("Initial Full Load         : PASS")
        print("Controlled Failure        : PASS")
        print("Automatic Rollback        : PASS")
        print("Previous Data Protection  : PASS")
        print("Watermark Protection      : PASS")
        print("Failure Logging           : PASS")
        print("Recovery Logging          : PASS")
        print("Batch Restart             : PASS")
        print("Duplicate Prevention      : PASS")
        print("Final Reconciliation      : PASS")
        print("-" * 65)
        print("Successful Runs           : 3")
        print("Expected Failed Runs      : 1")
        print("Records Before Recovery   : 2")
        print("Records After Recovery    : 3")
        print("Duplicate Records         : 0")
        print("Recovery Status           : SUCCESS")
        print("=" * 65)
        print("FAILURE RECOVERY SIMULATION COMPLETED SUCCESSFULLY")
        print("=" * 65)


if __name__ == "__main__":
    run_recovery()
