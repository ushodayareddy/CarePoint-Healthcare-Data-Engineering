"""Independent tests for CarePoint Missions A/B/F; no database connection."""
import unittest
from pathlib import Path
from decimal import Decimal
from tempfile import TemporaryDirectory
from copy import deepcopy
import json
from collections import Counter
from types import SimpleNamespace
from unittest.mock import patch
import os
from src.quality.jyothsna_contract import *
from src.generation.jyothsna_generate import p,generate,write_batches
from src.cleaning.jyothsna_clean import State,normalize,apply_patient,RuleError,batch_process,validate_snapshot,references,clean_row
from src.quality.jyothsna_pipeline import publication_gate,replay_test,run_source,state_digest,project_lock,publish_clean,recover_clean,assert_synthetic_raw,run_locked

def new_delta():return {t:{} for t in CLEAN}
def normalized(i=1,**kwargs):return normalize('patient_master',dict(p(i),**kwargs))

class Rules(unittest.TestCase):
    def test_date_variants(self):self.assertEqual(date_value('02/12/2026 09:30:00'),'2026-12-02 09:30:00')
    def test_bad_date(self):
        with self.assertRaises(ValueError):date_value('2026-02-30',True)
    def test_amount_precision(self):
        for bad in ('-1','NaN','Inf','1.001','10000000000000'):
            with self.subTest(bad=bad),self.assertRaises(ValueError):numeric(bad,2)
    def test_quantity_precision(self):
        with self.assertRaises(ValueError):numeric('1000000000',3)
    def test_gender_standardization(self):self.assertEqual(normalized(gender_code=' female ')['gender_code'],'F')
    def test_namespace_collision_separated(self):
        state=State();d=new_delta()
        a=apply_patient(state,normalized(1,patient_id='SHARED'),d)
        b=apply_patient(state,normalized(2,patient_id='SHARED',source_system='SATELLITE'),d)
        self.assertNotEqual(a,b);self.assertEqual(len(state.tables['patient_cross_reference']),2)
    def test_exact_alias_matches(self):
        state=State();d=new_delta()
        a=apply_patient(state,normalized(1),d)
        b=apply_patient(state,normalized(1,patient_id='ALIAS',source_system='SATELLITE'),d)
        self.assertEqual(a,b);self.assertEqual(len(state.tables['patient_master']),1)
    def test_same_namespace_conflict(self):
        state=State();d=new_delta();apply_patient(state,normalized(1,patient_id='X'),d)
        with self.assertRaisesRegex(RuleError,'SOURCE_IDENTITY_COLLISION'):
            apply_patient(state,normalized(2,patient_id='X'),d)
        self.assertEqual(len(state.tables['patient_master']),1)
    def test_name_only_never_merges(self):
        with self.assertRaisesRegex(RuleError,'INSUFFICIENT_IDENTITY_EVIDENCE'):
            apply_patient(State(),normalized(1,phone_token=''),new_delta())
    def test_partial_match_review(self):
        state=State();d=new_delta();apply_patient(state,normalized(1),d)
        with self.assertRaisesRegex(RuleError,'POSSIBLE_IDENTITY_MATCH_REVIEW'):
            apply_patient(state,normalized(1,source_system='SATELLITE',patient_id='ALIAS',name_token='OTHER_TOKEN'),d)
    def test_scd2_interval_and_replay(self):
        s=State();d=new_delta();cid=apply_patient(s,normalized(1),d)
        change=normalized(1,city='Vijayawada',updated_at='2026-12-30 08:00:00')
        apply_patient(s,change,d);apply_patient(s,change,d)
        versions=s.history[cid]
        self.assertEqual(len(versions),2);self.assertEqual(versions[0]['effective_to'],versions[1]['effective_from'])
        self.assertEqual([v['current_flag'] for v in versions],['0','1']);self.assertTrue(validate_snapshot(s))
    def test_same_timestamp_conflict(self):
        s=State();d=new_delta();apply_patient(s,normalized(1),d)
        with self.assertRaisesRegex(RuleError,'SAME_TIMESTAMP_ATTRIBUTE_CONFLICT'):apply_patient(s,normalized(1,city='New City'),d)
    def test_invalid_visit_order(self):
        r=dict(source_system='CAREPOINT',visit_id='V1',appointment_id='',patient_id='P1',department_id='D01',
           checkin_time='2026-12-01 10:00:00',consultation_start='2026-12-01 11:00:00',consultation_end='2026-12-01 10:30:00',
           visit_status='COMPLETED',updated_at='2026-12-01 12:00:00')
        with self.assertRaisesRegex(RuleError,'INVALID_CONSULTATION_CHRONOLOGY'):normalize('visits',r)
    def test_invalid_admission(self):
        r=dict(source_system='CAREPOINT',admission_id='AD1',patient_id='P1',visit_id='',ward_id='W1',
            admitted_at='2026-12-03 00:00:00',discharged_at='2026-12-02 00:00:00',discharge_status='DISCHARGED',
            updated_at='2026-12-03 01:00:00')
        with self.assertRaisesRegex(RuleError,'INVALID_ADMISSION_CHRONOLOGY'):normalize('admissions_discharge',r)
    def test_invalid_bill_total(self):
        r=dict(source_system='CAREPOINT',bill_id='B1',visit_id='V1',bill_date='2026-12-01',consultation_charge='500',lab_charge='100',pharmacy_charge='50',discount='20',net_amount='700',bill_status='ISSUED',updated_at='2026-12-01 12:00:00')
        with self.assertRaisesRegex(RuleError,'BILL_TOTAL_MISMATCH'):normalize('bills',r)
    def test_gate_critical(self):self.assertEqual(publication_gate([{'quality_status':'FAIL'}],'PASS')['publication_status'],'BLOCKED')
    def test_gate_reconciliation_failure(self):self.assertEqual(publication_gate([{'quality_status':'PASS'}],'FAIL')['publication_status'],'BLOCKED')
    def test_gate_pending(self):self.assertFalse(publication_gate([{'quality_status':'PASS'}])['eligible_for_team_publication'])
    def test_gate_pass_never_publishes(self):
        gate=publication_gate([{'quality_status':'WARNING'}],'PASS')
        self.assertTrue(gate['eligible_for_team_publication']);self.assertNotEqual(gate['publication_status'],'PUBLISHED')

class FullData(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.tmp=TemporaryDirectory();root=Path(cls.tmp.name)
        cls.root=root
        write_batches(root/'raw',True);write_batches(root/'reissue',False)
        cls.before,cls.bs,cls.bq,cls.bsum=run_source(root/'raw',root/'dirty_clean',root/'dirty_reports',root/'dirty_q',False)
        cls.after,cls.cs,cls.cq,cls.csum=run_source(root/'reissue',root/'clean',root/'reports',root/'q',False)
    @classmethod
    def tearDownClass(cls):cls.tmp.cleanup()
    def test_all_rows_accounted(self):
        for s in self.bs+self.cs:
            self.assertEqual(s['total_records'],sum(s[k] for k in ('accepted_records','rejected_records','duplicate_records','unresolved_records')))
    def test_scale(self):
        counts=self.csum['batch_clean_rows']['batch_001']
        for t,n in {'patient_master':5000,'appointments':8000,'visits':6000,'bills':5000,'payments':5000}.items():
            self.assertGreaterEqual(counts[t],n)
    def test_quality_block_and_recovery(self):
        self.assertEqual(self.bsum['publication_gate']['publication_status'],'BLOCKED')
        self.assertNotIn('FAIL',{s['quality_status'] for s in self.cs});self.assertEqual(len(self.cq),0)
    def test_all_incidents_have_reasons(self):
        codes={r['reason_code'] for r in self.bq}
        for code in ('SOURCE_IDENTITY_COLLISION','INVALID_CONSULTATION_CHRONOLOGY','INVALID_ADMISSION_CHRONOLOGY','BILL_TOTAL_MISMATCH','DUPLICATE_TRANSACTION_REFERENCE','PRESCRIPTION_MEDICINE_MISMATCH'):
            self.assertIn(code,codes)
    def test_no_orphan_clean(self):self.assertTrue(validate_snapshot(self.after))
    def test_no_duplicate_reference(self):
        tx=[(r['source_system'],r['transaction_reference']) for r in self.after.tables['payments'].values()]
        self.assertEqual(len(tx),len(set(tx)))
    def test_scd2_40_real_changes(self):self.assertEqual(self.csum['scd_changed_patients'],40)
    def test_late_result_updates(self):
        self.assertEqual(sum(r['late_arriving_records'] for r in self.cs),3)
        old=next(r for _,r in read_rows(self.root/'clean/batch_001/lab_orders.csv') if r['lab_status']=='COLLECTED')
        now=self.after.tables['lab_orders'][(old['source_system'],old['lab_order_id'])]
        self.assertEqual(now['lab_status'],'RESULT_READY')
    def test_two_batch_merge_replay(self):
        result=replay_test(self.root/'clean',self.after)
        self.assertEqual(result['replay_key_writes'],0)
        self.assertEqual(result['successful_payment_total_before'],result['successful_payment_total_after'])
    def test_all_twelve_csvs(self):
        for folder in ['batch_001','batch_002','snapshot_after_batch_002']:
            self.assertEqual(set(p.stem for p in (self.root/'clean'/folder).glob('*.csv')),set(CLEAN))
    def test_canonical_history_no_duplicates(self):
        self.assertEqual(len(self.after.history),len(self.after.tables['patient_master']))
        self.assertEqual(sum(map(len,self.after.history.values())),5440)
    def test_raw_not_overwritten(self):
        for _,r in read_rows(self.root/'dirty_reports/source_profile.csv'):
            path=self.root/'raw'/r['batch_id']/r['source_name']
            self.assertEqual(file_sha(path),r['sha256'])
        # The source chronology error remains in original raw, and the reissue differs.
        self.assertNotEqual(file_sha(self.root/'raw/batch_001/visits.csv'),file_sha(self.root/'reissue/batch_001/visits.csv'))
class ReviewRegression(unittest.TestCase):
    def test_formula_text_rejected_and_export_safe(self):
        with self.assertRaisesRegex(RuleError,'UNSAFE_SPREADSHEET_TEXT'):
            normalized(city='  =1+1')
        for bad in ('+1+1','@SUM(1,2)','-1+1','\t=1'):
            with self.subTest(bad=bad),self.assertRaises(RuleError):normalized(city=bad)
        with TemporaryDirectory() as tmp:
            file=Path(tmp)/'report.csv'
            write_rows(file,['text'],[{'text':'=1+1'},{'text':'normal'}])
            self.assertEqual([row['text'] for _,row in read_rows(file)],["'=1+1",'normal'])

    def test_admission_patient_must_match_visit(self):
        s=State();d=new_delta();apply_patient(s,normalized(1),d);apply_patient(s,normalized(2),d)
        s.tables['visits']['CAREPOINT','V1']={'source_system':'CAREPOINT','source_patient_id':'PAT000001','checkin_time':'2026-12-01 00:00:00'}
        with self.assertRaisesRegex(RuleError,'PATIENT_REFERENCE_MISMATCH'):
            references(s,'admissions_discharge',{'source_system':'CAREPOINT','patient_id':'PAT000002','visit_id':'V1','admitted_at':'2026-12-01 01:00:00'})

    def test_status_timestamp_bidirectional(self):
        a=generate()['batch_001']
        lab=next(r for r in a['lab_orders'] if r['lab_status']=='RESULT_READY')
        for status in ('ORDERED','COLLECTED','CANCELLED'):
            with self.subTest(status=status),self.assertRaisesRegex(RuleError,'LAB_STATUS_TIMESTAMP_CONFLICT'):
                normalize('lab_orders',dict(lab,lab_status=status))
        stay=next(r for r in a['admissions_discharge'] if r['discharge_status']=='DISCHARGED')
        with self.assertRaisesRegex(RuleError,'ADMISSION_STATUS_TIMESTAMP_CONFLICT'):
            normalize('admissions_discharge',dict(stay,discharge_status='ADMITTED'))

    def test_late_scd_history_keeps_newest_current(self):
        s=State();d=new_delta();cid=apply_patient(s,normalized(1,city='NEW',updated_at='2026-12-30 08:00:00'),d)
        apply_patient(s,normalized(1,city='OLD',updated_at='2026-11-03 08:00:00'),d)
        apply_patient(s,normalized(1,source_system='SATELLITE',patient_id='ALIAS',city='MID',updated_at='2026-12-01 08:00:00'),d)
        self.assertEqual([v['city'] for v in s.history[cid]],['OLD','MID','NEW'])
        self.assertEqual(s.tables['patient_master'][None,cid]['city'],'NEW')
        self.assertTrue(validate_snapshot(s))
        apply_patient(s,normalized(1,source_system='SATELLITE',patient_id='ALIAS',city='MID',updated_at='2026-12-01 08:00:00'),d)
        self.assertEqual(len(s.history[cid]),3)

    def test_conflict_blocks_dependents_even_with_old_mapping(self):
        s=State();d=new_delta();apply_patient(s,normalized(1),d)
        raw=generate()['batch_001']
        with TemporaryDirectory() as tmp:
            root=Path(tmp)
            for t in RAW:
                rows=[]
                if t in GLOBAL:rows=raw[t][:1]
                if t=='patient_master':rows=[p(2,pid='PAT000001',update=True)]
                if t=='appointments':rows=[dict(raw[t][0],source_system='CAREPOINT',patient_id='PAT000001')]
                write_rows(root/(t+'.csv'),FIELDS[t],rows,spreadsheet_safe=False)
            _,_,q,_,_=batch_process(root,'batch_002',s)
            self.assertIn('SOURCE_IDENTITY_COLLISION',{r['reason_code'] for r in q})
            self.assertIn('PATIENT_IDENTITY_CONFLICT_IN_BATCH',{r['reason_code'] for r in q})
            self.assertFalse(s.tables['appointments'])
            self.assertTrue(all('original_record' not in r for r in q))
            self.assertIn(('CAREPOINT','PAT000001'),s.tables['patient_cross_reference'])

    def test_raw_only_rejects_unverified_source(self):
        with TemporaryDirectory() as tmp:
            root=Path(tmp);(root/'batch_001').mkdir()
            (root/'batch_001/patient_master.csv').write_text('unknown source')
            with self.assertRaisesRegex(ValueError,'external/real feeds are prohibited'):
                assert_synthetic_raw(root)

    def test_atomic_csv_preserves_previous_on_failure(self):
        with TemporaryDirectory() as tmp:
            path=Path(tmp)/'out.csv';path.write_bytes(b'old')
            def broken():
                yield {'x':'good'}
                raise OSError('simulated write failure')
            with self.assertRaises(OSError):write_rows(path,['x'],broken())
            self.assertEqual(path.read_bytes(),b'old')
            self.assertEqual(list(path.parent.iterdir()),[path])

    def test_atomic_raw_preserves_previous_on_failure(self):
        with TemporaryDirectory() as tmp:
            path=Path(tmp)/'raw.csv';path.write_bytes(b'old')
            with patch('src.quality.jyothsna_contract.os.replace',side_effect=OSError('simulated interruption')):
                with self.assertRaises(OSError):atomic_bytes(path,b'new')
            self.assertEqual(path.read_bytes(),b'old')

    def test_project_lock_rejects_overlap(self):
        with TemporaryDirectory() as tmp:
            with project_lock(Path(tmp)):
                with self.assertRaisesRegex(RuntimeError,'Another CarePoint'):
                    with project_lock(Path(tmp)):self.fail('overlap allowed')
            with project_lock(Path(tmp)):pass

    def test_interrupted_delivery_restores_previous(self):
        with TemporaryDirectory() as tmp:
            root=Path(tmp); target=root/'clean';staged=root/'staged';backup=root/'previous'
            target.mkdir();staged.mkdir();(target/'old.csv').write_text('old');(staged/'new.csv').write_text('new')
            original_replace=os.replace
            def fail_new(src,dst):
                if Path(src)==staged:raise OSError('interrupted')
                return original_replace(src,dst)
            with patch('src.quality.jyothsna_pipeline.os.replace',side_effect=fail_new):
                with self.assertRaises(OSError):publish_clean(staged,target,backup)
            self.assertEqual((target/'old.csv').read_text(),'old');self.assertFalse((target/'new.csv').exists())
            os.replace(target,backup);recover_clean(target,backup)
            self.assertTrue((target/'old.csv').exists())
            publish_clean(staged,target,backup)
            self.assertEqual((target/'new.csv').read_text(),'new');self.assertFalse((target/'old.csv').exists())

    def test_failed_corrected_gate_preserves_delivery(self):
        with TemporaryDirectory() as tmp:
            root=Path(tmp); target=root/'data/clean';runtime=root/'runtime';runtime.mkdir();target.mkdir(parents=True)
            (target/'old.csv').write_text('old')
            incidents=[{'reason_code':c} for c in ('SOURCE_IDENTITY_COLLISION','INVALID_CONSULTATION_CHRONOLOGY','INVALID_ADMISSION_CHRONOLOGY')]
            def fake(src,clean,out,q):
                clean.mkdir(parents=True,exist_ok=True);(clean/'new.csv').write_text('blocked')
                return State(),[{'quality_status':'FAIL'}],incidents,{'publication_gate':{'publication_status':'BLOCKED'}}
            with patch('src.quality.jyothsna_pipeline.protected_generate',return_value=([],[],[],[])),patch('src.quality.jyothsna_pipeline.run_source',side_effect=fake):
                with self.assertRaisesRegex(AssertionError,'previous clean delivery retained'):
                    run_locked(root,SimpleNamespace(raw_only=False),runtime)
            self.assertEqual((target/'old.csv').read_text(),'old');self.assertFalse((target/'new.csv').exists())

if __name__=='__main__':unittest.main()
