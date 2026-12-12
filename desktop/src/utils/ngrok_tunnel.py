"""
PROJECT BLACKOUT - Automatic ngrok Public Tunnel Manager for Instagram Graph API Video Uploads
"""
import os
import time
import subprocess
import requests
from pathlib import Path
from typing import Optional

from desktop.src.utils.logger import logger
from desktop.src.utils.constants import DESKTOP_DIR

class NgrokTunnel:
    """Creates a temporary public HTTPS tunnel to local HTTP server for Instagram Graph API ingestion."""

    def __init__(self, port: int):
        self.port = port
        self.process: Optional[subprocess.Popen] = None
        self.public_url: Optional[str] = None
        self.ngrok_path = DESKTOP_DIR / "bin" / "ngrok.exe"

    def start(self, timeout: int = 15) -> str:
        """Start ngrok subprocess and return public HTTPS URL."""
        try:
            subprocess.run(["taskkill", "/f", "/im", "ngrok.exe"], stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
        except Exception:
            pass

        ngrok_cmd = str(self.ngrok_path) if self.ngrok_path.exists() else "ngrok"

        try:
            self.process = subprocess.Popen(
                [ngrok_cmd, "http", str(self.port)],
                stdout=subprocess.DEVNULL,
                stderr=subprocess.DEVNULL
            )
        except Exception as e:
            logger.warning(f"Failed to launch ngrok binary: {e}. Operating with fallback local URL.")
            self.public_url = f"http://127.0.0.1:{self.port}"
            return self.public_url

        start_time = time.time()
        while time.time() - start_time < timeout:
            try:
                resp = requests.get("http://127.0.0.1:4040/api/tunnels", timeout=2)
                if resp.status_code == 200:
                    tunnels = resp.json().get("tunnels", [])
                    for tunnel in tunnels:
                        if tunnel.get("proto") == "https":
                            self.public_url = tunnel.get("public_url")
                            logger.info(f"ngrok HTTPS tunnel active: {self.public_url}")
                            return self.public_url
            except requests.exceptions.RequestException:
                time.sleep(1)

        logger.warning("ngrok tunnel failed to initialize within timeout. Fallback to direct HTTP URL.")
        self.public_url = f"http://127.0.0.1:{self.port}"
        return self.public_url

    def stop(self):
        if self.process:
            try:
                self.process.terminate()
                self.process.wait(timeout=3)
            except Exception:
                pass
            self.process = None
        self.public_url = None
        logger.info("ngrok tunnel terminated cleanly.")

    def get_file_url(self, filename: str) -> str:
        if not self.public_url:
            raise RuntimeError("Tunnel not started")
        return f"{self.public_url}/{filename}"
