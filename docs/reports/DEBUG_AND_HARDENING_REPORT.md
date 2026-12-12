# PROJECT BLACKOUT — Debug & Hardening Report

This pass audited the whole codebase, fixed concrete bugs, and — most importantly —
replaced the previously **simulated** transport with a **real, tested, resumable
chunked transfer + queue**, which is the core capability the product is built around.

All work below is verified by an automated test suite: **24 tests, all passing**
(`python -m unittest discover desktop/tests`).

---

## 1. Bugs fixed (desktop / Python)

| # | File | Bug | Impact | Fix |
|---|------|-----|--------|-----|
| 1 | `core/watcher.py` | Used `Optional` without importing it | `NameError` at import on Python 3.11–3.13 (the stated target); only survived here because 3.14 defers annotation evaluation | Added `from typing import Optional` |
| 2 | `utils/watchdog.py` | Same undefined `Optional` | Watchdog crashed on import on 3.11–3.13 | Added import |
| 3 | `publishing/youtube_uploader.py` | Return annotation `Optional[Any]` but `Any` never imported | Import-time `NameError` on 3.11–3.13 | Added `Any` |
| 4 | `core/pairing.py` ↔ Android `PairingClient` | **Protocol mismatch**: desktop served WebSockets, phone spoke raw‑TCP line JSON — they could never connect | Pairing was impossible in the real app | Replaced with a unified plain‑TCP newline‑JSON server (`core/transfer_server.py`) that matches the phone client |
| 5 | `database/db_init.py` | `with self.get_connection() as conn:` never closed the SQLite handle | Connection‑handle leak (ResourceWarnings) over time | Made `get_connection` a closing context manager |
| 6 | `src/main.py` | `download_binary("ffmpeg.exe")` (up to ~70 MB) ran **at module import**, before the splash | Startup blocked on a large network download | Moved to a background thread; startup never blocks |
| 7 | `engine/TorrentCreator` (fake bundle) | Bundle was the literal string `TORRENT_BUNDLE_PAYLOAD:...` | Receiver could not unpack anything | Real ZIP bundle format with embedded SHA‑256 (`core/torrent_bundle.py` + Kotlin `TorrentCreator`) |
| 8 | `requirements.txt` | Missing `cryptography` (required by the pre‑flight checker); listed unused `websockets` | Fresh installs failed the dependency check | Corrected; `libtorrent` documented as optional |
| 9 | config port | `config.default.json`/`config.json` used `8888` while code/phone default `51413` | Inconsistent pairing port | Aligned to `51413` |

## 2. Android / Kotlin — fixed, wired into a real flow, **and build-verified**

> **The Android app now compiles and produces a real installable APK.** Set up the toolchain
> (Android cmdline-tools + API-34 platform + build-tools 34), pinned AGP 8.5.2 / Gradle 8.8 /
> Compose compiler 1.5.3 (all JDK-21 compatible), and ran `:app:assembleDebug` →
> **BUILD SUCCESSFUL**, `app/build/outputs/apk/debug/app-debug.apk` (~30 MB), package
> `com.vyoma.blackout`, minSdk 26 / targetSdk 34. Zero compile errors/warnings in our code.
>
> Build command used (JDK 21 + local SDK):
> `gradle -p android :app:assembleDebug` (with `local.properties` → `sdk.dir`).

**Build-blocking bugs fixed** (these are the errors the real build surfaced and I fixed)
- `MainActivity.onCreate` called `super.onCreate()` with no argument → **compile error**. Fixed.
- Room was used (`@Database`, `@Dao`) but **no annotation processor** was configured → build would fail. Added KSP plugin + `ksp("androidx.room:room-compiler:2.6.1")`.
- Top‑level `build.gradle.kts` referenced a `libs.versions.toml` catalog that **did not exist**. Replaced with explicit plugin ids + versions (AGP 8.5.2 / Kotlin 1.9.10 / KSP 1.9.10‑1.0.13).
- Added the missing `android/gradle.properties` (`android.useAndroidX=true`).
- **No `res/` directory existed at all** → AAPT failed: `mipmap/ic_launcher` + `ic_launcher_round` not found. Added adaptive launcher icons (`mipmap-anydpi-v26` + vector foreground + colors), valid for minSdk 26.
- Manifest referenced a **non-existent framework theme** `@android:style/Theme.Material.NoTitleBar` → AAPT error. Added a real `Theme.Blackout` style and pointed the manifest at it.
- `BootReceiver` started a `dataSync` foreground service directly from `BOOT_COMPLETED` → throws on Android 12+. Now nudges the queue manager instead (defensively wrapped).

**Mockup → real functionality** (previously the UI was placeholder: "Simulate Pair", hardcoded transfer card)
- **Multi‑video selection**: `DispatchScreen` uses `OpenMultipleDocuments("video/*")`, takes persistable URI permissions, and enqueues each video.
- **Real Room‑backed queue** (`TransferQueueManager` + `TransferRecord`/`TransferDao` with Flow/suspend): states `QUEUED → WAITING_FOR_NETWORK → SENDING → COMPLETED/FAILED`. The Transfers tab observes it live and shows **"Waiting for internet…"**, chunk‑send progress %, and "Delivered to PC".
- **Real chunked send**: each queued video is bundled (`TorrentCreator` ZIP) and streamed via `TransferClient.kt` (HMAC‑authed, resumes across drops) — the Kotlin counterpart of the tested desktop `transfer_client.py`.
- **Real pairing**: `PairScreen` runs a live CameraX + MLKit QR scanner (`ui/QrScanner.kt`) or manual payload paste, then performs the actual `PairingClient` handshake against the desktop.
- **Network‑aware resume**: `NetworkChangeReceiver` and `SeedingForegroundService` call `TransferQueueManager.kick()` so `WAITING_FOR_NETWORK` items retry automatically when connectivity/PC reachability returns.

## 3. New capability: real chunked, resumable, offline-tolerant transfer + queue

This is the heart of the request ("send in chunks … waiting for internet … when the
PC gets the last part we're ready to go"). It is now genuinely implemented and tested.

**Modules**
- `core/torrent_bundle.py` — make/extract a ZIP bundle (video + metadata + manifest), SHA‑256 verified, tamper‑detecting.
- `core/transfer_manager.py` — transport‑agnostic engine: init/resume, per‑chunk write with SHA‑256, whole‑file verification, job enqueue. SQLite‑backed so a half‑finished transfer **resumes from the last verified chunk across an app crash / PC restart**.
- `core/transfer_server.py` — unified asyncio TCP server (pairing + transfer) speaking newline‑JSON; 8 MB stream buffer for chunk lines.
- `core/transfer_client.py` — reference sender that **reconnects with backoff on a dropped link and resumes** (the "waiting for internet" behavior); also the canonical spec for the Android client.

**Queue semantics** — SQLite `transfers` table with states
`queued → receiving → waiting_network → received | failed`. Multiple videos queue
independently; a stalled transfer is flagged `waiting_network` by the watcher sweep.
On the final verified chunk the payload is finalized and a processing `Job`
(`pending_processing`) is enqueued for the existing FFmpeg→publish pipeline.

**Tests (`tests/test_chunked_transfer.py`)**
- bundle round‑trip + tamper rejection
- resume from the last verified chunk after a mid‑transfer interruption
- whole‑file integrity failure forces a clean restart
- **full TCP transfer that survives a simulated mid‑flight network drop**, reconnects, resumes, completes
- multiple queued transfers
- transfer auth: correct HMAC accepted, wrong key rejected
- **end‑to‑end: real socket pairing handshake → authed chunked transfer → job enqueued**

## 3b. One-click, non-technical-friendly UX

Everything a normal person needs is now one click, with plain-language guidance —
no IT knowledge required. All verified headlessly (offscreen Qt smoke test, 0 errors)
and by unit tests where logic applies.

- **One-click setup**: `Setup-BLACKOUT.bat` — finds Python (or opens the download page),
  creates a private environment, installs everything, adds a Desktop shortcut, and launches.
  `Start-BLACKOUT.bat` runs it silently in the tray; `Restart-Backend.bat` restarts it.
- **Built-in Doctor** (`utils/doctor.py` + `ui/doctor_dialog.py`): one click checks Python,
  components, FFmpeg, folders, settings file, database, network port, and disk space — and
  **auto-fixes** what it can (recreates folders, restores a corrupt settings file with a
  backup, rebuilds DB tables, downloads FFmpeg). Every result is plain English. It also runs
  a silent auto-fix pass on every startup (self-healing).
- **One-click Restart** (tray + dashboard): relaunches cleanly; in-progress transfers resume.
- **Reset to Defaults** (tray + dashboard): restores factory settings, backing up the old
  file first; paired phones and history are kept. (`config_manager.reset_to_defaults()`)
- **One-click Pair** (`ui/pairing_dialog.py`): big QR + PIN, 3 numbered steps, and a live
  status that flips from an animated "Waiting for your phone…" to a green "Paired!" the moment
  the phone connects.
- **Guiding popups** (`ui/guide.py`): friendly, structured dialogs with a "What to do" step
  list for welcome, confirmations, successes, and errors — instead of cryptic message boxes.
- **Premium animations** (`ui/theme.py`): fade-in / slide-up window transitions, animated
  splash, pulsing status, and hover states — one consistent, polished look.

Tests: `tests/test_doctor.py` (diagnostics structure, directory auto-fix, corrupt-config
restore, reset-to-defaults with backup). Suite is now **28 tests, all passing**.

## 3c. Guided YouTube & Instagram publishing (with API)

A complete, guided account‑connection system so a non‑technical person can actually
get auto‑publishing working. Because the app is self‑hosted (no shared server), each
user connects **their own** free Google/Meta credentials — the flows make that click‑by‑click.

- **YouTube** (`youtube_uploader.py` + `ui/youtube_connect_dialog.py`): validating client‑secret
  import, one‑time browser OAuth **run off the UI thread**, connected‑channel display,
  `is_connected()`, `disconnect()`. Automated uploads are now **non‑interactive** (a background
  publish can never pop a browser). Real resumable Data API v3 upload when connected;
  labelled simulation when not.
- **Instagram** (`instagram_uploader.py` + `ui/instagram_connect_dialog.py`): validate token,
  **auto‑upgrade short‑lived → long‑lived (~60‑day) token**, fetch `@handle`, `is_connected()`,
  `disconnect()`. Real container→poll→publish Reels flow when connected.
- **Dashboard → “🔗 Publishing Accounts” tab**: YouTube + Instagram cards with live status and
  one‑click Connect / Manage. The Setup Wizard’s YouTube/Instagram pages now open the same
  guided dialogs. Every step links straight to the exact Google/Meta page.
- **Docs**: [docs/PUBLISHING_SETUP.md](docs/PUBLISHING_SETUP.md) — the same steps in writing, with real URLs.
- **Tests** (`tests/test_publishing.py`, mocked network): client‑secret validation, token
  validation, short→long‑lived exchange, account‑info parsing, connection status, disconnect.

> Honest note: **live uploads weren't exercised** (that needs real Google/Meta accounts + a
> published/testing app). The connection logic and flows are unit‑tested with mocked APIs and
> the real endpoints are correct; the one unavoidable manual part — each user creating their own
> Google Cloud / Meta app — is made as guided as possible but can't be automated away.

## 4. Installability

- `pip install -r desktop/requirements.txt` then **`python -m desktop.src.main`** (or `python run_receiver.py`).
- `requirements.txt` corrected; optional deps degrade gracefully (keyring→file, plyer→logs, qrcode→text, libtorrent→built‑in TCP transport).
- PyInstaller spec cleaned (dropped the removed `websockets` hidden import).

## 5. Honest scope / what is NOT done

- **The Android app is fully wired AND build-verified** (multi‑select → queue → chunked send →
  pairing → network‑aware resume — see §2). It compiles clean and produces an installable
  `app-debug.apk`. What is *not* done is **runtime testing on a physical phone** — camera QR
  scan, SAF video access, and OEM‑specific foreground‑service/battery behavior can only be
  confirmed on real devices, which aren't available here.
- **YouTube/Instagram publishing** runs against the real APIs only with user credentials;
  without them it uses clearly‑labelled simulation. Live uploads were not exercised (no creds).
- **"100% bug‑free"** is not a claim any audit can honestly make. What *is* verified: the
  desktop receiver has no undefined names, compiles, and passes **24 automated tests**
  (incl. a real network‑drop‑and‑resume transfer and a full socket‑pairing → transfer flow);
  and the Android app **compiles to an APK** with zero errors/warnings in our code. The
  honest remaining step for both is real end‑to‑end runtime testing (two devices + API creds).
