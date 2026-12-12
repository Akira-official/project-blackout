"""
PROJECT BLACKOUT - Non-Blocking GitHub Releases Auto-Update Checker
"""
import webbrowser
import requests
from typing import Optional, Dict, Any

from desktop.src.utils.logger import logger
from desktop.src.utils.constants import APP_VERSION
from desktop.src.utils.notifier import send_notification

GITHUB_RELEASES_API = "https://api.github.com/repos/Akira-official/project-blackout/releases/latest"

def parse_version_tuple(v_str: str) -> tuple:
    try:
        clean = v_str.lstrip("v").strip()
        parts = [int(p) for p in clean.split(".")[:3]]
        return tuple(parts)
    except Exception:
        return (0, 0, 0)

def check_for_updates(current_version: str = APP_VERSION) -> Optional[Dict[str, Any]]:
    """Queries GitHub Releases API for newer version tags."""
    try:
        resp = requests.get(
            GITHUB_RELEASES_API,
            headers={"Accept": "application/vnd.github.v3+json"},
            timeout=8
        )
        if resp.status_code != 200:
            return None

        release = resp.json()
        latest_tag = release.get("tag_name", "v1.0.0")

        if parse_version_tuple(latest_tag) > parse_version_tuple(current_version):
            assets = release.get("assets", [])
            exe_asset = next((a for a in assets if a.get("name", "").endswith(".exe")), None)

            return {
                "version": latest_tag.lstrip("v"),
                "release_notes": release.get("body", "")[:500],
                "download_url": exe_asset.get("browser_download_url") if exe_asset else release.get("html_url"),
                "published_at": release.get("published_at")
            }
        return None
    except Exception as e:
        logger.debug(f"Update check failed (non-critical): {e}")
        return None

def trigger_update_notification_if_available():
    """Runs non-blocking update check and triggers desktop notification if update is found."""
    info = check_for_updates()
    if info and info.get("download_url"):
        send_notification(
            f"PROJECT BLACKOUT v{info['version']} Available",
            "New release ready on GitHub. Click to view release download."
        )
