"""
PROJECT BLACKOUT - System Diagnostics & Redacted Error Report Generator
"""
import os
import sys
import re
import time
import json
import platform
from pathlib import Path
from datetime import datetime

from desktop.src.utils.constants import APP_VERSION, LOG_FILE
from desktop.src.core.config_manager import config_manager
from desktop.src.database.db_init import db_manager

def generate_diagnostic_report() -> str:
    """Generates a comprehensive diagnostic report with sensitive credentials redacted."""
    report = []
    report.append("=== PROJECT BLACKOUT DIAGNOSTIC REPORT ===")
    report.append(f"Generated: {datetime.now().isoformat()}")
    report.append(f"App Version: {APP_VERSION}")
    report.append("")

    # System specs
    report.append("--- SYSTEM SPECS ---")
    report.append(f"OS: {platform.platform()}")
    report.append(f"Python: {sys.version}")
    report.append(f"Architecture: {platform.machine()}")
    report.append(f"Processor: {platform.processor()}")
    report.append("")

    # Redacted config
    report.append("--- CONFIGURATION (REDACTED) ---")
    try:
        raw_config = config_manager.load_config()
        safe_config = {k: v for k, v in raw_config.items() if k not in ("youtube", "instagram")}
        safe_config["youtube"] = {"enabled": raw_config.get("youtube", {}).get("enabled", True)}
        safe_config["instagram"] = {"enabled": raw_config.get("instagram", {}).get("enabled", True)}
        report.append(json.dumps(safe_config, indent=2))
    except Exception as e:
        report.append(f"Error loading config: {e}")
    report.append("")

    # Recent job history
    report.append("--- RECENT JOBS (Last 5 Entries) ---")
    try:
        jobs = db_manager.get_all_jobs()[:5]
        for job in jobs:
            report.append(
                f"  [{job.created_at}] {job.title[:30]}... | "
                f"Status: {job.status} | "
                f"YouTube: {'✓' if job.youtube_url else '✗'} | "
                f"Instagram: {'✓' if job.instagram_url else '✗'}"
            )
    except Exception as e:
        report.append(f"Error querying job history: {e}")
    report.append("")

    # Redacted log tail
    report.append("--- RECENT LOGS (Last 50 Lines, Redacted) ---")
    try:
        if LOG_FILE.exists():
            with open(LOG_FILE, "r", encoding="utf-8") as f:
                lines = f.readlines()
                last_50 = lines[-50:] if len(lines) > 50 else lines
                for line in last_50:
                    clean_line = re.sub(
                        r'(token|secret|key|password|pin)\s*[=:]\s*\S+',
                        r'\1=****',
                        line,
                        flags=re.IGNORECASE
                    )
                    report.append(clean_line.rstrip())
        else:
            report.append("  (No log file found)")
    except Exception as e:
        report.append(f"Error reading logs: {e}")

    return "\n".join(report)

def export_diagnostic_report() -> Path:
    """Exports diagnostic report file to Desktop and opens it in Notepad."""
    report_text = generate_diagnostic_report()
    desktop_dir = Path.home() / "Desktop"
    desktop_dir.mkdir(parents=True, exist_ok=True)
    report_path = desktop_dir / f"blackout_diagnostic_{int(time.time())}.txt"

    with open(report_path, "w", encoding="utf-8") as f:
        f.write(report_text)

    if sys.platform == "win32":
        try:
            os.startfile(report_path)
        except Exception:
            pass

    return report_path
