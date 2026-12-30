"""CarePoint Mission D. Default to isolated MySQL temporary tables."""
import argparse
import csv
import json
import logging
from contextlib import closing
from datetime import date, datetime
from pathlib import Path
from uuid import uuid4
from src.etl.atomic_load import atomic_load

FIELDS = {
    'department': 'department_id department_name department_type active_flag'.split(),
    'patient': 'canonical_patient_id name_token dob gender_code phone_token city registration_date source_updated_at'.split()
}


def extract(path):
    with path.open(encoding='utf-8-sig', newline='') as stream:
        reader = csv.DictReader(stream, strict=True)
        if not reader.fieldnames or len(reader.fieldnames) != len(set(reader.fieldnames)):
            raise ValueError(f'Invalid header in {path.name}')
        return list(reader)


def transform(table, row):
    if None in row or None in row.values():
        raise ValueError('Malformed CSV row')
    r = {k: v.strip() or None for k,v in row.items()}
    if table == 'department':
        r['active_flag'] = {'true':1,'false':0,'1':1,'0':0}[(r['active_flag'] or '').lower()]
        if not r['department_name'] or not r['department_type']:
            raise ValueError('Incomplete department')
    else:
        if r.get('resolution_status','MATCHED') != 'MATCHED':
            raise ValueError('Unresolved identity')
        r['registration_date'] = date.fromisoformat(r['registration_date'])
        r['dob'] = date.fromisoformat(r['dob']) if r['dob'] else None
        if r['dob'] and r['dob'] > r['registration_date']:
            raise ValueError('DOB after registration')
        stamp = datetime.fromisoformat(r['updated_at'])
        if stamp.tzinfo or stamp.microsecond:
            raise ValueError('Expected UTC timestamp at second precision')
        r['source_updated_at'] = stamp
    values = tuple(r[k] for k in FIELDS[table])
    if not values[0]:
        raise ValueError('Missing business key')
    return values


def load(cur, target, table, values, batch):
    key, *cols = FIELDS[table]
    cur.execute(f"SELECT {','.join(cols)} FROM {target} WHERE {key}=%s FOR UPDATE", (values[0],))
    previous = cur.fetchone()
    if previous is None:
        names = FIELDS[table]+['batch_id']
        cur.execute(f"INSERT INTO {target} ({','.join(names)}) VALUES ({','.join(['%s']*len(names))})",values+(batch,))
        return 'inserted'
    if tuple(previous) == values[1:]:
        return 'skipped'
    if table == 'patient' and previous[-1]:
        if previous[-1] > values[-1]:
            return 'skipped'
        if previous[-1] == values[-1]:
            raise ValueError('Conflicting patient versions at same timestamp')
    assignments = ','.join(c+'=%s' for c in cols)
    cur.execute(f"UPDATE {target} SET {assignments},batch_id=%s WHERE {key}=%s",values[1:]+(batch,values[0]))
    return 'updated'


def run_source(db, cfg, root, batch, filename, table, prefix, run):
    mode = cfg['batches'][batch]
    sequence = int(batch.removeprefix('batch_'))
    control, marks = prefix+'etl_run_control', prefix+'etl_watermark'
    counts = dict(inserted=0,updated=0,skipped=0,rejected=0)
    total = 0
    with atomic_load(db) as cur:
        cur.execute(f"INSERT INTO {control} (run_id,batch_id,source_name,load_mode,status) VALUES (%s,%s,%s,%s,'RUNNING')",(run,batch,filename,mode))
    try:
        raw = extract(root/batch/filename)
        total = len(raw)
        if not total:
            raise ValueError('Empty input')
        with atomic_load(db) as cur:
            cur.execute(f"SELECT last_source_sequence FROM {marks} WHERE source_name=%s FOR UPDATE",(filename,))
            mark = cur.fetchone()
            old = mark[0] if mark else None
            if old is None and mode != 'FULL':
                raise ValueError('Run full batch first')
            if old is not None and sequence <= old:
                counts['skipped'] = total
            else:
                if old is not None and sequence != old+1:
                    raise ValueError('Missing intermediate batch')
                seen = set()
                for line,row in enumerate(raw,2):
                    try:
                        values = transform(table,row)
                        if values[0].casefold() in seen:
                            raise ValueError('Duplicate business key')
                        seen.add(values[0].casefold())
                    except (KeyError,TypeError,ValueError) as error:
                        logging.warning('%s line %s rejected (%s)',filename,line,type(error).__name__)
                        counts['rejected'] += 1
                        continue
                    counts[load(cur,prefix+table,table,values,batch)] += 1
                if counts['rejected'] > cfg['max_rejected'] or counts['rejected']==total:
                    raise ValueError('Rejection threshold exceeded. Check clean input headers and values.')
                if mark:
                    cur.execute(f"UPDATE {marks} SET last_source_sequence=%s,last_successful_run_id=%s,last_batch_id=%s WHERE source_name=%s",(sequence,run,batch,filename))
                else:
                    cur.execute(f"INSERT INTO {marks} (source_name,watermark_column,last_source_sequence,last_successful_run_id,last_batch_id) VALUES (%s,'batch_sequence',%s,%s,%s)",(filename,sequence,run,batch))
            status = 'PARTIAL_SUCCESS' if counts['rejected'] else 'SUCCESS'
            cur.execute(f"UPDATE {control} SET status=%s,end_time=NOW(6),rows_read=%s,rows_inserted=%s,rows_updated=%s,rows_skipped=%s,rows_rejected=%s WHERE run_id=%s AND source_name=%s",(status,total,*counts.values(),run,filename))
    except Exception as error:
        summary = str(error) if type(error) is ValueError else type(error).__name__
        with atomic_load(db) as cur:
            cur.execute(f"UPDATE {control} SET status='FAILED',end_time=NOW(6),rows_read=%s,rows_rejected=%s,error_summary=%s WHERE run_id=%s AND source_name=%s",(total,counts['rejected'],summary,run,filename))
        raise
    print(batch,mode,table,'read',total,counts)
    return tuple(counts.values())


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument('--live-batch',help='Explicitly write a configured clean batch to warehouse tables')
    args = parser.parse_args()
    cfg = json.loads(Path('config/mission_d.json').read_text())
    if set(cfg['sources'].values()) != set(FIELDS):
        raise ValueError('Unexpected target mapping')
    from config.database import get_connection
    with closing(get_connection()) as db:
        demo = args.live_batch is None
        prefix = 'cp_demo_'+uuid4().hex[:10]+'_' if demo else ''
        root = Path(cfg['demo_root' if demo else 'source_root'])
        if demo:
            with closing(db.cursor()) as cur:
                for name in [*FIELDS,'etl_watermark','etl_run_control']:
                    cur.execute(f'CREATE TEMPORARY TABLE {prefix}{name} LIKE {name}')
            db.commit()
        batches = ['batch_001','batch_002','batch_002'] if demo else [args.live_batch]
        for i,batch in enumerate(batches):
            run = uuid4().hex
            for filename,table in cfg['sources'].items():
                result = run_source(db,cfg,root,batch,filename,table,prefix,run)
                if demo and result != [(2,0,0,0),(1,1,0,0),(0,0,2,0)][i]:
                    raise AssertionError(result)
        if demo:
            with closing(db.cursor()) as cur:
                for name,expected in [('department',3),('patient',3),('etl_run_control',6),('etl_watermark',2)]:
                    cur.execute(f'SELECT COUNT(*) FROM {prefix}{name}')
                    if cur.fetchone()[0] != expected:
                        raise AssertionError(name)
            print('DEMO PASSED | Full load, incremental load and replay | Temporary tables only')


if __name__ == '__main__':
    main()
