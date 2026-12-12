"""
Unit & Integration Tests for HMAC Signing & Rate-Limiting Security
"""
import unittest
from desktop.src.core.pairing import PairingManager

class TestSecurityHardening(unittest.TestCase):
    def test_hmac_signature_verification(self):
        pm = PairingManager()
        payload = '{"title": "Test Video"}'
        secret = pm.pairing_secret

        sig = pm.generate_hmac_signature(payload, secret)
        self.assertTrue(pm.verify_hmac_signature(payload, sig, secret))

        # Tampered payload should fail
        tampered_payload = '{"title": "Tampered Video"}'
        self.assertFalse(pm.verify_hmac_signature(tampered_payload, sig, secret))

    def test_rate_limiting_trigger(self):
        pm = PairingManager()
        test_ip = "192.168.1.100"

        # Record 5 failed attempts
        for _ in range(5):
            pm.record_failed_attempt(test_ip)

        # 6th attempt must be rate limited
        self.assertTrue(pm.is_ip_rate_limited(test_ip))

if __name__ == "__main__":
    unittest.main()
