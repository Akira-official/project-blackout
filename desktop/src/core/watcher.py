"""
PROJECT BLACKOUT - Download Watcher & Job Enqueuer
"""
import time
import uuid
import json
import threading
from pathlib import Path
from typing import Optional
from datetime import datetime
from desktop.src.utils.logger import logger
from desktop.src.utils.constants import JobStatus, TRANSFER_STALL_SECONDS
from desktop.src.core.torrent_engine import torrent_engine
from desktop.src.core.transfer_manager import transfer_manager
from desktop.src.database.db_init import db_manager, Job

class DownloadWatcher:
    def __init__(self, poll_interval: int = 5):
        self.poll_interval = poll_interval
        self.running = False
        self.thread: Optional[threading.Thread] = None

    def start(self):
        self.running = True
        self.thread = threading.Thread(target=self._watch_loop, daemon=True, name="DownloadWatcher")
        self.thread.start()
        logger.info(f"Download Watcher service started (Interval: {self.poll_interval}s).")

    def stop(self):
        self.running = False
        if self.thread:
            self.thread.join(timeout=3)
        logger.info("Download Watcher service stopped.")

    def _watch_loop(self):
        while self.running:
            try:
                self.check_incoming_downloads()
                # Flag transfers that have gone quiet as "waiting for internet".
                transfer_manager.mark_stalled_waiting(TRANSFER_STALL_SECONDS)
            except Exception as e:
                logger.error(f"Error in Download Watcher loop: {e}")
            time.sleep(self.poll_interval)

    def check_incoming_downloads(self):
        incoming_files = torrent_engine.get_active_downloads()
        existing_jobs = {j.raw_file_path: j for j in db_manager.get_all_jobs()}

        for item in incoming_files:
            file_path = item["path"]
            if file_path not in existing_jobs:
                logger.info(f"Watcher discovered new completed download: {file_path}")
                job_id = str(uuid.uuid4())[:8]
                metadata = self._extract_bundled_metadata(Path(file_path))

                job = Job(
                    id=job_id,
                    torrent_hash=item.get("hash", job_id),
                    title=metadata.get("title", Path(file_path).stem),
                    description=metadata.get("description", "Uploaded via PROJECT BLACKOUT"),
                    tags=metadata.get("tags", ["blackout", "video"]),
                    raw_file_path=file_path,
                    processed_file_path=None,
                    thumbnail_path=None,
                    status=JobStatus.PENDING_PROCESSING,
                    platform_targets=metadata.get("platform_targets", ["youtube", "instagram"]),
                    youtube_status="pending",
                    youtube_url=None,
                    instagram_status="pending",
                    instagram_url=None,
                    created_at=datetime.utcnow().isoformat(),
                    updated_at=datetime.utcnow().isoformat()
                )
                db_manager.create_job(job)
                logger.info(f"Created new pending job #{job.id} for file '{file_path}'")

    def _extract_bundled_metadata(self, file_path: Path) -> dict:
        metadata_file = file_path.parent / f"{file_path.stem}_metadata.json"
        if metadata_file.exists():
            try:
                with open(metadata_file, "r", encoding="utf-8") as f:
                    return json.load(f)
            except Exception as e:
                logger.warning(f"Could not parse metadata file {metadata_file}: {e}")
        return {}

download_watcher = DownloadWatcher()
