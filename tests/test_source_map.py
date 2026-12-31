from pathlib import Path
from tempfile import TemporaryDirectory
from unittest import TestCase
from src.etl.source_map import demo_inputs, snapshot


class TestSourceMap(TestCase):
    def setUp(self):
        temp = TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        self.root = Path(temp.name)
        demo_inputs(self.root)

    def change(self, name, old, new):
        path = self.root / (name+'.csv')
        text = path.read_text()
        self.assertIn(old,text)
        path.write_text(text.replace(old,new))

    def test_alias_and_totals(self):
        self.change('appointments','source_patient_id','patient_id')
        data = snapshot(self.root)
        self.assertEqual((len(data),sum(map(len,data.values()))),(12,14))
        self.assertEqual(data['appointment'][0]['source_patient_id'],'A1')

    def test_missing_master(self):
        (self.root/'doctor_master.csv').unlink()
        with self.assertRaisesRegex(ValueError,'doctor_master'):
            snapshot(self.root)

    def test_missing_column(self):
        self.change('patient_master','canonical_patient_id','unknown')
        with self.assertRaisesRegex(ValueError,'missing columns'):
            snapshot(self.root)

    def test_duplicate(self):
        self.change('department_master','D02','D01')
        with self.assertRaisesRegex(ValueError,'duplicate business key'):
            snapshot(self.root)

    def test_orphan_payment(self):
        self.change('payments','B1','B9')
        with self.assertRaisesRegex(ValueError,'missing parent bill'):
            snapshot(self.root)

    def test_medicine(self):
        self.change('pharmacy_dispensing','MED01','OTHER')
        with self.assertRaisesRegex(ValueError,'mismatched medicine_code'):
            snapshot(self.root)

    def test_unresolved_identity(self):
        self.change('patient_cross_reference','MATCHED','UNRESOLVED')
        with self.assertRaisesRegex(ValueError,'unresolved identity'):
            snapshot(self.root)
