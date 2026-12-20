import unittest
from pathlib import Path
from scripts.webhook_emitter import build_delivery_queue, load_source_events, wrap_events

ROOT = Path(__file__).resolve().parents[1]
FIXTURE = ROOT / "data" / "webhook_events.jsonl"

class WebhookEmitterTests(unittest.TestCase):
    def test_default_fixture_path_exists_and_contains_all_source_events(self):
        rows = load_source_events(FIXTURE)
        self.assertEqual(len(rows), 3619)

    def test_refund_event_keeps_refund_id_and_payment_id(self):
        rows = load_source_events(FIXTURE)
        refund = next(row for row in rows if row["event"] == "refund.processed")
        event = wrap_events([refund], seed=11)[0]
        self.assertEqual(event["type"], "refund.processed")
        self.assertIn("refund_id", event["data"])
        self.assertIn("payment_id", event["data"])
        self.assertEqual(event["id"], "evt_11_000000")

    def test_delivery_queue_includes_duplicate_and_forged_event(self):
        events = wrap_events(load_source_events(FIXTURE)[:100], seed=7)
        queue = build_delivery_queue(events, seed=7)
        ids = [event["id"] for event, tampered in queue]
        self.assertGreater(len(queue), len(events))
        self.assertIn("evt_forged_000001", ids)
        self.assertTrue(any(ids.count(event["id"]) > 1 for event in events))
        self.assertEqual(sum(1 for _, tampered in queue if tampered), 1)

if __name__ == "__main__":
    unittest.main()
