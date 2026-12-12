"""
PROJECT BLACKOUT - Unit Tests for QR Code Expiry (5 Mins) & Single-Use Validation
"""
import unittest
from datetime import datetime, timezone, timedelta
from desktop.src.core.pairing import pairing_manager
from desktop.src.database.db_init import db_manager

class TestQRExpiry(unittest.TestCase):
    def test_qr_single_use_and_expiry(self):
        # Generate fresh QR payload
        qr_path = pairing_manager.generate_pairing_qr()
        self.assertTrue(qr_path.exists())

        secret = pairing_manager.pairing_secret
        pin = pairing_manager.pairing_pin

        # 1. Valid pairing handshake
        ok, msg = pairing_manager.verify_pairing_request("device_test_1", "Test Phone", secret, pin, "127.0.0.1")
        self.assertTrue(ok)

        # 2. Second pairing attempt with same secret must be rejected (Single-Use)
        ok2, msg2 = pairing_manager.verify_pairing_request("device_test_2", "Attacker Phone", secret, pin, "127.0.0.1")
        self.assertFalse(ok2)
        self.assertIn("already used", msg2.lower())

        # 3. Expired secret validation test
        expired_secret = "expired_secret_123"
        db_manager.store_pending_pairing(
            secret=expired_secret,
            pin="123456",
            expires_at=datetime.now(timezone.utc) - timedelta(minutes=10)
        )
        ok3, msg3 = pairing_manager.verify_pairing_request("device_test_3", "Phone 3", expired_secret, "123456", "127.0.0.1")
        self.assertFalse(ok3)
        self.assertIn("expired", msg3.lower())

if __name__ == "__main__":
    unittest.main()
