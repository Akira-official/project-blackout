"""
PROJECT BLACKOUT - Chunked, Resumable, Offline-Tolerant Transfer Manager

This is the heart of the receiver. It accepts a video (optionally wrapped in a
.blackout bundle) as an ordered sequence of chunks and can survive the sender
dropping offline at any point:

  * State for every transfer is persisted in SQLite, so a half-finished transfer
    resumes from the last verified chunk even across an app crash / PC restart.
  * Chunks are validated (per-chunk SHA-256) and written at their exact offset;
    the whole-file SHA-256 is verified before the file is accepted.
  * When the final chunk lands and the hash matches, the payload is finalized
    (bundle extracted if needed) and a processing Job is enqueued — "when the PC
    gets the last part of the chunk, we are ready to go".

The logic here is deliberately transport-agnostic (no sockets), so it is unit
testable on its own and reused by the TCP transfer server.
"""
import os
import base64
import threading
from pathlib import Path
from datetime import datetime, timezone
from typing import Dict, Any, Optional

from desktop.src.utils.logger import logger
from desktop.src.utils.constants import (
    CONFIG_DIR, DOWNLOADS_DIR, JobStatus, TransferStatus,
)
from desktop.src.core.config_manager import config_manager
from desktop.src.core import torrent_bundle
from desktop.src.database.db_init import db_manager, Job
from desktop.src.utils.notifier import send_notification


class TransferManager:
    def __init__(self):
        self.transfers_dir = CONFIG_DIR / "transfers"
        self.transfers_dir.mkdir(parents=True, exist_ok=True)
        self.incoming_dir = Path(config_manager.get("paths", "incoming_folder", str(DOWNLOADS_DIR / "incoming")))
        self.incoming_dir.mkdir(parents=True, exist_ok=True)
        # Per-transfer locks so concurrent chunk writes to the same transfer serialize.
        self._locks: Dict[str, threading.Lock] = {}
        self._locks_guard = threading.Lock()

    def _lock_for(self, transfer_id: str) -> threading.Lock:
        with self._locks_guard:
            if transfer_id not in self._locks:
                self._locks[transfer_id] = threading.Lock()
            return self._locks[transfer_id]

    def _part_path(self, transfer_id: str) -> Path:
        # transfer_id is validated to be filesystem-safe by init_transfer.
        return self.transfers_dir / f"{transfer_id}.part"

    @staticmethod
    def _safe_id(transfer_id: str) -> bool:
        return bool(transfer_id) and all(c.isalnum() or c in "-_" for c in transfer_id) and len(transfer_id) <= 128

    # ------------------------------------------------------------------ init
    def init_transfer(
        self,
        device_id: str,
        transfer_id: str,
        file_name: str,
        file_size: int,
        chunk_size: int,
        total_chunks: int,
        sha256: str,
        metadata: Optional[Dict[str, Any]] = None,
    ) -> Dict[str, Any]:
        """
        Registers (or resumes) a transfer. Returns the next chunk index the sender
        should start from — 0 for a brand-new transfer, or the last verified index
        for one that was interrupted.
        """
        if not self._safe_id(transfer_id):
            return {"status": "error", "message": "Invalid transfer_id"}
        if file_size is None or file_size < 0 or chunk_size <= 0 or total_chunks <= 0:
            return {"status": "error", "message": "Invalid transfer parameters"}

        # Reject transfers larger than the configured ceiling / free disk.
        max_gb = config_manager.get("torrent", "max_file_size_gb", 10)
        if file_size > max_gb * (1024 ** 3):
            return {"status": "error", "message": f"File exceeds {max_gb}GB limit"}
        try:
            import shutil
            free = shutil.disk_usage(self.transfers_dir).free
            if file_size > free * 0.9:
                return {"status": "error", "message": "Insufficient disk space"}
        except Exception:
            pass

        part = self._part_path(transfer_id)
        existing = db_manager.get_transfer(transfer_id)

        if existing and existing["sha256"] == sha256 and existing["status"] != TransferStatus.FAILED:
            # Resume: trust the DB's verified-chunk count, and align the .part file
            # to exactly that many chunks (drop any half-written tail).
            received = int(existing["received_chunks"] or 0)
            received = min(received, total_chunks)
            offset = received * chunk_size
            if part.exists():
                cur = part.stat().st_size
                if cur > offset:
                    with open(part, "r+b") as f:
                        f.truncate(offset)
                elif cur < offset:
                    # File shorter than DB claims — cannot trust; restart cleanly.
                    received = 0
                    part.unlink(missing_ok=True)
            else:
                received = 0
            db_manager.update_transfer_progress(transfer_id, received, TransferStatus.RECEIVING)
            logger.info(f"Resuming transfer {transfer_id} from chunk {received}/{total_chunks}")
            return {"status": "ready", "resume_from": received, "received_chunks": received}

        # Fresh transfer (or hash changed / previously failed) — start clean.
        part.unlink(missing_ok=True)
        record = {
            "transfer_id": transfer_id,
            "device_id": device_id,
            "file_name": os.path.basename(file_name or f"{transfer_id}.bin"),
            "file_size": file_size,
            "chunk_size": chunk_size,
            "total_chunks": total_chunks,
            "sha256": sha256,
            "received_chunks": 0,
            "status": TransferStatus.QUEUED,
            "metadata": metadata or {},
            "part_path": str(part),
            "created_at": datetime.now(timezone.utc).isoformat(),
        }
        db_manager.create_transfer(record)
        logger.info(f"Initialized new transfer {transfer_id}: '{record['file_name']}' "
                    f"({file_size} bytes, {total_chunks} chunks)")
        return {"status": "ready", "resume_from": 0, "received_chunks": 0}

    # ----------------------------------------------------------------- chunk
    def write_chunk(self, transfer_id: str, index: int, data: bytes, chunk_sha256: Optional[str] = None) -> Dict[str, Any]:
        """
        Writes one in-order chunk. Idempotent for already-seen chunks; requests a
        resend if the sender skips ahead. Returns the next expected index.
        """
        lock = self._lock_for(transfer_id)
        with lock:
            t = db_manager.get_transfer(transfer_id)
            if not t:
                return {"status": "error", "message": "Unknown transfer_id"}
            if t["status"] == TransferStatus.RECEIVED:
                return {"status": "ack", "next": t["total_chunks"], "complete": True}

            received = int(t["received_chunks"] or 0)
            total = int(t["total_chunks"])
            chunk_size = int(t["chunk_size"])

            if index < received:
                # Duplicate/replay of an already-verified chunk — safely ignore.
                return {"status": "ack", "next": received, "duplicate": True}
            if index > received:
                # Sender jumped ahead; tell it exactly where to continue from.
                return {"status": "resend", "expected": received}

            # index == received: the chunk we want.
            if chunk_sha256:
                actual = torrent_bundle.compute_bytes_sha256(data)
                if actual != chunk_sha256:
                    logger.warning(f"Transfer {transfer_id} chunk {index} hash mismatch; requesting resend")
                    return {"status": "resend", "expected": received}

            part = Path(t["part_path"])
            offset = index * chunk_size
            part.parent.mkdir(parents=True, exist_ok=True)
            # Open for read+write without truncating; create if missing.
            mode = "r+b" if part.exists() else "w+b"
            with open(part, mode) as f:
                f.seek(offset)
                f.write(data)
                f.flush()
                os.fsync(f.fileno())

            received += 1
            # Status stays RECEIVING until complete_transfer() verifies the whole
            # file; only then does it become RECEIVED (verified + job enqueued).
            db_manager.update_transfer_progress(transfer_id, received, TransferStatus.RECEIVING)

            return {
                "status": "ack",
                "next": received,
                "complete": received >= total,
                "progress": round(received / total * 100, 2),
            }

    # -------------------------------------------------------------- complete
    def complete_transfer(self, transfer_id: str) -> Dict[str, Any]:
        """
        Verifies the fully-assembled file against the declared SHA-256, finalizes
        the payload (extracting a bundle if present) and enqueues a processing Job.
        """
        lock = self._lock_for(transfer_id)
        with lock:
            t = db_manager.get_transfer(transfer_id)
            if not t:
                return {"status": "error", "message": "Unknown transfer_id"}

            received = int(t["received_chunks"] or 0)
            total = int(t["total_chunks"])
            if received < total:
                return {"status": "error", "message": "Transfer incomplete", "resume_from": received}

            part = Path(t["part_path"])
            if not part.exists():
                db_manager.set_transfer_status(transfer_id, TransferStatus.FAILED)
                return {"status": "error", "message": "Partial file missing", "resume_from": 0}

            # Size + whole-file integrity check.
            if t["file_size"] is not None and part.stat().st_size != t["file_size"]:
                db_manager.set_transfer_status(transfer_id, TransferStatus.FAILED)
                return {"status": "error", "message": "Size mismatch", "resume_from": 0}

            actual_sha = torrent_bundle.compute_sha256(part)
            if t["sha256"] and actual_sha != t["sha256"]:
                logger.error(f"Transfer {transfer_id} failed whole-file integrity check")
                db_manager.set_transfer_status(transfer_id, TransferStatus.FAILED)
                part.unlink(missing_ok=True)
                return {"status": "error", "message": "Integrity check failed — restart transfer", "resume_from": 0}

            # Finalize into the incoming folder (extract bundle if it is one).
            try:
                video_path, metadata = self._finalize_payload(t, part)
            except Exception as e:
                logger.error(f"Failed to finalize transfer {transfer_id}: {e}")
                db_manager.set_transfer_status(transfer_id, TransferStatus.FAILED)
                return {"status": "error", "message": f"Finalization failed: {e}"}

            job_id = self._enqueue_job(video_path, metadata, t)
            db_manager.set_transfer_status(transfer_id, TransferStatus.RECEIVED)
            part.unlink(missing_ok=True)

            logger.info(f"Transfer {transfer_id} complete and verified -> job {job_id}")
            send_notification("Transfer Complete", f"'{metadata.get('title', video_path.name)}' received and queued for publishing.")
            return {"status": "completed", "job_id": job_id, "video_path": str(video_path)}

    def _finalize_payload(self, t: Dict[str, Any], part: Path):
        """Move/extract the verified file into incoming/ and return (video_path, metadata)."""
        metadata = dict(t.get("metadata") or {})
        if torrent_bundle.is_bundle(part):
            result = torrent_bundle.extract_bundle(part, self.incoming_dir)
            video_path = result["video_path"]
            # Bundle metadata takes precedence, fall back to transfer metadata.
            merged = dict(metadata)
            merged.update(result.get("metadata") or {})
            metadata = merged
        else:
            dest = self.incoming_dir / os.path.basename(t["file_name"])
            if part.resolve() != dest.resolve():
                import shutil
                shutil.move(str(part), str(dest))
            video_path = dest

        # Write a sidecar metadata file so the DownloadWatcher path also finds it.
        try:
            import json
            sidecar = video_path.parent / f"{video_path.stem}_metadata.json"
            with open(sidecar, "w", encoding="utf-8") as f:
                json.dump(metadata, f, indent=2)
        except Exception as e:
            logger.debug(f"Could not write sidecar metadata: {e}")
        return video_path, metadata

    def _enqueue_job(self, video_path: Path, metadata: Dict[str, Any], t: Dict[str, Any]) -> str:
        import uuid
        job_id = str(uuid.uuid4())[:8]
        # Avoid a duplicate job if the watcher already created one for this file.
        for existing in db_manager.get_all_jobs():
            if existing.raw_file_path == str(video_path):
                return existing.id
        now = datetime.now(timezone.utc).isoformat()
        job = Job(
            id=job_id,
            torrent_hash=t["transfer_id"],
            title=metadata.get("title") or video_path.stem,
            description=metadata.get("description", "Received via PROJECT BLACKOUT"),
            tags=metadata.get("tags", ["blackout", "video"]),
            raw_file_path=str(video_path),
            processed_file_path=None,
            thumbnail_path=None,
            status=JobStatus.PENDING_PROCESSING,
            platform_targets=metadata.get("platform_targets", ["youtube", "instagram"]),
            youtube_status="pending",
            youtube_url=None,
            instagram_status="pending",
            instagram_url=None,
            created_at=now,
            updated_at=now,
        )
        db_manager.create_job(job)
        return job_id

    # --------------------------------------------------------------- helpers
    def get_status(self, transfer_id: str) -> Dict[str, Any]:
        t = db_manager.get_transfer(transfer_id)
        if not t:
            return {"status": "unknown"}
        received = int(t["received_chunks"] or 0)
        total = int(t["total_chunks"] or 1)
        return {
            "status": t["status"],
            "received_chunks": received,
            "total_chunks": total,
            "resume_from": received,
            "progress": round(received / total * 100, 2),
        }

    def decode_chunk(self, data_b64: str) -> bytes:
        return base64.b64decode(data_b64)

    def mark_stalled_waiting(self, stall_seconds: int):
        """Sweep in-flight transfers with no recent activity and flag them as
        'waiting_network' so the UI can show 'Waiting for internet...'."""
        from datetime import timedelta
        cutoff = datetime.now(timezone.utc) - timedelta(seconds=stall_seconds)
        for t in db_manager.get_all_transfers():
            if t["status"] != TransferStatus.RECEIVING:
                continue
            try:
                updated = datetime.fromisoformat(t["updated_at"])
                if updated.tzinfo is None:
                    updated = updated.replace(tzinfo=timezone.utc)
            except Exception:
                continue
            if updated < cutoff:
                db_manager.set_transfer_status(t["transfer_id"], TransferStatus.WAITING_NETWORK)
                logger.info(f"Transfer {t['transfer_id']} stalled — marked waiting_network")


transfer_manager = TransferManager()
