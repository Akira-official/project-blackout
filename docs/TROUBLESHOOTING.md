# 🔍 PROJECT BLACKOUT — Troubleshooting Guide

This guide covers solutions to common real-world issues.

---

## 1. Video Stuck at 0% Transfer Speed

- **Cause**: Phone and PC are not on the same local network or Local Peer Discovery (LSD) is blocked by Windows Firewall.
- **Fix**:
  1. Ensure both your phone and PC are connected to the same Wi-Fi network or phone Hotspot.
  2. Open Windows Defender Firewall → Allow an app through firewall → Ensure `BLACKOUT-RECEIVER.exe` is checked for both Private and Public networks.

---

## 2. Background Seeding Stops on Android

- **Cause**: Android aggressive battery optimization killed the background seeding service when the screen turned off.
- **Fix**:
  1. Open BLACKOUT Android App → Settings → Tap **Disable Battery Optimization**.
  2. For Xiaomi, Huawei, Oppo, Vivo, or OnePlus devices, see `OEM_BATTERY_GUIDE.md` to enable Autostart permissions.

---

## 3. YouTube Upload Fails with Quota Exceeded

- **Cause**: YouTube Data API v3 default quota limit (10,000 units/day) reached.
- **Fix**: The app automatically queues failed uploads and retries them when the quota resets at midnight PST.

---

## 4. Instagram Upload Fails with Media Processing Error

- **Cause**: Video aspect ratio or duration does not meet Instagram Reels technical specs.
- **Fix**: Ensure your video is under 60 seconds (for Reels) or standard 9:16 aspect ratio. The desktop FFmpeg module will automatically re-encode the container.
