"""Read-only full-snapshot preflight for the CarePoint loaders."""
import argparse
import csv
import json
from pathlib import Path
from tempfile import TemporaryDirectory
from src.etl.warehouse19 import SPEC
from src.etl.mission_d import transform

FILES = dict(zip(
    ('department','patient',*SPEC),
    'department_master patient_master doctor_master patient_cross_reference appointments visits lab_orders prescriptions pharmacy_dispensing admissions_discharge bills payments'.split()))
KEY = {'department':'department_id','patient':'canonical_patient_id',
       **{t:s[0] for t,s in SPEC.items()}}
GLOBAL = {'department','patient','doctor'}
OPTIONAL = {'doctor_name_token','specialization','active_flag','confidence_score',
            'resolution_reason','consultation_start','consultation_end','sample_collected_at',
            'result_ready_at','discharged_at'}


def required(t):
    if t == 'department':
        return set('department_id department_name department_type active_flag'.split())
    if t == 'patient':
        return set('canonical_patient_id registration_date updated_at'.split())
    key, cols, parents = SPEC[t]
    fields = {key} | (set(cols.split()) - OPTIONAL)
    for parent in parents.split():
        if (t,parent) not in [('visit','appointment'),('admission','visit')]:
            fields.add('source_patient_id' if parent == 'identity' else KEY[parent])
    return fields


def read_file(folder, t):
    path = folder / (FILES[t]+'.csv')
    with path.open(encoding='utf-8-sig',newline='') as f:
        reader = csv.DictReader(f,strict=True)
        head = reader.fieldnames or []
        if len(set(head)) != len(head) or '' in head:
            raise ValueError(f'{path.name}: duplicate or blank header')
        rename = t in ('appointment','visit','admission','patient_cross_reference') and 'patient_id' in head
        if rename and 'source_patient_id' in head:
            raise ValueError(f'{path.name}: ambiguous patient headers')
        missing = required(t) - set(head) - ({'source_patient_id'} if rename else set())
        if missing:
            raise ValueError(f'{path.name}: missing columns {sorted(missing)}')
        for line,r in enumerate(reader,2):
            if None in r or None in r.values():
                raise ValueError(f'{path.name} row {line}: malformed CSV')
            r = {k:v.strip() for k,v in r.items()}
            if rename:
                r['source_patient_id'] = r.pop('patient_id')
            if not all(r.get(k) for k in required(t)):
                raise ValueError(f'{path.name} row {line}: empty required field')
            if not r.get('source_system','CAREPOINT'):
                raise ValueError(f'{path.name} row {line}: blank source system')
            if t in ('patient','department'):
                for k in ('name_token','dob','gender_code','phone_token','city'):
                    r.setdefault(k,'')
                try:
                    transform(t,r)
                except (ValueError,TypeError,KeyError):
                    raise ValueError(f'{path.name} row {line}: invalid master values') from None
            if t=='patient_cross_reference' and r['resolution_status']!='MATCHED':
                raise ValueError(f'{path.name} row {line}: unresolved identity')
            yield line,r


def snapshot(folder):
    absent = [f+'.csv' for f in FILES.values() if not (folder/(f+'.csv')).is_file()]
    if absent:
        raise ValueError('Missing inputs: '+', '.join(absent))
    index = {}
    for t in FILES:
        index[t] = {}
        for line,r in read_file(folder,t):
            tag = f'{FILES[t]}.csv row {line}'
            system = r.get('source_system','CAREPOINT')
            key = (None if t in GLOBAL else system, r[KEY[t]])
            if key in index[t]:
                raise ValueError(f'{tag}: duplicate business key')
            for ref in SPEC[t][2].split() if t in SPEC else []:
                p = 'patient_cross_reference' if ref=='identity' else ref
                value = r.get(KEY[p])
                if not value:
                    continue
                parent = index[p].get((None if p in GLOBAL else system,value))
                if parent is None:
                    raise ValueError(f'{tag}: missing parent {p}')
                for col in ('department_id','source_patient_id','medicine_code'):
                    if col in parent and col in r and parent[col]!=r[col]:
                        raise ValueError(f'{tag}: mismatched {col}')
            index[t][key] = r
        if not index[t]:
            raise ValueError(f'{FILES[t]}.csv: empty snapshot')
    return {t:list(rows.values()) for t,rows in index.items()}


def demo_inputs(folder):
    import shutil
    for t in ('patient','department'):
        shutil.copyfile(Path('tests/fixtures/mission_d/batch_001')/(FILES[t]+'.csv'),
                        folder/(FILES[t]+'.csv'))
    for t,rows in json.loads(Path('tests/fixtures/warehouse19.json').read_text()).items():
        with (folder/(FILES[t]+'.csv')).open('w',newline='') as stream:
            writer = csv.DictWriter(stream,fieldnames=list(rows[0]))
            writer.writeheader()
            writer.writerows(rows)


def report(folder):
    data = snapshot(folder)
    for t,rows in data.items():
        print(f'{FILES[t]+".csv":32} -> {t:26} {len(rows)}')
    print(f'PASS | {len(data)} mapped tables | {sum(map(len,data.values()))} rows | No database writes')


if __name__=='__main__':
    cli = argparse.ArgumentParser()
    cli.add_argument('--snapshot',type=Path)
    args = cli.parse_args()
    try:
        if args.snapshot:
            print('FULL SNAPSHOT |',args.snapshot)
            report(args.snapshot)
        else:
            print('DEMO | Synthetic CSV files in a temporary directory')
            with TemporaryDirectory() as temp:
                demo_inputs(Path(temp))
                report(Path(temp))
    except (OSError,ValueError,csv.Error) as exc:
        raise SystemExit(f'BLOCKED | {exc}')
