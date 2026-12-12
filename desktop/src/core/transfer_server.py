"""
PROJECT BLACKOUT - Unified TCP Server (pairing + chunked transfer)

A single newline-delimited JSON protocol over plain TCP, matching the Android
sender (which uses a raw Socket + BufferedReader.readLine()). Every message is
one UTF-8 JSON object terminated by '\n'; every reply is likewise one JSON line.

Actions
-------
  pair              {action, device_id, device_name, secret, pin}
  transfer_init     {action, device_id, transfer_id, file_name, file_size,
                     chunk_size, total_chunks, sha256, signature, metadata}
  chunk             {action, transfer_id, index, sha256, data(base64)}
  transfer_complete {action, transfer_id}
  transfer_status   {action, transfer_id}

Replies always carry a "status" field. transfer_init/chunk/complete return the
next chunk index so a sender that dropped offline can resume precisely.
"""
import json
import hmac
import hashlib
import asyncio
import threading
from typing import Optional

from desktop.src.utils.logger import logger
from desktop.src.core.pairing import pairing_manager
from desktop.src.core.transfer_manager import transfer_manager
from desktop.src.database.db_init import db_manager

# StreamReader buffer must exceed one base64-encoded chunk line. A 512 KB chunk
# is ~700 KB base64; 8 MB headroom comfortably supports larger chunk sizes too.
STREAM_LIMIT = 8 * 1024 * 1024


def transfer_signature(shared_key: str, transfer_id: str, sha256: str) -> str:
    msg = f"{transfer_id}:{sha256}".encode("utf-8")
    return hmac.new(shared_key.encode("utf-8"), msg, hashlib.sha256).hexdigest()


class TransferServer:
    def __init__(self, host: str = "0.0.0.0", port: Optional[int] = None, require_auth: bool = True):
        self.host = host
        self.port = port if port is not None else pairing_manager.port
        self.require_auth = require_auth
        self._server: Optional[asyncio.AbstractServer] = None
        self._loop: Optional[asyncio.AbstractEventLoop] = None
        self._thread: Optional[threading.Thread] = None

    # ------------------------------------------------------------- dispatch
    def _authorize_transfer(self, data: dict) -> Optional[str]:
        """Returns an error string if the transfer request is not authorized, else None."""
        if not self.require_auth:
            return None
        device_id = data.get("device_id")
        if not device_id or not pairing_manager.is_device_paired(device_id):
            return "Rejected: device is not paired with this receiver."
        shared_key = pairing_manager.get_shared_key(device_id)
        if not shared_key:
            return "Rejected: no shared key for device — please re-pair."
        signature = data.get("signature", "")
        expected = transfer_signature(shared_key, data.get("transfer_id", ""), data.get("sha256", ""))
        if not signature or not hmac.compare_digest(expected, signature):
            return "Rejected: invalid transfer signature."
        return None

    async def _handle_message(self, data: dict, client_ip: str) -> dict:
        action = data.get("action")
        loop = asyncio.get_event_loop()

        if action == "pair":
            success, msg = await loop.run_in_executor(
                None,
                pairing_manager.verify_pairing_request,
                data.get("device_id", "unknown_device"),
                data.get("device_name", "Android Mobile Client"),
                data.get("secret", ""),
                data.get("pin", ""),
                client_ip,
            )
            return {"status": "success" if success else "error", "message": msg}

        if action == "transfer_init":
            err = self._authorize_transfer(data)
            if err:
                return {"status": "error", "message": err}
            return await loop.run_in_executor(
                None,
                lambda: transfer_manager.init_transfer(
                    device_id=data.get("device_id"),
                    transfer_id=data.get("transfer_id"),
                    file_name=data.get("file_name"),
                    file_size=int(data.get("file_size", 0)),
                    chunk_size=int(data.get("chunk_size", 0)),
                    total_chunks=int(data.get("total_chunks", 0)),
                    sha256=data.get("sha256", ""),
                    metadata=data.get("metadata", {}),
                ),
            )

        if action == "chunk":
            transfer_id = data.get("transfer_id")
            try:
                raw = transfer_manager.decode_chunk(data.get("data", ""))
            except Exception:
                return {"status": "error", "message": "Bad base64 chunk data"}
            return await loop.run_in_executor(
                None, transfer_manager.write_chunk, transfer_id, int(data.get("index", -1)), raw, data.get("sha256"),
            )

        if action == "transfer_complete":
            return await loop.run_in_executor(
                None, transfer_manager.complete_transfer, data.get("transfer_id"),
            )

        if action == "transfer_status":
            return transfer_manager.get_status(data.get("transfer_id"))

        return {"status": "error", "message": f"Unknown action: {action}"}

    async def handle_client(self, reader: asyncio.StreamReader, writer: asyncio.StreamWriter):
        peer = writer.get_extra_info("peername")
        client_ip = peer[0] if peer else "unknown"
        try:
            while True:
                try:
                    line = await reader.readline()
                except (asyncio.LimitOverrunError, ValueError):
                    await self._send(writer, {"status": "error", "message": "Message too large"})
                    break
                if not line:
                    break  # client closed
                line = line.strip()
                if not line:
                    continue
                try:
                    data = json.loads(line.decode("utf-8"))
                except (json.JSONDecodeError, UnicodeDecodeError):
                    await self._send(writer, {"status": "error", "message": "Invalid JSON"})
                    continue

                try:
                    response = await self._handle_message(data, client_ip)
                except Exception as e:
                    logger.error(f"Error handling '{data.get('action')}' from {client_ip}: {e}")
                    response = {"status": "error", "message": str(e)}
                await self._send(writer, response)
        except (ConnectionResetError, BrokenPipeError):
            pass
        except Exception as e:
            logger.error(f"Connection error with {client_ip}: {e}")
        finally:
            try:
                writer.close()
                await writer.wait_closed()
            except Exception:
                pass

    async def _send(self, writer: asyncio.StreamWriter, obj: dict):
        writer.write((json.dumps(obj) + "\n").encode("utf-8"))
        await writer.drain()

    # ---------------------------------------------------------------- serve
    async def start_server(self):
        self._server = await asyncio.start_server(
            self.handle_client, self.host, self.port, limit=STREAM_LIMIT
        )
        sockets = self._server.sockets or []
        if sockets:
            self.port = sockets[0].getsockname()[1]
        logger.info(f"Transfer/Pairing TCP server listening on {self.host}:{self.port}")
        async with self._server:
            await self._server.serve_forever()

    def serve_in_thread(self) -> int:
        """Starts the server on a background thread; returns the bound port."""
        ready = threading.Event()

        def _run():
            self._loop = asyncio.new_event_loop()
            asyncio.set_event_loop(self._loop)
            self._server = self._loop.run_until_complete(
                asyncio.start_server(self.handle_client, self.host, self.port, limit=STREAM_LIMIT)
            )
            sockets = self._server.sockets or []
            if sockets:
                self.port = sockets[0].getsockname()[1]
            logger.info(f"Transfer/Pairing TCP server (thread) on {self.host}:{self.port}")
            ready.set()
            try:
                self._loop.run_forever()
            finally:
                self._server.close()
                self._loop.run_until_complete(self._server.wait_closed())
                self._loop.close()

        self._thread = threading.Thread(target=_run, daemon=True, name="TransferServerThread")
        self._thread.start()
        ready.wait(timeout=10)
        return self.port

    def stop(self):
        if self._loop and self._loop.is_running():
            self._loop.call_soon_threadsafe(self._loop.stop)
        if self._thread:
            self._thread.join(timeout=5)


transfer_server = TransferServer()
