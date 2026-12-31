"""Missions B/F: conservative identity resolution, record validation and quarantine."""
from collections import defaultdict,Counter
from dataclasses import dataclass,field
from decimal import Decimal
from datetime import datetime,timedelta
from src.quality.jyothsna_contract import *

RELATIONS={
    'doctor_master': [('department_master','department_id')],
    'appointments': [('patient_cross_reference','patient_id'),('department_master','department_id'),('doctor_master','doctor_id')],
    'visits': [('patient_cross_reference','patient_id'),('department_master','department_id'),('appointments','appointment_id')],
    'lab_orders':[('visits','visit_id')],
    'prescriptions':[('visits','visit_id')],
    'pharmacy_dispensing':[('prescriptions','prescription_id')],
    'admissions_discharge':[('patient_cross_reference','patient_id'),('visits','visit_id')],
    'bills':[('visits','visit_id')],
    'payments':[('bills','bill_id')],
}
ORDER=['department_master','doctor_master','patient_master','appointments','visits','lab_orders','prescriptions','pharmacy_dispensing','admissions_discharge','bills','payments']
ATTRS=['name_token','dob','gender_code','phone_token','city','registration_date']
MINIMUM_ID=('name_token','dob','phone_token')
class RuleError(ValueError):
    def __init__(self,code,unresolved=False):
        super().__init__(code);self.code=code;self.unresolved=unresolved

def reject(condition,code,unresolved=False):
    if condition:raise RuleError(code,unresolved)

def normalize(t,raw):
    r={c:raw[c].strip() for c in FIELDS[t]}
    reject(any(not r[c] for c in r if c not in OPTIONAL_BY_TABLE.get(t,set())), 'MISSING_REQUIRED_FIELD')
    for c,v in list(r.items()):
        if not v: continue
        reject(c not in DATES|TIMES|MONEY|QTY and formula_prefix(v),'UNSAFE_SPREADSHEET_TEXT')
        try:
            if c in DATES:r[c]=date_value(v,True)
            elif c in TIMES:r[c]=date_value(v)
            elif c in MONEY:r[c]=numeric(v,2)
            elif c in QTY:r[c]=numeric(v,3)
            elif c.endswith('_id') or c.endswith('_code') or c in ('source_system','transaction_reference','name_token','phone_token','payment_mode','doctor_name_token'):
                r[c]=v.upper()
            elif c=='active_flag':
                r[c]={'TRUE':'1','FALSE':'0','1':'1','0':'0'}[v.upper()]
            elif c=='department_type':r[c]=v.upper()
        except (ValueError,KeyError) as e:
            raise RuleError('INVALID_TIMESTAMP' if c in DATES|TIMES else 'INVALID_VALUE_'+c.upper()) from e
    for c,v in r.items():
        maxlen=100 if c in ('transaction_reference','city','specialization','doctor_name_token') else 150 if c in ('name_token','phone_token','department_name') else 50 if c.endswith('_id') or c in ('source_system','test_code','medicine_code') else None
        reject(maxlen is not None and len(v)>maxlen,'FIELD_TOO_LONG_'+c.upper())
    if 'gender_code' in r:
        r['gender_code']={'FEMALE':'F','MALE':'M','OTHER':'X','UNKNOWN':'U'}.get(r['gender_code'],r['gender_code'])
        reject(r['gender_code'] not in ('','F','M','X','U'),'INVALID_GENDER')
    if t in STATUS:
        c,allowed=STATUS[t]
        s=r[c].upper().replace('-','_')
        r[c]=STATUS_ALIASES.get(s,s.replace(' ','_'))
        reject(r[c] not in allowed,'INVALID_STATUS')
    if t=='patient_master':
        reject(r['dob'] and r['dob']>r['registration_date'],'DOB_AFTER_REGISTRATION')
        reject(r['updated_at'][:10]<r['registration_date'],'UPDATE_BEFORE_REGISTRATION')
    if t=='visits':
        a,b,c=(r[k] for k in ('checkin_time','consultation_start','consultation_end'))
        reject(bool(b and b<a or c and (not b or c<b)),'INVALID_CONSULTATION_CHRONOLOGY')
        reject(r['visit_status']=='COMPLETED' and not (b and c),'COMPLETED_VISIT_WITHOUT_TIMES')
    if t=='lab_orders':
        a,b,c=(r[k] for k in ('ordered_at','sample_collected_at','result_ready_at'))
        reject(bool(b and b<a or c and (not b or c<b)),'INVALID_LAB_CHRONOLOGY')
        reject(r['lab_status']=='RESULT_READY' and not c,'RESULT_WITHOUT_TIMESTAMP')
        reject(r['lab_status']=='COLLECTED' and not b,'COLLECTION_WITHOUT_TIMESTAMP')
        reject(r['lab_status']=='COLLECTED' and bool(c) or r['lab_status']=='ORDERED' and bool(b or c) or r['lab_status']=='CANCELLED' and bool(c),'LAB_STATUS_TIMESTAMP_CONFLICT')
    if t=='admissions_discharge':
        reject(bool(r['discharged_at'] and r['discharged_at']<r['admitted_at']),'INVALID_ADMISSION_CHRONOLOGY')
        reject(r['discharge_status']=='DISCHARGED' and not r['discharged_at'],'MISSING_DISCHARGE_TIME')
        reject(r['discharge_status']=='ADMITTED' and bool(r['discharged_at']),'ADMISSION_STATUS_TIMESTAMP_CONFLICT')
    if t=='prescriptions':
        reject(Decimal(r['prescribed_quantity'])<=0,'NONPOSITIVE_PRESCRIBED_QUANTITY')
    if t=='bills':
        total=sum(Decimal(r[c]) for c in ('consultation_charge','lab_charge','pharmacy_charge'))-Decimal(r['discount'])
        reject(total!=Decimal(r['net_amount']),'BILL_TOTAL_MISMATCH')
    if t=='payments':
        reject(r['payment_mode'] not in ('CASH','CARD','UPI','INSURANCE','BANK_TRANSFER'),'INVALID_PAYMENT_MODE')
    return r

def fingerprint(r):
    reject(any(not r[x] for x in MINIMUM_ID),'INSUFFICIENT_IDENTITY_EVIDENCE',True)
    return value_sha([r[x] for x in MINIMUM_ID])
def canonical_id(fp): return 'CP'+fp[:24].upper()
def clear_patient(r,cid):
    return dict(canonical_patient_id=cid,**{c:r[c] for c in ATTRS},updated_at=r['updated_at'],resolution_status='MATCHED')
def clean_row(t,r):
    if t in ('appointments','visits','admissions_discharge'):
        return {('source_patient_id' if c=='patient_id' else c):v for c,v in r.items()}
    return r.copy()

@dataclass
class State:
    tables:dict=field(default_factory=lambda:{t:{} for t in CLEAN})
    raw:dict=field(default_factory=lambda:{t:{} for t in RAW})
    fingerprints:dict=field(default_factory=dict)
    history:dict=field(default_factory=dict)
    patient_events:dict=field(default_factory=dict)
    invalid_patient_keys:set=field(default_factory=set)
    partial_identity:dict=field(default_factory=dict)
    transactions:dict=field(default_factory=dict)

def parent(state,t,col,r,*,check_batch=True):
    value=r[col]
    if not value:return None
    system=None if t in GLOBAL else r['source_system']
    if t=='patient_cross_reference' and check_batch:
        reject((system,value) in state.invalid_patient_keys,'PATIENT_IDENTITY_CONFLICT_IN_BATCH',True)
    p=state.tables[t].get((system,value))
    reject(p is None,'MISSING_PARENT_'+t.upper(),t=='patient_cross_reference')
    return p

def references(state,t,r,*,check_batch=True):
    for target,col in RELATIONS.get(t,[]):
        p=parent(state,target,col,r,check_batch=check_batch)
        if p is None:continue
        if target in ('doctor_master','department_master'):
            reject(p['active_flag']!='1','INACTIVE_'+target.upper())
        if target=='doctor_master':reject(p['department_id']!=r['department_id'],'DOCTOR_DEPARTMENT_MISMATCH')
        if target in ('appointments','visits'):
            # Validate the parent patient even for laboratory/billing rows without their own patient ID.
            parent(state,'patient_cross_reference','source_patient_id',p,check_batch=check_batch)
            if 'patient_id' in r:
                child=parent(state,'patient_cross_reference','patient_id',r,check_batch=check_batch)
                pp=parent(state,'patient_cross_reference','source_patient_id',p,check_batch=check_batch)
                reject(child['canonical_patient_id']!=pp['canonical_patient_id'],'PATIENT_REFERENCE_MISMATCH')
            if 'department_id' in r and 'department_id' in p:reject(r['department_id']!=p['department_id'],'DEPARTMENT_REFERENCE_MISMATCH')
        if target in ('prescriptions','bills') and check_batch:
            visit=parent(state,'visits','visit_id',p)
            parent(state,'patient_cross_reference','source_patient_id',visit)
        if target=='prescriptions':
            reject(p['medicine_code']!=r['medicine_code'],'PRESCRIPTION_MEDICINE_MISMATCH')
            reject(r['dispensed_at']<p['prescribed_at'],'DISPENSE_BEFORE_PRESCRIPTION')
        if target=='bills':reject(r['payment_datetime'][:10]<p['bill_date'],'PAYMENT_BEFORE_BILL')
        if target=='visits':
            event={'lab_orders':'ordered_at','prescriptions':'prescribed_at','admissions_discharge':'admitted_at','bills':'bill_date'}.get(t)
            if event:
                start=p['checkin_time'][:10] if event=='bill_date' else p['checkin_time']
                reject(r[event]<start,'EVENT_BEFORE_VISIT')

def apply_patient(state,r,delta):
    fp=fingerprint(r); cid=canonical_id(fp); k=key('patient_master',r)
    known=state.fingerprints.get(k)
    reject(known is not None and known!=fp,'SOURCE_IDENTITY_COLLISION',True)
    partial=[('phone',r['dob'],r['phone_token']),('name',r['dob'],r['name_token'])]
    reject(any(state.partial_identity.get(x,fp)!=fp for x in partial),'POSSIBLE_IDENTITY_MATCH_REVIEW',True)
    old=state.tables['patient_master'].get((None,cid))
    if old:
        reject(old['gender_code'] and r['gender_code'] and old['gender_code']!=r['gender_code'],'CONFLICTING_IDENTITY_ATTRIBUTES',True)
    # Retain each effective-time observation and rebuild intervals chronologically.
    # Validate/merge equal-time observations before changing state.
    ts=r['updated_at']; events=dict(state.patient_events.get(cid,{}))
    incoming={c:r[c] for c in ATTRS}
    prior=events.get(ts)
    if prior:
        reject(any(prior[c] and incoming[c] and prior[c]!=incoming[c] for c in ('city','gender_code')),
               'SAME_TIMESTAMP_ATTRIBUTE_CONFLICT',True)
        incoming={c:incoming[c] or prior[c] for c in ATTRS}
        incoming['registration_date']=min(prior['registration_date'],incoming['registration_date'])
    events[ts]=incoming
    earliest=min(e['registration_date'] for e in events.values())
    versions=[]; carried={}
    for effective, attrs in sorted(events.items()):
        carried={c:attrs[c] or carried.get(c,'') for c in ATTRS}
        carried['registration_date']=earliest
        if not versions or any(versions[-1][c]!=carried[c] for c in ATTRS):
            if versions:
                versions[-1]['effective_to']=effective; versions[-1]['current_flag']='0'
            versions.append(dict(canonical_patient_id=cid,**carried,effective_from=effective,effective_to='',current_flag='1'))
    fresh=dict(canonical_patient_id=cid,**carried,updated_at=max(events),resolution_status='MATCHED')
    state.fingerprints[k]=fp
    for x in partial:state.partial_identity[x]=fp
    if k not in state.tables['patient_cross_reference']:
        x=dict(source_system=r['source_system'],source_patient_id=r['patient_id'],canonical_patient_id=cid,
               match_method='EXACT_NAME_TOKEN_DOB_PHONE_TOKEN',confidence_score='100.00',resolution_status='MATCHED',
               resolution_reason='Exact synthetic token and DOB match; source namespace retained')
        state.tables['patient_cross_reference'][k]=x;delta['patient_cross_reference'][k]=x
    state.patient_events[cid]=events;state.history[cid]=versions
    if fresh!=old:
        state.tables['patient_master'][(None,cid)]=fresh
        delta['patient_master'][(None,cid)]=fresh
    return cid

def batch_process(folder,batch,state):
    delta={t:{} for t in CLEAN}
    state.invalid_patient_keys.clear()
    audits=[]; quarantines=[]; score=[]; changes=[]
    def record(t,line,raw,disposition,reason='',severity='',canonical='',corrected=False,late=False):
        entry=dict(batch_id=batch,source_name=t+'.csv',source_row=line,source_system=raw.get('source_system','CAREPOINT'),
            source_record_id=raw.get(KEY[t],''),disposition=disposition,reason_code=reason,severity=severity,
            canonical_patient_id=canonical,corrected=int(corrected),late_arriving=int(late),original_sha256=value_sha(raw))
        audits.append(entry)
        if disposition!='ACCEPTED':
            # Persist reason, row location and digest, not the original patient payload.
            quarantines.append(dict(**entry,
                resolution_status='UNRESOLVED' if disposition=='UNRESOLVED' else 'REJECTED'))
    for t in ORDER:
        start=len(audits)
        groups=defaultdict(list)
        for line,raw in read_rows(folder/(t+'.csv'),FIELDS[t]):
            try:
                r=normalize(t,raw);groups[key(t,r)].append((line,raw,r))
            except RuleError as e:
                if t=='patient_master':state.invalid_patient_keys.add((raw['source_system'].strip().upper(),raw['patient_id'].strip().upper()))
                record(t,line,raw,'UNRESOLVED' if e.unresolved else 'REJECTED',e.code,'CRITICAL')
        for k,items in groups.items():
            signatures={value_sha(r) for _,_,r in items}
            if len(signatures)>1:
                if t=='patient_master':state.invalid_patient_keys.add(k)
                for line,raw,r in items:record(t,line,raw,'UNRESOLVED' if t=='patient_master' else 'REJECTED','SOURCE_IDENTITY_COLLISION' if t=='patient_master' else 'CONFLICTING_BUSINESS_KEY','CRITICAL')
                continue
            line,original,r=items[0]
            for dl,dr,_ in items[1:]:
                record(t,dl,dr,'DUPLICATE','DUPLICATE_TRANSACTION_KEY' if t=='payments' else 'EXACT_DUPLICATE','CRITICAL' if t=='payments' else 'WARNING')
            try:
                if t=='patient_master':reject(k in state.invalid_patient_keys,'PATIENT_IDENTITY_CONFLICT_IN_BATCH',True)
                previous=state.raw[t].get(k)
                if previous==r:
                    record(t,line,original,'DUPLICATE','EXACT_BATCH_REPLAY','WARNING');continue
                if previous and 'updated_at' in r and t!='patient_master':
                    reject(r['updated_at']<=previous['updated_at'],'STALE_OR_CONFLICTING_UPDATE')
                if t=='payments':
                    tx=(r['source_system'],r['transaction_reference'])
                    prior=state.transactions.get(tx)
                    if prior is not None and prior!=k:
                        # Preserve accepted original; reject duplicate transaction even with different payment ID.
                        raise RuleError('DUPLICATE_TRANSACTION_REFERENCE')
                    reject(previous is not None and previous['transaction_reference']!=r['transaction_reference'],'TRANSACTION_REFERENCE_CHANGED')
                references(state,t,r)
                late=False;warn=[]
                if t=='lab_orders' and r['result_ready_at']:
                    late=(datetime.fromisoformat(r['result_ready_at'])-datetime.fromisoformat(r['ordered_at']))>timedelta(hours=24)
                    if late:warn.append('LATE_LAB_RESULT')
                if t=='patient_master':
                    cid=apply_patient(state,r,delta)
                    if any(not r[c] for c in ('city','gender_code')):warn.append('OPTIONAL_PATIENT_ATTRIBUTE_MISSING')
                else:
                    cid=''
                    c=clean_row(t,r)
                    state.tables[t][k]=c;delta[t][k]=c
                    if t=='payments':state.transactions[tx]=k
                    if t=='pharmacy_dispensing':
                        pr=parent(state,'prescriptions','prescription_id',r)
                        if Decimal(r['dispensed_quantity'])!=Decimal(pr['prescribed_quantity']):warn.append('DISPENSING_VARIANCE')
                if t!='patient_master' or previous is None or r['updated_at']>=previous['updated_at']:
                    state.raw[t][k]=r
                corrected=r!=original
                if corrected:
                    changes.append(dict(batch_id=batch,source_name=t+'.csv',source_row=line,source_record_id=r[KEY[t]],changed_fields='|'.join(c for c in r if r[c]!=original[c]),original_sha256=value_sha(original),clean_sha256=value_sha(r)))
                record(t,line,original,'ACCEPTED','|'.join(warn) or ('STANDARDISED' if corrected else 'VALID'),'WARNING' if warn else '',cid,corrected,late)
            except RuleError as e:
                if t=='patient_master':state.invalid_patient_keys.add(k)
                record(t,line,original,'UNRESOLVED' if e.unresolved else 'REJECTED',e.code,'CRITICAL')
        records=audits[start:]; counts=Counter(r['disposition'] for r in records)
        critical=sum(r['severity']=='CRITICAL' for r in records); warning=sum(r['severity']=='WARNING' for r in records)
        total=len(records)
        score.append(dict(batch_id=batch,source_name=t+'.csv',total_records=total,accepted_records=counts['ACCEPTED'],
          rejected_records=counts['REJECTED'],duplicate_records=counts['DUPLICATE'],unresolved_records=counts['UNRESOLVED'],
          late_arriving_records=sum(r['late_arriving'] for r in records),critical_errors=critical,warning_count=warning,
          corrected_records=sum(r['corrected'] for r in records),quality_score=round(100*counts['ACCEPTED']/max(1,total),2),
          quality_status='FAIL' if critical or not total else 'WARNING' if warning else 'PASS'))
    return delta,audits,quarantines,score,changes

def validate_snapshot(state):
    """Independent consistency check of candidate warehouse inputs."""
    for t,rows in state.tables.items():
        for k,r in rows.items():
            if t=='patient_cross_reference':
                reject((None,r['canonical_patient_id']) not in state.tables['patient_master'],'MISSING_CANONICAL_PATIENT')
                continue
            if t=='patient_master':continue
            pretend=dict(r)
            if 'source_patient_id' in pretend:pretend['patient_id']=pretend['source_patient_id']
            references(state,t,pretend,check_batch=False)
    reject(len(state.transactions)!=len(state.tables['payments']),'DUPLICATE_TRANSACTION_REFERENCE')
    for cid,versions in state.history.items():
        reject(sum(v['current_flag']=='1' for v in versions)!=1,'INVALID_SCD_CURRENT_FLAG')
        reject(versions[-1]['effective_to']!='','INVALID_SCD_OPEN_INTERVAL')
        for old,new in zip(versions,versions[1:]):
            reject(old['effective_to']!=new['effective_from'] or old['effective_from']>=new['effective_from'],'INVALID_SCD_INTERVAL')
    return True
