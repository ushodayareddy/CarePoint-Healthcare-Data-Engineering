"""Independent tests for CarePoint Missions A/B/F; no database connection."""
import unittest
from pathlib import Path
from decimal import Decimal
from tempfile import TemporaryDirectory
from copy import deepcopy
import json
from collections import Counter
from src.quality.jyothsna_contract import *
from src.generation.jyothsna_generate import p,generate,write_batches
from src.cleaning.jyothsna_clean import State,normalize,apply_patient,RuleError,batch_process,validate_snapshot
from src.quality.jyothsna_pipeline import publication_gate,replay_test,run_source,state_digest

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
if __name__=='__main__':unittest.main()
