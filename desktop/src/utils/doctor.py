"""
PROJECT BLACKOUT - Built-in "Doctor": self-diagnosis and one-click auto-repair.

Designed for non-technical users: every check produces a plain-English message and,
where possible, fixes itself. No PyQt import here so it can run headless / in tests.

Usage:
    report = run_diagnostics(auto_fix=True)
    report["summary"]  -> "ok" | "warn" | "fail"
    report["checks"]   -> list[CheckResult]
"""
import os
import json
import socket
import shutil
import sqlite3
import importlib.util
from dataclasses import dataclass, field
from pathlib import Path
from typing import List, Optional

from desktop.src.utils.logger import logger
from desktop.src.utils.constants import (
    DESKTOP_DIR, CONFIG_DIR, DOWNLOADS_DIR, DATABASE_PATH,
    USER_CONFIG_PATH, DEFAULT_CONFIG_PATH,
)

# Status constants
OK = "ok"
WARN = "warn"
FAIL = "fail"


@dataclass
class CheckResult:
    name: str
    status: str
    message: str            # plain-language explanation
    detail: str = ""        # optional extra technical detail
    fixable: bool = False
    fixed: bool = False
    fix_action: str = ""    # what the user can do if not auto-fixed

    def to_dict(self):
        return {
            "name": self.name, "status": self.status, "message": self.message,
            "detail": self.detail, "fixable": self.fixable, "fixed": self.fixed,
            "fix_action": self.fix_action,
        }


def _has_module(mod: str) -> bool:
    try:
        return importlib.util.find_spec(mod) is not None
    except Exception:
        return False


def _check_python() -> CheckResult:
    import sys
    v = sys.version_info
    if v < (3, 11):
        return CheckResult("Python version", FAIL,
                           f"Your Python is {v.major}.{v.minor}; BLACKOUT needs 3.11 or newer.",
                           fix_action="Install Python 3.11+ from python.org, then run Setup again.")
    return CheckResult("Python version", OK, f"Python {v.major}.{v.minor} is good to go.")


def _check_core_modules() -> CheckResult:
    missing = [m for m in ("PyQt6", "requests", "cryptography") if not _has_module(m)]
    if missing:
        return CheckResult("Core components", FAIL,
                           "Some required components are missing: " + ", ".join(missing) + ".",
                           fixable=True,
                           fix_action="Run Setup-BLACKOUT.bat (or: pip install -r desktop/requirements.txt).")
    return CheckResult("Core components", OK, "All core components are installed.")


def _check_optional_modules() -> CheckResult:
    optional = {
        "keyring": "secure password storage",
        "plyer": "desktop notifications",
        "qrcode": "pairing QR image",
        "googleapiclient": "YouTube upload",
    }
    missing = [f"{name} ({desc})" for name, desc in optional.items() if not _has_module(name)]
    if missing:
        return CheckResult("Optional features", WARN,
                           "Some optional features aren't installed (the app still works without them): "
                           + "; ".join(missing) + ".",
                           fixable=True,
                           fix_action="Run Setup again to add them, or ignore if you don't need those features.")
    return CheckResult("Optional features", OK, "All optional features are available.")


def _check_ffmpeg(auto_fix: bool) -> CheckResult:
    bundled = DESKTOP_DIR / "bin" / "ffmpeg.exe"
    if bundled.exists() or shutil.which("ffmpeg"):
        return CheckResult("Video converter (FFmpeg)", OK, "FFmpeg is ready for video conversion.")
    result = CheckResult("Video converter (FFmpeg)", WARN,
                         "FFmpeg (the video converter) isn't installed yet.",
                         fixable=True,
                         fix_action="The Doctor can download it automatically in the background.")
    if auto_fix:
        try:
            import threading
            from desktop.src.utils.binary_downloader import download_binary
            threading.Thread(target=lambda: download_binary("ffmpeg.exe"), daemon=True).start()
            result.fixed = True
            result.message = "FFmpeg is downloading in the background — it'll be ready shortly."
        except Exception as e:
            result.detail = str(e)
    return result


def _check_directories(auto_fix: bool) -> CheckResult:
    needed = [
        CONFIG_DIR, DOWNLOADS_DIR, DOWNLOADS_DIR / "incoming",
        DOWNLOADS_DIR / "processed", DOWNLOADS_DIR / "archive", DOWNLOADS_DIR / "failed",
        CONFIG_DIR / "transfers",
    ]
    missing = [p for p in needed if not p.exists()]
    if not missing:
        return CheckResult("App folders", OK, "All working folders are in place.")
    result = CheckResult("App folders", WARN,
                         f"{len(missing)} working folder(s) were missing.",
                         fixable=True, fix_action="The Doctor recreates them automatically.")
    if auto_fix:
        for p in missing:
            try:
                p.mkdir(parents=True, exist_ok=True)
            except Exception as e:
                result.detail += f"{p}: {e}; "
        still = [p for p in missing if not p.exists()]
        if not still:
            result.fixed = True
            result.status = OK
            result.message = "Recreated the missing working folders."
    return result


def _check_config(auto_fix: bool) -> CheckResult:
    if not USER_CONFIG_PATH.exists():
        result = CheckResult("Settings file", WARN, "Settings file is missing.",
                             fixable=True, fix_action="The Doctor restores default settings.")
        if auto_fix:
            _restore_default_config()
            result.fixed = True
            result.status = OK
            result.message = "Restored default settings."
        return result
    try:
        with open(USER_CONFIG_PATH, "r", encoding="utf-8") as f:
            json.load(f)
        return CheckResult("Settings file", OK, "Your settings file is valid.")
    except Exception as e:
        result = CheckResult("Settings file", FAIL,
                             "Your settings file is corrupted and can't be read.",
                             detail=str(e), fixable=True,
                             fix_action="The Doctor restores default settings (a backup is kept).")
        if auto_fix:
            _restore_default_config(backup_corrupt=True)
            result.fixed = True
            result.status = OK
            result.message = "Restored default settings (your old file was backed up)."
        return result


def _restore_default_config(backup_corrupt: bool = False):
    if backup_corrupt and USER_CONFIG_PATH.exists():
        try:
            shutil.copy(USER_CONFIG_PATH, USER_CONFIG_PATH.with_suffix(".json.corrupt.bak"))
        except Exception:
            pass
    if DEFAULT_CONFIG_PATH.exists():
        shutil.copy(DEFAULT_CONFIG_PATH, USER_CONFIG_PATH)


def _check_database(auto_fix: bool) -> CheckResult:
    try:
        conn = sqlite3.connect(str(DATABASE_PATH))
        try:
            names = {r[0] for r in conn.execute(
                "SELECT name FROM sqlite_master WHERE type='table'").fetchall()}
        finally:
            conn.close()
        required = {"jobs", "paired_devices", "pending_pairings", "transfers"}
        missing = required - names
        if not missing:
            return CheckResult("Database", OK, "The job/transfer database is healthy.")
        result = CheckResult("Database", WARN,
                             "The database is missing some tables.",
                             detail="missing: " + ", ".join(sorted(missing)),
                             fixable=True, fix_action="The Doctor rebuilds the database structure.")
        if auto_fix:
            from desktop.src.database.db_init import db_manager
            db_manager.init_db()
            result.fixed = True
            result.status = OK
            result.message = "Rebuilt the database structure (your history is preserved)."
        return result
    except Exception as e:
        result = CheckResult("Database", FAIL, "The database couldn't be opened.",
                             detail=str(e), fixable=True,
                             fix_action="The Doctor reinitializes the database.")
        if auto_fix:
            try:
                from desktop.src.database.db_init import db_manager
                db_manager.init_db()
                result.fixed = True
                result.status = OK
                result.message = "Reinitialized the database."
            except Exception as e2:
                result.detail += f" | fix failed: {e2}"
        return result


def _check_pairing_port() -> CheckResult:
    from desktop.src.core.config_manager import config_manager
    preferred = config_manager.get("app", "pairing_socket_port", 51413)
    # We try a small range like the server does; only warn if the whole range is busy.
    free = None
    for port in range(preferred, preferred + 10):
        with socket.socket(socket.AF_INET, socket.SOCK_STREAM) as s:
            try:
                s.bind(("", port))
                free = port
                break
            except OSError:
                continue
    if free is not None:
        return CheckResult("Network port", OK, f"Pairing port {free} is available.")
    return CheckResult("Network port", WARN,
                       f"Ports {preferred}-{preferred + 9} are all busy right now.",
                       fix_action="Close other apps using these ports, or restart the laptop.")


def _check_disk_space() -> CheckResult:
    try:
        incoming = DOWNLOADS_DIR / "incoming"
        incoming.mkdir(parents=True, exist_ok=True)
        free_gb = shutil.disk_usage(incoming).free / (1024 ** 3)
        if free_gb < 1:
            return CheckResult("Disk space", FAIL,
                               f"Only {free_gb:.1f} GB free — too low to receive videos.",
                               fix_action="Free up disk space (delete old files) and try again.")
        if free_gb < 5:
            return CheckResult("Disk space", WARN,
                               f"{free_gb:.1f} GB free — getting low.",
                               fix_action="Consider freeing up space soon.")
        return CheckResult("Disk space", OK, f"{free_gb:.1f} GB free — plenty of room.")
    except Exception as e:
        return CheckResult("Disk space", WARN, "Couldn't check disk space.", detail=str(e))


def run_diagnostics(auto_fix: bool = False) -> dict:
    """Runs every check; returns {summary, checks:[dict], counts}. Never raises."""
    checks: List[CheckResult] = []
    runners = [
        lambda: _check_python(),
        lambda: _check_core_modules(),
        lambda: _check_optional_modules(),
        lambda: _check_ffmpeg(auto_fix),
        lambda: _check_directories(auto_fix),
        lambda: _check_config(auto_fix),
        lambda: _check_database(auto_fix),
        lambda: _check_pairing_port(),
        lambda: _check_disk_space(),
    ]
    for run in runners:
        try:
            checks.append(run())
        except Exception as e:
            checks.append(CheckResult("Internal check", WARN,
                                      "A diagnostic couldn't complete.", detail=str(e)))

    # Summary: fail if any unfixed FAIL; warn if any unfixed WARN; else ok.
    def effective(c: CheckResult) -> str:
        return OK if c.fixed else c.status
    statuses = [effective(c) for c in checks]
    summary = FAIL if FAIL in statuses else (WARN if WARN in statuses else OK)

    logger.info(f"Doctor ran ({'auto-fix' if auto_fix else 'diagnose'}): summary={summary}")
    return {
        "summary": summary,
        "checks": [c.to_dict() for c in checks],
        "counts": {
            "ok": statuses.count(OK),
            "warn": statuses.count(WARN),
            "fail": statuses.count(FAIL),
        },
    }
