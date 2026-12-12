# 🕶️ PROJECT BLACKOUT — Desktop & Mobile Setup Guide

### Version: v1.0.0 (Public Release)

---

## 1. System Overview

PROJECT BLACKOUT consists of two components:
1. **BLACKOUT-RECEIVER**: Desktop companion application (Windows 10/11) running an always-on background server.
2. **BLACKOUT-SENDER**: Mobile sender client (Android 8.0+) running P2P BitTorrent seeding services.

---

## 2. Desktop Installation & First Launch

1. Download [`BLACKOUT-Setup-v1.0.0.exe`](../installer/blackout_installer.iss).
2. Double-click the installer and complete the setup wizard.
3. The app automatically launches the **First-Run Setup Wizard**:
   - **Step 1**: Prerequisites check (FFmpeg binary validation).
   - **Step 2**: Mobile Device Pairing (Scan the displayed QR Code).
   - **Step 3**: Platform Credentials (Configure YouTube OAuth and Instagram access token).

> [!NOTE]
> **ngrok Tunnel Integration**: For Instagram Reel publishing, Meta Graph API requires a public HTTPS URL. PROJECT BLACKOUT automatically launches a temporary local HTTP server and ngrok tunnel (`bin/ngrok.exe`) strictly during the upload phase, terminating the tunnel immediately upon completion.

---

## 3. Mobile Installation & Pairing

1. Download and install [`app-release.apk`](../android/README.md) on your Android device.
2. Grant Camera permission when prompted.
3. Tap **📷 Pair PC** and scan the QR code displayed on your PC screen.
4. QR codes are valid for **5 minutes** and enforce **single-use** security.

---

## 4. Sending Your First Video

1. Select a video from your phone gallery.
2. Type a title, description, and hashtags.
3. Select publishing targets (**YouTube** / **Instagram**).
4. Tap **🚀 Create Torrent & Dispatch to PC**.
5. Your PC will automatically download the video over P2P, convert it to standard MP4 format via FFmpeg, and publish it directly to your accounts.
