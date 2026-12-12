"""
PROJECT BLACKOUT - Real Transfer Bundle Format (creation + extraction)

A "bundle" is the unit that the mobile sender packages and the desktop receiver
ingests. It replaces the previous placeholder string payload with a real,
round-trippable container so that make/extract are genuinely verifiable.

Format: a standard ZIP archive (readable by Python `zipfile` and Java
`java.util.zip`, so both the desktop and Android clients can produce/consume it):

    <bundle>.blackout   (ZIP)
    ├── manifest.json     # {schema, video_name, video_sha256, size_bytes, created_at}
    ├── metadata.json     # {title, description, tags, platform_targets, ...}
    └── video/<video_name>

Using a well-known container (ZIP) instead of a bespoke binary blob means the
integrity of every field can be checked, the video can be extracted losslessly,
and the same bundle streams over the chunked transport unchanged.
"""
import io
import json
import zipfile
import hashlib
from pathlib import Path
from datetime import datetime, timezone
from typing import Dict, Any, Optional

from desktop.src.utils.logger import logger

BUNDLE_SCHEMA_VERSION = 1
MANIFEST_NAME = "manifest.json"
METADATA_NAME = "metadata.json"
VIDEO_DIR = "video"


def compute_sha256(path: Path, chunk_size: int = 1024 * 1024) -> str:
    """Streams a file through SHA-256 without loading it fully into memory."""
    h = hashlib.sha256()
    with open(path, "rb") as f:
        for block in iter(lambda: f.read(chunk_size), b""):
            h.update(block)
    return h.hexdigest()


def compute_bytes_sha256(data: bytes) -> str:
    return hashlib.sha256(data).hexdigest()


def create_bundle(video_path: Path, metadata: Dict[str, Any], output_path: Path) -> Dict[str, Any]:
    """
    Packages a video file plus its metadata into a single .blackout ZIP bundle.
    Returns the manifest that was embedded.
    """
    video_path = Path(video_path)
    output_path = Path(output_path)
    if not video_path.exists():
        raise FileNotFoundError(f"Video file not found: {video_path}")

    video_sha = compute_sha256(video_path)
    manifest = {
        "schema": BUNDLE_SCHEMA_VERSION,
        "video_name": video_path.name,
        "video_sha256": video_sha,
        "size_bytes": video_path.stat().st_size,
        "created_at": datetime.now(timezone.utc).isoformat(),
    }

    output_path.parent.mkdir(parents=True, exist_ok=True)
    # ZIP_STORED keeps already-compressed video data intact and fast (no double compression).
    with zipfile.ZipFile(output_path, "w", compression=zipfile.ZIP_STORED) as zf:
        zf.writestr(MANIFEST_NAME, json.dumps(manifest, indent=2))
        zf.writestr(METADATA_NAME, json.dumps(metadata or {}, indent=2))
        zf.write(video_path, f"{VIDEO_DIR}/{video_path.name}")

    logger.info(f"Created transfer bundle '{output_path.name}' ({manifest['size_bytes']} bytes, sha256={video_sha[:12]}...)")
    return manifest


def is_bundle(path: Path) -> bool:
    """True if `path` is a valid BLACKOUT bundle (ZIP containing a manifest)."""
    path = Path(path)
    if not path.exists() or not zipfile.is_zipfile(path):
        return False
    try:
        with zipfile.ZipFile(path, "r") as zf:
            return MANIFEST_NAME in zf.namelist()
    except Exception:
        return False


def read_manifest(bundle_path: Path) -> Optional[Dict[str, Any]]:
    try:
        with zipfile.ZipFile(Path(bundle_path), "r") as zf:
            return json.loads(zf.read(MANIFEST_NAME).decode("utf-8"))
    except Exception as e:
        logger.warning(f"Could not read bundle manifest from {bundle_path}: {e}")
        return None


def extract_bundle(bundle_path: Path, dest_dir: Path) -> Dict[str, Any]:
    """
    Extracts the video and metadata from a bundle into `dest_dir`, verifying the
    embedded SHA-256 so a corrupted/tampered bundle is rejected loudly.

    Returns: {"video_path": Path, "metadata": dict, "manifest": dict}
    """
    bundle_path = Path(bundle_path)
    dest_dir = Path(dest_dir)
    dest_dir.mkdir(parents=True, exist_ok=True)

    if not zipfile.is_zipfile(bundle_path):
        raise ValueError(f"Not a valid bundle (not a ZIP archive): {bundle_path}")

    with zipfile.ZipFile(bundle_path, "r") as zf:
        names = zf.namelist()
        if MANIFEST_NAME not in names:
            raise ValueError(f"Bundle missing {MANIFEST_NAME}: {bundle_path}")

        manifest = json.loads(zf.read(MANIFEST_NAME).decode("utf-8"))
        metadata = {}
        if METADATA_NAME in names:
            try:
                metadata = json.loads(zf.read(METADATA_NAME).decode("utf-8"))
            except Exception as e:
                logger.warning(f"Bundle metadata unreadable, using empty metadata: {e}")

        video_name = manifest.get("video_name")
        # Guard against path traversal in the archived video entry.
        candidates = [n for n in names if n.startswith(f"{VIDEO_DIR}/") and not n.endswith("/")]
        if not candidates:
            raise ValueError(f"Bundle contains no video payload: {bundle_path}")
        video_entry = candidates[0]
        safe_name = Path(video_name or Path(video_entry).name).name
        video_out = dest_dir / safe_name

        with zf.open(video_entry) as src, open(video_out, "wb") as dst:
            while True:
                block = src.read(1024 * 1024)
                if not block:
                    break
                dst.write(block)

    expected = manifest.get("video_sha256")
    if expected:
        actual = compute_sha256(video_out)
        if actual != expected:
            video_out.unlink(missing_ok=True)
            raise ValueError(
                f"Bundle integrity check failed for {safe_name}: "
                f"expected {expected[:12]}..., got {actual[:12]}..."
            )

    logger.info(f"Extracted bundle {bundle_path.name} -> {video_out}")
    return {"video_path": video_out, "metadata": metadata, "manifest": manifest}
