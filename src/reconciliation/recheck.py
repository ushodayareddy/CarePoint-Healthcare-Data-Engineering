"""Recheck accepted demo rows separately from rejected incident inputs."""

from .analytics import connect
from .demo import DEMO

CHECKS = {
    "payments.csv": (
        "payment t LEFT JOIN bill b USING(bill_key)",
        "b.bill_key IS NULL",
    ),
    "lab_orders.csv": (
        "lab_order l LEFT JOIN visit v USING(visit_key)",
        "v.visit_key IS NULL",
    ),
    "pharmacy_dispensing.csv": (
        "pharmacy_dispensing f LEFT JOIN prescription p USING(prescription_key,medicine_code)",
        "p.prescription_key IS NULL",
    ),
}


def recheck(db):
    if db.database.lower() != DEMO:
        raise ValueError("Rechecks are for the synthetic demo only")
    with db.cursor() as cur:
        for source, (joins, invalid) in CHECKS.items():
            cur.execute(f"SELECT COUNT(*),COALESCE(SUM({invalid}),0) FROM {joins}")
            total, errors = cur.fetchone()
            if not total or errors:
                raise ValueError(f"Failed link check for {source}")
            cur.execute(
                """UPDATE quarantine_records SET resolution_status='REJECTED',
                resolved_at=NOW(),resolution_notes='Excluded from demo warehouse. Parent links revalidated.'
                WHERE run_id='INC-16' AND source_name=%s AND resolution_status='PENDING'""",
                (source,),
            )
            cur.execute(
                """SELECT COUNT(*) FROM quarantine_records WHERE run_id='INC-16'
                AND source_name=%s AND resolution_status='REJECTED'""",
                (source,),
            )
            rejected = cur.fetchone()[0]
            cur.execute(
                """INSERT INTO data_quality_results
                (run_id,batch_id,source_name,total_records,accepted_records,rejected_records,
                 warning_count,quality_score,quality_status)
                VALUES ('RECHECK-16','demo_recheck',%s,%s,%s,%s,%s,%s,%s)
                ON DUPLICATE KEY UPDATE checked_at=NOW(6),total_records=%s,accepted_records=%s,
                rejected_records=%s,warning_count=%s,quality_score=%s,quality_status=%s""",
                (
                    source,
                    *(
                        (
                            total + rejected,
                            total,
                            rejected,
                            rejected,
                            100 * total / (total + rejected),
                            "WARNING" if rejected else "PASS",
                        )
                        * 2
                    ),
                ),
            )
            print(
                source,
                total,
                "valid parent links,",
                rejected,
                "rejected outside warehouse",
            )


if __name__ == "__main__":
    with connect() as db:
        recheck(db)
        db.commit()
