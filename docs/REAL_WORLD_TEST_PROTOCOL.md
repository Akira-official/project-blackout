# 🧪 PROJECT BLACKOUT — Real-World Hardware Testing Protocol

This document provides instructions for physically deploying and testing **PROJECT BLACKOUT** on real Android hardware and Windows PCs.

---

## 1. Hardware Requirements

- **Desktop PC**: Windows 10/11 (64-bit) connected to home Wi-Fi or Ethernet.
- **Android Phone**: Physical Android device (Android 8.0+, e.g., Pixel, Samsung, Xiaomi) with camera and Wi-Fi enabled.
- **Wi-Fi Router**: Local wireless access point or mobile phone hotspot.

---

## 2. Step-by-Step Hardware Test Procedure

### Step 1: Launch Desktop Receiver
1. Run `python -m desktop.src.main` (or launch `BLACKOUT-RECEIVER.exe`).
2. The Setup Wizard will open automatically. Navigate to **Step 2 (Pairing)** to display the QR Code.

### Step 2: Pair Mobile Client
1. Install `app-release.apk` on the physical Android phone.
2. Launch **PROJECT BLACKOUT** → Tap **📷 Pair PC**.
3. Point phone camera at the PC screen QR code.
4. Verify instant pairing response: phone displays **"✅ Paired"** and PC wizard displays **"Paired with [Phone Name]"**.

### Step 3: Video Recording & Dispatch
1. Record a 15-second video on the phone camera.
2. Open **🚀 Dispatch** tab on the phone.
3. Select the recorded video, type title *"Real Hardware Field Test"*, and tap **🚀 Create Torrent & Dispatch to PC**.

### Step 4: Verify Transmission & Auto-Publishing
1. Observe phone notification: **"Seeding 'Real Hardware Field Test' to PC..."**.
2. Observe PC system tray notification: **"New transfer received"**.
3. PC converts video to standard MP4 via FFmpeg and uploads to YouTube & Instagram.
4. Open PC Dashboard → **History** tab → Click live YouTube & Instagram permalinks.

---

## 3. Log Inspection Checklist

If any step fails, check the following logs:
- **Desktop Logs**: `logs/blackout.log`
- **Android Logcat**: `adb logcat -s BLACKOUT:V`
