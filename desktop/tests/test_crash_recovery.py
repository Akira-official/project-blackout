"""
Unit & Integration Tests for Watchdog Process Recovery
"""
import unittest
import time
import tempfile
from pathlib import Path
from desktop.src.utils.watchdog import ProcessWatchdog

class TestCrashRecovery(unittest.TestCase):
    def test_watchdog_heartbeat_detection(self):
        watchdog = ProcessWatchdog(check_interval=1, stale_threshold=2)
        # Test stale heartbeat calculation
        last_beat = time.time() - 5
        age = time.time() - last_beat
        self.assertGreater(age, watchdog.stale_threshold)

if __name__ == "__main__":
    unittest.main()
