"""Run the CarePoint fixture demonstrations and local MySQL test suite."""
from pathlib import Path
from tempfile import TemporaryDirectory
from time import monotonic
import subprocess
import sys
import xml.etree.ElementTree as ET

ROOT = Path(__file__).resolve().parents[2]
EXPECTED = {'test_warehouse':1,'test_atomic_load':3,'test_mission_d':9,
            'test_warehouse19':1,'test_source_map':7}


def audit(report):
    cases = list(ET.parse(report).iter('testcase'))
    failures = sum(c.find('failure') is not None for c in cases)
    errors = sum(c.find('error') is not None for c in cases)
    skips = sum(c.find('skipped') is not None for c in cases)
    missing = []
    for module, minimum in EXPECTED.items():
        names = {(c.get('classname'),c.get('name')) for c in cases
                 if module in c.get('classname','').split('.')}
        if len(names) < minimum:
            missing.append(module)
    summary = (f'{len(cases)} collected | {failures} failed | {errors} errors | '
               f'{skips} skipped')
    if missing:
        summary += ' | Incomplete coverage: ' + ', '.join(missing)
    return not (failures or errors or skips or missing), summary


def main():
    out = ROOT/'Evidence'/'Ushodaya'
    out.mkdir(parents=True, exist_ok=True)
    log = out/'21_Pipeline_Validation.txt'
    stages = [
        ('Source mapping', ['src.etl.source_map']),
        ('Full load, delta and replay', ['src.etl.orchestrate']),
        ('Rollback and recovery', ['src.etl.failure_recovery']),
        ('Related loads and reconciliation', ['src.etl.warehouse19']),
        ('Warehouse schema and test suite', ['pytest','tests/','-v','--color=no'])]
    results = []
    with TemporaryDirectory() as tmp, log.open('w',encoding='utf8') as stream:
        def emit(text):
            print(text,flush=True)
            print(text,file=stream,flush=True)
        emit('CarePoint | Step 21 | Synthetic fixtures and MySQL validation')
        emit('Independent module runs. Team dataset integration is outside this check.')
        report = Path(tmp)/'suite.xml'
        for label,args in stages:
            emit('\n--- '+label+' ---')
            start = monotonic()
            suite = args[0]=='pytest'
            if suite:
                args = args + ['--junitxml='+str(report)]
            try:
                proc = subprocess.run([sys.executable,'-m',*args],cwd=ROOT,
                    stdout=subprocess.PIPE,stderr=subprocess.STDOUT,
                    text=True,errors='replace',timeout=300)
                emit(proc.stdout.rstrip())
                ok = proc.returncode==0
                details = f'exit {proc.returncode}'
                if suite:
                    valid, counts = audit(report)
                    ok = ok and valid
                    details += ' | '+counts
            except (OSError,ET.ParseError,subprocess.TimeoutExpired) as exc:
                ok = False
                details = str(exc)
                if isinstance(exc,subprocess.TimeoutExpired) and exc.stdout:
                    emit(exc.stdout.decode(errors='replace'))
            results.append((label,ok,monotonic()-start,details))
        emit('\nCAREPOINT | STEP 21 SUMMARY')
        for label,ok,seconds,details in results:
            emit(f'{"PASS" if ok else "FAIL"} | {label} | {seconds:.2f}s | {details}')
        passed = sum(row[1] for row in results)
        emit(f'{passed}/{len(stages)} stages passed')
        emit('Evidence: Evidence/Ushodaya/21_Pipeline_Validation.txt')
        return int(passed != len(stages))


if __name__ == '__main__':
    sys.exit(main())
