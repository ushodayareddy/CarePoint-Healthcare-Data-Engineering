"""Mission D integration tests. Writes only to temporary tables and copied fixtures."""
import json
import shutil
import tempfile
import unittest
from contextlib import closing
from pathlib import Path
from uuid import uuid4

from config.database import get_connection
from src.etl.mission_d import run_source

ROOT = Path(__file__).resolve().parents[1]
FULL, DELTA = 'batch_001', 'batch_002'


class TestMissionD(unittest.TestCase):
    def setUp(self):
        self.cfg = json.loads((ROOT / 'config/mission_d.json').read_text())
        self.paths = {table: name for name, table in self.cfg['sources'].items()}
        self.temp = tempfile.TemporaryDirectory()
        self.addCleanup(self.temp.cleanup)
        self.root = Path(self.temp.name) / 'inputs'
        shutil.copytree(ROOT / self.cfg['demo_root'], self.root)
        self.db = get_connection()
        self.addCleanup(self.db.close)
        self.db.autocommit = True
        self.prefix = 'test_' + uuid4().hex[:12] + '_'
        with closing(self.db.cursor()) as cur:
            for table in ('patient', 'department', 'etl_watermark', 'etl_run_control'):
                cur.execute(f'CREATE TEMPORARY TABLE {self.prefix}{table} LIKE {table}')

    def batch(self, code=FULL, table='department'):
        self.run_id = uuid4().hex
        return run_source(self.db, self.cfg, self.root, code, self.paths[table],
                          table, self.prefix, self.run_id)

    def rows(self, query, args=()):
        with closing(self.db.cursor()) as cur:
            cur.execute(query.replace('@', self.prefix), args)
            return cur.fetchall()

    def mark(self):
        return self.rows('SELECT source_name,last_source_sequence,last_successful_run_id,'
                         'last_batch_id FROM @etl_watermark ORDER BY source_name')

    def audit(self):
        return self.rows('SELECT status,rows_read,rows_inserted,rows_updated,rows_skipped,'
                         'rows_rejected,error_summary FROM @etl_run_control WHERE run_id=%s',
                         (self.run_id,))[0]

    def departments(self):
        return self.rows('SELECT department_id,active_flag,batch_id FROM @department ORDER BY department_id')

    def test_full_load_both_sources(self):
        for table in ('patient','department'):
            self.assertEqual(self.batch(FULL, table), (2,0,0,0))
            self.assertEqual(self.rows(f'SELECT COUNT(*) FROM @{table}'), [(2,)])
        self.assertEqual([row[1] for row in self.mark()], [1,1])

    def test_incremental_insert_and_update(self):
        for table in ('patient','department'):
            self.batch(FULL, table)
            self.assertEqual(self.batch(DELTA, table), (1,1,0,0))
        self.assertEqual(self.departments(), [('D01',0,DELTA),('D02',1,FULL),('D03',1,DELTA)])
        self.assertEqual(self.rows('SELECT canonical_patient_id,city FROM @patient ORDER BY canonical_patient_id'),
                         [('C1','Chittoor'),('C2','Kadapa'),('C3','Tirupati')])

    def test_replay_is_idempotent(self):
        self.batch()
        self.batch(DELTA)
        before = self.departments(), self.mark()
        self.assertEqual(self.batch(DELTA), (0,0,2,0))
        self.assertEqual((self.departments(), self.mark()), before)
        self.assertEqual(self.audit(), ('SUCCESS',2,0,0,2,0,None))

    def test_invalid_flag_rejected(self):
        path = self.root / FULL / self.paths['department']
        with path.open('a') as stream:
            stream.write('D99,Example,LAB,invalid\n')
        with self.assertRaisesRegex(ValueError, 'Rejection threshold'):
            self.batch()
        self.assertEqual(self.audit()[:6], ('FAILED',3,0,0,0,1))
        self.assertFalse(self.departments())
        self.assertFalse(self.mark())

    def test_missing_source_is_logged(self):
        (self.root / FULL / self.paths['patient']).unlink()
        with self.assertRaises(FileNotFoundError):
            self.batch(FULL, 'patient')
        self.assertEqual(self.audit(), ('FAILED',0,0,0,0,0,'FileNotFoundError'))
        self.assertFalse(self.mark())

    def test_stale_batch_preserves_watermark(self):
        self.batch()
        self.batch(DELTA)
        saved = self.mark()
        self.assertEqual(saved[0][1:], (2,self.run_id,DELTA))
        self.assertEqual(self.batch(FULL), (0,0,2,0))
        self.assertEqual(self.mark(), saved)
        self.assertEqual(self.departments()[0], ('D01',0,DELTA))

    def test_failed_delta_rolls_back_then_retries(self):
        self.batch()
        before = self.departments(), self.mark()
        path = self.root / DELTA / self.paths['department']
        original = path.read_bytes()
        path.write_bytes(original + b'D03,Duplicate,LAB,1\n')
        with self.assertRaisesRegex(ValueError, 'Rejection threshold'):
            self.batch(DELTA)
        self.assertEqual((self.departments(), self.mark()), before)
        self.assertEqual(self.audit()[:6], ('FAILED',3,0,0,0,1))
        path.write_bytes(original)
        self.assertEqual(self.batch(DELTA), (1,1,0,0))
        self.assertEqual(self.mark()[0][1], 2)

    def test_out_of_order_batches_blocked(self):
        with self.assertRaisesRegex(ValueError, 'full batch first'):
            self.batch(DELTA)
        self.batch()
        before = self.departments(), self.mark()
        self.cfg['batches']['batch_003'] = 'INCREMENTAL'
        shutil.copytree(self.root / DELTA, self.root / 'batch_003')
        with self.assertRaisesRegex(ValueError, 'Missing intermediate'):
            self.batch('batch_003')
        self.assertEqual((self.departments(), self.mark()), before)

    def test_run_control_counts_and_completion(self):
        self.batch()
        self.assertEqual(self.audit(), ('SUCCESS',2,2,0,0,0,None))
        self.batch(DELTA)
        self.assertEqual(self.audit(), ('SUCCESS',2,1,1,0,0,None))
        self.assertEqual(self.rows('SELECT COUNT(*) FROM @etl_run_control WHERE end_time >= start_time'), [(2,)])
