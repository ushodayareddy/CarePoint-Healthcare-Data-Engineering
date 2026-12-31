"""Read the clean handoff archive without changing the project data directories."""
from collections import Counter, defaultdict
from decimal import Decimal as D
from pathlib import Path
from tempfile import TemporaryDirectory
from zipfile import ZipFile
import csv
import json
import sys

from src.etl.source_map import FILES, KEY, GLOBAL, snapshot


def require(condition, msg):
    if not condition:
        raise ValueError(msg)


def check(path):
    with TemporaryDirectory() as work, ZipFile(path) as z:
        folder = Path(work)
        summary = json.loads(z.read('Evidence/Jyothsna/corrected_quality_summary.json'))
        for stem in FILES.values():
            name = stem+'.csv'
            (folder/name).write_bytes(z.read('data/clean/snapshot_after_batch_002/'+name))
        data = snapshot(folder)
        print('Table | Baseline | New | Existing keys | Snapshot')
        total = Counter()
        for table,stem in FILES.items():
            def keyed(rows):
                result = {}
                for row in rows:
                    key = (None if table in GLOBAL else row.get('source_system','CAREPOINT'),row[KEY[table]])
                    require(key not in result, f'Duplicate key in {table}')
                    result[key] = row
                return result
            def read(batch):
                lines = z.read('data/clean/'+batch+'/'+stem+'.csv').decode('utf-8-sig').splitlines(keepends=True)
                return keyed(csv.DictReader(lines))
            base,delta = read('batch_001'),read('batch_002')
            merged = {**base, **delta}
            require(merged == read('snapshot_after_batch_002'), f'Batch mismatch in {table}')
            require(len(merged)==summary['final_snapshot_rows'][stem], 'Summary mismatch '+stem)
            counts = dict(base=len(base),new=len(delta.keys()-base.keys()),existing=len(delta.keys()&base.keys()),final=len(merged))
            print(table,*counts.values(),sep=' | ')
            total.update(counts)
        print('TOTAL',*total.values(),sep=' | ')
        paid = defaultdict(D)
        tx = set()
        for p in data['payment']:
            ref = p['source_system'],p['transaction_reference']
            require(ref not in tx,'Duplicate transaction reference')
            tx.add(ref)
            if p['payment_status']=='SUCCESS':
                paid[p['source_system'],p['bill_id']] += D(p['amount'])
        net = D(0)
        buckets = Counter()
        differences = Counter()
        excess = outstanding = D(0)
        for bill in data['bill']:
            amount = D(bill['net_amount'])
            require(amount==sum(D(bill[k]) for k in ['consultation_charge','lab_charge','pharmacy_charge'])-D(bill['discount']), 'Bill arithmetic mismatch')
            net += amount
            collected = paid[bill['source_system'],bill['bill_id']]
            state = 'OVERPAID' if collected>amount else 'PAID' if collected==amount else 'UNPAID' if not collected else 'PARTIAL'
            buckets[state]+=1
            excess += max(collected-amount, D(0))
            outstanding += max(amount-collected, D(0))
            if state!=bill['bill_status']:
                differences[(bill['bill_status'],state)] += 1
        receipts = sum(paid.values())
        require(receipts==D(summary['successful_payment_total']), 'Payment total mismatch')
        print('Net bills',net,'| Successful payments',receipts,'| Net gap',net-receipts)
        print('Computed payment categories',dict(buckets))
        print("Gross outstanding",outstanding,"| Excess payments",excess)
        print("Status differences (reported, computed)",dict(differences))
        print('Source quality',summary['publication_gate']['quality_status'])
        print('PASS | Batch reconstruction and source mapping | No MySQL writes')
        print('Warehouse reconciliation and publication still pending')


if __name__ == '__main__':
    check(Path(sys.argv[1]).expanduser())
