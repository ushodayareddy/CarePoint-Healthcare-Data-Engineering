"""Deterministic, entirely synthetic source exports; no real names or numbers."""
import argparse
from datetime import datetime,timedelta
from pathlib import Path
from copy import deepcopy
from src.quality.jyothsna_contract import ROOT, FIELDS, RAW, BATCHES, write_rows, file_sha
import json

def stamp(d): return d.strftime('%Y-%m-%d %H:%M:%S')
def day(d): return d.strftime('%Y-%m-%d')
def row(**kw): return {k:str(v) for k,v in kw.items()}
def p(i,system='CAREPOINT',pid=None,update=False):
    return row(source_system=system,patient_id=pid or f'PAT{i:06}',name_token=f'NAME_TOKEN_{i:06}',
               dob=f'{1950+i%50:04}-{1+i%12:02}-{1+i%28:02}',gender_code=('F','M','X')[i%3],
               phone_token=f'PHONE_TOKEN_{i:06}',city=('Tirupati','Kurnool','Hyderabad','Nandyal')[i%4] if not update else 'Vijayawada',
               registration_date='2026-11-01' if i<=5200 else '2026-12-30',
               updated_at='2026-12-30 08:00:00' if update else ('2026-11-01 08:00:00' if i<=5200 else '2026-12-30 08:00:00'))
def generate():
    a={t:[] for t in RAW}; b={t:[] for t in RAW}
    depts=['Cardiology','General Medicine','Emergency','Orthopedics','Pediatrics','Neurology','Diagnostics','Surgery']
    for i,name in enumerate(depts,1):
        a['department_master'].append(row(department_id=f'D{i:02}',department_name=name,department_type='ER' if i==3 else 'OPD',active_flag=1))
        for j in range(1,6):
            a['doctor_master'].append(row(doctor_id=f'DR{i:02}{j:02}',department_id=f'D{i:02}',doctor_name_token=f'DOCTOR_TOKEN_{i:02}{j:02}',specialization=name,active_flag=1))
    b['department_master']=[row(department_id='D09',department_name='Rehabilitation',department_type='OPD',active_flag=1),
                            dict(a['department_master'][0],department_name='Cardiology Services')]
    b['doctor_master']=[row(doctor_id='DR0901',department_id='D09',doctor_name_token='DOCTOR_TOKEN_0901',specialization='Rehabilitation',active_flag=1)]
    a['patient_master']=[p(i) for i in range(1,5201)]
    # The same literal ID in another source identifies a different person.
    a['patient_master'] += [p(2,'SATELLITE','PAT000001')]
    a['patient_master'] += [p(i,'SATELLITE',f'SAT{i:06}') for i in range(1,101)]
    # Optional attributes may be absent, without discarding a proven identity.
    a['patient_master'][79]['city']=''
    b['patient_master']=[p(i,update=True) for i in range(201,241)]+[p(i) for i in range(5201,5401)]
    def operations(out,start,n,completed,new=False):
        base=datetime(2026,12,30,8) if new else datetime(2026,12,1,8)
        for j in range(n):
            i=start+j
            system='SATELLITE' if (not new and j in (0,1,2)) else 'CAREPOINT'
            pi=5201+j%200 if new else 1+j%5200
            pid=f'PAT{pi:06}' if system=='CAREPOINT' else ('PAT000001' if j==0 else f'SAT{pi:06}')
            dept=9 if new and j%5==0 else 1+j%8
            doctor=f'DR{dept:02}01'
            ts=base+timedelta(days=(0 if new else j%28),minutes=(j*7)%600)
            ap=f'AP{i:07}'; vi=f'V{i:07}'; rx=f'RX{i:07}'; lab=f'L{i:07}'; bill=f'B{i:07}'
            out['appointments'].append(row(source_system=system,appointment_id=ap,patient_id=pid,department_id=f'D{dept:02}',doctor_id=doctor,appointment_datetime=stamp(ts),status='COMPLETED' if j<completed else ['CONFIRMED','CANCELLED','NO_SHOW'][j%3],updated_at=stamp(ts+timedelta(hours=2))))
            if j>=completed: continue
            out['visits'].append(row(source_system=system,visit_id=vi,appointment_id='' if j%97==0 else ap,patient_id=pid,department_id=f'D{dept:02}',checkin_time=stamp(ts-timedelta(minutes=5)),consultation_start=stamp(ts+timedelta(minutes=j%31)),consultation_end=stamp(ts+timedelta(minutes=j%31+15)),visit_status='COMPLETED',updated_at=stamp(ts+timedelta(hours=2))))
            if j%4!=3:
                collected=ts+timedelta(minutes=45); ready=collected+timedelta(hours=2+j%5)
                pending=not new and j in (8,12,16)
                out['lab_orders'].append(row(source_system=system,lab_order_id=lab,visit_id=vi,test_code=f'TEST{1+j%12:02}',ordered_at=stamp(ts+timedelta(minutes=30)),sample_collected_at=stamp(collected),result_ready_at='' if pending else stamp(ready),lab_status='COLLECTED' if pending else 'RESULT_READY',updated_at=stamp(collected if pending else ready)))
            qty=2+j%7; med=f'MED{1+j%20:03}'
            out['prescriptions'].append(row(source_system=system,prescription_id=rx,visit_id=vi,medicine_code=med,prescribed_quantity=qty,prescribed_at=stamp(ts+timedelta(minutes=50)),prescription_status='ISSUED',updated_at=stamp(ts+timedelta(minutes=50))))
            if j%31:
                disp=qty-1 if j%17==0 else qty+1 if j%41==0 else qty
                out['pharmacy_dispensing'].append(row(source_system=system,dispense_id=f'DS{i:07}',prescription_id=rx,medicine_code=med,dispensed_quantity=disp,dispensed_at=stamp(ts+timedelta(minutes=65)),dispense_status='PARTIAL' if disp<qty else 'DISPENSED',updated_at=stamp(ts+timedelta(minutes=65))))
            if j%8==0:
                admitted=ts+timedelta(hours=2); discharge=admitted+timedelta(days=1+j%4)
                pending=j%32==0 or new
                out['admissions_discharge'].append(row(source_system=system,admission_id=f'AD{i:07}',patient_id=pid,visit_id=vi,ward_id=f'W{1+j%6}',admitted_at=stamp(admitted),discharged_at='' if pending else stamp(discharge),discharge_status='ADMITTED' if pending else 'DISCHARGED',updated_at=stamp(admitted if pending else discharge)))
            if j%41==40: continue
            c=400+(j%6)*50;l=250 if j%4!=3 else 0;ph=100+(qty*20);d=50 if j%9==0 else 0;net=c+l+ph-d
            status='UNPAID' if j%23==0 else 'PARTIAL' if j%19==0 else 'PAID'
            out['bills'].append(row(source_system=system,bill_id=bill,visit_id=vi,bill_date=day(ts),consultation_charge=c,lab_charge=l,pharmacy_charge=ph,discount=d,net_amount=net,bill_status=status,updated_at=stamp(ts+timedelta(minutes=70))))
            if j%23:
                amount=net//2 if j%19==0 else net+25 if j%43==0 else net
                out['payments'].append(row(source_system=system,payment_id=f'PAY{i:07}',bill_id=bill,payment_datetime=stamp(ts+timedelta(minutes=80)),amount=amount,payment_mode=('UPI','CARD','CASH')[j%3],payment_status='SUCCESS',transaction_reference=f'TXN{i:07}',updated_at=stamp(ts+timedelta(minutes=80))))
            if j%47==0:
                out['payments'].append(row(source_system=system,payment_id=f'FAIL{i:07}',bill_id=bill,payment_datetime=stamp(ts+timedelta(minutes=75)),amount=net,payment_mode='CARD',payment_status='FAILED',transaction_reference=f'FAILED-TXN{i:07}',updated_at=stamp(ts+timedelta(minutes=75))))
    operations(a,1,8500,6500)
    operations(b,8501,400,300,True)
    for x in a['lab_orders']:
        if x['lab_status']=='COLLECTED':
            b['lab_orders'].append(dict(x,result_ready_at='2026-12-30 07:00:00',lab_status='RESULT_READY',updated_at='2026-12-30 07:00:00'))
    # Revises an existing bill while preserving earlier successful payments for reconciliation.
    old=a['bills'][2]
    b['bills'].append(dict(old,consultation_charge=str(int(old['consultation_charge'])+75),net_amount=str(int(old['net_amount'])+75),bill_status='PARTIAL',updated_at='2026-12-30 09:00:00'))
    return {'batch_001':a,'batch_002':b}

def inject(data):
    a=data['batch_001']; b=data['batch_002']; changes=[]
    def append(t, x, label, batch='batch_001'):
        data[batch][t].append(x); changes.append((batch,t,label,'VOID_SYNTHETIC_EXTRA'))
    def mutate(t,n,delta,label,batch='batch_001'):
        data[batch][t][n].update(delta);changes.append((batch,t,label,'REISSUE_ORIGINAL'))
    # Formatting variants are resolvable, not rejected.
    mutate('appointments',10,{'status':' complete ','appointment_datetime':datetime.strptime(a['appointments'][10]['appointment_datetime'],'%Y-%m-%d %H:%M:%S').strftime('%d/%m/%Y %H:%M:%S')},'FORMAT_VARIANT')
    mutate('patient_master',11,{'gender_code':' female ','city':'  '+a['patient_master'][11]['city']+'  '},'STANDARDISE')
    append('patient_master',dict(a['patient_master'][15]),'EXACT_DUPLICATE')
    append('patient_master',p(5300, pid='PAT000030'),'SAME_NAMESPACE_ID_COLLISION')
    append('patient_master',dict(p(5301,pid='MISSING_EVIDENCE'),phone_token=''),'UNCERTAIN_IDENTITY')
    append('patient_master',dict(p(5302,pid='NAME_ONLY'),name_token=a['patient_master'][10]['name_token'],dob='',phone_token=''),'NAME_ONLY_NOT_MERGED')
    append('appointments',dict(a['appointments'][20],appointment_id='UNKNOWN_PATIENT',patient_id='NOT_REGISTERED'),'ORPHAN_PATIENT')
    append('appointments',dict(a['appointments'][21],appointment_id='UNKNOWN_DEPT',department_id='D99'),'ORPHAN_DEPARTMENT')
    append('appointments',dict(a['appointments'][22],appointment_id='BAD_STATUS',status='???'),'INVALID_STATUS')
    append('appointments',dict(a['appointments'][23],appointment_id=''),'NULL_KEY')
    mutate('visits',100,{'consultation_end':a['visits'][100]['checkin_time']},'INVALID_CONSULTATION_CHRONOLOGY')
    # Extra bad admission; its valid parent and original admission survive.
    append('admissions_discharge',dict(a['admissions_discharge'][4],admission_id='BAD_STAY',discharged_at='2026-11-01 00:00:00',discharge_status='DISCHARGED'),'INVALID_ADMISSION_CHRONOLOGY')
    append('lab_orders',dict(a['lab_orders'][30],lab_order_id='ORPHAN_LAB',visit_id='V_MISSING'),'MISSING_VISIT')
    append('prescriptions',dict(a['prescriptions'][4],prescription_id='BAD_QTY',prescribed_quantity='-2'),'NEGATIVE_QUANTITY')
    append('pharmacy_dispensing',dict(a['pharmacy_dispensing'][4],dispense_id='BAD_MED',medicine_code='UNKNOWN_MED'),'MEDICINE_MISMATCH')
    append('bills',dict(a['bills'][7],bill_id='BAD_TOTAL',net_amount='1'),'FINANCIAL_MISMATCH')
    append('payments',dict(a['payments'][8],payment_id='NEG_PAY',transaction_reference='NEG_TXN',amount='-50'),'NEGATIVE_PAYMENT')
    append('payments',dict(a['payments'][9],payment_id='ORPHAN_PAY',transaction_reference='ORPHAN_TXN',bill_id='MISSING_BILL'),'ORPHAN_PAYMENT')
    append('payments',dict(a['payments'][10]),'DUPLICATE_PAYMENT_KEY')
    append('payments',dict(a['payments'][11],payment_id='DUP_TXN'),'DUPLICATE_TRANSACTION')
    append('payments',dict(a['payments'][12]),'REPLAY_PREVIOUS_EXPORT','batch_002')
    append('department_master',row(department_id='D98',department_name='Closed Unit',department_type='OPD',active_flag=0),'INACTIVE_DEPARTMENT')
    append('appointments',dict(a['appointments'][24],appointment_id='INACTIVE_DEPT',department_id='D98'),'INACTIVE_DEPT_REFERENCE')
    return changes

def write_batches(root, dirty=True):
    data=generate()
    changes=inject(data) if dirty else []
    manifest=[]
    for batch in BATCHES:
        for t in RAW:
            path=root/batch/(t+'.csv')
            write_rows(path,FIELDS[t],data[batch][t],spreadsheet_safe=False) # preserve deliberately dirty synthetic source bytes
            manifest.append({'batch':batch,'file':path.name,'rows':len(data[batch][t]),'sha256':file_sha(path)})
    return manifest,changes

def main():
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--root',type=Path,default=ROOT/'data/raw')
    args=parser.parse_args()
    if any((args.root/b/(t+'.csv')).exists() for b in BATCHES for t in RAW):
        raise SystemExit('Existing raw exports preserved. Use a new --root for regeneration.')
    manifest,changes=write_batches(args.root)
    print(json.dumps({'files':manifest,'injected_conditions':changes},indent=2))
if __name__=='__main__': main()
