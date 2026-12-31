"""Replay the two cleaned CSV batches in an isolated analytics test warehouse."""

import csv
import os
import sys
from datetime import datetime
from decimal import Decimal
from pathlib import Path

from src.reconciliation.analytics import SQL, connect, filters, frame, report, script
from src.reconciliation.demo import schema

# Dependency order, natural ID and parent relationships for the clean contract.
SOURCES = {
    "department": ("department_master", "department_id", ()),
    "patient": ("patient_master", "canonical_patient_id", ()),
    "doctor": ("doctor_master", "doctor_id", ("department",)),
    "patient_cross_reference": (
        "patient_cross_reference",
        "source_patient_id",
        ("patient",),
    ),
    "appointment": (
        "appointments",
        "appointment_id",
        ("identity", "department", "doctor"),
    ),
    "visit": ("visits", "visit_id", ("identity", "department", "appointment")),
    "lab_order": ("lab_orders", "lab_order_id", ("visit",)),
    "prescription": ("prescriptions", "prescription_id", ("visit",)),
    "pharmacy_dispensing": ("pharmacy_dispensing", "dispense_id", ("prescription",)),
    "admission": ("admissions_discharge", "admission_id", ("identity", "visit")),
    "bill": ("bills", "bill_id", ("visit",)),
    "payment": ("payments", "payment_id", ("bill",)),
}
SHARED = {"department", "patient", "doctor"}
TARGET = "carepoint_shreya_handoff"


def records(path):
    with path.open(encoding="utf-8-sig", newline="") as source:
        return list(csv.DictReader(source))


def keyed(rows, table):
    index = {
        (None if table in SHARED else r["source_system"], r[SOURCES[table][1]]): r
        for r in rows
    }
    if len(index) != len(rows):
        raise ValueError(f"Duplicate key in {table}")
    return index


def load(db, root):
    ids = {table: {} for table in SOURCES}
    ids["identity"] = {}
    combined = {t: {} for t in SOURCES}
    for batch in ("batch_001", "batch_002"):
        run = "ANALYTICS-" + batch
        for table, (file, _, parents) in SOURCES.items():
            started = datetime.now()
            filename = file + ".csv"
            rows = keyed(records(root / "data" / "clean" / batch / filename), table)
            updates = len(rows.keys() & combined[table].keys())
            combined[table].update(rows)
            with db.cursor() as cur:
                cur.execute(f"SHOW COLUMNS FROM {table}")
                columns = [
                    x[0]
                    for x in cur.fetchall()
                    if x[0] not in ("created_at", "updated_at")
                ]
                pk = columns[0]
                values = []
                for natural, row in rows.items():
                    data = {
                        "active_flag": 1,
                        **row,
                        pk: ids[table].setdefault(natural, len(ids[table]) + 1),
                        "batch_id": batch,
                        "source_updated_at": row.get("updated_at"),
                        "source_system": row.get("source_system", "CAREPOINT"),
                    }
                    for parent in parents:
                        ref = (
                            "source_patient_id"
                            if parent == "identity"
                            else SOURCES[parent][1]
                        )
                        target = "patient" if parent == "identity" else parent
                        key = (
                            None if parent in SHARED else row.get("source_system"),
                            row[ref],
                        )
                        data[target + "_key"] = ids[parent][key] if row[ref] else None
                    if table == "patient_cross_reference":
                        ids["identity"][natural] = data["patient_key"]
                    values.append(tuple(data.get(k) or None for k in columns))
                marks = ",".join(["%s"] * len(columns))
                # Explicit surrogate IDs are stable across the two input batches.
                assignment = ",".join(f"{k}=incoming.{k}" for k in columns[1:])
                query = f"INSERT INTO {table} ({','.join(columns)}) VALUES ({marks}) AS incoming ON DUPLICATE KEY UPDATE {assignment}"
                for offset in range(0, len(values), 500):
                    cur.executemany(query, values[offset : offset + 500])
                cur.execute(
                    """INSERT INTO etl_run_control
                    (run_id,batch_id,source_name,load_mode,start_time,end_time,status,rows_read,rows_inserted,rows_updated)
                    VALUES(%s,%s,%s,%s,%s,NOW(6),'SUCCESS',%s,%s,%s)""",
                    (
                        run,
                        batch,
                        filename,
                        "FULL" if batch == "batch_001" else "INCREMENTAL",
                        started,
                        len(rows),
                        len(rows) - updates,
                        updates,
                    ),
                )
                print(batch, table, len(rows) - updates, "new", updates, "revised")
        filters(db)
        print(
            batch,
            "lab backlog",
            report(db, 12).pending.sum(),
            "net",
            report(db, 12).net_revenue.sum(),
        )
    for table, (file, _, _) in SOURCES.items():
        snapshot = records(
            root / "data" / "clean" / "snapshot_after_batch_002" / (file + ".csv")
        )
        if (
            keyed(snapshot, table) != combined[table]
            or len(snapshot) != frame(db, f"SELECT COUNT(*) n FROM {table}").iat[0, 0]
        ):
            raise ValueError(f"Snapshot disagreement in {table}")
    print("All 12 merged source maps match the final snapshot. MySQL row counts match.")
    with db.cursor() as cur:
        for row in records(root / "Evidence" / "Jyothsna" / "corrected_scorecard.csv"):
            fields = "batch_id source_name total_records accepted_records rejected_records duplicate_records unresolved_records late_arriving_records critical_errors warning_count quality_score quality_status".split()
            cur.execute(
                f"INSERT INTO data_quality_results (run_id,{','.join(fields)}) VALUES ({','.join(['%s'] * (len(fields) + 1))})",
                ("ANALYTICS-" + row["batch_id"], *(row[k] for k in fields)),
            )
    net = sum(Decimal(r["net_amount"]) for r in combined["bill"].values())
    paid = sum(
        Decimal(r["amount"])
        for r in combined["payment"].values()
        if r["payment_status"] == "SUCCESS"
    )
    score = report(db, 12)
    assert net == Decimal(str(score.net_revenue.sum())).quantize(Decimal(".01"))
    assert paid == Decimal(str(score.collected.sum())).quantize(Decimal(".01"))
    assert score.appointments.sum() == len(combined["appointment"])
    assert score.completed.sum() == len(combined["visit"])
    assert (
        frame(
            db, "SELECT COUNT(*) FROM cp_collection_lineage WHERE run_id IS NULL"
        ).iat[0, 0]
        == 0
    )
    print(
        "Verified source totals",
        net,
        "net",
        paid,
        "collected",
        round(paid * 100 / net, 2),
        "%",
    )
    print(score.to_string(index=False))
    for n in range(1, 13):
        print(f"Q{n:02}", len(report(db, n)), "rows")
    for n in [7, 9]:
        print(report(db, n).iloc[:, -1].value_counts().to_dict())


if __name__ == "__main__":
    if os.environ.get("DB_NAME") != TARGET:
        raise SystemExit(f"Set DB_NAME={TARGET} for the isolated test only")
    with connect(False) as db:
        with db.cursor() as cur:
            cur.execute(f"CREATE DATABASE IF NOT EXISTS {TARGET} CHARACTER SET utf8mb4")
            cur.execute(f"USE {TARGET}")
            cur.execute("SHOW TABLES")
            if cur.fetchall():
                raise SystemExit("Choose an empty test schema")
        schema(db)
        script(db, (SQL / "views.sql").read_text())
        load(db, Path(sys.argv[1]))
        db.commit()
