# 🕶️ PROJECT BLACKOUT — Desktop Receiver (BLACKOUT-RECEIVER)

PROJECT BLACKOUT is a resilience-first, two-part system designed to transmit video content from a mobile device to a home PC/laptop under poor or zero-connectivity conditions using P2P BitTorrent transport, followed by automated post-processing (FFmpeg) and social media publishing (YouTube & Instagram).

## 🚀 Key Features

- **System Tray Operation**: Runs silently in the background with dynamic status icons.
- **Zero-Touch Publishing**: Converts videos to standardized MP4, extracts thumbnails, and uploads directly to YouTube and Instagram.
- **Mobile Pairing**: Secure pairing via QR code and 6-digit PIN over a local TCP socket (single protocol shared with the Android sender).
- **Chunked, resumable, offline-tolerant transfer**: files arrive in chunks; if the
  link drops mid-transfer the sender reconnects and resumes from the last verified
  chunk. Every chunk and the whole file are SHA-256 verified before acceptance.
- **Resilient Queue**: SQLite-backed transfer + job queues survive app crashes, system
  restarts, and network drops. Stalled transfers show as `waiting_network`.
- **Management Dashboard**: History, settings, active transfers, logs, and paired device management.

## 🔌 Transfer protocol (receiver ↔ sender)

Plain TCP, one UTF-8 JSON object per line (`\n`-terminated). Actions:
`pair`, `transfer_init` (returns `resume_from`), `chunk` (base64 + per-chunk SHA-256,
acked with the next index or a `resend`), `transfer_complete` (whole-file SHA-256
verified, then a processing job is enqueued), `transfer_status`. Transfers from a
paired device are HMAC-SHA256 signed with the shared key negotiated at pairing.
`core/transfer_client.py` is the reference sender; `engine/TransferClient.kt` mirrors it.

## 📁 Installation & Setup

1. **Install dependencies** (from the repo root):
   ```bash
   pip install -r desktop/requirements.txt
   ```
2. **Run the receiver**:
   ```bash
   python -m desktop.src.main      # or:  python run_receiver.py
   ```
3. **Run the test suite** (24 tests, incl. network-drop/resume):
   ```bash
   python -m unittest discover desktop/tests
   ```

Optional binaries (`ffmpeg`, `ngrok`) auto-download in the background on first run;
missing optional Python deps degrade gracefully (see `requirements.txt`).
