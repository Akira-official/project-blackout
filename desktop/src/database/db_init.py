"""
PROJECT BLACKOUT - SQLite Database Initialization & Data Access Layer (WAL Mode & Performance Indexed)
"""
import sqlite3
import json
import shutil
from contextlib import contextmanager
from typing import List, Optional, Dict, Any
from datetime import datetime, timezone

from desktop.src.utils.constants import DATABASE_PATH, DESKTOP_DIR, CREDENTIALS_DIR
from desktop.src.utils.logger import logger
from desktop.src.database.models import Job, PairedDevice

class DatabaseManager:
    def __init__(self, db_path=DATABASE_PATH):
        self.db_path = str(db_path)
        self.init_db()

    @contextmanager
    def get_connection(self):
        """Yields a configured connection and guarantees it is closed afterward.

        Writes commit explicitly inside each method; this wrapper's job is purely
        to prevent the connection-handle leak that unclosed `with conn:` caused.
        """
        conn = sqlite3.connect(self.db_path)
        conn.row_factory = sqlite3.Row
        # WAL mode & performance pragmas.
        conn.execute("PRAGMA journal_mode=WAL")
        conn.execute("PRAGMA synchronous=NORMAL")
        conn.execute("PRAGMA cache_size=10000")
        conn.execute("PRAGMA foreign_keys=ON")
        try:
            yield conn
        finally:
            conn.close()

    def init_db(self):
        with self.get_connection() as conn:
            cursor = conn.cursor()

            # Schema version tracking
            cursor.execute("""
                CREATE TABLE IF NOT EXISTS schema_version (
                    version INTEGER PRIMARY KEY,
                    applied_at TEXT NOT NULL
                )
            """)
            cursor.execute("INSERT OR IGNORE INTO schema_version VALUES (1, ?)", (datetime.now(timezone.utc).isoformat(),))

            # Jobs Table
            cursor.execute("""
                CREATE TABLE IF NOT EXISTS jobs (
                    id TEXT PRIMARY KEY,
                    torrent_hash TEXT,
                    title TEXT,
                    description TEXT,
                    tags TEXT,
                    raw_file_path TEXT,
                    processed_file_path TEXT,
                    thumbnail_path TEXT,
                    status TEXT,
                    platform_targets TEXT,
                    youtube_status TEXT,
                    youtube_url TEXT,
                    instagram_status TEXT,
                    instagram_url TEXT,
                    created_at TEXT,
                    updated_at TEXT,
                    error_message TEXT
                )
            """)

            # SQL Performance Indexes
            cursor.execute("CREATE INDEX IF NOT EXISTS idx_jobs_status ON jobs(status)")
            cursor.execute("CREATE INDEX IF NOT EXISTS idx_jobs_created_at ON jobs(created_at DESC)")
            cursor.execute("CREATE INDEX IF NOT EXISTS idx_jobs_torrent_hash ON jobs(torrent_hash)")

            # Paired Devices Table
            cursor.execute("""
                CREATE TABLE IF NOT EXISTS paired_devices (
                    device_id TEXT PRIMARY KEY,
                    device_name TEXT,
                    secret_hash TEXT,
                    ip_address TEXT,
                    paired_at TEXT
                )
            """)

            # FIX 5: Pending Pairing QR Single-Use & Expiry Table
            cursor.execute("""
                CREATE TABLE IF NOT EXISTS pending_pairings (
                    secret TEXT PRIMARY KEY,
                    pin TEXT,
                    expires_at TEXT,
                    used INTEGER DEFAULT 0
                )
            """)

            # Chunked Transfer Queue Table — survives crashes/restarts so a
            # partially-received transfer can resume from the last good chunk.
            cursor.execute("""
                CREATE TABLE IF NOT EXISTS transfers (
                    transfer_id TEXT PRIMARY KEY,
                    device_id TEXT,
                    file_name TEXT,
                    file_size INTEGER,
                    chunk_size INTEGER,
                    total_chunks INTEGER,
                    sha256 TEXT,
                    received_chunks INTEGER DEFAULT 0,
                    status TEXT,
                    metadata TEXT,
                    part_path TEXT,
                    created_at TEXT,
                    updated_at TEXT
                )
            """)
            cursor.execute("CREATE INDEX IF NOT EXISTS idx_transfers_status ON transfers(status)")

            # Migration: shared symmetric key per paired device (for transfer HMAC auth).
            existing_cols = {r["name"] for r in cursor.execute("PRAGMA table_info(paired_devices)").fetchall()}
            if "shared_key" not in existing_cols:
                cursor.execute("ALTER TABLE paired_devices ADD COLUMN shared_key TEXT")

            conn.commit()

    def has_completed_setup(self) -> bool:
        paired_devices = self.get_paired_devices()
        if not paired_devices:
            return False

        yt_secret = CREDENTIALS_DIR / "youtube_client_secret.json"
        ig_keys = CREDENTIALS_DIR / "instagram_keys.json"
        if not (yt_secret.exists() or ig_keys.exists()):
            return False

        bundled_ffmpeg = DESKTOP_DIR / "bin" / "ffmpeg.exe"
        if not (bundled_ffmpeg.exists() or shutil.which("ffmpeg")):
            return False

        return True

    # --- PENDING PAIRING METHODS (FIX 5) ---

    def store_pending_pairing(self, secret: str, pin: str, expires_at: datetime):
        with self.get_connection() as conn:
            cursor = conn.cursor()
            cursor.execute("""
                INSERT OR REPLACE INTO pending_pairings (secret, pin, expires_at, used)
                VALUES (?, ?, ?, 0)
            """, (secret, pin, expires_at.isoformat()))
            conn.commit()

    def get_pending_pairing(self, secret: str) -> Optional[Dict[str, Any]]:
        with self.get_connection() as conn:
            cursor = conn.cursor()
            cursor.execute("SELECT * FROM pending_pairings WHERE secret = ?", (secret,))
            row = cursor.fetchone()
            if row:
                return {
                    "secret": row["secret"],
                    "pin": row["pin"],
                    "expires_at": row["expires_at"],
                    "used": bool(row["used"])
                }
            return None

    def mark_pairing_used(self, secret: str):
        with self.get_connection() as conn:
            cursor = conn.cursor()
            cursor.execute("UPDATE pending_pairings SET used = 1 WHERE secret = ?", (secret,))
            conn.commit()

    # --- JOB METHODS ---

    def create_job(self, job: Job) -> bool:
        with self.get_connection() as conn:
            cursor = conn.cursor()
            cursor.execute("""
                INSERT INTO jobs (
                    id, torrent_hash, title, description, tags, raw_file_path,
                    processed_file_path, thumbnail_path, status, platform_targets,
                    youtube_status, youtube_url, instagram_status, instagram_url,
                    created_at, updated_at, error_message
                ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
            """, (
                job.id, job.torrent_hash, job.title, job.description,
                job.tags_json(), job.raw_file_path, job.processed_file_path,
                job.thumbnail_path, job.status, job.targets_json(),
                job.youtube_status, job.youtube_url, job.instagram_status,
                job.instagram_url, job.created_at, job.updated_at, job.error_message
            ))
            conn.commit()
            return True

    def update_job_status(self, job_id: str, status: str, error_message: Optional[str] = None):
        now = datetime.now(timezone.utc).isoformat()
        with self.get_connection() as conn:
            cursor = conn.cursor()
            cursor.execute("""
                UPDATE jobs SET status = ?, error_message = ?, updated_at = ? WHERE id = ?
            """, (status, error_message, now, job_id))
            conn.commit()

    def update_job_processed_files(self, job_id: str, processed_path: str, thumbnail_path: str):
        now = datetime.now(timezone.utc).isoformat()
        with self.get_connection() as conn:
            cursor = conn.cursor()
            cursor.execute("""
                UPDATE jobs SET processed_file_path = ?, thumbnail_path = ?, updated_at = ? WHERE id = ?
            """, (processed_path, thumbnail_path, now, job_id))
            conn.commit()

    def update_publish_status(self, job_id: str, platform: str, status: str, url: Optional[str] = None):
        now = datetime.now(timezone.utc).isoformat()
        with self.get_connection() as conn:
            cursor = conn.cursor()
            if platform == "youtube":
                cursor.execute("""
                    UPDATE jobs SET youtube_status = ?, youtube_url = ?, updated_at = ? WHERE id = ?
                """, (status, url, now, job_id))
            elif platform == "instagram":
                cursor.execute("""
                    UPDATE jobs SET instagram_status = ?, instagram_url = ?, updated_at = ? WHERE id = ?
                """, (status, url, now, job_id))
            conn.commit()

    def get_job(self, job_id: str) -> Optional[Job]:
        with self.get_connection() as conn:
            cursor = conn.cursor()
            cursor.execute("SELECT * FROM jobs WHERE id = ?", (job_id,))
            row = cursor.fetchone()
            if row:
                return self._row_to_job(row)
            return None

    def get_all_jobs(self) -> List[Job]:
        with self.get_connection() as conn:
            cursor = conn.cursor()
            cursor.execute("SELECT * FROM jobs ORDER BY created_at DESC")
            rows = cursor.fetchall()
            return [self._row_to_job(r) for r in rows]

    def _row_to_job(self, row: sqlite3.Row) -> Job:
        return Job(
            id=row["id"],
            torrent_hash=row["torrent_hash"],
            title=row["title"],
            description=row["description"],
            tags=json.loads(row["tags"]) if row["tags"] else [],
            raw_file_path=row["raw_file_path"],
            processed_file_path=row["processed_file_path"],
            thumbnail_path=row["thumbnail_path"],
            status=row["status"],
            platform_targets=json.loads(row["platform_targets"]) if row["platform_targets"] else [],
            youtube_status=row["youtube_status"],
            youtube_url=row["youtube_url"],
            instagram_status=row["instagram_status"],
            instagram_url=row["instagram_url"],
            created_at=row["created_at"],
            updated_at=row["updated_at"],
            error_message=row["error_message"]
        )

    # --- PAIRED DEVICE METHODS ---

    def add_paired_device(self, device: PairedDevice, shared_key: Optional[str] = None):
        with self.get_connection() as conn:
            cursor = conn.cursor()
            cursor.execute("""
                INSERT OR REPLACE INTO paired_devices (device_id, device_name, secret_hash, ip_address, paired_at, shared_key)
                VALUES (?, ?, ?, ?, ?, ?)
            """, (device.device_id, device.device_name, device.secret_hash, device.ip_address, device.paired_at, shared_key))
            conn.commit()

    def get_paired_devices(self) -> List[PairedDevice]:
        with self.get_connection() as conn:
            cursor = conn.cursor()
            cursor.execute("SELECT * FROM paired_devices")
            rows = cursor.fetchall()
            return [PairedDevice(
                device_id=r["device_id"],
                device_name=r["device_name"],
                secret_hash=r["secret_hash"],
                ip_address=r["ip_address"],
                paired_at=r["paired_at"]
            ) for r in rows]

    def get_device_shared_key(self, device_id: str) -> Optional[str]:
        with self.get_connection() as conn:
            cursor = conn.cursor()
            cursor.execute("SELECT shared_key FROM paired_devices WHERE device_id = ?", (device_id,))
            row = cursor.fetchone()
            return row["shared_key"] if row else None

    def remove_paired_device(self, device_id: str):
        with self.get_connection() as conn:
            cursor = conn.cursor()
            cursor.execute("DELETE FROM paired_devices WHERE device_id = ?", (device_id,))
            conn.commit()

    # --- CHUNKED TRANSFER QUEUE METHODS ---

    def create_transfer(self, transfer: Dict[str, Any]):
        now = datetime.now(timezone.utc).isoformat()
        with self.get_connection() as conn:
            conn.execute("""
                INSERT OR REPLACE INTO transfers (
                    transfer_id, device_id, file_name, file_size, chunk_size,
                    total_chunks, sha256, received_chunks, status, metadata,
                    part_path, created_at, updated_at
                ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
            """, (
                transfer["transfer_id"], transfer.get("device_id"), transfer.get("file_name"),
                transfer.get("file_size"), transfer.get("chunk_size"), transfer.get("total_chunks"),
                transfer.get("sha256"), transfer.get("received_chunks", 0), transfer.get("status", "queued"),
                json.dumps(transfer.get("metadata", {})), transfer.get("part_path"),
                transfer.get("created_at", now), now,
            ))
            conn.commit()

    def get_transfer(self, transfer_id: str) -> Optional[Dict[str, Any]]:
        with self.get_connection() as conn:
            cursor = conn.cursor()
            cursor.execute("SELECT * FROM transfers WHERE transfer_id = ?", (transfer_id,))
            row = cursor.fetchone()
            return self._row_to_transfer(row) if row else None

    def get_all_transfers(self) -> List[Dict[str, Any]]:
        with self.get_connection() as conn:
            cursor = conn.cursor()
            cursor.execute("SELECT * FROM transfers ORDER BY created_at DESC")
            return [self._row_to_transfer(r) for r in cursor.fetchall()]

    def _row_to_transfer(self, row: sqlite3.Row) -> Dict[str, Any]:
        try:
            metadata = json.loads(row["metadata"]) if row["metadata"] else {}
        except Exception:
            metadata = {}
        return {
            "transfer_id": row["transfer_id"],
            "device_id": row["device_id"],
            "file_name": row["file_name"],
            "file_size": row["file_size"],
            "chunk_size": row["chunk_size"],
            "total_chunks": row["total_chunks"],
            "sha256": row["sha256"],
            "received_chunks": row["received_chunks"],
            "status": row["status"],
            "metadata": metadata,
            "part_path": row["part_path"],
            "created_at": row["created_at"],
            "updated_at": row["updated_at"],
        }

    def update_transfer_progress(self, transfer_id: str, received_chunks: int, status: str):
        now = datetime.now(timezone.utc).isoformat()
        with self.get_connection() as conn:
            conn.execute(
                "UPDATE transfers SET received_chunks = ?, status = ?, updated_at = ? WHERE transfer_id = ?",
                (received_chunks, status, now, transfer_id),
            )
            conn.commit()

    def set_transfer_status(self, transfer_id: str, status: str):
        now = datetime.now(timezone.utc).isoformat()
        with self.get_connection() as conn:
            conn.execute(
                "UPDATE transfers SET status = ?, updated_at = ? WHERE transfer_id = ?",
                (status, now, transfer_id),
            )
            conn.commit()

    def delete_transfer(self, transfer_id: str):
        with self.get_connection() as conn:
            conn.execute("DELETE FROM transfers WHERE transfer_id = ?", (transfer_id,))
            conn.commit()

db_manager = DatabaseManager()
