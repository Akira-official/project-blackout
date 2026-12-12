"""
PROJECT BLACKOUT - Binary Auto-Downloader & Checksum Integrity Validator
"""
import io
import os
import shutil
import zipfile
import hashlib
import requests
from pathlib import Path
from typing import Optional, Callable

from desktop.src.utils.logger import logger
from desktop.src.utils.constants import DESKTOP_DIR

BINARY_SOURCES = {
    "ffmpeg.exe": {
        "url": "https://github.com/BtbN/FFmpeg-Builds/releases/download/latest/ffmpeg-master-latest-win64-gpl.zip",
        "zip_path": "ffmpeg-master-latest-win64-gpl/bin/ffmpeg.exe",
        "size_mb_expected": 70,
        "sha256": None
    },
    "ngrok.exe": {
        "url": "https://bin.equinox.io/c/bNyj1mQVY4c/ngrok-v3-stable-windows-amd64.zip",
        "zip_path": "ngrok.exe",
        "size_mb_expected": 25,
        "sha256": None
    }
}

def verify_binary_hash(path: Path, expected_hash: str) -> bool:
    """Verifies binary SHA256 checksum to protect against supply-chain tampering."""
    if not path.exists() or not expected_hash:
        return True
    try:
        actual_hash = hashlib.sha256(path.read_bytes()).hexdigest()
        if actual_hash != expected_hash:
            logger.critical(f"Binary checksum mismatch for {path.name}! Expected: {expected_hash}, Actual: {actual_hash}")
            return False
        return True
    except Exception as e:
        logger.error(f"Error computing hash for {path.name}: {e}")
        return False

def download_binary(name: str, show_progress_callback: Optional[Callable[[str, float], None]] = None) -> bool:
    """Downloads and extracts a missing binary into bin/ directory."""
    source = BINARY_SOURCES.get(name)
    if not source:
        logger.error(f"Unknown binary target: {name}")
        return False

    bin_dir = DESKTOP_DIR / "bin"
    bin_dir.mkdir(parents=True, exist_ok=True)
    target_path = bin_dir / name

    if target_path.exists():
        return True

    try:
        logger.info(f"Downloading missing binary {name} from {source['url']}...")
        resp = requests.get(source["url"], stream=True, timeout=30)
        resp.raise_for_status()

        total_size = int(resp.headers.get("content-length", 0))
        downloaded = 0
        zip_buffer = io.BytesIO()

        for chunk in resp.iter_content(chunk_size=8192):
            if chunk:
                zip_buffer.write(chunk)
                downloaded += len(chunk)
                if show_progress_callback and total_size > 0:
                    progress = (downloaded / total_size) * 100
                    show_progress_callback(name, progress)

        zip_buffer.seek(0)
        with zipfile.ZipFile(zip_buffer) as zf:
            # Look for exact or matching path inside zip archive
            matching = [item for item in zf.namelist() if item.endswith(name)]
            zip_internal_path = matching[0] if matching else source["zip_path"]

            with zf.open(zip_internal_path) as src_file:
                with open(target_path, "wb") as dst_file:
                    shutil.copyfileobj(src_file, dst_file)

        logger.info(f"Successfully downloaded and extracted {name} to {target_path}")

        if source.get("sha256"):
            if not verify_binary_hash(target_path, source["sha256"]):
                target_path.unlink()
                return False

        return True
    except Exception as e:
        logger.error(f"Failed to download binary {name}: {e}")
        return False
