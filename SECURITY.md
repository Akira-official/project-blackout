# 🔒 Security Policy — PROJECT BLACKOUT

### Version: 1.0.0
### Organization: VYOMA GROUP

---

## Security Model & Protections

PROJECT BLACKOUT enforces multi-layer security protections across P2P transfers and cloud API publishing:

### 1. P2P Payload Signing (HMAC-SHA256)
- All torrent payloads transmitted between the mobile sender and desktop receiver are signed using **HMAC-SHA256**.
- The secret key is generated locally during initial QR pairing and stored in hardware-backed `EncryptedSharedPreferences` on Android and SQLite on Desktop.
- Payload replay attacks and tampered torrents are rejected before download begins.

### 2. QR Code Single-Use & Expiration
- Desktop pairing QR codes are generated with a **5-minute expiration ceiling**.
- Pairing secrets are strictly **single-use**; once a device completes pairing, the secret hash is invalidated for future pairing requests.

### 3. Disk Exhaustion Protection
- The desktop torrent engine validates file size before initiating download, capping transfers to a maximum of **10GB** per payload.
- The engine checks available storage space and requires a **10% free disk buffer** before accepting downloads.

### 4. Temporary Upload Tunnels (ngrok)
- Meta Graph API for Instagram publishing requires a public HTTPS video URL.
- PROJECT BLACKOUT spins up a temporary local HTTP server and `ngrok` tunnel **only** for the duration of the Meta API upload step.
- The tunnel and local HTTP server process are killed and destroyed immediately after container creation.

---

## Reporting Vulnerabilities

If you discover a potential security vulnerability in PROJECT BLACKOUT, please report it privately from this repository's **Security → Report a vulnerability** page. Do not open public GitHub issues for security vulnerabilities.

If that page is not available, email support@vyomagroup.online.
