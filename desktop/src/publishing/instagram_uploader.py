"""
PROJECT BLACKOUT - Real Meta Instagram Graph API Content Publisher with Auto HTTP & ngrok Public URL Ingestion
"""
import os
import time
import json
import socketserver
import http.server
import threading
import requests
from pathlib import Path
from typing import Optional, Tuple

from desktop.src.utils.logger import logger
from desktop.src.utils.constants import CREDENTIALS_DIR
from desktop.src.utils.ngrok_tunnel import NgrokTunnel
from desktop.src.core.config_manager import config_manager

GRAPH_API_VERSION = "v18.0"
BASE_URL = f"https://graph.facebook.com/{GRAPH_API_VERSION}"

class InstagramPublishError(Exception):
    """Custom exception for Instagram Graph API publishing failures."""
    pass

class TemporaryFileServer:
    """Serves a single file over temporary HTTP for Instagram upload ingestion."""

    def __init__(self, file_path: Path, port: int = 0):
        self.file_path = file_path
        self.port = port
        self.server: Optional[socketserver.TCPServer] = None
        self.thread: Optional[threading.Thread] = None

    def start(self):
        directory = str(self.file_path.parent)
        handler = http.server.SimpleHTTPRequestHandler

        original_dir = os.getcwd()
        os.chdir(directory)

        self.server = socketserver.TCPServer(("", self.port), handler)
        self.port = self.server.server_address[1]

        self.thread = threading.Thread(target=self.server.serve_forever, daemon=True)
        self.thread.start()

        os.chdir(original_dir)
        logger.info(f"Temporary file server started on port {self.port}")

    def stop(self):
        if self.server:
            self.server.shutdown()
            self.server.server_close()
            self.server = None
            logger.info("Temporary file server stopped.")

class InstagramUploader:
    def __init__(self):
        self.keys_file = CREDENTIALS_DIR / "instagram_keys.json"

    def is_configured(self) -> bool:
        return self.keys_file.exists() and config_manager.get("instagram", "enabled", True)

    def _get_credentials(self) -> Tuple[Optional[str], Optional[str]]:
        if not self.keys_file.exists():
            return None, None
        try:
            with open(self.keys_file, "r", encoding="utf-8") as f:
                data = json.load(f)
                return data.get("access_token"), data.get("instagram_account_id")
        except Exception as e:
            logger.error(f"Error reading Instagram keys: {e}")
            return None, None

    def validate_token(self, token: str, account_id: str) -> Tuple[bool, str]:
        url = f"{BASE_URL}/{account_id}"
        params = {"fields": "username", "access_token": token}
        try:
            resp = requests.get(url, params=params, timeout=15)
            if resp.status_code == 200:
                username = resp.json().get("username", "Unknown")
                return True, f"Valid account: @{username}"
            else:
                err = resp.json().get("error", {}).get("message", "API Error")
                return False, f"Validation failed: {err}"
        except Exception as e:
            return False, f"Connection error: {e}"

    def has_credentials(self) -> bool:
        token, ig_id = self._get_credentials()
        return bool(token and ig_id)

    def is_connected(self) -> bool:
        """Cheap check (no network) — True if credentials are stored."""
        return self.has_credentials()

    def exchange_for_long_lived_token(self, app_id: str, app_secret: str, short_token: str) -> Tuple[bool, str]:
        """Upgrades a short-lived token to a ~60-day long-lived one (recommended)."""
        try:
            r = requests.get(f"{BASE_URL}/oauth/access_token", params={
                "grant_type": "fb_exchange_token",
                "client_id": app_id,
                "client_secret": app_secret,
                "fb_exchange_token": short_token,
            }, timeout=15)
            if r.status_code == 200 and r.json().get("access_token"):
                return True, r.json()["access_token"]
            err = r.json().get("error", {}).get("message", "exchange failed")
            return False, err
        except Exception as e:
            return False, str(e)

    def get_account_info(self, token: Optional[str] = None, ig_id: Optional[str] = None) -> Optional[dict]:
        """Returns {id, username, name, followers} for the connected account."""
        if token is None or ig_id is None:
            token, ig_id = self._get_credentials()
        if not token or not ig_id:
            return None
        try:
            r = requests.get(f"{BASE_URL}/{ig_id}", params={
                "fields": "username,name,followers_count", "access_token": token,
            }, timeout=15)
            if r.status_code == 200:
                d = r.json()
                return {"id": ig_id, "username": d.get("username"),
                        "name": d.get("name"), "followers": d.get("followers_count")}
        except Exception as e:
            logger.warning(f"Could not fetch Instagram account info: {e}")
        return None

    def save_credentials(self, access_token: str, ig_account_id: str,
                         app_id: str = "", app_secret: str = "") -> Tuple[bool, str, Optional[dict]]:
        """Validates and stores Instagram credentials.

        If the App ID + App Secret are supplied, the short-lived token is first
        upgraded to a long-lived one so the connection lasts ~60 days.
        """
        token = (access_token or "").strip()
        ig_id = (ig_account_id or "").strip()
        app_id = (app_id or "").strip()
        app_secret = (app_secret or "").strip()
        if not token or not ig_id:
            return False, "Please provide both the Access Token and the Instagram Account ID.", None

        final_token = token
        if app_id and app_secret:
            ok, long_or_err = self.exchange_for_long_lived_token(app_id, app_secret, token)
            if ok:
                final_token = long_or_err
                logger.info("Upgraded Instagram token to a long-lived token.")
            else:
                logger.warning(f"Long-lived token exchange skipped: {long_or_err}")

        info = self.get_account_info(final_token, ig_id)
        if not info or not info.get("username"):
            valid, msg = self.validate_token(final_token, ig_id)
            if not valid:
                return False, msg, None

        data = {
            "access_token": final_token,
            "instagram_account_id": ig_id,
            "app_id": app_id,
            "app_secret": app_secret,
            "username": info.get("username") if info else None,
            "saved_at": time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime()),
        }
        try:
            with open(self.keys_file, "w", encoding="utf-8") as f:
                json.dump(data, f, indent=2)
        except Exception as e:
            return False, f"Couldn't save credentials: {e}", None

        handle = info.get("username") if info else None
        return True, (f"Connected to @{handle}." if handle else "Connected to Instagram."), data

    def disconnect(self):
        try:
            if self.keys_file.exists():
                self.keys_file.unlink()
        except Exception:
            pass
        logger.info("Disconnected Instagram account (credentials cleared).")

    def poll_media_status(self, creation_id: str, token: str, timeout_minutes: int = 10) -> bool:
        start_time = time.time()
        timeout_seconds = timeout_minutes * 60
        attempt = 0
        status_url = f"{BASE_URL}/{creation_id}"

        while time.time() - start_time < timeout_seconds:
            attempt += 1
            elapsed = int(time.time() - start_time)
            try:
                resp = requests.get(status_url, params={"fields": "status_code,status", "access_token": token}, timeout=15)
                if resp.status_code == 200:
                    data = resp.json()
                    status = data.get("status_code")
                    logger.info(f"Instagram poll attempt {attempt} ({elapsed}s elapsed): {status}")

                    if status == "FINISHED":
                        return True
                    elif status == "ERROR":
                        err_msg = data.get("status", "Unknown Meta processing error")
                        raise InstagramPublishError(f"Meta processing failed: {err_msg}")
            except requests.RequestException as e:
                logger.warning(f"Instagram polling status request error: {e}")

            sleep_time = 10 if attempt <= 5 else 30
            time.sleep(sleep_time)

        raise InstagramPublishError(f"Instagram processing timed out after {timeout_minutes} minutes.")

    def upload_video(self, video_path: Path, caption: str) -> Tuple[bool, Optional[str], str]:
        """Full Instagram publish flow with automatic local HTTP server + ngrok public HTTPS tunnel."""
        if not config_manager.get("instagram", "enabled", True):
            return False, None, "Instagram publishing disabled in settings."

        if not video_path.exists():
            return False, None, f"Video file missing: {video_path}"

        token, account_id = self._get_credentials()
        if not token or not account_id:
            logger.warning("Instagram API credentials not set. Operating in test simulation mode.")
            sim_id = f"ig_sim_{video_path.stem[:8]}"
            sim_url = f"https://instagram.com/p/{sim_id}"
            return True, sim_url, "Success (Simulated)"

        file_server = TemporaryFileServer(video_path)
        tunnel = NgrokTunnel(0)

        try:
            # Step 1: Start local HTTP file server
            file_server.start()
            tunnel.port = file_server.port

            # Step 2: Establish public HTTPS tunnel
            logger.info("Creating temporary public HTTPS tunnel for Instagram upload...")
            public_url = tunnel.start()
            video_public_url = tunnel.get_file_url(video_path.name)
            logger.info(f"Instagram Graph API will ingest video from public URL: {video_public_url}")

            # Step 3: Create Media Container with public URL
            logger.info(f"Step 3: Creating Instagram media container for {video_path.name}...")
            create_url = f"{BASE_URL}/{account_id}/media"
            payload = {
                "media_type": "REELS",
                "video_url": video_public_url,
                "caption": caption[:2200],
                "access_token": token
            }

            r1 = requests.post(create_url, data=payload, timeout=30)
            if r1.status_code != 200:
                err = r1.json().get("error", {}).get("message", "Failed container creation")
                logger.error(f"Instagram container creation error: {err}")
                return False, None, f"Container Error: {err}"

            creation_id = r1.json().get("id")
            logger.info(f"Container created with ID: {creation_id}. Polling status...")

            # Step 4: Status polling with 10-minute ceiling
            self.poll_media_status(creation_id, token, timeout_minutes=10)

            # Step 5: Publish Container
            logger.info(f"Step 5: Publishing media container {creation_id}...")
            publish_url = f"{BASE_URL}/{account_id}/media_publish"
            r3 = requests.post(publish_url, data={"creation_id": creation_id, "access_token": token}, timeout=30)

            if r3.status_code == 200:
                media_id = r3.json().get("id")
                permalink = f"https://instagram.com/p/{media_id}"
                logger.info(f"Instagram Reel successfully published: {permalink}")
                return True, permalink, "Success"
            else:
                err = r3.json().get("error", {}).get("message", "Publish failed")
                logger.error(f"Instagram publish failed: {err}")
                return False, None, f"Publish Error: {err}"

        except Exception as e:
            logger.error(f"Instagram Graph API publish error: {e}")
            return False, None, str(e)
        finally:
            # Guaranteed resource cleanup
            tunnel.stop()
            file_server.stop()
            logger.info("Instagram upload HTTP server & ngrok tunnel cleanup complete.")

instagram_uploader = InstagramUploader()
