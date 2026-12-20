import csv
import tempfile
import unittest
from pathlib import Path
from src.reconcile import build, money

ROOT = Path(__file__).resolve().parents[1]
DATA = ROOT / 'data'

class ReconciliationTests(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.out = Path(self.tmp.name)
        self.summary = build(DATA, self.out)

    def tearDown(self):
        self.tmp.cleanup()

    def test_dataset_counts_and_cutoff(self):
        self.assertEqual(self.summary['period'], 'November 2026')
        self.assertEqual(self.summary['orders']['total'], 5000)
        self.assertEqual(self.summary['orders']['prepaid'], 3354)
        self.assertEqual(self.summary['orders']['cod'], 1586)
        self.assertEqual(self.summary['snapshot_cutoff'], '2026-12-09T23:59:59+05:30')

    def test_expected_exceptions_are_reproducible(self):
        self.assertEqual(self.summary['exceptions']['count'], 51)
        self.assertEqual(self.summary['exceptions']['by_type']['DUPLICATE_PAYMENT']['count'], 4)
        self.assertEqual(self.summary['exceptions']['by_type']['COD_REMITTANCE_OVERDUE']['count'], 10)
        self.assertEqual(self.summary['exceptions']['by_type']['BANK_SETTLEMENT_SHORTFALL']['amount'], '250.00')
        self.assertEqual(self.summary['exceptions']['by_type']['SETTLEMENT_NOT_IN_BANK']['amount'], '79720.43')

    def test_required_csv_columns_and_rows(self):
        with (self.out / 'exceptions.csv').open(newline='', encoding='utf-8') as f:
            reader = csv.DictReader(f)
            self.assertEqual(reader.fieldnames, ['issue_type','order_id','payment_id','amount','explanation'])
            rows = list(reader)
        self.assertEqual(len(rows), 51)
        self.assertTrue(all(row['explanation'] for row in rows))

    def test_failed_refund_rows_preserve_payment_id_not_refund_id(self):
        with (self.out / 'exceptions.csv').open(newline='', encoding='utf-8') as f:
            rows = list(csv.DictReader(f))
        with (DATA / 'refunds.csv').open(newline='', encoding='utf-8') as f:
            refund_rows = list(csv.DictReader(f))
        expected = {r['payment_id'] for r in refund_rows if r['status'].lower() == 'failed'}
        actual = {r['payment_id'] for r in rows if r['issue_type'] == 'REFUND_FAILED'}
        self.assertEqual(actual, expected)
        explanation_by_payment = {r['payment_id']: r['explanation'] for r in rows if r['issue_type'] == 'REFUND_FAILED'}
        self.assertTrue(all(r['refund_id'] in explanation_by_payment[r['payment_id']] for r in refund_rows if r['status'].lower() == 'failed'))

    def test_orphan_capture_rows_keep_the_missing_order_reference(self):
        with (self.out / 'exceptions.csv').open(newline='', encoding='utf-8') as f:
            rows = [r for r in csv.DictReader(f) if r['issue_type'] == 'CAPTURE_WITHOUT_STORE_ORDER']
        self.assertEqual(len(rows), 6)
        self.assertTrue(all(r['order_id'] and r['order_id'] in r['explanation'] for r in rows))

    def test_no_false_bank_overcredit_flags_in_supplied_snapshot(self):
        self.assertNotIn('BANK_SETTLEMENT_OVER_CREDIT', self.summary['exceptions']['by_type'])
        self.assertNotIn('COD_BANK_OVER_CREDIT', self.summary['exceptions']['by_type'])

    def test_timezone_boundary_captures_are_not_false_missing(self):
        with (self.out / 'exceptions.csv').open(newline='', encoding='utf-8') as f:
            rows = list(csv.DictReader(f))
        missing_order_ids = {r['order_id'] for r in rows if r['issue_type'] == 'ORDER_MARKED_PAID_WITHOUT_CAPTURE'}
        self.assertNotIn('PG101533', missing_order_ids)
        self.assertNotIn('PG103488', missing_order_ids)

    def test_decimal_rounding(self):
        self.assertEqual(money('18.235'), money('18.24'))

    def test_cash_bridge_ties_to_the_rupee(self):
        bridge = self.summary['cash_position']
        self.assertTrue(bridge['total']['reconciled'])
        self.assertEqual(bridge['total']['difference'], '0.00')
        self.assertEqual(bridge['total']['expected'], '5367067.61')
        self.assertEqual(bridge['total']['received'], '5084720.13')
        self.assertEqual(bridge['total']['in_transit'], '185327.35')
        self.assertEqual(bridge['total']['exceptions'], '97020.13')

if __name__ == '__main__':
    unittest.main()
