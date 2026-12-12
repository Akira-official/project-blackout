"""
PROJECT BLACKOUT - Configuration Manager
"""
import json
import shutil
from pathlib import Path
from typing import Any, Dict
from desktop.src.utils.constants import USER_CONFIG_PATH, DEFAULT_CONFIG_PATH
from desktop.src.utils.logger import logger

class ConfigManager:
    def __init__(self, config_path: Path = USER_CONFIG_PATH, default_path: Path = DEFAULT_CONFIG_PATH):
        self.config_path = config_path
        self.default_path = default_path
        self.config: Dict[str, Any] = {}
        self.load_config()

    def load_config(self) -> Dict[str, Any]:
        if not self.config_path.exists():
            if self.default_path.exists():
                shutil.copy(self.default_path, self.config_path)
                logger.info(f"Copied default config to {self.config_path}")
            else:
                self.config = self._get_fallback_defaults()
                self.save_config()
                return self.config

        try:
            with open(self.config_path, "r", encoding="utf-8") as f:
                self.config = json.load(f)
            logger.info("Configuration successfully loaded.")
        except Exception as e:
            logger.error(f"Failed to read config file, resetting to defaults: {e}")
            self.config = self._get_fallback_defaults()
            self.save_config()
        return self.config

    def save_config(self):
        try:
            with open(self.config_path, "w", encoding="utf-8") as f:
                json.dump(self.config, f, indent=2)
            logger.info("Configuration saved to disk.")
        except Exception as e:
            logger.error(f"Failed to save configuration: {e}")

    def get(self, category: str, key: str, default: Any = None) -> Any:
        return self.config.get(category, {}).get(key, default)

    def set(self, category: str, key: str, value: Any):
        if category not in self.config:
            self.config[category] = {}
        self.config[category][key] = value
        self.save_config()

    def reset_to_defaults(self) -> bool:
        """One-click restore of all settings to factory defaults.

        The current settings are backed up first (so nothing is lost irreversibly),
        then defaults are restored from config.default.json (or built-in fallbacks).
        """
        try:
            if self.config_path.exists():
                backup = self.config_path.with_suffix(".json.bak")
                shutil.copy(self.config_path, backup)
                logger.info(f"Backed up current settings to {backup}")
            if self.default_path.exists():
                shutil.copy(self.default_path, self.config_path)
                self.load_config()
            else:
                self.config = self._get_fallback_defaults()
                self.save_config()
            logger.info("Settings reset to defaults.")
            return True
        except Exception as e:
            logger.error(f"Failed to reset settings to defaults: {e}")
            return False

    def _get_fallback_defaults(self) -> Dict[str, Any]:
        return {
            "app": {
                "launch_on_startup": True,
                "minimize_to_tray": True,
                "max_download_speed_kbps": 0,
                "max_upload_speed_kbps": 0,
                "listening_port_start": 6881,
                "listening_port_end": 6891,
                "pairing_socket_port": 8888,
                "concurrent_processing_limit": 1
            },
            "paths": {
                "incoming_folder": "./downloads/incoming",
                "processed_folder": "./downloads/processed",
                "archive_folder": "./downloads/archive",
                "failed_folder": "./downloads/failed",
                "delete_raw_after_conversion": False
            },
            "ffmpeg": {
                "quality_preset": "balanced",
                "max_resolution": "1080p",
                "thumbnail_timestamp_sec": 3
            },
            "youtube": {
                "enabled": True,
                "default_privacy": "public",
                "default_category": "22"
            },
            "instagram": {
                "enabled": True,
                "post_type": "reels"
            },
            "pairing": {
                "paired_devices": []
            }
        }

config_manager = ConfigManager()
