"""
PROJECT BLACKOUT - Central Publishing & Post-Processing Orchestrator
"""
from pathlib import Path
import threading
from typing import Dict, Any
from desktop.src.utils.logger import logger
from desktop.src.utils.constants import JobStatus, PlatformTarget
from desktop.src.utils.notifier import send_notification
from desktop.src.database.db_init import db_manager, Job
from desktop.src.processing.ffmpeg_wrapper import ffmpeg_wrapper
from desktop.src.processing.metadata_parser import metadata_parser
from desktop.src.processing.file_manager import file_manager
from desktop.src.publishing.youtube_uploader import youtube_uploader
from desktop.src.publishing.instagram_uploader import instagram_uploader

class PublishOrchestrator:
    def process_job(self, job: Job):
        logger.info(f"Orchestrator starting post-processing for Job #{job.id}: '{job.title}'")
        db_manager.update_job_status(job.id, JobStatus.PROCESSING)
        send_notification("Processing Started", f"Converting '{job.title}' for distribution...")

        raw_path = Path(job.raw_file_path)
        if not raw_path.exists():
            err = f"Raw video file missing: {raw_path}"
            logger.error(err)
            db_manager.update_job_status(job.id, JobStatus.FAILED, error_message=err)
            send_notification("Processing Failed", f"Missing file: {raw_path.name}")
            return

        # 1. FFmpeg Conversion
        success, processed_path, err_msg = ffmpeg_wrapper.convert_video(raw_path)
        if not success:
            logger.error(f"Job #{job.id} failed during FFmpeg conversion: {err_msg}")
            db_manager.update_job_status(job.id, JobStatus.FAILED, error_message=err_msg)
            file_manager.handle_failed_job(raw_path)
            send_notification("Conversion Failed", f"Failed converting '{job.title}'")
            return

        # 2. Thumbnail Extraction
        thumb_ok, thumb_path = ffmpeg_wrapper.extract_thumbnail(processed_path)
        db_manager.update_job_processed_files(job.id, str(processed_path), str(thumb_path) if thumb_ok else "")

        # 3. Metadata Parsing
        meta_dict = {
            "title": job.title,
            "description": job.description,
            "tags": job.tags,
            "platform_targets": job.platform_targets
        }
        parsed = metadata_parser.parse_metadata_bundle(meta_dict)

        # 4. Parallel Publishing Execution
        db_manager.update_job_status(job.id, JobStatus.PUBLISHING)
        send_notification("Publishing Started", f"Uploading '{job.title}' to social platforms...")

        yt_res = {"success": True, "url": None, "msg": "Skipped"}
        ig_res = {"success": True, "url": None, "msg": "Skipped"}

        threads = []

        def upload_yt():
            nonlocal yt_res
            if PlatformTarget.YOUTUBE in job.platform_targets:
                s, url, msg = youtube_uploader.upload_video(
                    processed_path,
                    parsed["youtube_title"],
                    parsed["youtube_description"],
                    parsed["youtube_tags"],
                    thumb_path
                )
                yt_res = {"success": s, "url": url, "msg": msg}
                db_manager.update_publish_status(job.id, "youtube", "completed" if s else "failed", url)

        def upload_ig():
            nonlocal ig_res
            if PlatformTarget.INSTAGRAM in job.platform_targets:
                s, url, msg = instagram_uploader.upload_video(processed_path, parsed["instagram_caption"])
                ig_res = {"success": s, "url": url, "msg": msg}
                db_manager.update_publish_status(job.id, "instagram", "completed" if s else "failed", url)

        if PlatformTarget.YOUTUBE in job.platform_targets:
            t1 = threading.Thread(target=upload_yt, name=f"YT_Upload_{job.id}")
            threads.append(t1)
            t1.start()

        if PlatformTarget.INSTAGRAM in job.platform_targets:
            t2 = threading.Thread(target=upload_ig, name=f"IG_Upload_{job.id}")
            threads.append(t2)
            t2.start()

        for t in threads:
            t.join()

        # 5. Final Status Evaluation
        overall_success = yt_res["success"] and ig_res["success"]
        if overall_success:
            db_manager.update_job_status(job.id, JobStatus.COMPLETED)
            file_manager.handle_post_conversion(raw_path)
            send_notification("Publish Completed!", f"'{job.title}' is now live on all target platforms.")
            logger.info(f"Job #{job.id} completed successfully!")
        else:
            err_details = f"YouTube: {yt_res['msg']} | Instagram: {ig_res['msg']}"
            db_manager.update_job_status(job.id, JobStatus.FAILED, error_message=err_details)
            send_notification("Publish Partial Failure", f"Error publishing '{job.title}': {err_details}")

publish_orchestrator = PublishOrchestrator()
