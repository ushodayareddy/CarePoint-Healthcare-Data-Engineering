"""CarePoint | Step 19 | Add missing rows or reject conflicts in a single transaction."""
import json
import re
from collections import Counter
from contextlib import closing
from pathlib import Path
from uuid import uuid4

from src.etl.atomic_load import atomic_load
from src.etl.mission_d import run_source

# Business key, accepted scalar columns, parent references in dependency order.
SPEC = {
    'doctor': ('doctor_id', 'doctor_name_token specialization active_flag', 'department'),
    'patient_cross_reference': ('source_patient_id', 'match_method confidence_score resolution_status resolution_reason', 'patient'),
    'appointment': ('appointment_id', 'appointment_datetime status', 'identity department doctor'),
    'visit': ('visit_id', 'checkin_time consultation_start consultation_end visit_status', 'identity department appointment'),
    'lab_order': ('lab_order_id', 'test_code ordered_at sample_collected_at result_ready_at lab_status', 'visit'),
    'prescription': ('prescription_id', 'medicine_code prescribed_quantity prescribed_at prescription_status', 'visit'),
    'pharmacy_dispensing': ('dispense_id', 'medicine_code dispensed_quantity dispensed_at dispense_status', 'prescription'),
    'admission': ('admission_id', 'ward_id admitted_at discharged_at discharge_status', 'identity visit'),
    'bill': ('bill_id', 'bill_date consultation_charge lab_charge pharmacy_charge discount net_amount bill_status', 'visit'),
    'payment': ('payment_id', 'payment_datetime amount payment_mode payment_status transaction_reference', 'bill')
}


def require(ok, message):
    if not ok:
        raise ValueError(message)


def lookup(cur, prefix, parent, row, values):
    source = row.get('source_system', 'CAREPOINT')
    column = parent + '_key'
    field = parent + '_id'
    match = {}
    if parent == 'identity':
        parent, column, field = 'patient_cross_reference', 'patient_key', 'source_patient_id'
        match.update(resolution_status='MATCHED', source_system=source)
    elif parent == 'patient':
        field = 'canonical_patient_id'
    elif parent not in ('department', 'doctor'):
        match['source_system'] = source
    if parent == 'prescription':
        match['medicine_code'] = row['medicine_code']
    if parent in ('appointment', 'visit', 'doctor'):
        for key in ('patient_key', 'department_key'):
            if key in values and not (parent == 'doctor' and key == 'patient_key'):
                match[key] = values[key]
    value = row.get(field)
    if value is None and (parent == 'appointment' or
                          (parent == 'visit' and 'admission_id' in row)):
        return column, None
    require(value, f'Missing {field}')
    match[field] = value
    where = ' AND '.join(f'{k}=%s' for k in match)
    cur.execute(f'SELECT {column} FROM {prefix}{parent} WHERE {where}', tuple(match.values()))
    found = cur.fetchall()
    require(len(found) == 1 and found[0][0] is not None, f'Unresolved reference to {parent}')
    return column, found[0][0]


def load_related(db, prefix, payload, batch):
    require(re.fullmatch(r'wh19_[0-9a-f]{12}_', prefix), 'Expected isolated demo prefix')
    require(set(payload) <= set(SPEC), 'Unknown table')
    counts = Counter()
    with atomic_load(db) as cur:
        for table, (key, fields, parents) in SPEC.items():
            for row in payload.get(table, []):
                require(row.get(key), f'Missing {key}')
                if table == 'patient_cross_reference':
                    require(row.get('resolution_status') == 'MATCHED', 'Identity requires review')
                data = {key: row[key], 'source_system': row.get('source_system','CAREPOINT')}
                for field in fields.split():
                    if field in row:
                        data[field] = row[field]
                for parent in parents.split():
                    col, value = lookup(cur, prefix, parent, row, data)
                    data[col] = value
                target = prefix + table
                keys = [key] if table == 'doctor' else [key,'source_system']
                where = ' AND '.join(f'{k}=%s' for k in keys)
                same = ' AND '.join(f'({k} <=> %s)' for k in data)
                cur.execute(f'SELECT {same} FROM {target} WHERE {where} FOR UPDATE',
                            tuple(data.values()) + tuple(data[k] for k in keys))
                existing = cur.fetchall()
                if existing:
                    require(existing == [(1,)], f'Conflicting business key in {table}')
                    counts['skipped'] += 1
                    continue
                data['batch_id'] = batch
                placeholders = ','.join(['%s'] * len(data))
                cur.execute(f"INSERT INTO {target} ({','.join(data)}) VALUES ({placeholders})",
                            tuple(data.values()))
                counts['inserted'] += 1
    return counts


def demo(db):
    cfg = json.loads(Path('config/mission_d.json').read_text())
    root = Path('tests/fixtures/mission_d')
    payload = json.loads(Path('tests/fixtures/warehouse19.json').read_text())
    require(set(payload) == set(SPEC), 'Incomplete fixture')
    prefix = 'wh19_' + uuid4().hex[:12] + '_'
    db.autocommit = True

    def query(sql):
        with closing(db.cursor()) as cur:
            cur.execute(sql.replace('@', prefix))
            return cur.fetchall()

    print('CarePoint | Step 19 | Synthetic records, temporary tables only')
    with closing(db.cursor()) as cur:
        for name in ['department','patient','etl_watermark','etl_run_control',*SPEC]:
            cur.execute(f'CREATE TEMPORARY TABLE {prefix}{name} LIKE {name}')
    for name in ('department','patient'):
        result = run_source(db,cfg,root,'batch_001',name+'_master.csv',name,prefix,uuid4().hex)
        require(result == (2,0,0,0), 'Baseline fixture mismatch')
    print('PASS | Existing loaders seeded two patients and two departments')

    def snapshot():
        return {t:query(f'SELECT * FROM @{t} ORDER BY 1') for t in SPEC}

    broken = dict(payload)
    broken['payment'] = [dict(payload['payment'][0],bill_id='NO_SUCH_BILL')]
    try:
        load_related(db,prefix,broken,'batch_001')
    except ValueError as exc:
        require(str(exc)=='Unresolved reference to bill', str(exc))
    else:
        raise RuntimeError('Orphan payment accepted')
    require(not any(snapshot().values()), 'Partial rows survived failure')
    print('PASS | Missing bill rejected, all preceding related writes rolled back')
    require(load_related(db,prefix,payload,'batch_001') == {'inserted':10}, 'Load mismatch')
    before = snapshot()
    for table, rows in before.items():
        require(len(rows)==1, f'Unexpected row count in {table}')
        print(f'PASS | {table:26} 1 row')
    require(load_related(db,prefix,payload,'batch_001') == {'skipped':10}, 'Replay mismatch')
    require(snapshot()==before, 'Replay changed records')
    print('PASS | Replay skipped 10 rows and preserved all values')
    totals = query("""SELECT b.net_amount, SUM(p.amount)
                      FROM @bill b JOIN @payment p ON b.bill_key=p.bill_key
                      WHERE p.payment_status='SUCCESS'
                      GROUP BY b.bill_key,b.net_amount""")
    require(totals == [(750,750)], 'Payment reconciliation failed')
    print('PASS | Net bill 750.00 | Successful payments 750.00 | Difference 0.00')
    print('STEP 19 PASSED | 12 business tables | 14 rows | Temporary data only')


if __name__ == '__main__':
    from config.database import get_connection
    with closing(get_connection()) as db:
        demo(db)
