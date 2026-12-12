"""
PROJECT BLACKOUT - Desktop Receiver Main Entry Point (Pre-Flight Validated, Robust System Tray Service)
"""
import sys
import time
import threading

# Pre-flight environment & dependency validation as very first action
from desktop.src.utils.dependency_checker import check_all_dependencies, show_dependency_error_dialog
errors = check_all_dependencies()
if errors:
    critical_errors = [e for e in errors if not e.startswith("Missing binary:")]
    if critical_errors:
        show_dependency_error_dialog(critical_errors)

from desktop.src.utils.constants import APP_NAME, APP_VERSION, CONFIG_DIR
from desktop.src.utils.logger import logger
from desktop.src.utils.crash_handler import register_crash_handler
from desktop.src.utils.binary_downloader import download_binary
from desktop.src.utils.notifier import send_notification

HEARTBEAT_FILE = CONFIG_DIR / "heartbeat.tmp"

def ensure_binaries_async():
    """Downloads any missing helper binaries (ffmpeg/ngrok) off the UI thread so
    startup is never blocked by a large download."""
    for name in ("ffmpeg.exe", "ngrok.exe"):
        try:
            download_binary(name)
        except Exception as e:
            logger.warning(f"Background binary provisioning for {name} failed: {e}")

def start_heartbeat_loop():
    while True:
        try:
            with open(HEARTBEAT_FILE, "w", encoding="utf-8") as f:
                f.write(str(time.time()))
        except Exception as e:
            logger.warning(f"Failed to update heartbeat file: {e}")
        time.sleep(5)

def main():
    startup_start = time.perf_counter()
    register_crash_handler()
    logger.info(f"Starting {APP_NAME} v{APP_VERSION}...")

    from PyQt6.QtWidgets import QApplication
    from desktop.src.ui.splash_screen import SplashScreen

    app = QApplication(sys.argv)
    app.setQuitOnLastWindowClosed(False)

    # Show Splash Screen immediately
    splash = SplashScreen()
    splash.show()
    app.processEvents()

    # Load core heavy modules
    from desktop.src.database.db_init import db_manager
    from desktop.src.core.pairing import pairing_manager
    from desktop.src.core.transfer_server import transfer_server
    from desktop.src.core.watcher import download_watcher
    from desktop.src.core.event_queue import event_queue
    from desktop.src.publishing.publish_orchestrator import publish_orchestrator
    from desktop.src.ui.tray_icon import SystemTrayApp
    from desktop.src.ui.dashboard.dashboard_main import DashboardWindow
    from desktop.src.ui.setup_wizard.wizard_main import SetupWizard
    from desktop.src.utils.update_checker import trigger_update_notification_if_available

    # Start heartbeat updater thread for watchdog
    hb_thread = threading.Thread(target=start_heartbeat_loop, daemon=True, name="HeartbeatThread")
    hb_thread.start()

    # Provision helper binaries in the background (never blocks startup).
    threading.Thread(target=ensure_binaries_async, daemon=True, name="BinaryProvisioner").start()

    # Self-healing: silently run the Doctor's auto-fix on startup (recreate folders,
    # repair a corrupt settings file, rebuild DB tables). Notify only if something
    # genuinely needs the user's attention.
    def startup_selfheal():
        try:
            from desktop.src.utils.doctor import run_diagnostics
            report = run_diagnostics(auto_fix=True)
            if report["summary"] == "fail":
                send_notification(
                    "Action needed",
                    "Some items need your attention. Open the tray menu → Run Doctor.",
                )
        except Exception as e:
            logger.warning(f"Startup self-heal skipped: {e}")
    threading.Thread(target=startup_selfheal, daemon=True, name="StartupDoctor").start()

    # Start background engine services
    event_queue.register_processor(publish_orchestrator.process_job)
    event_queue.start()
    download_watcher.start()

    # Start unified TCP pairing + chunked-transfer server on a daemon thread.
    try:
        bound_port = transfer_server.serve_in_thread()
        pairing_manager.port = bound_port
        logger.info(f"Receiver accepting pairing + transfers on port {bound_port}.")
    except Exception as e:
        logger.error(f"Failed to start transfer server: {e}")

    # Check for updates in non-blocking thread
    threading.Thread(target=trigger_update_notification_if_available, daemon=True).start()

    dashboard_window = None
    wizard_window = None

    def open_dashboard():
        nonlocal dashboard_window
        if dashboard_window is None:
            dashboard_window = DashboardWindow()
        dashboard_window.show()
        dashboard_window.raise_()

    def open_wizard():
        nonlocal wizard_window
        wizard_window = SetupWizard()
        wizard_window.show()
        wizard_window.raise_()

    # Initialize System Tray App
    tray_app = SystemTrayApp(app, open_dashboard_cb=open_dashboard, open_wizard_cb=open_wizard)

    splash.finish(None)

    startup_end = time.perf_counter()
    logger.info(f"{APP_NAME} ready in {startup_end - startup_start:.2f} seconds.")

    # Check setup completion status without force-killing the app
    if not db_manager.has_completed_setup():
        logger.info("First-run setup incomplete. Showing welcome guide + Setup Wizard...")
        try:
            from desktop.src.ui import guide
            guide.guide(
                None,
                "Welcome to PROJECT BLACKOUT!",
                "This app quietly receives videos from your phone and posts them for you — "
                "even on a weak connection. Setup takes about a minute.",
                steps=[
                    "Pair your phone (we'll show a QR code to scan).",
                    "Optionally connect YouTube / Instagram.",
                    "That's it — leave it running in the tray and you're done!",
                ],
                emoji="🎉",
            )
        except Exception as e:
            logger.warning(f"Welcome guide skipped: {e}")
        open_wizard()
        send_notification("Setup Required", f"{APP_NAME} is active in System Tray. Scan QR code to pair mobile app.")

    sys.exit(app.exec())

if __name__ == "__main__":
    main()
