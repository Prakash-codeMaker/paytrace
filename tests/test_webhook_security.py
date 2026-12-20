import hashlib
import hmac
import unittest

def signature(secret, raw):
    return hmac.new(secret.encode(), raw, hashlib.sha256).hexdigest()

class WebhookSignatureTests(unittest.TestCase):
    def test_valid_hmac_matches_raw_bytes(self):
        raw = b'{"id":"evt_1","type":"payment.captured"}'
        self.assertEqual(signature('demo-secret', raw), hmac.new(b'demo-secret', raw, hashlib.sha256).hexdigest())

    def test_tampered_body_has_different_signature(self):
        raw = b'{"id":"evt_1","amount":100}'
        changed = b'{"id":"evt_1","amount":1000}'
        self.assertNotEqual(signature('demo-secret', raw), signature('demo-secret', changed))

    def test_wrong_secret_has_different_signature(self):
        raw = b'{"id":"evt_1"}'
        self.assertNotEqual(signature('demo-secret', raw), signature('wrong-secret', raw))

if __name__ == '__main__':
    unittest.main()
