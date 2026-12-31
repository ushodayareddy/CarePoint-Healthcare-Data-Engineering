"""Pre-load check against already loaded parents in the same source namespace."""

import json
from decimal import Decimal
from datetime import datetime

PARENTS = {
    "pharmacy_dispensing.csv": (
        "dispense_id",
        "prescription_id",
        "prescription",
        "UNMATCHED_DISPENSING",
    ),
    "lab_orders.csv": ("lab_order_id", "visit_id", "visit", "LAB_WITHOUT_VISIT"),
    "payments.csv": ("payment_id", "bill_id", "bill", "ORPHAN_PAYMENT"),
}


def screen(db, source, records, batch, run):
    """Return accepted rows, quarantine exceptions once per run. Caller owns transaction."""
    key, ref, table, missing = PARENTS[source]
    accepted = []
    with db.cursor() as cur:
        extra = ", medicine_code" if table == "prescription" else ""
        cur.execute(f"SELECT source_system,{ref}{extra} FROM {table}")
        parents = {(system, ident): rest for system, ident, *rest in cur.fetchall()}
        for row in records:
            parent = parents.get((row.get("source_system", "CAREPOINT"), row.get(ref)))
            reason = None
            if parent is None:
                reason = missing
            elif extra and row.get("medicine_code") != parent[0]:
                reason = "MEDICINE_MISMATCH"
            if not reason:
                accepted.append(row)
                continue
            fields = (str(row[key]), reason, run, batch, source)
            cur.execute(
                """INSERT INTO quarantine_records
                (source_record_id,reason_code,run_id,batch_id,source_name,severity,original_record)
                SELECT %s,%s,%s,%s,%s,'CRITICAL',%s WHERE NOT EXISTS
                (SELECT 1 FROM quarantine_records WHERE source_record_id=%s AND reason_code=%s
                AND run_id=%s AND batch_id=%s AND source_name=%s
                AND COALESCE(original_record->>'$.source_system','CAREPOINT')=%s)""",
                (
                    *fields,
                    json.dumps(row, default=str),
                    *fields,
                    row.get("source_system", "CAREPOINT"),
                ),
            )
    return accepted


def correct_bill(db, system, bill_id, charges, updated_at, batch):
    """Apply a newer, balanced source revision in the caller's transaction."""
    consultation, lab, pharmacy, discount, net = map(Decimal, map(str, charges))
    if (
        min(consultation, lab, pharmacy, discount, net) < 0
        or consultation + lab + pharmacy - discount != net
    ):
        raise ValueError("Invalid bill totals")
    version = datetime.fromisoformat(str(updated_at))
    with db.cursor() as cur:
        cur.execute(
            """SELECT source_updated_at FROM bill
                       WHERE source_system=%s AND bill_id=%s FOR UPDATE""",
            (system, bill_id),
        )
        old = cur.fetchone()
        if old is None:
            raise KeyError(bill_id)
        if old[0] and old[0] >= version:
            return False
        cur.execute(
            """UPDATE bill SET consultation_charge=%s,lab_charge=%s,pharmacy_charge=%s,
                       discount=%s,net_amount=%s,source_updated_at=%s,batch_id=%s
                       WHERE source_system=%s AND bill_id=%s""",
            (
                consultation,
                lab,
                pharmacy,
                discount,
                net,
                version,
                batch,
                system,
                bill_id,
            ),
        )
        return True
