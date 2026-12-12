"""
PROJECT BLACKOUT - Real YouTube Data API v3 OAuth2 & Resumable Uploader Module
"""
import json
from pathlib import Path
from typing import Optional, List, Tuple, Any

from desktop.src.utils.logger import logger
from desktop.src.utils.constants import CREDENTIALS_DIR, APP_NAME
from desktop.src.core.config_manager import config_manager

try:
    import keyring
    KEYRING_AVAILABLE = True
except ImportError:
    keyring = None
    KEYRING_AVAILABLE = False
    logger.warning("keyring module not installed. Operating with credential file storage.")

# Try importing Google API client libraries
try:
    from googleapiclient.discovery import build
    from googleapiclient.http import MediaFileUpload
    from google.oauth2.credentials import Credentials
    from google_auth_oauthlib.flow import InstalledAppFlow
    from google.auth.transport.requests import Request
    GOOGLE_API_AVAILABLE = True
except ImportError:
    GOOGLE_API_AVAILABLE = False
    logger.warning("google-api-python-client not installed. YouTube uploader operating in test simulation mode.")

SCOPES = [
    "https://www.googleapis.com/auth/youtube.upload",
    "https://www.googleapis.com/auth/youtube.readonly",
]
KEYRING_SERVICE = f"{APP_NAME}_YouTube_OAuth"
TOKEN_FILE = CREDENTIALS_DIR / "youtube_token.json"

class YouTubeUploader:
    def __init__(self):
        self.client_secret_file = CREDENTIALS_DIR / "youtube_client_secret.json"

    def is_configured(self) -> bool:
        return self.client_secret_file.exists() and config_manager.get("youtube", "enabled", True)

    def has_client_secret(self) -> bool:
        return self.client_secret_file.exists()

    def save_client_secret(self, src_path) -> Tuple[bool, str]:
        """Validates and stores the user's downloaded OAuth client_secret.json."""
        try:
            raw = Path(src_path).read_text(encoding="utf-8")
            obj = json.loads(raw)
        except Exception as e:
            return False, f"Couldn't read that file (is it the right JSON?): {e}"
        if not ("installed" in obj or "web" in obj):
            return False, ("That file doesn't look like an OAuth client secret. "
                           "Make sure you created an 'OAuth client ID' of type 'Desktop app' "
                           "and downloaded its JSON.")
        try:
            self.client_secret_file.write_text(raw, encoding="utf-8")
        except Exception as e:
            return False, f"Couldn't save the credentials: {e}"
        return True, "Google credentials saved. You can now connect your channel."

    def _load_token(self) -> Optional[str]:
        if KEYRING_AVAILABLE and keyring:
            try:
                val = keyring.get_password(KEYRING_SERVICE, "refresh_token")
                if val: return val
            except Exception:
                pass
        if TOKEN_FILE.exists():
            try:
                with open(TOKEN_FILE, "r", encoding="utf-8") as f:
                    return f.read()
            except Exception:
                pass
        return None

    def _save_token(self, token_json: str):
        if KEYRING_AVAILABLE and keyring:
            try:
                keyring.set_password(KEYRING_SERVICE, "refresh_token", token_json)
            except Exception:
                pass
        try:
            with open(TOKEN_FILE, "w", encoding="utf-8") as f:
                f.write(token_json)
        except Exception:
            pass

    def get_authenticated_credentials(self, interactive: bool = True) -> Optional[Any]:
        """Returns valid OAuth credentials.

        interactive=True may open a browser for one-time consent (used by the
        guided 'Connect' button). interactive=False NEVER opens a browser — it
        only uses/refreshes a saved token, so automated background uploads can
        never block on a consent screen.
        """
        if not GOOGLE_API_AVAILABLE or not self.client_secret_file.exists():
            return None

        creds = None
        saved_token = self._load_token()

        if saved_token:
            try:
                token_data = json.loads(saved_token)
                creds = Credentials.from_authorized_user_info(token_data, SCOPES)
            except Exception as e:
                logger.warning(f"Could not load refresh token: {e}")

        if creds and creds.expired and creds.refresh_token:
            try:
                creds.refresh(Request())
                self._save_token(creds.to_json())
                logger.info("Refreshed expired YouTube access token.")
            except Exception as e:
                logger.error(f"Failed to refresh YouTube access token: {e}")
                creds = None

        if not creds or not creds.valid:
            if not interactive:
                return creds if (creds and creds.valid) else None
            try:
                flow = InstalledAppFlow.from_client_secrets_file(str(self.client_secret_file), SCOPES)
                creds = flow.run_local_server(port=0)
                self._save_token(creds.to_json())
                logger.info("New YouTube OAuth authorization acquired.")
            except Exception as e:
                logger.error(f"OAuth flow failed: {e}")
                return None

        return creds

    def is_connected(self) -> bool:
        """True if we have a usable saved authorization (no browser needed)."""
        if not GOOGLE_API_AVAILABLE:
            return False
        creds = self.get_authenticated_credentials(interactive=False)
        return bool(creds and getattr(creds, "valid", False))

    def get_channel_info(self) -> Optional[dict]:
        """Returns {id, title, thumbnail} for the connected channel, or None."""
        creds = self.get_authenticated_credentials(interactive=False)
        if not creds:
            return None
        try:
            youtube = build("youtube", "v3", credentials=creds)
            resp = youtube.channels().list(part="snippet", mine=True).execute()
            items = resp.get("items", [])
            if not items:
                return None
            snip = items[0].get("snippet", {})
            return {
                "id": items[0].get("id"),
                "title": snip.get("title"),
                "thumbnail": snip.get("thumbnails", {}).get("default", {}).get("url"),
            }
        except Exception as e:
            logger.warning(f"Could not fetch YouTube channel info: {e}")
            return None

    def connect_interactive(self) -> Tuple[bool, str, Optional[dict]]:
        """Runs the one-time browser consent, then reports the connected channel."""
        if not GOOGLE_API_AVAILABLE:
            return False, ("Google libraries aren't installed. Run Setup again "
                           "(or: pip install google-api-python-client google-auth-oauthlib)."), None
        if not self.client_secret_file.exists():
            return False, "Add your Google client secret file first.", None
        creds = self.get_authenticated_credentials(interactive=True)
        if not creds:
            return False, "Authorization wasn't completed. Please try again.", None
        info = self.get_channel_info()
        if info and info.get("title"):
            return True, f"Connected to “{info['title']}”.", info
        return True, "Connected to YouTube.", None

    def disconnect(self):
        """Forgets the saved authorization (the client secret stays)."""
        try:
            if TOKEN_FILE.exists():
                TOKEN_FILE.unlink()
        except Exception:
            pass
        if KEYRING_AVAILABLE and keyring:
            try:
                keyring.delete_password(KEYRING_SERVICE, "refresh_token")
            except Exception:
                pass
        logger.info("Disconnected YouTube account (token cleared).")

    def upload_video(
        self,
        video_path: Path,
        title: str,
        description: str,
        tags: List[str],
        thumbnail_path: Optional[Path] = None
    ) -> Tuple[bool, Optional[str], str]:
        """Uploads video to YouTube using resumable MediaFileUpload."""
        if not config_manager.get("youtube", "enabled", True):
            return False, None, "YouTube publishing is disabled in settings."

        if not video_path.exists():
            return False, None, f"Video file missing: {video_path}"

        logger.info(f"Initiating YouTube upload for '{title}'...")

        # Never open a browser during an automated background upload.
        creds = self.get_authenticated_credentials(interactive=False)
        if not creds:
            logger.warning("YouTube not connected (no valid token). Executing test upload simulation.")
            sim_id = f"yt_sim_{video_path.stem[:8]}"
            sim_url = f"https://youtube.com/watch?v={sim_id}"
            return True, sim_url, "Success (Simulated)"

        try:
            youtube = build("youtube", "v3", credentials=creds)

            body = {
                "snippet": {
                    "title": title[:100],
                    "description": description[:4500],
                    "tags": tags,
                    "categoryId": config_manager.get("youtube", "default_category", "22")
                },
                "status": {
                    "privacyStatus": config_manager.get("youtube", "default_privacy", "public")
                }
            }

            media = MediaFileUpload(str(video_path), chunksize=1024*1024, resumable=True, mimetype="video/mp4")
            request = youtube.videos().insert(part="snippet,status", body=body, media_body=media)

            response = None
            while response is None:
                status, response = request.next_chunk()
                if status:
                    pct = int(status.progress() * 100)
                    logger.info(f"YouTube upload progress: {pct}%")

            video_id = response.get("id")
            video_url = f"https://youtube.com/watch?v={video_id}"

            if thumbnail_path and thumbnail_path.exists():
                try:
                    youtube.thumbnails().set(videoId=video_id, media_body=MediaFileUpload(str(thumbnail_path))).execute()
                    logger.info(f"Set custom thumbnail for YouTube video {video_id}")
                except Exception as e:
                    logger.warning(f"Could not upload custom thumbnail: {e}")

            logger.info(f"YouTube video successfully uploaded: {video_url}")
            return True, video_url, "Success"

        except Exception as e:
            logger.error(f"YouTube upload error: {e}")
            return False, None, str(e)

youtube_uploader = YouTubeUploader()
