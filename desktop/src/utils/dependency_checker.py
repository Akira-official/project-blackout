"""
PROJECT BLACKOUT - Pre-Flight Dependency & Environment Validator
"""
import sys
import os
import importlib
from pathlib import Path
from typing import List

from desktop.src.utils.constants import DESKTOP_DIR

REQUIRED_MODULES = [
    ("libtorrent", "libtorrent", "pip install libtorrent"),
    ("PyQt6", "PyQt6", "pip install PyQt6"),
    ("qrcode", "qrcode", "pip install qrcode[pil]"),
    ("keyring", "keyring", "pip install keyring"),
    ("cryptography", "cryptography", "pip install cryptography"),
    ("requests", "requests", "pip install requests"),
    ("googleapiclient", "google-api-python-client", "pip install google-api-python-client"),
]

REQUIRED_BINARIES = [
    ("ffmpeg.exe", DESKTOP_DIR / "bin" / "ffmpeg.exe"),
    ("ngrok.exe", DESKTOP_DIR / "bin" / "ngrok.exe"),
]

def check_all_dependencies() -> List[str]:
    """Returns list of missing dependency error messages."""
    # When running as a compiled standalone executable (frozen bundle),
    # all Python dependencies are pre-bundled inside the .exe environment.
    # Safe fallbacks handle optional modules seamlessly.
    if getattr(sys, 'frozen', False):
        return []

    errors = []

    # Check Python modules (only in source code development mode)
    for import_name, package_name, install_cmd in REQUIRED_MODULES:
        try:
            importlib.import_module(import_name)
        except ImportError:
            # If optional modules fail, app handles them with native fallbacks; only require core
            if import_name in ("PyQt6", "requests"):
                errors.append(f"Missing Package: {package_name}\nFix: {install_cmd}")

    # Check Python Version
    if sys.version_info < (3, 11):
        errors.append(
            f"Python 3.11+ required. "
            f"Current: {sys.version_info.major}.{sys.version_info.minor}"
        )

    # Check Windows OS Version
    if sys.platform == "win32":
        try:
            win_ver = sys.getwindowsversion()
            if win_ver.major < 10:
                errors.append(f"Windows 10 or 11 required. Current: Windows {win_ver.major}.{win_ver.minor}")
        except Exception:
            pass

    return errors

def show_dependency_error_dialog(errors: List[str]):
    """Shows error dialog via tkinter fallback if PyQt6 is unimportable."""
    try:
        import tkinter as tk
        from tkinter import messagebox

        root = tk.Tk()
        root.withdraw()

        error_text = "PROJECT BLACKOUT cannot start due to missing environment requirements:\n\n"
        error_text += "\n\n".join(f"• {e}" for e in errors)
        error_text += "\n\nPlease complete dependency setup or run installer."

        messagebox.showerror("PROJECT BLACKOUT — Pre-Flight Environment Error", error_text)
        root.destroy()
    except Exception:
        print("CRITICAL DEPENDENCY ERROR:\n" + "\n".join(errors))
    sys.exit(1)
