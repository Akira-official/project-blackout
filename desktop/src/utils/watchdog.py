"""
PROJECT BLACKOUT - Process Supervisor Watchdog
"""
import sys
import time
import subprocess
from typing import Optional

from desktop.src.utils.constants import DESKTOP_DIR, CONFIG_DIR
from desktop.src.utils.logger import logger

HEARTBEAT_FILE = CONFIG_DIR / "heartbeat.tmp"
MAIN_SCRIPT = DESKTOP_DIR / "src" / "main.py"

class ProcessWatchdog:
    def __init__(self, check_interval: int = 5, stale_threshold: int = 30):
        self.check_interval = check_interval
        self.stale_threshold = stale_threshold
        self.process: Optional[subprocess.Popen] = None

    def start_process(self):
        logger.info(f"Watchdog starting main process: {MAIN_SCRIPT}")
        # Write initial heartbeat so check doesn't trigger immediately
        with open(HEARTBEAT_FILE, "w", encoding="utf-8") as f:
            f.write(str(time.time()))

        cmd = [sys.executable, "-m", "desktop.src.main"]
        self.process = subprocess.Popen(cmd, cwd=str(DESKTOP_DIR.parent))

    def monitor_loop(self):
        self.start_process()

        while True:
            time.sleep(self.check_interval)

            # Check if process is still running
            poll_status = self.process.poll()
            if poll_status is not None:
                logger.warning(f"Main process terminated unexpectedly with exit code {poll_status}. Restarting...")
                self.start_process()
                continue

            # Check heartbeat file freshness
            if HEARTBEAT_FILE.exists():
                try:
                    with open(HEARTBEAT_FILE, "r", encoding="utf-8") as f:
                        last_beat = float(f.read().strip())
                    age = time.time() - last_beat
                    if age > self.stale_threshold:
                        logger.error(f"Heartbeat stale ({age:.1f}s > {self.stale_threshold}s). Terminating main process...")
                        self.process.terminate()
                        try:
                            self.process.wait(timeout=5)
                        except subprocess.TimeoutExpired:
                            self.process.kill()
                        self.start_process()
                except Exception as e:
                    logger.warning(f"Could not read heartbeat file: {e}")

if __name__ == "__main__":
    watchdog = ProcessWatchdog()
    watchdog.monitor_loop()
