"""
PROJECT BLACKOUT - Reference Chunked Sender Client

A blocking, newline-JSON socket client that mirrors what the Android sender does.
Its job is to deliver a file to the receiver reliably even over a terrible or
intermittent link:

  * If the connection drops mid-transfer, it reconnects (with backoff — this is
    the "waiting for internet" state) and asks the server where to resume, then
    continues sending only the missing chunks.
  * Every chunk is SHA-256 tagged; the server verifies and can request a resend.
  * Once the final chunk is acknowledged it asks the server to finalize, which
    only succeeds if the reassembled file's hash matches.

Used directly by the test-suite to exercise real network drops, and kept as the
canonical protocol reference for the mobile client.
"""
import json
import time
import math
import socket
import base64
from pathlib import Path
from typing import Optional, Dict, Any, Callable

from desktop.src.core.torrent_bundle import compute_sha256, compute_bytes_sha256
from desktop.src.core.transfer_server import transfer_signature
from desktop.src.utils.constants import DEFAULT_CHUNK_SIZE


class TransferError(Exception):
    pass


class TransferClient:
    def __init__(self, host: str, port: int, device_id: str = "reference-sender",
                 shared_key: Optional[str] = None, timeout: float = 5.0):
        self.host = host
        self.port = port
        self.device_id = device_id
        self.shared_key = shared_key
        self.timeout = timeout

    # ---------------------------------------------------------- primitives
    def _open(self):
        sock = socket.create_connection((self.host, self.port), timeout=self.timeout)
        return sock, sock.makefile("rwb")

    def _rpc(self, fh, obj: Dict[str, Any]) -> Dict[str, Any]:
        fh.write((json.dumps(obj) + "\n").encode("utf-8"))
        fh.flush()
        line = fh.readline()
        if not line:
            raise ConnectionError("Server closed connection")
        return json.loads(line.decode("utf-8"))

    # --------------------------------------------------------------- pair
    def pair(self, secret: str, pin: str, device_name: str = "Reference Sender") -> (bool, str):
        sock, fh = self._open()
        try:
            resp = self._rpc(fh, {
                "action": "pair", "device_id": self.device_id, "device_name": device_name,
                "secret": secret, "pin": pin,
            })
            return resp.get("status") == "success", resp.get("message", "")
        finally:
            sock.close()

    # ---------------------------------------------------------- send file
    def send_file(
        self,
        file_path: Path,
        metadata: Optional[Dict[str, Any]] = None,
        transfer_id: str = "transfer-1",
        chunk_size: int = DEFAULT_CHUNK_SIZE,
        max_attempts: int = 20,
        backoff: float = 0.2,
        on_chunk_sent: Optional[Callable[[int], None]] = None,
    ) -> Dict[str, Any]:
        """
        Sends `file_path` in chunks, transparently resuming across connection
        drops. `on_chunk_sent(index)` is invoked after each chunk is acked and may
        raise to simulate the link going down (the client will then reconnect and
        resume). Returns the server's final completion response.
        """
        file_path = Path(file_path)
        file_size = file_path.stat().st_size
        total_chunks = max(1, math.ceil(file_size / chunk_size))
        file_sha = compute_sha256(file_path)
        signature = transfer_signature(self.shared_key, transfer_id, file_sha) if self.shared_key else ""

        attempt = 0
        while attempt < max_attempts:
            attempt += 1
            try:
                sock, fh = self._open()
            except OSError:
                time.sleep(backoff * attempt)  # link down — "waiting for internet"
                continue
            try:
                init = self._rpc(fh, {
                    "action": "transfer_init", "device_id": self.device_id,
                    "transfer_id": transfer_id, "file_name": file_path.name,
                    "file_size": file_size, "chunk_size": chunk_size,
                    "total_chunks": total_chunks, "sha256": file_sha,
                    "signature": signature, "metadata": metadata or {},
                })
                if init.get("status") != "ready":
                    raise TransferError(init.get("message", "init rejected"))

                index = int(init.get("resume_from", 0))
                with open(file_path, "rb") as vf:
                    while index < total_chunks:
                        vf.seek(index * chunk_size)
                        blob = vf.read(chunk_size)
                        resp = self._rpc(fh, {
                            "action": "chunk", "transfer_id": transfer_id, "index": index,
                            "sha256": compute_bytes_sha256(blob),
                            "data": base64.b64encode(blob).decode("ascii"),
                        })
                        status = resp.get("status")
                        if status == "resend":
                            index = int(resp.get("expected", index))
                            continue
                        if status != "ack":
                            raise TransferError(resp.get("message", "chunk rejected"))
                        index = int(resp.get("next", index + 1))
                        if on_chunk_sent:
                            on_chunk_sent(index - 1)  # may raise to simulate a drop

                final = self._rpc(fh, {"action": "transfer_complete", "transfer_id": transfer_id})
                if final.get("status") == "completed":
                    return final
                if "resume_from" in final:
                    raise ConnectionError("incomplete, will resume")
                raise TransferError(final.get("message", "completion failed"))
            except (ConnectionError, OSError, TransferError) as e:
                # Reconnect and resume; init will report the server's resume point.
                time.sleep(backoff * attempt)
                continue
            finally:
                try:
                    sock.close()
                except Exception:
                    pass

        raise TransferError(f"Transfer failed after {max_attempts} attempts")
