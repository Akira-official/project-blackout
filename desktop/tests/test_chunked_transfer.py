"""
PROJECT BLACKOUT - Chunked / Resumable / Offline-Tolerant Transfer Tests

These exercise the real transport the product is built around:
  * bundle make + extract round-trips and rejects tampering
  * the transfer manager resumes from the last verified chunk after an
    interruption (simulating an app crash / PC restart mid-transfer)
  * a full TCP transfer survives a mid-flight network drop, reconnects,
    resumes, verifies the whole-file hash and enqueues a processing job
  * transfer auth (HMAC over the pairing shared-key) accepts the paired
    device and rejects a wrong key
"""
import os
import json
import shutil
import tempfile
import unittest
from pathlib import Path

import desktop.src.core.transfer_manager as tm_mod
import desktop.src.core.pairing as pairing_mod
from desktop.src.core import torrent_bundle
from desktop.src.core.transfer_manager import transfer_manager
from desktop.src.core.transfer_server import TransferServer, transfer_signature
from desktop.src.core.transfer_client import TransferClient, TransferError
from desktop.src.database.db_init import DatabaseManager, PairedDevice
from desktop.src.utils.constants import TransferStatus, JobStatus


def make_video(path: Path, size: int = 7000):
    # Deterministic pseudo-video payload.
    path.write_bytes(bytes((i * 37 + 11) % 256 for i in range(size)))


class TestBundle(unittest.TestCase):
    def setUp(self):
        self.tmp = Path(tempfile.mkdtemp())

    def tearDown(self):
        shutil.rmtree(self.tmp, ignore_errors=True)

    def test_bundle_roundtrip(self):
        video = self.tmp / "clip.mp4"
        make_video(video, 5000)
        meta = {"title": "Roundtrip", "tags": ["a", "b"], "platform_targets": ["youtube"]}
        bundle = self.tmp / "clip.blackout"
        manifest = torrent_bundle.create_bundle(video, meta, bundle)

        self.assertTrue(torrent_bundle.is_bundle(bundle))
        out = self.tmp / "out"
        result = torrent_bundle.extract_bundle(bundle, out)
        self.assertEqual(result["video_path"].read_bytes(), video.read_bytes())
        self.assertEqual(result["metadata"]["title"], "Roundtrip")
        self.assertEqual(result["manifest"]["video_sha256"], manifest["video_sha256"])

    def test_bundle_tamper_detected(self):
        video = self.tmp / "clip.mp4"
        make_video(video, 3000)
        bundle = self.tmp / "clip.blackout"
        torrent_bundle.create_bundle(video, {"title": "x"}, bundle)

        # Corrupt the manifest's declared hash so extraction must fail.
        import zipfile
        data = {}
        with zipfile.ZipFile(bundle, "r") as zf:
            for n in zf.namelist():
                data[n] = zf.read(n)
        manifest = json.loads(data[torrent_bundle.MANIFEST_NAME])
        manifest["video_sha256"] = "0" * 64
        with zipfile.ZipFile(bundle, "w") as zf:
            for n, b in data.items():
                if n == torrent_bundle.MANIFEST_NAME:
                    zf.writestr(n, json.dumps(manifest))
                else:
                    zf.writestr(n, b)

        with self.assertRaises(ValueError):
            torrent_bundle.extract_bundle(bundle, self.tmp / "out")


class _DBFixture(unittest.TestCase):
    """Redirects the transfer + pairing singletons at an isolated DB / dirs."""

    def setUp(self):
        self.tmp = Path(tempfile.mkdtemp())
        self.db = DatabaseManager(db_path=self.tmp / "test.db")
        self._orig_tm_db = tm_mod.db_manager
        self._orig_pair_db = pairing_mod.db_manager
        tm_mod.db_manager = self.db
        pairing_mod.db_manager = self.db

        self._orig_transfers_dir = transfer_manager.transfers_dir
        self._orig_incoming_dir = transfer_manager.incoming_dir
        transfer_manager.transfers_dir = self.tmp / "transfers"
        transfer_manager.incoming_dir = self.tmp / "incoming"
        transfer_manager.transfers_dir.mkdir(parents=True, exist_ok=True)
        transfer_manager.incoming_dir.mkdir(parents=True, exist_ok=True)
        transfer_manager._locks.clear()

    def tearDown(self):
        tm_mod.db_manager = self._orig_tm_db
        pairing_mod.db_manager = self._orig_pair_db
        transfer_manager.transfers_dir = self._orig_transfers_dir
        transfer_manager.incoming_dir = self._orig_incoming_dir
        shutil.rmtree(self.tmp, ignore_errors=True)


class TestManagerResume(_DBFixture):
    def test_resume_from_last_chunk(self):
        # Prepare a bundle and stream it manually with an interruption.
        video = self.tmp / "src.mp4"
        make_video(video, 6000)
        bundle = self.tmp / "src.blackout"
        torrent_bundle.create_bundle(video, {"title": "Resumable"}, bundle)

        payload = bundle.read_bytes()
        sha = torrent_bundle.compute_bytes_sha256(payload)
        chunk_size = 1000
        total = (len(payload) + chunk_size - 1) // chunk_size
        tid = "resume-test"

        init = transfer_manager.init_transfer("dev1", tid, "src.blackout", len(payload),
                                              chunk_size, total, sha, {"title": "Resumable"})
        self.assertEqual(init["resume_from"], 0)

        # Deliver the first 3 chunks, then simulate a crash (stop writing).
        for i in range(3):
            blob = payload[i * chunk_size:(i + 1) * chunk_size]
            r = transfer_manager.write_chunk(tid, i, blob, torrent_bundle.compute_bytes_sha256(blob))
            self.assertEqual(r["status"], "ack")

        t = self.db.get_transfer(tid)
        self.assertEqual(t["received_chunks"], 3)
        self.assertEqual(t["status"], TransferStatus.RECEIVING)

        # "Restart": re-init should tell us to resume exactly at chunk 3.
        init2 = transfer_manager.init_transfer("dev1", tid, "src.blackout", len(payload),
                                               chunk_size, total, sha, {"title": "Resumable"})
        self.assertEqual(init2["resume_from"], 3)

        # An out-of-order chunk is rejected with the expected index.
        bad = transfer_manager.write_chunk(tid, 5, b"xxxx", None)
        self.assertEqual(bad["status"], "resend")
        self.assertEqual(bad["expected"], 3)

        # Finish delivering the rest.
        for i in range(3, total):
            blob = payload[i * chunk_size:(i + 1) * chunk_size]
            transfer_manager.write_chunk(tid, i, blob, torrent_bundle.compute_bytes_sha256(blob))

        done = transfer_manager.complete_transfer(tid)
        self.assertEqual(done["status"], "completed")

        # Job enqueued, file extracted losslessly.
        job = self.db.get_job(done["job_id"])
        self.assertIsNotNone(job)
        self.assertEqual(job.status, JobStatus.PENDING_PROCESSING)
        self.assertEqual(Path(job.raw_file_path).read_bytes(), video.read_bytes())
        self.assertEqual(self.db.get_transfer(tid)["status"], TransferStatus.RECEIVED)

    def test_integrity_failure_forces_restart(self):
        data = b"A" * 4000
        sha = torrent_bundle.compute_bytes_sha256(data)
        tid = "bad-hash"
        transfer_manager.init_transfer("dev1", tid, "x.bin", len(data), 1000, 4, sha, {})
        # Send corrupted content whose per-chunk hashes we (dishonestly) match by
        # skipping the chunk hash, so only the whole-file check catches it.
        for i in range(4):
            transfer_manager.write_chunk(tid, i, b"B" * 1000, None)
        res = transfer_manager.complete_transfer(tid)
        self.assertEqual(res["status"], "error")
        self.assertEqual(res["resume_from"], 0)
        self.assertEqual(self.db.get_transfer(tid)["status"], TransferStatus.FAILED)


class TestTcpTransferWithDrop(_DBFixture):
    def setUp(self):
        super().setUp()
        self.shared_key = "shared-secret-key"
        self.db.add_paired_device(
            PairedDevice(device_id="phone-1", device_name="Phone", secret_hash="h",
                         ip_address="127.0.0.1", paired_at="2026-01-01T00:00:00Z"),
            shared_key=self.shared_key,
        )
        self.server = TransferServer(host="127.0.0.1", port=0, require_auth=True)
        self.port = self.server.serve_in_thread()

    def tearDown(self):
        self.server.stop()
        super().tearDown()

    def test_transfer_survives_midflight_drop(self):
        video = self.tmp / "field.mp4"
        make_video(video, 8000)
        bundle = self.tmp / "field.blackout"
        torrent_bundle.create_bundle(video, {"title": "Field Report", "tags": ["news"]}, bundle)

        client = TransferClient("127.0.0.1", self.port, device_id="phone-1", shared_key=self.shared_key)

        dropped = {"done": False}

        def drop_after_chunk_2(index):
            # Simulate the phone losing internet after the 3rd chunk, exactly once.
            if index == 2 and not dropped["done"]:
                dropped["done"] = True
                raise ConnectionError("simulated network drop")

        result = client.send_file(
            bundle, metadata={"title": "Field Report", "tags": ["news"], "platform_targets": ["youtube"]},
            transfer_id="tcp-1", chunk_size=1000, on_chunk_sent=drop_after_chunk_2,
        )

        self.assertEqual(result["status"], "completed")
        self.assertTrue(dropped["done"], "the simulated drop should have fired")

        job = self.db.get_job(result["job_id"])
        self.assertIsNotNone(job)
        self.assertEqual(job.title, "Field Report")
        self.assertEqual(Path(job.raw_file_path).read_bytes(), video.read_bytes())

    def test_multiple_queued_transfers(self):
        client = TransferClient("127.0.0.1", self.port, device_id="phone-1", shared_key=self.shared_key)
        for n in range(3):
            v = self.tmp / f"v{n}.mp4"
            make_video(v, 2500 + n * 500)
            b = self.tmp / f"v{n}.blackout"
            torrent_bundle.create_bundle(v, {"title": f"Clip {n}"}, b)
            res = client.send_file(b, metadata={"title": f"Clip {n}"},
                                   transfer_id=f"multi-{n}", chunk_size=800)
            self.assertEqual(res["status"], "completed")

        transfers = self.db.get_all_transfers()
        self.assertEqual(len([t for t in transfers if t["status"] == TransferStatus.RECEIVED]), 3)
        pending = [j for j in self.db.get_all_jobs() if j.status == JobStatus.PENDING_PROCESSING]
        self.assertGreaterEqual(len(pending), 3)

    def test_wrong_key_rejected(self):
        video = self.tmp / "secret.mp4"
        make_video(video, 2000)
        client = TransferClient("127.0.0.1", self.port, device_id="phone-1", shared_key="WRONG-KEY")
        with self.assertRaises(TransferError):
            client.send_file(video, transfer_id="rej-1", chunk_size=1000,
                             max_attempts=2, backoff=0.01)


class TestPairThenTransfer(_DBFixture):
    """Full real flow: pair over the socket, then transfer — no shortcuts."""

    def setUp(self):
        super().setUp()
        # Clean any rate-limit state carried on the pairing singleton.
        pairing_mod.pairing_manager.failed_attempts.clear()
        pairing_mod.pairing_manager.banned_ips.clear()
        self.server = TransferServer(host="127.0.0.1", port=0, require_auth=True)
        self.port = self.server.serve_in_thread()

    def tearDown(self):
        self.server.stop()
        super().tearDown()

    def test_pair_then_transfer_end_to_end(self):
        pm = pairing_mod.pairing_manager
        pm.generate_pairing_qr()          # creates a pending single-use secret+pin in the test DB
        secret, pin = pm.pairing_secret, pm.pairing_pin

        client = TransferClient("127.0.0.1", self.port, device_id="e2e-phone", shared_key=secret)
        ok, msg = client.pair(secret, pin, device_name="E2E Phone")
        self.assertTrue(ok, msg)
        self.assertTrue(self.db.get_paired_devices())

        video = self.tmp / "e2e.mp4"
        make_video(video, 5500)
        bundle = self.tmp / "e2e.blackout"
        torrent_bundle.create_bundle(video, {"title": "E2E Clip"}, bundle)

        res = client.send_file(bundle, metadata={"title": "E2E Clip"},
                               transfer_id="e2e-1", chunk_size=1000)
        self.assertEqual(res["status"], "completed")
        job = self.db.get_job(res["job_id"])
        self.assertEqual(Path(job.raw_file_path).read_bytes(), video.read_bytes())


if __name__ == "__main__":
    unittest.main()
