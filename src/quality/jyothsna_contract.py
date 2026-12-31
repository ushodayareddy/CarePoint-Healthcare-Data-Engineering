"""CarePoint input agreement; aligned to warehouse reference 34e551d."""
from pathlib import Path
import csv
import hashlib
import json
import os
from tempfile import NamedTemporaryFile
from contextlib import contextmanager
from datetime import datetime
from decimal import Decimal, InvalidOperation

ROOT = Path(__file__).resolve().parents[2]
BATCHES = ('batch_001', 'batch_002')
FIELDS = {
    'department_master': 'department_id department_name department_type active_flag',
    'doctor_master': 'doctor_id department_id doctor_name_token specialization active_flag',
    'patient_master': 'source_system patient_id name_token dob gender_code phone_token city registration_date updated_at',
    'patient_cross_reference': 'source_system source_patient_id canonical_patient_id match_method confidence_score resolution_status resolution_reason',
    'appointments': 'source_system appointment_id patient_id department_id doctor_id appointment_datetime status updated_at',
    'visits': 'source_system visit_id appointment_id patient_id department_id checkin_time consultation_start consultation_end visit_status updated_at',
    'lab_orders': 'source_system lab_order_id visit_id test_code ordered_at sample_collected_at result_ready_at lab_status updated_at',
    'prescriptions': 'source_system prescription_id visit_id medicine_code prescribed_quantity prescribed_at prescription_status updated_at',
    'pharmacy_dispensing': 'source_system dispense_id prescription_id medicine_code dispensed_quantity dispensed_at dispense_status updated_at',
    'admissions_discharge': 'source_system admission_id patient_id visit_id ward_id admitted_at discharged_at discharge_status updated_at',
    'bills': 'source_system bill_id visit_id bill_date consultation_charge lab_charge pharmacy_charge discount net_amount bill_status updated_at',
    'payments': 'source_system payment_id bill_id payment_datetime amount payment_mode payment_status transaction_reference updated_at',
}
FIELDS = {k: v.split() for k,v in FIELDS.items()}
RAW = [k for k in FIELDS if k != 'patient_cross_reference']
CLEAN = {k: v.copy() for k,v in FIELDS.items()}
CLEAN['patient_master'] = 'canonical_patient_id name_token dob gender_code phone_token city registration_date updated_at resolution_status'.split()
for t in ('appointments','visits','admissions_discharge'):
    CLEAN[t] = ['source_patient_id' if c=='patient_id' else c for c in CLEAN[t]]
KEY = {t: next(c for c in cols if c.endswith('_id')) for t,cols in FIELDS.items()}
KEY['patient_cross_reference']='source_patient_id'
GLOBAL = {'department_master','doctor_master'}
STATUS = {
    'appointments': ('status', set('SCHEDULED CONFIRMED COMPLETED CANCELLED NO_SHOW RESCHEDULED'.split())),
    'visits': ('visit_status', set('CHECKED_IN IN_PROGRESS COMPLETED CANCELLED'.split())),
    'lab_orders': ('lab_status', set('ORDERED COLLECTED RESULT_READY CANCELLED'.split())),
    'prescriptions': ('prescription_status', set('ISSUED CANCELLED'.split())),
    'pharmacy_dispensing': ('dispense_status', set('DISPENSED PARTIAL PENDING CANCELLED'.split())),
    'admissions_discharge': ('discharge_status', set('ADMITTED DISCHARGED'.split())),
    'bills': ('bill_status', set('ISSUED PAID PARTIAL UNPAID CANCELLED'.split())),
    'payments': ('payment_status', set('SUCCESS FAILED PENDING CANCELLED REFUNDED'.split())),
}
DATES={'dob','registration_date','bill_date'}
TIMES={'updated_at','appointment_datetime','checkin_time','consultation_start','consultation_end',
       'ordered_at','sample_collected_at','result_ready_at','prescribed_at','dispensed_at',
       'admitted_at','discharged_at','payment_datetime'}
OPTIONAL={'name_token','dob','gender_code','phone_token','city','doctor_name_token','specialization',
          'appointment_id','consultation_start','consultation_end','sample_collected_at','result_ready_at',
          'visit_id','discharged_at'}
OPTIONAL_BY_TABLE={'patient_master':{'name_token','dob','gender_code','phone_token','city'},
                   'doctor_master':{'doctor_name_token','specialization'},
                   'visits':{'appointment_id','consultation_start','consultation_end'},
                   'lab_orders':{'sample_collected_at','result_ready_at'},
                   'admissions_discharge':{'visit_id','discharged_at'}}
MONEY={'consultation_charge','lab_charge','pharmacy_charge','discount','net_amount','amount'}
QTY={'prescribed_quantity','dispensed_quantity'}
STATUS_ALIASES={'CANCELED':'CANCELLED','NO SHOW':'NO_SHOW','NOSHOW':'NO_SHOW','COMPLETE':'COMPLETED',
                'SUCCESSFUL':'SUCCESS','RESULT READY':'RESULT_READY','IN PROGRESS':'IN_PROGRESS'}
def value_sha(value):
    return hashlib.sha256(json.dumps(value,sort_keys=True,ensure_ascii=True,separators=(',',':')).encode()).hexdigest()
def file_sha(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()
@contextmanager
def atomic_output(path, binary=False):
    """Stage on the same filesystem; replace only after a complete, flushed write."""
    path=Path(path); path.parent.mkdir(parents=True,exist_ok=True)
    tmp=None
    try:
        options={} if binary else {'encoding':'utf-8','newline':''}
        with NamedTemporaryFile(mode='wb' if binary else 'w',dir=path.parent,
                                prefix='.'+path.name+'.',suffix='.tmp',delete=False,**options) as f:
            tmp=Path(f.name)
            yield f
            f.flush(); os.fsync(f.fileno())
        os.replace(tmp,path)
    finally:
        if tmp is not None and tmp.exists():tmp.unlink()

def atomic_bytes(path,data):
    with atomic_output(path,binary=True) as f:f.write(data)

def formula_prefix(value):
    # Excel formula prefixes, including after whitespace/control characters.
    return isinstance(value,str) and (value.startswith(('\t','\r','\n')) or
           value.lstrip().startswith(('=','+','-','@')))

def spreadsheet_cell(value):
    return "'"+value if formula_prefix(value) else value

def write_rows(path, columns, rows, *, spreadsheet_safe=True):
    with atomic_output(path) as f:
        w=csv.DictWriter(f,fieldnames=columns,extrasaction='ignore',lineterminator='\n')
        w.writeheader()
        if spreadsheet_safe:
            w.writerows({k:spreadsheet_cell(v) for k,v in row.items()} for row in rows)
        else:
            w.writerows(rows)
def read_rows(path, expected=None):
    with path.open(encoding='utf-8-sig',newline='') as f:
        rd=csv.DictReader(f,strict=True)
        head=rd.fieldnames or []
        if len(set(head))!=len(head) or not head or '' in head:
            raise ValueError(f'Invalid header: {path}')
        if expected is not None and set(head)!=set(expected):
            raise ValueError(f'Unexpected headers: {path} expected {expected}, found {head}')
        for line,r in enumerate(rd,2):
            if None in r or None in r.values():
                raise ValueError(f'Malformed CSV: {path.name} line {line}')
            yield line,r
def key(t,r):
    col='canonical_patient_id' if t=='patient_master' and 'canonical_patient_id' in r else KEY[t]
    return (None if t in GLOBAL or col=='canonical_patient_id' else r.get('source_system','CAREPOINT'), r[col])
def date_value(s, date_only=False):
    for fmt in (('%Y-%m-%d','%d/%m/%Y') if date_only else
                ('%Y-%m-%d %H:%M:%S','%Y-%m-%dT%H:%M:%S','%d/%m/%Y %H:%M:%S')):
        try:
            d=datetime.strptime(s,fmt)
            return d.strftime('%Y-%m-%d' if date_only else '%Y-%m-%d %H:%M:%S')
        except ValueError: pass
    raise ValueError('INVALID_TIMESTAMP')
def numeric(s,scale):
    try:
        d=Decimal(s)
        if not d.is_finite() or d<0 or d!=d.quantize(Decimal(10)**-scale) or d>=Decimal(10)**(9 if scale==3 else 13):
            raise ValueError
        return f'{d:.{scale}f}'
    except (InvalidOperation,ValueError):
        raise ValueError('INVALID_NUMERIC') from None
