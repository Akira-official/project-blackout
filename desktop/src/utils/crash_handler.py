"""
PROJECT BLACKOUT - Global Unhandled Exception & Crash Recovery Handler
"""
import sys
import traceback
from desktop.src.utils.logger import logger
from desktop.src.utils.notifier import send_notification

def handle_exception(exc_type, exc_value, exc_traceback):
    if issubclass(exc_type, KeyboardInterrupt):
        sys.__excepthook__(exc_type, exc_value, exc_traceback)
        return

    err_msg = "".join(traceback.format_exception(exc_type, exc_value, exc_traceback))
    logger.critical(f"Unhandled Exception Encountered:\n{err_msg}")
    send_notification("System Alert", f"An unexpected error occurred: {exc_value}")

def register_crash_handler():
    sys.excepthook = handle_exception
    logger.info("Global crash recovery & exception handler registered.")
