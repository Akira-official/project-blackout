"""
PROJECT BLACKOUT - Desktop Toast Notification Service
"""
from desktop.src.utils.logger import logger
from desktop.src.utils.constants import APP_NAME

try:
    from plyer import notification
    PLYER_AVAILABLE = True
except ImportError:
    notification = None
    PLYER_AVAILABLE = False
    logger.warning("plyer not installed. Notifications will log to console.")

def send_notification(title: str, message: str, timeout: int = 5):
    """Sends native Windows desktop toast notification safely."""
    logger.info(f"Notification Triggered: [{title}] {message}")
    if PLYER_AVAILABLE and notification:
        try:
            notification.notify(
                title=f"{APP_NAME} - {title}",
                message=message,
                app_name=APP_NAME,
                timeout=timeout
            )
        except Exception as e:
            logger.warning(f"Failed to send toast notification: {e}")
