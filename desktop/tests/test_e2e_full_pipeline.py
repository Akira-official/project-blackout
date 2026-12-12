"""
Full End-to-End Integration Test for PROJECT BLACKOUT Desktop Pipeline
"""
import os
import json
import time
import unittest
import tempfile
from pathlib import Path
from unittest.mock import patch, MagicMock

from desktop.src.database.db_init import DatabaseManager, Job
from desktop.src.core.torrent_engine import TorrentEngine
from desktop.src.core.watcher import DownloadWatcher
from desktop.src.processing.metadata_parser import MetadataParser
from desktop.src.publishing.publish_orchestrator import PublishOrchestrator
from desktop.src.utils.constants import JobStatus

class TestE2EFullPipeline(unittest.TestCase):
    def test_e2e_pipeline_flow(self):
        with tempfile.TemporaryDirectory(ignore_cleanup_errors=True) as tmp_dir:
            tmp_path = Path(tmp_dir)
            db_file = tmp_path / "e2e_test.db"
            db_manager = DatabaseManager(db_path=db_file)

            incoming_dir = tmp_path / "incoming"
            processed_dir = tmp_path / "processed"
            incoming_dir.mkdir(parents=True, exist_ok=True)
            processed_dir.mkdir(parents=True, exist_ok=True)

            # 1. Create dummy sample video file & bundled metadata
            raw_video = incoming_dir / "sample_video.mp4"
            with open(raw_video, "wb") as f:
                f.write(b"FTYP" + b"\x00" * (1024 * 1024)) # 1MB dummy video binary

            metadata_file = incoming_dir / "sample_video_metadata.json"
            meta_payload = {
                "title": "E2E Field Video",
                "description": "Captured under poor network conditions",
                "tags": ["e2e", "blackout", "test"],
                "platform_targets": ["youtube", "instagram"]
            }
            with open(metadata_file, "w", encoding="utf-8") as f:
                json.dump(meta_payload, f)

            # 2. Simulate Watcher discovering file and creating Job in SQLite
            job_id = "e2e_job_001"
            now = "2026-07-21T23:50:00Z"
            job = Job(
                id=job_id,
                torrent_hash="e2e_hash_123",
                title=meta_payload["title"],
                description=meta_payload["description"],
                tags=meta_payload["tags"],
                raw_file_path=str(raw_video),
                processed_file_path=None,
                thumbnail_path=None,
                status=JobStatus.PENDING_PROCESSING,
                platform_targets=meta_payload["platform_targets"],
                youtube_status="pending",
                youtube_url=None,
                instagram_status="pending",
                instagram_url=None,
                created_at=now,
                updated_at=now
            )
            db_manager.create_job(job)

            # Verify Job created in DB
            created_job = db_manager.get_job(job_id)
            self.assertIsNotNone(created_job)
            self.assertEqual(created_job.status, JobStatus.PENDING_PROCESSING)

            # 3. Process Job through Orchestrator with mocked API calls & FFmpeg
            converted_mp4 = processed_dir / "sample_video_converted.mp4"
            thumb_jpg = processed_dir / "sample_video_thumb.jpg"
            with open(converted_mp4, "wb") as f:
                f.write(b"CONVERTED_MP4_BINARY")
            with open(thumb_jpg, "wb") as f:
                f.write(b"THUMBNAIL_BINARY")

            orchestrator = PublishOrchestrator()

            with patch("desktop.src.publishing.publish_orchestrator.ffmpeg_wrapper.convert_video") as mock_convert, \
                 patch("desktop.src.publishing.publish_orchestrator.ffmpeg_wrapper.extract_thumbnail") as mock_thumb, \
                 patch("desktop.src.publishing.publish_orchestrator.youtube_uploader.upload_video") as mock_yt, \
                 patch("desktop.src.publishing.publish_orchestrator.instagram_uploader.upload_video") as mock_ig, \
                 patch("desktop.src.publishing.publish_orchestrator.db_manager", db_manager):

                mock_convert.return_value = (True, converted_mp4, "Success")
                mock_thumb.return_value = (True, thumb_jpg)
                mock_yt.return_value = (True, "https://youtube.com/watch?v=e2e_yt_id", "Success")
                mock_ig.return_value = (True, "https://instagram.com/p/e2e_ig_id", "Success")

                orchestrator.process_job(created_job)

            # 4. Assert final state in Database
            final_job = db_manager.get_job(job_id)
            self.assertEqual(final_job.status, JobStatus.COMPLETED)
            self.assertEqual(final_job.youtube_status, "completed")
            self.assertEqual(final_job.youtube_url, "https://youtube.com/watch?v=e2e_yt_id")
            self.assertEqual(final_job.instagram_status, "completed")
            self.assertEqual(final_job.instagram_url, "https://instagram.com/p/e2e_ig_id")

if __name__ == "__main__":
    unittest.main()
