"""
Unit Tests for Database Manager
"""
import unittest
import tempfile
from pathlib import Path
from datetime import datetime, timezone
from desktop.src.database.db_init import DatabaseManager
from desktop.src.database.models import Job, PairedDevice

class TestDatabaseManager(unittest.TestCase):
    def test_job_crud(self):
        with tempfile.TemporaryDirectory(ignore_cleanup_errors=True) as tmp_dir:
            db_file = Path(tmp_dir) / "test.db"
            db = DatabaseManager(db_path=db_file)

            now = datetime.now(timezone.utc).isoformat()
            job = Job(
                id="job123",
                torrent_hash="hash123",
                title="Test Title",
                description="Test Desc",
                tags=["test", "video"],
                raw_file_path="/tmp/test.mp4",
                processed_file_path=None,
                thumbnail_path=None,
                status="pending_processing",
                platform_targets=["youtube"],
                youtube_status="pending",
                youtube_url=None,
                instagram_status="pending",
                instagram_url=None,
                created_at=now,
                updated_at=now
            )

            self.assertTrue(db.create_job(job))
            retrieved = db.get_job("job123")
            self.assertIsNotNone(retrieved)
            self.assertEqual(retrieved.title, "Test Title")
            self.assertIn("video", retrieved.tags)

            db.update_job_status("job123", "completed")
            updated = db.get_job("job123")
            self.assertEqual(updated.status, "completed")

    def test_paired_devices(self):
        with tempfile.TemporaryDirectory(ignore_cleanup_errors=True) as tmp_dir:
            db_file = Path(tmp_dir) / "test.db"
            db = DatabaseManager(db_path=db_file)

            dev = PairedDevice(
                device_id="dev1",
                device_name="Pixel 8",
                secret_hash="secret123",
                ip_address="192.168.1.50",
                paired_at=datetime.now(timezone.utc).isoformat()
            )
            db.add_paired_device(dev)
            devices = db.get_paired_devices()
            self.assertEqual(len(devices), 1)
            self.assertEqual(devices[0].device_name, "Pixel 8")

if __name__ == "__main__":
    unittest.main()
