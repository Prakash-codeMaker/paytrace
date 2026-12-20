import csv
import tempfile
import unittest
from datetime import datetime, timezone
from pathlib import Path
from src.reconcile import build

class DynamicPeriodTests(unittest.TestCase):
    def test_new_month_reconciles_without_source_changes(self):
        with tempfile.TemporaryDirectory() as root:
            data = Path(root) / 'data'
            output = Path(root) / 'out'
            data.mkdir()
            def write(name, headers, rows):
                with (data / name).open('w', newline='', encoding='utf-8') as f:
                    w = csv.DictWriter(f, fieldnames=headers)
                    w.writeheader(); w.writerows(rows)
            write('store_orders.csv', ['order_id','created_at','total','payment_method','gateway','financial_status','delivered_at'], [
                {'order_id':'JAN001','created_at':'2027-01-03T10:00:00+05:30','total':'100.00','payment_method':'prepaid','gateway':'razorpay','financial_status':'paid','delivered_at':'2027-01-05T10:00:00+05:30'}
            ])
            ts = int(datetime(2027,1,3,4,30,tzinfo=timezone.utc).timestamp())
            write('razorpay_payments.csv', ['id','order_receipt','amount','status','fee','tax','created_at'], [
                {'id':'pay_jan_1','order_receipt':'JAN001','amount':'10000','status':'captured','fee':'200','tax':'36','created_at':str(ts)}
            ])
            write('cashfree_payments.csv', ['cf_payment_id','order_id','payment_amount','payment_status','payment_time','service_charge','service_tax'], [])
            write('refunds.csv', ['refund_id','gateway','order_id','payment_id','amount','status','created_at'], [])
            write('chargebacks.csv', ['dispute_id','gateway','payment_id','amount','reason','status','opened_at'], [])
            write('razorpay_settlements.csv', ['settlement_id','type','entity_id','amount','fee','tax','settled_on','utr'], [
                {'settlement_id':'setl_jan','type':'payment','entity_id':'pay_jan_1','amount':'10000','fee':'200','tax':'36','settled_on':'2027-01-04','utr':'UTR_JAN'}
            ])
            write('cashfree_settlements.csv', ['settlement_id','transfer_type','reference_id','amount','service_charge','service_tax','settlement_date','utr_no'], [])
            write('cod_remittances.csv', ['courier','awb','order_id','cod_collected','remitted_amount','remittance_ref','remittance_date'], [])
            write('bank_statement.csv', ['date','narration','credit','debit','balance'], [
                {'date':'04-Jan-2027','narration':'NEFT/UTR_JAN/RAZORPAY','credit':'97.64','debit':'','balance':'10097.64'}
            ])
            (data / 'webhook_events.jsonl').write_text('', encoding='utf-8')
            summary = build(data, output)
            self.assertEqual(summary['period'], 'January 2027')
            self.assertEqual(summary['cash_position']['total']['expected'], '97.64')
            self.assertEqual(summary['cash_position']['total']['received'], '97.64')
            self.assertTrue(summary['cash_position']['total']['reconciled'])
            self.assertTrue((output / 'exceptions.csv').exists())

if __name__ == '__main__':
    unittest.main()
