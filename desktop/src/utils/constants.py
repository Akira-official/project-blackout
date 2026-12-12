"""
PROJECT BLACKOUT - System Constants & Enum Definitions
"""
import os
from pathlib import Path

APP_NAME = "PROJECT BLACKOUT"
APP_CODENAME = "BLACKOUT-RECEIVER"
APP_VERSION = "1.0.0"
ORGANIZATION = "VYOMA GROUP"

# Base Directory Resolution
DESKTOP_DIR = Path(__file__).resolve().parent.parent.parent
CONFIG_DIR = DESKTOP_DIR / "config"
LOGS_DIR = DESKTOP_DIR / "logs"
DOWNLOADS_DIR = DESKTOP_DIR / "downloads"
CREDENTIALS_DIR = DESKTOP_DIR / "credentials"
ASSETS_DIR = DESKTOP_DIR / "assets"
DATABASE_PATH = DESKTOP_DIR / "blackout.db"

# Ensure runtime directories exist
for folder in [CONFIG_DIR, LOGS_DIR, DOWNLOADS_DIR, CREDENTIALS_DIR, ASSETS_DIR,
               DOWNLOADS_DIR / "incoming", DOWNLOADS_DIR / "processed",
               DOWNLOADS_DIR / "archive", DOWNLOADS_DIR / "failed"]:
    folder.mkdir(parents=True, exist_ok=True)

DEFAULT_CONFIG_PATH = CONFIG_DIR / "config.default.json"
USER_CONFIG_PATH = CONFIG_DIR / "config.json"
LOG_FILE_PATH = LOGS_DIR / "blackout.log"
LOG_FILE = LOG_FILE_PATH

# Status Enums
class JobStatus:
    DOWNLOADING = "downloading"
    PENDING_PROCESSING = "pending_processing"
    PROCESSING = "processing"
    PENDING_PUBLISH = "pending_publish"
    PUBLISHING = "publishing"
    COMPLETED = "completed"
    FAILED = "failed"

class PlatformTarget:
    YOUTUBE = "youtube"
    INSTAGRAM = "instagram"

class TransferStatus:
    QUEUED = "queued"                     # accepted, no chunks yet
    RECEIVING = "receiving"               # chunks actively arriving
    WAITING_NETWORK = "waiting_network"   # stalled — sender offline / no internet
    RECEIVED = "received"                 # all chunks in, hash verified, job enqueued
    FAILED = "failed"                     # integrity failure / unrecoverable

# Chunked transfer defaults
DEFAULT_CHUNK_SIZE = 512 * 1024          # 512 KB per chunk
TRANSFER_STALL_SECONDS = 20              # no activity beyond this => waiting_network
