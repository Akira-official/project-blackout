"""
PROJECT BLACKOUT - App lifecycle control (one-click restart / quit).

Kept free of PyQt imports so the restart logic is testable and reusable. The UI
calls request_restart()/request_quit() which flush state, then relaunch or exit.
"""
import os
import sys
import subprocess
from pathlib import Path
from typing import Optional

from desktop.src.utils.logger import logger
from desktop.src.utils.constants import DESKTOP_DIR


def _relaunch_command() -> list:
    """Command that starts a fresh instance of the receiver."""
    if getattr(sys, "frozen", False):
        # Packaged .exe — just run ourselves again.
        return [sys.executable]
    # Source checkout — re-run the module from the repo root.
    return [sys.executable, "-m", "desktop.src.main"]


def spawn_new_instance() -> Optional[subprocess.Popen]:
    """Launches a new detached receiver process. Returns the Popen (or None)."""
    cmd = _relaunch_command()
    repo_root = str(DESKTOP_DIR.parent)
    try:
        creationflags = 0
        if os.name == "nt":
            # DETACHED_PROCESS | CREATE_NEW_PROCESS_GROUP so it survives our exit.
            creationflags = 0x00000008 | 0x00000200
        proc = subprocess.Popen(cmd, cwd=repo_root, creationflags=creationflags, close_fds=True)
        logger.info(f"Spawned new receiver instance: {' '.join(cmd)}")
        return proc
    except Exception as e:
        logger.error(f"Failed to spawn new instance: {e}")
        return None


def request_restart(on_before_exit=None) -> bool:
    """One-click restart: start a fresh instance, then exit this one.

    `on_before_exit` (optional) lets the caller flush/stop services first.
    Returns True if a new instance was spawned (caller should then quit the UI).
    """
    logger.info("Restart requested.")
    if on_before_exit:
        try:
            on_before_exit()
        except Exception as e:
            logger.warning(f"Pre-restart cleanup error (continuing): {e}")
    proc = spawn_new_instance()
    return proc is not None
