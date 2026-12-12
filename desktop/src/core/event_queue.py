"""
PROJECT BLACKOUT - Download Watcher & Job Processing Event Queue
"""
import time
import threading
from typing import Callable, Optional
from desktop.src.utils.logger import logger
from desktop.src.utils.constants import JobStatus
from desktop.src.database.db_init import db_manager, Job

class EventQueue:
    def __init__(self):
        self.running = False
        self.worker_thread: Optional[threading.Thread] = None
        self.processor_callback: Optional[Callable[[Job], None]] = None

    def register_processor(self, callback: Callable[[Job], None]):
        self.processor_callback = callback

    def start(self):
        self.running = True
        self.worker_thread = threading.Thread(target=self._queue_loop, daemon=True, name="EventQueueWorker")
        self.worker_thread.start()
        logger.info("Event Queue worker started.")

    def stop(self):
        self.running = False
        if self.worker_thread:
            self.worker_thread.join(timeout=3)
        logger.info("Event Queue worker stopped.")

    def _queue_loop(self):
        while self.running:
            try:
                jobs = db_manager.get_all_jobs()
                pending_jobs = [j for j in jobs if j.status == JobStatus.PENDING_PROCESSING]
                for job in pending_jobs:
                    logger.info(f"Picked up job from queue: {job.id} - '{job.title}'")
                    if self.processor_callback:
                        self.processor_callback(job)
            except Exception as e:
                logger.error(f"Error in Event Queue processing loop: {e}")
            time.sleep(5)

event_queue = EventQueue()
