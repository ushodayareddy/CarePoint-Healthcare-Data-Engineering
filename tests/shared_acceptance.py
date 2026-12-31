"""Explicit snapshot checks for the integrated CarePoint warehouse, batches 001 and 002.
Run python -m pytest tests/shared_acceptance.py -v. No demo seed or DDL.
"""
import unittest
from src.reconciliation.analytics import connect, filters, REPORTS, report

COUNTS = dict(department=9, patient=5400, doctor=41, patient_cross_reference=5501,
              appointment=8900, visit=6800, lab_order=5100, prescription=6800,
              pharmacy_dispensing=6580, admission=851, bill=6635, payment=6488)
CONTROL = set("etl_run_control etl_watermark data_quality_results quarantine_records recovery_log publication_status".split())
VIEWS = dict(cp_visit=6800, cp_lab=5100, cp_stay=851, cp_pharmacy=6800,
             cp_billing=6635, cp_journey=59263, cp_exceptions=3244, cp_collection_lineage=6345)


class TestSharedWarehouse(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.db = connect()
        cls.addClassCleanup(cls.db.close)
        cls.db.start_transaction(consistent_snapshot=True, isolation_level='REPEATABLE READ', readonly=True)
        cls.addClassCleanup(cls.db.rollback)
        with cls.db.cursor() as cur:
            cur.execute("SELECT DATABASE()")
            if (cur.fetchone()[0] or '').lower() != 'carepoint_healthcare_dw':
                raise RuntimeError('Expected carepoint_healthcare_dw. Do not use a demo database.')
        filters(cls.db)

    def rows(self, sql):
        with self.db.cursor() as cur:
            cur.execute(sql)
            return cur.fetchall()

    def one(self, sql, *expected):
        self.assertEqual(self.rows(sql), [expected], sql)

    def test_01_schema(self):
        names = dict(self.rows("""SELECT table_name, engine FROM information_schema.tables
            WHERE table_schema=DATABASE() AND table_type='BASE TABLE'"""))
        self.assertEqual(set(names),set(COUNTS)|CONTROL)
        self.assertEqual(set(names.values()),{'InnoDB'})

    def test_02_analytical_views(self):
        names = {r[0] for r in self.rows("SELECT table_name FROM information_schema.views WHERE table_schema=DATABASE()")}
        self.assertTrue(VIEWS.keys() <= names, VIEWS.keys()-names)
        for name,n in VIEWS.items():
            self.one(f'SELECT COUNT(*) FROM {name}',n)

    def test_03_reports_and_department_totals(self):
        self.assertEqual(sorted(REPORTS),list(range(1,13)))
        q={n:report(self.db,n) for n in range(1,13)}
        self.assertEqual([len(f) for f in q.values()],[260,9,65,9,27,0,6800,65,6635,2,5400,9])
        for n,field,total in [(1,'appointments',8900),(2,'booked',8900),(3,'timed_visits',6800),
                (4,'timed_visits',6800),(5,'resulted',5100),(8,'net_revenue',6016705),
                (8,'collected',5605420),(9,'balance',411285),(10,'admissions',851),
                (11,'completed',6800),(11,'revisits',1400),(12,'missed',1399),
                (12,'pending',0),(12,'rx_exceptions',758)]:
            self.assertEqual(q[n][field].sum(),total,f'Q{n:02} {field}')
        self.assertTrue(q[2].conversion_pct.between(0,100).all())
        score=q[12].set_index('department_name',verify_integrity=True)
        for n,col,target in [(1,'appointments','appointments'),(3,'timed_visits','completed'),
                             (8,'net_revenue','net_revenue'),(8,'collected','collected')]:
            totals=q[n].groupby('department_name')[col].sum()
            self.assertTrue(set(totals.index)<=set(score.index))
            self.assertEqual(totals.reindex(score.index,fill_value=0).tolist(),score[target].tolist())

    def test_04_business_rows_and_load_audit(self):
        actual={t:self.rows(f'SELECT COUNT(*) FROM {t}')[0][0] for t in COUNTS}
        self.assertEqual(actual,COUNTS)
        self.assertEqual(sum(actual.values()),59105)
        self.one("""SELECT COUNT(DISTINCT source_name),SUM(rows_inserted),SUM(rows_rejected)
          FROM etl_run_control WHERE batch_id='snapshot_after_batch_002' AND status='SUCCESS'""",12,59105,0)

    def test_05_patient_identity(self):
        self.one('SELECT COUNT(DISTINCT canonical_patient_id) FROM patient',5400)
        self.one("""SELECT COUNT(*),COUNT(DISTINCT p.patient_key) FROM patient_cross_reference x
          JOIN patient p ON x.patient_key=p.patient_key WHERE x.resolution_status='MATCHED'""",5501,5400)

    def test_06_appointments(self):
        self.one("""SELECT COUNT(*),SUM(status='NO_SHOW'),SUM(status='CANCELLED'),
          SUM(status='COMPLETED') FROM appointment""",8900,700,699,6800)

    def test_07_completed_visits(self):
        self.one("""SELECT COUNT(*),ROUND(AVG(wait_min),1),SUM(wait_min<0 OR consult_min<0)
          FROM cp_visit WHERE visit_status='COMPLETED'""",6800,20,0)

    def test_08_labs(self):
        self.one("""SELECT COUNT(*),SUM(pending),COUNT(result_ready_at),
          SUM(result_ready_at<ordered_at) FROM cp_lab""",5100,0,5100,0)

    def test_09_prescription_links(self):
        self.one('SELECT COUNT(DISTINCT prescription_key) FROM cp_pharmacy',6800)
        self.one("""SELECT COUNT(*) FROM pharmacy_dispensing d LEFT JOIN prescription p
          ON d.prescription_key=p.prescription_key AND d.medicine_code=p.medicine_code
          WHERE p.prescription_key IS NULL""",0)

    def test_10_bills(self):
        self.one("""SELECT COUNT(DISTINCT bill_key),SUM(net_amount),
          SUM(net_amount<>consultation_charge+lab_charge+pharmacy_charge-discount) FROM bill""",6635,6016705,0)

    def test_11_payment_reconciliation(self):
        self.one("""SELECT SUM(collected),SUM(balance),SUM(GREATEST(balance,0)),SUM(GREATEST(-balance,0)),
          SUM(balance<0),SUM(balance=0),SUM(balance>0 AND collected>0),SUM(balance>0 AND collected=0)
          FROM cp_billing""",5605420,411285,414785,3500,140,5868,337,290)
        self.one("""SELECT COUNT(*) FROM bill b LEFT JOIN cp_billing c ON c.bill_key=b.bill_key
          LEFT JOIN (SELECT bill_key,SUM(amount) paid FROM payment WHERE payment_status='SUCCESS'
          GROUP BY bill_key) p ON p.bill_key=b.bill_key
          WHERE c.bill_key IS NULL OR NOT(c.collected <=> COALESCE(p.paid,0))
          OR NOT(c.balance <=> b.net_amount-COALESCE(p.paid,0))""",0)

    def test_12_pharmacy_reconciliation(self):
        self.one("""SELECT SUM(dispensed_quantity=prescribed_quantity),
          SUM(dispensed_quantity>0 AND dispensed_quantity<prescribed_quantity),
          SUM(dispensed_quantity=0),SUM(dispensed_quantity>prescribed_quantity)
          FROM cp_pharmacy""",6042,387,220,151)
        self.one("""SELECT COUNT(*) FROM cp_pharmacy c LEFT JOIN
          (SELECT prescription_key,SUM(dispensed_quantity) qty FROM pharmacy_dispensing GROUP BY prescription_key) d
          ON c.prescription_key=d.prescription_key WHERE NOT(c.dispensed_quantity <=> COALESCE(d.qty,0))""",0)

    def test_13_patient_journey(self):
        self.one("""SELECT COUNT(DISTINCT canonical_patient_id),COUNT(DISTINCT visit_key)
          FROM cp_journey""",5400,6800)
        self.one("""SELECT COUNT(*) FROM cp_journey j LEFT JOIN patient p
          ON p.canonical_patient_id=j.canonical_patient_id LEFT JOIN visit v ON v.visit_key=j.visit_key
          WHERE p.patient_key IS NULL OR (j.visit_key IS NOT NULL AND
          (v.visit_key IS NULL OR v.patient_key<>p.patient_key))""",0)

    def test_14_quality_by_batch(self):
        self.assertEqual(self.rows("""SELECT batch_id,COUNT(DISTINCT source_name),SUM(critical_errors),
          SUM(warning_count),SUM(quality_status='WARNING'),SUM(quality_status='PASS')
          FROM data_quality_results GROUP BY batch_id ORDER BY batch_id"""),
          [('batch_001',11,0,515,2,9),('batch_002',11,0,27,2,9)])
        self.one('SELECT COUNT(*) FROM quarantine_records',0)

    def test_15_publication_remains_pending(self):
        self.one("""SELECT quality_status,reconciliation_status,publication_status,
          published_at IS NULL,CHAR_LENGTH(TRIM(blocking_reason))>0 FROM publication_status
          WHERE dataset_name='CarePoint' AND batch_id='snapshot_after_batch_002'""",
          'WARNING','PENDING','PENDING',1,1)
