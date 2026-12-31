"""Seed an empty, dedicated MySQL demo database with deterministic synthetic rows."""

import os
import random
import subprocess
from datetime import date, datetime, timedelta as delta

from .analytics import ROOT, SQL, connect, script, frame
from .intake import screen, correct_bill

DEMO = "carepoint_shreya_demo"
SCHEMA_REF = "34e551dd624e79dc6f49936c57b7fdb00a69ced4"
BATCH = "shreya_demo_001"
RUN = "DEMO-001"


def schema(db):
    for filename in (
        "02_master_tables.sql",
        "03_operational_tables.sql",
        "04_control_tables.sql",
    ):
        file = ROOT / "sql" / filename
        ddl = (
            file.read_text()
            if file.exists()
            else subprocess.check_output(
                ["git", "show", f"{SCHEMA_REF}:sql/{filename}"], cwd=ROOT, text=True
            )
        )
        # Never switch to the team database.
        script(db, ddl.replace("USE CarePoint_Healthcare_DW;", ""))


def seed(db):
    rng = random.Random(4018)
    first = date.today() - delta(days=28)
    start = datetime.now()

    def load(table, cols, rows, filename):
        columns = cols.split()
        data = [(*row, BATCH) for row in rows]
        values = ",".join(["%s"] * (len(columns) + 1))
        with db.cursor() as cur:
            cur.executemany(
                f"INSERT INTO {table} ({','.join(columns)},batch_id) VALUES ({values})",
                data,
            )
            cur.execute(
                """INSERT INTO etl_run_control
            (run_id,batch_id,source_name,load_mode,start_time,end_time,status,rows_read,rows_inserted)
            VALUES (%s,%s,%s,'FULL',%s,NOW(6),'SUCCESS',%s,%s)""",
                (RUN, BATCH, filename, start, len(data), len(data)),
            )
            cur.execute(
                """INSERT INTO data_quality_results
            (run_id,batch_id,source_name,total_records,accepted_records,quality_score,quality_status)
            VALUES (%s,%s,%s,%s,%s,100,'PASS')""",
                (RUN, BATCH, filename, len(data), len(data)),
            )
        print(table, len(data))

    names = [
        "General Medicine",
        "Cardiology",
        "Orthopedics",
        "Pediatrics",
        "Neurology",
        "Emergency",
    ]
    load(
        "department",
        "department_key department_id department_name department_type",
        [
            (i, f"D{i}", name, "ER" if i == 6 else "OPD")
            for i, name in enumerate(names, 1)
        ],
        "department_master.csv",
    )
    load(
        "doctor",
        "doctor_key doctor_id department_key",
        [(i, f"DR{i}", i) for i in range(1, 7)],
        "doctor_master.csv",
    )
    load(
        "patient",
        "patient_key canonical_patient_id registration_date",
        [(i, f"CP{i:05}", first - delta(days=i % 90 + 1)) for i in range(1, 5001)],
        "patient_master.csv",
    )
    load(
        "patient_cross_reference",
        "source_system source_patient_id patient_key match_method resolution_status",
        [("CAREPOINT", f"S{i}", i, "SYNTHETIC", "MATCHED") for i in range(1, 5001)],
        "patient_cross_reference.csv",
    )
    appts, visits, labs, rx, fills, stays, bills, payments = ([] for _ in range(8))
    for i in range(1, 9001):
        patient = (i - 1) % 5000 + 1
        dept = rng.choices(range(1, 7), [30, 22, 17, 15, 10, 6])[0]
        day = first + delta(
            days=rng.choices(
                range(28), weights=[5 if j % 7 < 5 else 3 for j in range(28)]
            )[0]
        )
        t = datetime.combine(day, datetime.min.time()) + delta(
            minutes=rng.randrange(480, 1020)
        )
        status = rng.choices(["COMPLETED", "CANCELLED", "NO_SHOW"], [84, 9, 7])[0]
        if i == 1:
            status, day, dept = "COMPLETED", first, 1
            t = datetime.combine(day, datetime.min.time()) + delta(hours=9)
        walk = i % 29 == 0
        if not walk:
            appts.append((i, f"A{i}", patient, dept, dept, t, status, "CAREPOINT"))
        if status != "COMPLETED" and not walk:
            continue
        consult = t + delta(minutes=rng.randrange(3, 45) + dept)
        end = consult + delta(minutes=rng.randrange(8, 34))
        visits.append(
            (
                i,
                f"V{i}",
                None if walk else i,
                patient,
                dept,
                t,
                consult,
                end,
                "COMPLETED",
            )
        )
        for k in range(2 if i % 7 == 0 else int(i % 3 != 0)):
            order = consult + delta(minutes=k + 2)
            result = (
                None if i % 23 == 0 else order + delta(minutes=rng.randrange(32, 250))
            )
            labs.append(
                (
                    f"L{i}-{k}",
                    i,
                    f"T{(i + k) % 6}",
                    order,
                    order + delta(minutes=8),
                    result,
                    "READY" if result else "PENDING",
                )
            )
        if i % 4:
            rx.append((i, f"RX{i}", i, "M" + str(i % 9), 10, end, "ISSUED"))
            amounts = {0: [], 1: [4, 6], 2: [6], 3: [12]}.get(i % 17, [10])
            for j, q in enumerate(amounts):
                fills.append(
                    (
                        f"F{i}-{j}",
                        i,
                        "M" + str(i % 9),
                        q,
                        end + delta(minutes=10 + j),
                        "DISPENSED",
                    )
                )
        if i % 11 == 0 or i == 1:
            out = end + delta(days=i % 5 + 1)
            if out >= datetime.now() or i % 121 == 0:
                out = None
            stays.append(
                (
                    f"AD{i}",
                    patient,
                    i,
                    "W1",
                    end,
                    out,
                    "DISCHARGED" if out else "ADMITTED",
                )
            )
        net = 750 if i == 1 else rng.randrange(10, 45) * 50
        bills.append((i, f"B{i}", i, day, net - 250, 200, 100, 50, net, "ISSUED", end))
        amounts = {
            0: [],
            1: [250, net - 250],
            2: [net // 2],
            3: [net + 50],
            4: [net],
        }.get(i % 13, [net])
        for j, q in enumerate(amounts):
            payments.append(
                (
                    f"P{i}-{j}",
                    i,
                    end + delta(minutes=30 + j),
                    q,
                    "UPI",
                    "FAILED" if i % 13 == 4 else "SUCCESS",
                    f"TX{i}-{j}",
                )
            )
    load(
        "appointment",
        "appointment_key appointment_id patient_key department_key doctor_key appointment_datetime status source_system",
        appts,
        "appointments.csv",
    )
    load(
        "visit",
        "visit_key visit_id appointment_key patient_key department_key checkin_time consultation_start consultation_end visit_status",
        visits,
        "visits.csv",
    )
    load(
        "lab_order",
        "lab_order_id visit_key test_code ordered_at sample_collected_at result_ready_at lab_status",
        labs,
        "lab_orders.csv",
    )
    load(
        "prescription",
        "prescription_key prescription_id visit_key medicine_code prescribed_quantity prescribed_at prescription_status",
        rx,
        "prescriptions.csv",
    )
    load(
        "pharmacy_dispensing",
        "dispense_id prescription_key medicine_code dispensed_quantity dispensed_at dispense_status",
        fills,
        "pharmacy_dispensing.csv",
    )
    load(
        "admission",
        "admission_id patient_key visit_key ward_id admitted_at discharged_at discharge_status",
        stays,
        "admissions_discharge.csv",
    )
    load(
        "bill",
        "bill_key bill_id visit_key bill_date consultation_charge lab_charge pharmacy_charge discount net_amount bill_status source_updated_at",
        bills,
        "bills.csv",
    )
    load(
        "payment",
        "payment_id bill_key payment_datetime amount payment_mode payment_status transaction_reference",
        payments,
        "payments.csv",
    )


def incidents(db):
    cases = {
        "pharmacy_dispensing.csv": [
            dict(dispense_id="BAD1", prescription_id="RX1", medicine_code="M0"),
            dict(dispense_id="BAD2", prescription_id="ABSENT", medicine_code="M1"),
        ],
        "payments.csv": [dict(payment_id="BAD3", bill_id="ABSENT")],
        "lab_orders.csv": [dict(lab_order_id="BAD4", visit_id="ABSENT")],
    }
    for attempt in range(2):
        for source, records in cases.items():
            if screen(db, source, records, "incident_16", "INC-16"):
                raise AssertionError("Invalid record passed")
        print(
            "Screen",
            attempt + 1,
            frame(
                db,
                "SELECT reason_code,COUNT(*) n FROM quarantine_records GROUP BY reason_code",
            ).to_dict("records"),
        )
    query = "SELECT bill_id,net_amount,collected,balance,payment_state FROM cp_billing WHERE bill_id='B1'"
    print("Before", frame(db, query).to_dict("records"))
    for _ in range(2):
        changed = correct_bill(
            db,
            "CAREPOINT",
            "B1",
            (650, 200, 100, 50, 900),
            datetime.combine(date.today(), datetime.min.time()),
            "incident_18",
        )
        print("Applied", changed, frame(db, query).to_dict("records"))
    with db.cursor() as cur:
        cur.execute("""INSERT INTO data_quality_results
          (run_id,batch_id,source_name,total_records,rejected_records,critical_errors,quality_status)
          SELECT run_id,batch_id,source_name,COUNT(*),COUNT(*),COUNT(*),'FAIL'
          FROM quarantine_records WHERE run_id='INC-16' GROUP BY run_id,batch_id,source_name""")


if __name__ == "__main__":
    if os.environ.get("DB_NAME") != DEMO:
        raise SystemExit("Use DB_NAME=carepoint_shreya_demo for this fixture only.")
    with connect(False) as db:
        with db.cursor() as cur:
            cur.execute(f"CREATE DATABASE IF NOT EXISTS {DEMO} CHARACTER SET utf8mb4")
            cur.execute(f"USE {DEMO}")
            cur.execute("SHOW TABLES")
            if cur.fetchall():
                raise SystemExit("Refusing to seed a nonempty database.")
        schema(db)
        script(db, (SQL / "views.sql").read_text())
        seed(db)
        incidents(db)
        db.commit()
