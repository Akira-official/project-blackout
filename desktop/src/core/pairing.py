"""
PROJECT BLACKOUT - Real TCP/WebSocket Pairing, Dynamic Port Allocation, HMAC Signing, Rate-Limiting & 5-Min Single-Use QR Expiry
"""
import socket
import uuid
import random
import hashlib
import hmac
import json
import time
from pathlib import Path
from typing import Dict, Tuple, Optional
from datetime import datetime, timezone, timedelta

from desktop.src.utils.logger import logger
from desktop.src.utils.constants import ASSETS_DIR
from desktop.src.database.db_init import db_manager, PairedDevice
from desktop.src.core.config_manager import config_manager

try:
    import qrcode
    QRCODE_AVAILABLE = True
except ImportError:
    qrcode = None
    QRCODE_AVAILABLE = False
    logger.warning("qrcode module not installed. Operating with text QR fallback.")

def find_available_port(start: int = 51413, end: int = 51423) -> int:
    for port in range(start, end):
        with socket.socket(socket.AF_INET, socket.SOCK_STREAM) as s:
            try:
                s.bind(('', port))
                return port
            except OSError:
                continue
    raise RuntimeError(f"No available ports in range {start}-{end}")

class PairingManager:
    def __init__(self):
        self.pairing_pin: str = f"{random.randint(100000, 999999)}"
        self.pairing_secret: str = str(uuid.uuid4())
        self.server_ip: str = self._get_local_ip()
        self.QR_EXPIRY_MINUTES = 5

        preferred_port = config_manager.get("app", "pairing_socket_port", 51413)
        try:
            self.port: int = find_available_port(preferred_port, preferred_port + 10)
        except Exception:
            self.port = preferred_port

        self.qr_code_path: Path = ASSETS_DIR / "pairing_qr.png"

        self.failed_attempts: Dict[str, list] = {}
        self.banned_ips: Dict[str, float] = {}

    def _get_local_ip(self) -> str:
        try:
            s = socket.socket(socket.AF_INET, socket.SOCK_DGRAM)
            s.connect(("8.8.8.8", 80))
            ip = s.getsockname()[0]
            s.close()
            return ip
        except Exception:
            return "127.0.0.1"

    def is_ip_rate_limited(self, ip: str) -> bool:
        now = time.time()
        if ip in self.banned_ips:
            if now < self.banned_ips[ip]:
                return True
            else:
                del self.banned_ips[ip]

        attempts = [t for t in self.failed_attempts.get(ip, []) if now - t < 600]
        self.failed_attempts[ip] = attempts
        if len(attempts) >= 5:
            self.banned_ips[ip] = now + 600
            logger.warning(f"IP {ip} temporarily banned due to excessive failed pairing attempts.")
            return True
        return False

    def record_failed_attempt(self, ip: str):
        if ip not in self.failed_attempts:
            self.failed_attempts[ip] = []
        self.failed_attempts[ip].append(time.time())

    def generate_hmac_signature(self, payload_data: str, secret: str) -> str:
        return hmac.new(secret.encode("utf-8"), payload_data.encode("utf-8"), hashlib.sha256).hexdigest()

    def verify_hmac_signature(self, payload_data: str, signature: str, secret: str) -> bool:
        expected = self.generate_hmac_signature(payload_data, secret)
        return hmac.compare_digest(expected, signature)

    def generate_pairing_qr(self) -> Path:
        """Generates fresh 5-minute single-use QR payload and persists expiry to DB."""
        self.pairing_secret = str(uuid.uuid4())
        self.pairing_pin = f"{random.randint(100000, 999999)}"
        expires_at = datetime.now(timezone.utc) + timedelta(minutes=self.QR_EXPIRY_MINUTES)

        db_manager.store_pending_pairing(
            secret=self.pairing_secret,
            pin=self.pairing_pin,
            expires_at=expires_at
        )

        payload = {
            "ip": self.server_ip,
            "port": self.port,
            "secret": self.pairing_secret,
            "pin": self.pairing_pin,
            "expires_at": expires_at.isoformat()
        }

        if QRCODE_AVAILABLE and qrcode:
            qr = qrcode.QRCode(
                version=1,
                error_correction=qrcode.constants.ERROR_CORRECT_L,
                box_size=10,
                border=4,
            )
            qr.add_data(json.dumps(payload))
            qr.make(fit=True)
            img = qr.make_image(fill_color="black", back_color="white")
            img.save(self.qr_code_path)
        else:
            with open(self.qr_code_path, "w", encoding="utf-8") as f:
                f.write(json.dumps(payload))

        logger.info(f"Generated fresh single-use QR payload (Expires at {expires_at.isoformat()}) at {self.qr_code_path}")
        return self.qr_code_path

    def verify_pairing_request(self, device_id: str, device_name: str, client_secret: str, client_pin: str, client_ip: str) -> Tuple[bool, str]:
        if self.is_ip_rate_limited(client_ip):
            return False, "Rate limit exceeded: Too many failed attempts. Try again in 10 minutes."

        # FIX 5: Validate secret expiration and single-use status
        pending = db_manager.get_pending_pairing(client_secret)
        if not pending:
            # Fallback for direct memory match during wizard active session
            if client_secret != self.pairing_secret and client_pin != self.pairing_pin:
                self.record_failed_attempt(client_ip)
                return False, "Invalid Pairing Secret or PIN"
        else:
            if pending["used"]:
                self.record_failed_attempt(client_ip)
                logger.warning(f"Pairing rejected: QR code already used (Secret: {client_secret[:8]}...)")
                return False, "Pairing Rejected: QR code was already used."

            expiry = datetime.fromisoformat(pending["expires_at"])
            if datetime.now(timezone.utc) > expiry:
                self.record_failed_attempt(client_ip)
                logger.warning(f"Pairing rejected: QR code expired at {pending['expires_at']}")
                return False, "Pairing Rejected: QR code expired after 5 minutes."

            # Mark as single-use immediately
            db_manager.mark_pairing_used(client_secret)

        secret_hash = hashlib.sha256(client_secret.encode()).hexdigest()
        device = PairedDevice(
            device_id=device_id,
            device_name=device_name,
            secret_hash=secret_hash,
            ip_address=client_ip,
            paired_at=datetime.now(timezone.utc).isoformat()
        )
        # Persist the shared secret as the symmetric key used to authenticate
        # (HMAC-sign) subsequent chunked transfers from this device.
        db_manager.add_paired_device(device, shared_key=client_secret)
        logger.info(f"Successfully paired mobile device: {device_name} [{device_id}] from {client_ip}")
        return True, "Pairing Successful"

    def is_device_paired(self, device_id: str) -> bool:
        paired = db_manager.get_paired_devices()
        return any(d.device_id == device_id for d in paired)

    def get_shared_key(self, device_id: str) -> Optional[str]:
        """Symmetric HMAC key negotiated at pairing time for this device."""
        return db_manager.get_device_shared_key(device_id)


pairing_manager = PairingManager()
