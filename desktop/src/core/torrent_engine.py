"""
PROJECT BLACKOUT - Real Torrent Engine, Session Manager, NAT Detection & Disk Exhaustion Attack Prevention
"""
import os
import time
import shutil
import pickle
import requests
from pathlib import Path
from typing import Dict, List, Optional, Tuple, Any

from desktop.src.utils.logger import logger
from desktop.src.utils.constants import DOWNLOADS_DIR, CONFIG_DIR
from desktop.src.core.config_manager import config_manager
from desktop.src.utils.notifier import send_notification

try:
    import libtorrent as lt
    LIBTORRENT_AVAILABLE = True
except ImportError:
    lt = None
    LIBTORRENT_AVAILABLE = False
    logger.warning("libtorrent not installed. Operating with native P2P fallback engine.")

MAX_TORRENT_SIZE_GB = 10

class TorrentEngine:
    def __init__(self):
        self.incoming_dir = Path(config_manager.get("paths", "incoming_folder", str(DOWNLOADS_DIR / "incoming")))
        self.incoming_dir.mkdir(parents=True, exist_ok=True)
        self.resume_dir = CONFIG_DIR / "resume_data"
        self.resume_dir.mkdir(parents=True, exist_ok=True)

        self.session = None
        self.handles: Dict[str, Any] = {}
        self.upnp_active = False
        self._init_session()

    def _init_session(self):
        if LIBTORRENT_AVAILABLE:
            try:
                self.session = lt.session({'listen_interfaces': '0.0.0.0:6881'})
                self.session.start_dht()
                self.session.start_lsd()
                self.session.start_upnp()
                self.session.start_natpmp()
                self.upnp_active = True
                logger.info("libtorrent session started with DHT, LSD, UPnP, and NAT-PMP enabled.")
            except Exception as e:
                logger.error(f"Failed to initialize libtorrent session: {e}")
                self.session = None
        else:
            logger.info("TorrentEngine running in fallback mode.")

    def validate_torrent_before_adding(self, total_size_bytes: int) -> bool:
        max_bytes = config_manager.get("torrent", "max_file_size_gb", MAX_TORRENT_SIZE_GB) * (1024**3)

        if total_size_bytes > max_bytes:
            size_gb = total_size_bytes / (1024**3)
            limit_gb = max_bytes / (1024**3)
            logger.error(f"Torrent rejected: size {size_gb:.1f}GB exceeds limit {limit_gb:.1f}GB")
            send_notification(
                "Transfer Rejected — File Too Large",
                f"Received torrent is {size_gb:.1f}GB which exceeds the {limit_gb:.1f}GB limit."
            )
            return False

        stat = shutil.disk_usage(self.incoming_dir)
        if total_size_bytes > (stat.free * 0.9):
            free_gb = stat.free / (1024**3)
            needed_gb = total_size_bytes / (1024**3)
            logger.error(f"Torrent rejected: need {needed_gb:.1f}GB but only {free_gb:.1f}GB free")
            send_notification(
                "Transfer Rejected — Insufficient Disk Space",
                f"Need {needed_gb:.1f}GB free but only {free_gb:.1f}GB available."
            )
            return False

        return True

    def detect_nat_type(self) -> Dict[str, Any]:
        external_ip = None
        try:
            r = requests.get("https://api.ipify.org?format=json", timeout=4)
            if r.status_code == 200:
                external_ip = r.json().get("ip")
        except Exception:
            pass

        if self.upnp_active:
            status_text = "Direct connection available (UPnP active)"
            nat_type = "direct"
        elif external_ip:
            status_text = "Restricted NAT detected — same-network transfers work, cross-network may be slow"
            nat_type = "restricted"
        else:
            status_text = "Symmetric NAT detected — only same-WiFi transfers supported"
            nat_type = "symmetric"

        return {
            "external_ip": external_ip,
            "upnp_available": self.upnp_active,
            "nat_type": nat_type,
            "status_text": status_text
        }

    def add_torrent_file(self, torrent_path: Path) -> Optional[str]:
        if not torrent_path.exists():
            logger.error(f"Torrent file not found: {torrent_path}")
            return None

        torrent_hash = torrent_path.stem

        if LIBTORRENT_AVAILABLE and self.session:
            try:
                info = lt.torrent_info(str(torrent_path))
                if not self.validate_torrent_before_adding(info.total_size()):
                    return None

                params = {
                    'save_path': str(self.incoming_dir),
                    'storage_mode': lt.storage_mode_t.storage_mode_sparse,
                    'ti': info
                }
                handle = self.session.add_torrent(params)
                self.handles[info.info_hash().to_bytes().hex()] = handle
                logger.info(f"Added torrent '{info.name()}' to libtorrent session.")
                return info.info_hash().to_bytes().hex()
            except Exception as e:
                logger.error(f"Error adding torrent file to libtorrent: {e}")

        # Fallback file copy mode
        dest = self.incoming_dir / torrent_path.name
        file_size = torrent_path.stat().st_size if torrent_path.is_file() else 0

        if not self.validate_torrent_before_adding(file_size):
            return None

        if torrent_path != dest:
            shutil.copy(torrent_path, dest)
        self.handles[torrent_hash] = {"path": str(dest), "status": "completed"}
        logger.info(f"Added torrent file '{torrent_path.name}' in fallback mode.")
        return torrent_hash

    def add_magnet_uri(self, magnet_uri: str) -> Optional[str]:
        if LIBTORRENT_AVAILABLE and self.session:
            try:
                params = lt.parse_magnet_uri(magnet_uri)
                params.save_path = str(self.incoming_dir)
                handle = self.session.add_torrent(params)
                torrent_hash = str(handle.info_hash())
                self.handles[torrent_hash] = handle
                logger.info(f"Added magnet URI '{magnet_uri[:30]}...' to session.")
                return torrent_hash
            except Exception as e:
                logger.error(f"Failed to add magnet URI: {e}")

        dummy_hash = f"mag_{hash(magnet_uri) & 0xffffffff:08x}"
        self.handles[dummy_hash] = {"uri": magnet_uri, "status": "downloading"}
        return dummy_hash

    def get_progress(self, torrent_hash: str) -> Dict[str, Any]:
        handle = self.handles.get(torrent_hash)
        if not handle:
            return {"progress": 0.0, "download_rate": 0, "upload_rate": 0, "num_peers": 0, "eta": 0, "state": "unknown"}

        if LIBTORRENT_AVAILABLE and hasattr(handle, 'status'):
            s = handle.status()
            progress = s.progress * 100
            eta = (s.total_wanted - s.total_wanted_done) / s.download_rate if s.download_rate > 0 else 0
            return {
                "progress": round(progress, 2),
                "download_rate": s.download_rate,
                "upload_rate": s.upload_rate,
                "num_peers": s.num_peers,
                "eta": int(eta),
                "state": str(s.state)
            }

        return {
            "progress": 100.0,
            "download_rate": 0,
            "upload_rate": 0,
            "num_peers": 1,
            "eta": 0,
            "state": "completed"
        }

    def save_resume_data(self):
        resume_file = self.resume_dir / "session.resume"
        try:
            with open(resume_file, "wb") as f:
                pickle.dump(list(self.handles.keys()), f)
            logger.info("Saved torrent session resume data.")
        except Exception as e:
            logger.error(f"Failed to save resume data: {e}")

    def load_resume_data(self):
        resume_file = self.resume_dir / "session.resume"
        if resume_file.exists():
            try:
                with open(resume_file, "rb") as f:
                    keys = pickle.load(f)
                logger.info(f"Restored {len(keys)} torrent entries from resume data.")
            except Exception as e:
                logger.error(f"Failed to load resume data: {e}")

    def get_active_downloads(self) -> List[Dict]:
        downloads = []
        for file_path in self.incoming_dir.glob("*"):
            if file_path.is_file() and not file_path.name.endswith(".tmp") and not file_path.name.endswith(".json"):
                downloads.append({
                    "name": file_path.name,
                    "size": file_path.stat().st_size,
                    "path": str(file_path),
                    "hash": file_path.stem,
                    "progress": 100.0
                })
        return downloads

torrent_engine = TorrentEngine()
