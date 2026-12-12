"""
PROJECT BLACKOUT - Unit Tests for Disk Exhaustion & Storage Checks
"""
import unittest
import tempfile
from pathlib import Path
from desktop.src.core.torrent_engine import torrent_engine
from desktop.src.processing.file_manager import file_manager

class TestStorageChecks(unittest.TestCase):
    def test_torrent_size_limit_validation(self):
        # 1GB should pass size limit validation
        self.assertTrue(torrent_engine.validate_torrent_before_adding(1024**3))

        # 50GB should exceed default 10GB limit and return False
        self.assertFalse(torrent_engine.validate_torrent_before_adding(50 * (1024**3)))

    def test_disk_usage_monitoring(self):
        usage = file_manager.check_disk_usage_and_warn()
        self.assertIn("total_gb", usage)
        self.assertIn("breakdown", usage)
        self.assertIn("free_gb", usage)

if __name__ == "__main__":
    unittest.main()
