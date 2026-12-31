"""Local Missions A/B/F runner. Never writes to MySQL or publishes management tables."""
import argparse
from collections import Counter
from copy import deepcopy
from decimal import Decimal
from pathlib import Path
from tempfile import TemporaryDirectory
from contextlib import contextmanager
import shutil
import os
import json
from src.quality.jyothsna_contract import *
from src.generation.jyothsna_generate import write_batches
from src.profiling.jyothsna_profile import profile,save_profiles
from src.cleaning.jyothsna_clean import State,batch_process,validate_snapshot

AUDIT_COLUMNS='batch_id source_name source_row source_system source_record_id disposition reason_code severity canonical_patient_id corrected late_arriving original_sha256'.split()
CHANGE_COLUMNS='batch_id source_name source_row source_record_id changed_fields original_sha256 clean_sha256'.split()
SCORE_COLUMNS='batch_id source_name total_records accepted_records rejected_records duplicate_records unresolved_records late_arriving_records critical_errors warning_count corrected_records quality_score quality_status'.split()
SCD_COLUMNS='canonical_patient_id name_token dob gender_code phone_token city registration_date effective_from effective_to current_flag'.split()

def dump(path,obj):
    atomic_bytes(path,(json.dumps(obj,indent=2,sort_keys=True)+'\n').encode('utf-8'))
def write_snapshot(folder,tables):
    for t,items in tables.items():write_rows(folder/(t+'.csv'),CLEAN[t],[items[k] for k in sorted(items,key=str)])
def state_digest(state):
    return value_sha({t:[rows[k] for k in sorted(rows,key=str)] for t,rows in state.tables.items()})
def finance(state):
    return str(sum((Decimal(r['amount']) for r in state.tables['payments'].values() if r['payment_status']=='SUCCESS'),Decimal('0.00')))
def publication_gate(scores,reconciliation='PENDING'):
    if reconciliation not in ('PENDING','PASS','FAIL'):raise ValueError('Unknown reconciliation status')
    quality='FAIL' if any(r['quality_status']=='FAIL' for r in scores) or not scores else 'WARNING' if any(r['quality_status']=='WARNING' for r in scores) else 'PASS'
    blocked=quality=='FAIL' or reconciliation=='FAIL'
    return dict(quality_status=quality,reconciliation_status=reconciliation,publication_status='BLOCKED' if blocked else 'PENDING',
        eligible_for_team_publication=not blocked and reconciliation=='PASS',
        blocking_reason='Source critical rules failed' if quality=='FAIL' else 'Reconciliation failed' if reconciliation=='FAIL' else 'Awaiting warehouse and reconciliation sign-off' if reconciliation=='PENDING' else 'Eligible; team owns actual publication')

def run_source(root,clean,out,quarantine,verbose=True):
    """Build candidates only in caller-owned staging folders, never live delivery paths."""
    state=State();scores=[];audits=[];changes=[];summaries=[];columns=[];issues=[];batch_stats={}
    for batch in BATCHES:
        s,c=profile(root/batch,batch);summaries.extend(s);columns.extend(c)
        delta,a,q,score,ch=batch_process(root/batch,batch,state)
        validate_snapshot(state)
        write_snapshot(clean/batch,delta)
        write_rows(quarantine/batch/'quarantine_records.csv',AUDIT_COLUMNS+['resolution_status'],q)
        scores.extend(score);audits.extend(a);changes.extend(ch);issues.extend(q)
        batch_stats[batch]={t:len(rows) for t,rows in delta.items()}
        # Replaying a batch using the same staged delta does not create duplicate keys.
        if verbose:
            sums=Counter()
            for x in score:
                for field in ('total_records','accepted_records','rejected_records','duplicate_records','unresolved_records','late_arriving_records','critical_errors'):sums[field]+=x[field]
            print(batch,dict(sums),'|',publication_gate(score)['publication_status'])
    save_profiles(out,summaries,columns)
    write_rows(out/'row_dispositions.csv',AUDIT_COLUMNS,audits)
    write_rows(out/'standardisation_audit.csv',CHANGE_COLUMNS,changes)
    write_rows(out/'data_quality_scorecard.csv',SCORE_COLUMNS,scores)
    findings=Counter((e['batch_id'],e['source_name'],e['reason_code'],e['severity'],e['disposition']) for e in audits if e['severity'] or e['corrected'])
    write_rows(out/'rule_findings.csv',['batch_id','source_name','reason_code','severity','disposition','count'],
               [dict(zip(['batch_id','source_name','reason_code','severity','disposition','count'],[*k,v])) for k,v in sorted(findings.items())])
    write_rows(out/'patient_scd_type2.csv',SCD_COLUMNS,[v for k in sorted(state.history) for v in state.history[k]])
    write_snapshot(clean/'snapshot_after_batch_002',state.tables)
    summary={'batch_input_root':str(root.name),'batch_clean_rows':batch_stats,'final_snapshot_rows':{t:len(r) for t,r in state.tables.items()},
             'successful_payment_total':finance(state),'scd_rows':sum(map(len,state.history.values())),
             'scd_changed_patients':sum(len(v)>1 for v in state.history.values()),'snapshot_sha256':state_digest(state),
             'publication_gate':publication_gate(scores),'quarantine_count':len(issues)}
    dump(out/'summary.json',summary)
    return state,scores,issues,summary

def protected_generate(raw,corrected):
    """Corrected inputs are explicitly a synthetic source reissue, never silently modified raw data."""
    with TemporaryDirectory() as tmp:
        tmp=Path(tmp); original=tmp/'original'; reissue=tmp/'reissue'
        manifest,injections=write_batches(original,dirty=True)
        corrected_manifest,_=write_batches(reissue,dirty=False)
        missing=[]
        for folder,generated in [(raw,original),(corrected,reissue)]:
            for batch in BATCHES:
                for t in RAW:
                    dest=folder/batch/(t+'.csv'); src=generated/batch/(t+'.csv')
                    if dest.exists() and file_sha(dest)!=file_sha(src):
                        raise ValueError(f'Input differs from fixed synthetic scenario: {dest}. Real or external feeds are prohibited.')
                    if not dest.exists():missing.append((dest,src))
        for dest,src in missing:atomic_bytes(dest,src.read_bytes())
        review=[]
        for batch in BATCHES:
            for t in RAW:
                a=list(read_rows(raw/batch/(t+'.csv')));b=list(read_rows(corrected/batch/(t+'.csv')))
                for i,(line,r) in enumerate(a):
                    if i>=len(b): action='VOID_SYNTHETIC_EXTRA';new=''
                    elif r!=b[i][1]:action='REISSUE_ORIGINAL';new=value_sha(b[i][1])
                    else:continue
                    review.append(dict(batch_id=batch,source_name=t+'.csv',source_row=line,source_record_id=r[KEY[t]],action=action,
                        original_sha256=value_sha(r),reissued_sha256=new,review_basis='DETERMINISTIC_SYNTHETIC_SOURCE_TRUTH'))
        return manifest,corrected_manifest,injections,review

def replay_test(clean,state):
    # Replay the staged delta like a keyed upsert; also prove canonical and payment unique keys.
    merged={t:{} for t in CLEAN}
    def merge(batch):
        changed=0
        for t in CLEAN:
            for _,r in read_rows(clean/batch/(t+'.csv'),CLEAN[t]):
                k=key(t,r)
                if merged[t].get(k)!=r:
                    merged[t][k]=r;changed+=1
        return changed
    n1=merge('batch_001');n2=merge('batch_002')
    def digest():return value_sha({t:[v for _,v in sorted(rows.items(),key=lambda pair:str(pair[0]))] for t,rows in merged.items()})
    before=digest(); before_pay=finance(state)
    n3=merge('batch_002')
    after=digest()
    if n3 or before!=after or before!=state_digest(state):raise AssertionError('Snapshot or replay differs')
    pay_after=str(sum((Decimal(r['amount']) for r in merged['payments'].values() if r['payment_status']=='SUCCESS'),Decimal('0.00')))
    if before_pay!=pay_after:raise AssertionError('Payment totals changed')
    return dict(batch_001_key_writes=n1,batch_002_key_writes=n2,replay_key_writes=n3,rows_after_replay=sum(map(len,merged.values())),
                snapshot_before=before,snapshot_after=after,successful_payment_total_before=before_pay,successful_payment_total_after=pay_after,result='PASS')

@contextmanager
def project_lock(runtime):
    """Nonblocking OS lock; automatically released on process exit (Windows/POSIX)."""
    runtime.mkdir(parents=True,exist_ok=True)
    path=runtime/'pipeline.lock'
    with path.open('a+b') as lock:
        if path.stat().st_size==0:lock.write(b'0');lock.flush()
        lock.seek(0)
        try:
            if os.name=='nt':
                import msvcrt
                msvcrt.locking(lock.fileno(),msvcrt.LK_NBLCK,1)
            else:
                import fcntl
                fcntl.flock(lock.fileno(),fcntl.LOCK_EX|fcntl.LOCK_NB)
        except OSError as exc:
            raise RuntimeError('Another CarePoint pipeline is active for this project root') from exc
        try:
            yield
        finally:
            lock.seek(0)
            if os.name=='nt':msvcrt.locking(lock.fileno(),msvcrt.LK_UNLCK,1)
            else:fcntl.flock(lock.fileno(),fcntl.LOCK_UN)

def assert_synthetic_raw(raw):
    """Reject unverified external/real data before profiling, logging or writing any rows."""
    with TemporaryDirectory() as tmp:
        expected=Path(tmp)
        manifest,_=write_batches(expected,dirty=True)
        for entry in manifest:
            actual=raw/entry['batch']/entry['file']
            if not actual.is_file() or file_sha(actual)!=entry['sha256']:
                raise ValueError('Raw-only accepts only the fixed synthetic source scenario; external/real feeds are prohibited.')

def recover_clean(target,backup):
    if backup.exists():
        if target.exists():shutil.rmtree(backup)
        else:os.replace(backup,target)

def publish_clean(staged,target,backup):
    """Swap the entire clean tree, not individual batch CSVs.
    If interrupted between renames, consumers see no delivery rather than a mixed one;
    recover_clean restores the previous complete delivery on the next locked run.
    """
    recover_clean(target,backup)
    had_old=target.exists()
    if had_old:os.replace(target,backup)
    try:
        os.replace(staged,target)
    except BaseException:
        if had_old and not target.exists():os.replace(backup,target)
        raise
    if had_old:shutil.rmtree(backup)

def copy_generated_tree(staged,target):
    """Publish report files atomically, preserving other contributors' files."""
    for src in sorted(staged.rglob('*')):
        if src.is_file():
            atomic_bytes(target/src.relative_to(staged),src.read_bytes())

def run_locked(root,args,runtime):
    raw=root/'data/raw'; corrected=root/'data/corrected/Jyothsna'
    output=root/'outputs/Jyothsna'; ev=root/'Evidence/Jyothsna'
    quarantine=root/'data/quarantine/Jyothsna'
    target=root/'data/clean'; backup=runtime/'previous_clean'
    recover_clean(target,backup)
    if args.raw_only:assert_synthetic_raw(raw)
    else:manifest,corrected_manifest,injections,review=protected_generate(raw,corrected)
    with TemporaryDirectory(prefix='delivery-',dir=runtime) as temp:
        work=Path(temp); out=work/'outputs'; evidence=work/'evidence'; q=work/'quarantine'
        print('CAREPOINT | Missions A, B & F | synthetic sources | local validation')
        print('\nINITIAL SOURCE DELIVERY (dirty by design)')
        dirty,score,exceptions,dirty_summary=run_source(raw,out/'first_pass_clean',out/'initial',q/'initial')
        dump(evidence/'initial_quality_summary.json',dirty_summary)
        if args.raw_only:
            copy_generated_tree(out,output);copy_generated_tree(q,quarantine);copy_generated_tree(evidence,ev)
            print('Synthetic raw-only run: candidates isolated from warehouse-facing clean folders.')
            return
        dump(evidence/'source_manifests.json',{'original':manifest,'synthetic_source_reissue':corrected_manifest,'scenario':injections})
        write_rows(evidence/'synthetic_reissue_audit.csv',['batch_id','source_name','source_row','source_record_id','action','original_sha256','reissued_sha256','review_basis'],review)
        if dirty_summary['publication_gate']['publication_status']!='BLOCKED':
            raise AssertionError('Mandatory dirty incident did not block')
        codes={e['reason_code'] for e in exceptions}
        for code in ('SOURCE_IDENTITY_COLLISION','INVALID_CONSULTATION_CHRONOLOGY','INVALID_ADMISSION_CHRONOLOGY'):
            if code not in codes:raise AssertionError('Missing incident '+code)
        stage_clean=work/'clean'
        if target.exists():shutil.copytree(target,stage_clean)
        print('\nCORRECTED SYNTHETIC SOURCE REISSUE')
        final,final_score,final_exceptions,summary=run_source(corrected,stage_clean,out/'corrected',q/'corrected')
        if any(x['quality_status']=='FAIL' for x in final_score):raise AssertionError('Reissue still has critical defects; previous clean delivery retained')
        replay=replay_test(stage_clean,final)
        xref=final.tables['patient_cross_reference']; left=xref['CAREPOINT','PAT000001']['canonical_patient_id'];right=xref['SATELLITE','PAT000001']['canonical_patient_id']
        same=xref['SATELLITE','SAT000001']['canonical_patient_id']
        if left==right or left!=same:raise AssertionError('Unsafe cross-source identity mapping')
        if any(e['reason_code'].startswith('INVALID_') for e in final_exceptions):raise AssertionError('Invalid reissue')
        report={'patient_identity_collision':{'same_literal_id_different_sources_separate':left!=right,
            'alias_same_identity_matches':left==same,'same_namespace_collision_initial_quarantine':sum(e['reason_code']=='SOURCE_IDENTITY_COLLISION' for e in exceptions),
            'result':'PASS'},'invalid_chronology':{'initial_rejected':sum(e['reason_code'] in ('INVALID_CONSULTATION_CHRONOLOGY','INVALID_ADMISSION_CHRONOLOGY') for e in exceptions),
            'corrected_reissue_critical_errors':sum(x['critical_errors'] for x in final_score),'result':'PASS'},'corrected_rerun_replay':replay,'initial_publication_gate':dirty_summary['publication_gate'],'corrected_publication_gate':summary['publication_gate'],
            'scope':'File-level synthetic quality validation. MySQL loading and downstream reconciliation remain team integration responsibilities.'}
        dump(evidence/'incident_and_replay_results.json',report);dump(evidence/'corrected_quality_summary.json',summary)
        write_rows(evidence/'initial_scorecard.csv',SCORE_COLUMNS,score);write_rows(evidence/'corrected_scorecard.csv',SCORE_COLUMNS,final_score)
        # A single manifest travels with the complete delivery and is authoritative.
        files={str((Path(b)/(t+'.csv')).as_posix()):file_sha(stage_clean/b/(t+'.csv'))
               for b in (*BATCHES,'snapshot_after_batch_002') for t in CLEAN}
        dump(stage_clean/'snapshot_after_batch_002'/'DELIVERY_READY.json',
             {'source_quality':'READY','publication':'PENDING','snapshot_sha256':summary['snapshot_sha256'],
              'files':files,'integration_mode':'FRESH_FULL_SNAPSHOT_REQUIRED_FOR_REFERENCE_LOADER'})
        # No live candidate/evidence replacement before all critical gates and replay checks pass.
        copy_generated_tree(out,output);copy_generated_tree(q,quarantine);copy_generated_tree(evidence,ev)
        publish_clean(stage_clean,target,backup)
        print('\nFinal clean snapshot:',summary['final_snapshot_rows'])
        print('Patient SCD Type 2:',summary['scd_rows'],'versions;',summary['scd_changed_patients'],'changed patients')
        print('PASS | source-namespace patient collision separated and same-person alias matched')
        print('PASS | invalid consultation/admission chronology quarantined and corrected source reissue checked')
        print('PASS | keyed batch replay:',replay['replay_key_writes'],'new writes; stable successful payment total',replay['successful_payment_total_after'])
        print('SOURCE DELIVERY READY | corrected input passed critical rules; team reconciliation PENDING')
        print('Evidence: Evidence/Jyothsna | Detailed outputs: outputs/Jyothsna')

def main():
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument('--project-root',type=Path,default=ROOT)
    p.add_argument('--raw-only',action='store_true',help='Profile verified fixed synthetic raw feeds only; never accept external or real data')
    args=p.parse_args();root=args.project_root.resolve()
    runtime=root/'data/corrected/Jyothsna/.runtime'
    with project_lock(runtime):
        run_locked(root,args,runtime)

if __name__=='__main__':main()
