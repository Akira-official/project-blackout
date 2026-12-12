"""
PROJECT BLACKOUT - Tests for the built-in Doctor and reset-to-defaults.
"""
import json
import shutil
import tempfile
import unittest
from pathlib import Path

import desktop.src.utils.doctor as doctor
from desktop.src.utils.doctor import run_diagnostics, OK, WARN, FAIL
from desktop.src.core.config_manager import ConfigManager


class TestDoctorSmoke(unittest.TestCase):
    def test_run_diagnostics_structure(self):
        report = run_diagnostics(auto_fix=False)
        self.assertIn(report["summary"], (OK, WARN, FAIL))
        self.assertTrue(len(report["checks"]) >= 8)
        for c in report["checks"]:
            self.assertIn(c["status"], (OK, WARN, FAIL))
            self.assertTrue(c["message"])  # every check speaks plain language
        self.assertEqual(
            report["counts"]["ok"] + report["counts"]["warn"] + report["counts"]["fail"],
            len(report["checks"]),
        )


class TestDoctorDirectoryFix(unittest.TestCase):
    def setUp(self):
        self.tmp = Path(tempfile.mkdtemp())
        self._cfg, self._dl = doctor.CONFIG_DIR, doctor.DOWNLOADS_DIR
        doctor.CONFIG_DIR = self.tmp / "config"
        doctor.DOWNLOADS_DIR = self.tmp / "downloads"

    def tearDown(self):
        doctor.CONFIG_DIR, doctor.DOWNLOADS_DIR = self._cfg, self._dl
        shutil.rmtree(self.tmp, ignore_errors=True)

    def test_missing_folders_are_recreated(self):
        res = doctor._check_directories(auto_fix=False)
        self.assertTrue(res.status in (WARN, FAIL))
        res2 = doctor._check_directories(auto_fix=True)
        self.assertTrue(res2.fixed)
        self.assertTrue((self.tmp / "downloads" / "incoming").exists())
        self.assertTrue((self.tmp / "config" / "transfers").exists())


class TestDoctorConfigFix(unittest.TestCase):
    def setUp(self):
        self.tmp = Path(tempfile.mkdtemp())
        self.user = self.tmp / "config.json"
        self.default = self.tmp / "config.default.json"
        self.default.write_text(json.dumps({"app": {"launch_on_startup": True}}), encoding="utf-8")
        self._u, self._d = doctor.USER_CONFIG_PATH, doctor.DEFAULT_CONFIG_PATH
        doctor.USER_CONFIG_PATH = self.user
        doctor.DEFAULT_CONFIG_PATH = self.default

    def tearDown(self):
        doctor.USER_CONFIG_PATH, doctor.DEFAULT_CONFIG_PATH = self._u, self._d
        shutil.rmtree(self.tmp, ignore_errors=True)

    def test_corrupt_config_restored_with_backup(self):
        self.user.write_text("{ this is : not json", encoding="utf-8")
        res = doctor._check_config(auto_fix=False)
        self.assertEqual(res.status, FAIL)
        res2 = doctor._check_config(auto_fix=True)
        self.assertTrue(res2.fixed)
        # Restored to valid default, and corrupt copy backed up.
        json.loads(self.user.read_text(encoding="utf-8"))  # must parse now
        self.assertTrue(self.user.with_suffix(".json.corrupt.bak").exists())


class TestResetToDefaults(unittest.TestCase):
    def setUp(self):
        self.tmp = Path(tempfile.mkdtemp())
        self.user = self.tmp / "config.json"
        self.default = self.tmp / "config.default.json"
        self.default.write_text(json.dumps({"youtube": {"default_privacy": "public"}}), encoding="utf-8")

    def tearDown(self):
        shutil.rmtree(self.tmp, ignore_errors=True)

    def test_reset_restores_default_and_backs_up(self):
        cm = ConfigManager(config_path=self.user, default_path=self.default)
        cm.set("youtube", "default_privacy", "private")  # user changed a setting
        self.assertEqual(cm.get("youtube", "default_privacy"), "private")

        self.assertTrue(cm.reset_to_defaults())
        self.assertEqual(cm.get("youtube", "default_privacy"), "public")  # back to default
        self.assertTrue(self.user.with_suffix(".json.bak").exists())      # backup kept


if __name__ == "__main__":
    unittest.main()
