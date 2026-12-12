"""
Unit Tests for Config Manager
"""
import unittest
import tempfile
from pathlib import Path
from desktop.src.core.config_manager import ConfigManager

class TestConfigManager(unittest.TestCase):
    def test_config_defaults(self):
        with tempfile.TemporaryDirectory() as tmp_dir:
            tmp_path = Path(tmp_dir)
            user_cfg = tmp_path / "config.json"
            default_cfg = tmp_path / "config.default.json"
            cm = ConfigManager(config_path=user_cfg, default_path=default_cfg)
            self.assertEqual(cm.get("ffmpeg", "quality_preset"), "balanced")

    def test_config_set_and_save(self):
        with tempfile.TemporaryDirectory() as tmp_dir:
            tmp_path = Path(tmp_dir)
            user_cfg = tmp_path / "config.json"
            default_cfg = tmp_path / "config.default.json"
            cm = ConfigManager(config_path=user_cfg, default_path=default_cfg)
            cm.set("ffmpeg", "quality_preset", "high")
            self.assertEqual(cm.get("ffmpeg", "quality_preset"), "high")

if __name__ == "__main__":
    unittest.main()
