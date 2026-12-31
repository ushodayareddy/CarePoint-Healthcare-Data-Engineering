"""CarePoint initial snapshot. Trial by default. No deletes, schema changes or publication."""
import argparse
import csv
import hashlib
import io
from collections import Counter
from contextlib import closing
from decimal import Decimal
from pathlib import Path
from tempfile import TemporaryDirectory
from uuid import uuid4
from zipfile import ZipFile

from src.etl.source_map import snapshot, FILES, KEY, GLOBAL
from src.etl.warehouse19 import SPEC, require
from src.etl.mission_d import FIELDS, transform
from src.etl.check_handoff import check

BATCH = 'snapshot_after_batch_002'
XREF = 'patient_cross_reference'
PK = {t:t+'_key' for t in FILES}
PK.update(patient_cross_reference='cross_reference_key',pharmacy_dispensing='dispense_key')
CONTROLS = ['etl_run_control','etl_watermark','publication_status','data_quality_results',
            'quarantine_records','recovery_log']
MONEY = set('consultation_charge lab_charge pharmacy_charge discount net_amount amount confidence_score prescribed_quantity dispensed_quantity'.split())


def rows(cur,sql,args=()):
    cur.execute(sql,args)
    return cur.fetchall()


def insert(cur,t,items):
    cols = list(items[0])
    sql = f"INSERT INTO {t} ({','.join(cols)}) VALUES ({','.join(['%s']*len(cols))})"
    for i in range(0,len(items),400):
        cur.executemany(sql,[tuple(r[k] for k in cols) for r in items[i:i+400]])


def identity(t,r):
    return (None if t in GLOBAL else r['source_system'],r[KEY[t]])


def prepare(t,r,maps):
    if t in FIELDS:
        v = dict(zip(FIELDS[t],transform(t,r)))
        if t=='patient':
            v['active_flag']=1
        else:
            v['source_system']='CAREPOINT'
    else:
        key,fields,parents = SPEC[t]
        v = {k:r[k] or None for k in [key,*fields.split()]}
        system = r.get('source_system','CAREPOINT')
        v['source_system']=system
        if t not in ('doctor',XREF):
            v['source_updated_at']=r['updated_at'] or None
        for ref in parents.split():
            parent = XREF if ref=='identity' else ref
            field = 'patient_key' if ref=='identity' else PK[parent]
            val = r[KEY[parent]]
            v[field] = maps[parent][(None if parent in GLOBAL else system,val)] if val else None
    v['batch_id']=BATCH
    return v


def normalized(col,x):
    if x is None:
        return None
    if col in MONEY:
        return Decimal(str(x))
    return str(x)


def business(cur,data,write):
    maps={}
    for t,items in data.items():
        expected=[prepare(t,r,maps) for r in items]
        if write:
            insert(cur,t,expected)
        cols=list(expected[0])
        actual=rows(cur,f"SELECT {PK[t]},{','.join(cols)} FROM {t}")
        require(len(actual)==len(items),f'Count mismatch: {t}')
        indexed={}
        maps[t]={}
        for pk,*vals in actual:
            got=dict(zip(cols,vals))
            k=identity(t,got)
            indexed[k]=got
            maps[t][k]=got['patient_key'] if t==XREF else pk
        for record in expected:
            got=indexed[identity(t,record)]
            for col in cols:
                require(normalized(col,record[col])==normalized(col,got[col]),f'Mismatch: {t}.{col}')
        print(f'PASS | {t:26} {len(actual):6} rows verified',flush=True)
    balances=rows(cur,"""SELECT b.bill_key,b.net_amount,b.bill_status,
      COALESCE(SUM(CASE WHEN p.payment_status='SUCCESS' THEN p.amount ELSE 0 END),0)
      FROM bill b LEFT JOIN payment p ON p.bill_key=b.bill_key
      GROUP BY b.bill_key,b.net_amount,b.bill_status""")
    net=paid=excess=due=Decimal(0)
    states=Counter()
    for _,amount,status,received in balances:
        net+=amount
        paid+=received
        excess+=max(0,received-amount)
        due+=max(0,amount-received)
        label='OVERPAID' if received>amount else 'PAID' if received==amount else 'PARTIAL' if received else 'UNPAID'
        require(status==('PAID' if label=='OVERPAID' else label),'Unexpected reported status')
        states[label]+=1
    require((net,paid,due,excess)==(6016705,5605420,414785,3500),'Unexpected financial totals')
    require(states==dict(PAID=5868,PARTIAL=337,UNPAID=290,OVERPAID=140),'Category mismatch')
    print('Net bills',net,'| Collected',paid,'| Outstanding',due,'| Excess',excess)
    print('Computed',dict(states),'| Source statuses retained')


def run(db,data,score,mode):
    db.autocommit=True
    with closing(db.cursor()) as c:
        name,enabled=rows(c,'SELECT DATABASE(),@@foreign_key_checks')[0]
        require(name.lower()=='carepoint_healthcare_dw' and enabled==1,'Unexpected schema or disabled foreign keys')
        engines=dict(rows(c,"SELECT TABLE_NAME,ENGINE FROM information_schema.TABLES WHERE TABLE_SCHEMA=DATABASE()"))
        for t in [*FILES,*CONTROLS]:
            require(engines.get(t)=='InnoDB',f'Missing InnoDB table {t}')
        require(rows(c,"SELECT GET_LOCK('carepoint_snapshot25',0)")[0][0]==1,'Loader already running')
        db.start_transaction()
        try:
            if mode=='verify':
                business(c,data,False)
                require(rows(c,"SELECT COUNT(*) FROM etl_run_control WHERE batch_id=%s AND status='SUCCESS'",(BATCH,))[0][0]==12,'Missing audit rows')
                db.rollback()
                print('VERIFY PASS | Existing values match | No writes')
                return
            for t in [*FILES,*CONTROLS]:
                require(not rows(c,f'SELECT 1 FROM {t} LIMIT 1 FOR UPDATE'),f'{t} already populated. Use --verify. No rows replaced.')
            rid=uuid4().hex
            print('Run',rid,'|',mode)
            for stem in FILES.values():
                c.execute("INSERT INTO etl_run_control (run_id,batch_id,source_name,load_mode,status) VALUES (%s,%s,%s,'FULL','RUNNING')",(rid,BATCH,stem+'.csv'))
            business(c,data,True)
            for t,stem in FILES.items():
                filename=stem+'.csv'
                n=len(data[t])
                c.execute("UPDATE etl_run_control SET end_time=NOW(6),status='SUCCESS',rows_read=%s,rows_inserted=%s WHERE run_id=%s AND source_name=%s",(n,n,rid,filename))
                if t in FIELDS:
                    c.execute("INSERT INTO etl_watermark (source_name,watermark_column,last_source_sequence,last_batch_id,last_successful_run_id) VALUES (%s,'batch_sequence',2,'batch_002',%s)",(filename,rid))
            fields='batch_id source_name total_records accepted_records rejected_records duplicate_records unresolved_records late_arriving_records critical_errors warning_count quality_score quality_status'.split()
            insert(c,'data_quality_results',[dict(run_id=rid+'_'+r['batch_id'],**{k:r[k] for k in fields}) for r in score])
            c.execute("""INSERT INTO publication_status (run_id,batch_id,dataset_name,quality_status,reconciliation_status,publication_status,blocking_reason)
              VALUES (%s,%s,'CarePoint','WARNING','PENDING','PENDING','Review 140 excess payments and complete team reconciliation')""",(rid,BATCH))
            require(rows(c,"SELECT SUM(rows_inserted) FROM etl_run_control")[0][0]==59105,'Audit mismatch')
            if mode=='apply':
                db.commit()
                print('COMMIT PASS | 59105 business rows | Publication PENDING')
            else:
                db.rollback()
                require(all(not rows(c,f'SELECT 1 FROM {t} LIMIT 1') for t in [*FILES,*CONTROLS]),'Rollback check failed')
                print('TRIAL PASS | 59105 business rows checked | Rollback verified')
        except BaseException:
            db.rollback()
            raise


def main():
    cli=argparse.ArgumentParser()
    cli.add_argument('archive',type=Path)
    group=cli.add_mutually_exclusive_group()
    group.add_argument('--apply',action='store_true')
    group.add_argument('--verify',action='store_true')
    args=cli.parse_args()
    path=args.archive.expanduser()
    require(hashlib.sha256(path.read_bytes()).hexdigest()=='a101986d5a1c2255a1db9d464245fa1acd4a91bea441d4b9cd839994f910d06b','Expected original Jyothsna handoff ZIP')
    check(path)
    with ZipFile(path) as z, TemporaryDirectory() as tmp:
        for stem in FILES.values():
            (Path(tmp)/(stem+'.csv')).write_bytes(z.read(f'data/clean/{BATCH}/{stem}.csv'))
        data=snapshot(Path(tmp))
        score=list(csv.DictReader(io.StringIO(z.read('Evidence/Jyothsna/corrected_scorecard.csv').decode('utf-8-sig'))))
    require(sum(map(len,data.values()))==59105 and len(score)==22,'Unexpected source size')
    require(not any(int(r['critical_errors']) for r in score),'Critical source errors')
    from config.database import get_connection
    with closing(get_connection()) as db:
        run(db,data,score,'apply' if args.apply else 'verify' if args.verify else 'trial')


if __name__=='__main__':
    main()
