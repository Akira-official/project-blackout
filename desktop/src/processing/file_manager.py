"""
PROJECT BLACKOUT - File Management, Cleanup & Periodic Disk Usage Monitor
"""
import shutil
from pathlib import Path
from typing import Dict, Any, List
from desktop.src.utils.logger import logger
from desktop.src.utils.constants import DOWNLOADS_DIR
from desktop.src.core.config_manager import config_manager
from desktop.src.utils.notifier import send_notification

class FileManager:
    def __init__(self):
        self.incoming_folder = Path(config_manager.get("paths", "incoming_folder", str(DOWNLOADS_DIR / "incoming")))
        self.processed_folder = Path(config_manager.get("paths", "processed_folder", str(DOWNLOADS_DIR / "processed")))
        self.archive_folder = Path(config_manager.get("paths", "archive_folder", str(DOWNLOADS_DIR / "archive")))
        self.failed_folder = Path(config_manager.get("paths", "failed_folder", str(DOWNLOADS_DIR / "failed")))

        for folder in [self.incoming_folder, self.processed_folder, self.archive_folder, self.failed_folder]:
            folder.mkdir(parents=True, exist_ok=True)

    def handle_post_conversion(self, raw_path: Path):
        delete_raw = config_manager.get("app", "delete_raw_after_conversion", False)
        if delete_raw:
            try:
                if raw_path.exists():
                    raw_path.unlink()
                    logger.info(f"Deleted raw source file after processing: {raw_path}")
            except Exception as e:
                logger.error(f"Failed to delete raw file {raw_path}: {e}")
        else:
            try:
                dest = self.archive_folder / raw_path.name
                if raw_path.exists() and raw_path != dest:
                    shutil.move(str(raw_path), str(dest))
                    logger.info(f"Archived raw file to {dest}")
            except Exception as e:
                logger.error(f"Failed to archive raw file {raw_path}: {e}")

    def check_disk_usage_and_warn(self) -> Dict[str, Any]:
        """FIX 8: Periodic disk usage calculation across downloads folders."""
        folders_to_check = [
            ("Incoming Downloads", self.incoming_folder),
            ("Processed Videos", self.processed_folder),
            ("Archive", self.archive_folder),
            ("Failed Exports", self.failed_folder),
        ]

        total_blackout_bytes = 0
        breakdown: List[str] = []

        for name, folder in folders_to_check:
            if folder.exists():
                size = sum(f.stat().st_size for f in folder.rglob("*") if f.is_file())
                total_blackout_bytes += size
                breakdown.append(f"{name}: {size / (1024**3):.1f}GB")

        total_gb = total_blackout_bytes / (1024**3)

        if total_gb > 50:
            send_notification(
                "Storage Critical — PROJECT BLACKOUT",
                f"BLACKOUT is using {total_gb:.1f}GB of disk space. Consider enabling auto-delete in Settings."
            )
        elif total_gb > 10:
            send_notification(
                "Storage Notice — PROJECT BLACKOUT",
                f"BLACKOUT has accumulated {total_gb:.1f}GB. Check Dashboard Settings for cleanup."
            )

        free_bytes = shutil.disk_usage(self.incoming_folder).free
        return {
            "total_gb": round(total_gb, 2),
            "breakdown": breakdown,
            "free_gb": round(free_bytes / (1024**3), 2)
        }

file_manager = FileManager()
