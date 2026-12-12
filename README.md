# 🕶️ PROJECT BLACKOUT
### Offline-First P2P Video Transmission & Automated Social Publishing
**Codename:** `BLACKOUT-RECEIVER` (Desktop) & `BLACKOUT-SENDER` (Android Mobile)  
**Organization:** VYOMA GROUP | **License:** MIT | **Version:** 1.0.0

---

![CI Pipeline](https://img.shields.io/badge/CI%2FCD-GitHub%20Actions-blue)
![Platform](https://img.shields.io/badge/Platform-Windows%20%7C%20Android-green)
![Security](https://img.shields.io/badge/Security-HMAC--SHA256%20%7C%20AES--256-orange)
![License](https://img.shields.io/badge/License-MIT-purple)

---

## 📌 Executive Overview

**PROJECT BLACKOUT** is an offline-first P2P video pipeline designed to transmit high-definition video from an Android mobile client to a home Windows PC under **poor, intermittent, or zero-internet conditions**.

Using a resumable, chunked TCP transfer between paired devices on the local network, the desktop receiver automatically ingests incoming video bundles, converts them via FFmpeg (H.264/AAC MP4), and publishes them directly to **YouTube** and **Instagram**.

```text
+------------------------+             +------------------------+             +------------------------+
|  Android Mobile Client |  P2P WiFi   |   Windows Desktop App  |  Cloud API  | Social Media Platforms |
|   [BLACKOUT-SENDER]    | ----------->|   [BLACKOUT-RECEIVER]  | ----------->|  YouTube & Instagram   |
|  Torrent Creator & Seed| (LSD/Sockets|  Watcher, FFmpeg, Eng  | (HTTPS/OAuth|   Live Video Release   |
+------------------------+             +------------------------+             +------------------------+
```

---

## ✨ Key Features

- **Local transport**: a built-in chunked TCP engine resumes interrupted transfers over Wi-Fi without internet. `libtorrent` is optional.
- **HMAC-SHA256 Signed Bundles**: Encrypted pairing secrets protect against unauthorized payloads and tampering.
- **5-Min Single-Use QR Pairing**: QR codes expire in 5 minutes and enforce single-use pairing security.
- **Automated FFmpeg Processing**: Converts `.mov`, `.mp4`, `.mkv`, `.avi`, `.webm` to optimized H.264/AAC MP4 containers with faststart web flags.
- **Automated Social Uploads**: Resumable YouTube Data API v3 upload + 3-step Meta Graph API Instagram Reel publishing.
- **Temporary Public Tunneling (ngrok)**: Automated local HTTP server and bundled `ngrok` tunnel provide temporary public HTTPS URLs required by Meta Graph API, self-destructing immediately post-upload.
- **Resilient Engine Supervision**: Heartbeat supervisor automatically restarts process within 10 seconds of crashes.

---

## 🛠️ Technology Stack

| Layer | Component | Technologies Used |
|---|---|---|
| **Desktop Receiver** | Core Runtime | Python 3.11, PyQt6, SQLite (WAL mode) |
| **P2P Engine** | Transport | Chunked TCP over sockets, optional `libtorrent` |
| **Transcoding** | Processing | FFmpeg subprocess engine (`libx264`, `aac`) |
| **Social Media** | Publishing | YouTube Data API v3, Meta Graph API v18.0, `ngrok` |
| **Android Client** | Mobile Sender | Kotlin, Jetpack Compose, CameraX, MLKit |

---

## 🚀 Quick Start (Developer Setup)

```bash
# 1. Clone repository
git clone https://github.com/Akira-official/project-blackout.git
cd project-blackout

# 2. Install desktop dependencies
pip install -r desktop/requirements.txt

# 3. Execute unit & integration test suite
python -m pytest desktop/tests
```

---

## 📄 Documentation

- [Setup Guide](docs/SETUP_GUIDE.md)
- [Router Setup & UPnP Guide](docs/ROUTER_SETUP.md)
- [Troubleshooting Guide](docs/TROUBLESHOOTING.md)
- [Security Policy](SECURITY.md)
- [Hardware Testing Protocol](docs/REAL_WORLD_TEST_PROTOCOL.md)

## Author

Rudranshu Ray Chandra ([@Akira-official](https://github.com/Akira-official)), Vyoma Group.

## License

[MIT](LICENSE)
