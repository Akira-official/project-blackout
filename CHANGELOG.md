# Changelog

All notable changes to **PROJECT BLACKOUT** will be documented in this file.

## [1.0.0] - 2026-07-21

### Added
- **Desktop Companion App (`BLACKOUT-RECEIVER`)**:
  - Always-on System Tray background service with dynamic status icon states.
  - Interactive 5-step First-Run Setup Wizard and PyQt6 Management Dashboard.
  - Real libtorrent engine with DHT, Local Peer Discovery (LSD), UPnP, NAT-PMP, and resume state serialization.
  - Real TCP/WebSocket pairing server on port `51413` with scannable QR code generator (`qrcode`).
  - HMAC-SHA256 payload verification and socket IP rate-limiting protection.
  - Subprocess FFmpeg converter with live stderr percentage parsing (`frame=`, `time=`, `speed=`) and thumbnail frame extraction.
  - YouTube Data API v3 resumable chunked uploader and Meta Graph API Instagram publisher.
  - Process supervisor watchdog (`watchdog.py`) with heartbeat monitoring.
  - PyInstaller build spec (`build_installer.spec`) and Inno Setup script (`blackout_installer.iss`).

- **Android Mobile Client (`BLACKOUT-SENDER`)**:
  - Jetpack Compose UI with Dispatch Form, Camera QR scanner, Transfer Status, and Settings screens.
  - Multi-file torrent bundle creator (`TorrentCreator.kt`) bundling video and `metadata.json`.
  - Android Foreground Service with live seeding notifications (`SeedingForegroundService.kt`).
  - Manufacturer-specific battery optimization helper (`OemBatteryHelper.kt`) for Xiaomi, Huawei, Oppo, Vivo, OnePlus, and stock Android.
  - Auto-start `BOOT_COMPLETED` receiver and periodic WorkManager backup worker (`SeedingBackupWorker.kt`).

- **Documentation & Releases**:
  - Comprehensive Setup Guide (`SETUP_GUIDE.md`), Troubleshooting Guide (`TROUBLESHOOTING.md`), and OEM Battery Whitelist Guide (`OEM_BATTERY_GUIDE.md`).
  - Open-source governance templates (`CONTRIBUTING.md`, `CODE_OF_CONDUCT.md`, `SECURITY.md`, `LICENSE`).
