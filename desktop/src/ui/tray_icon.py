"""
PROJECT BLACKOUT - System Tray App & Controller (PyQt6)

The tray is the everyday control center: everything a non-technical user needs is
one click away — Pair a Phone, run the Doctor, Restart, or Reset to defaults —
each with a friendly confirmation/guide popup.
"""
from PyQt6.QtWidgets import QApplication, QSystemTrayIcon, QMenu
from PyQt6.QtGui import QIcon, QAction, QColor, QPixmap, QPainter
from PyQt6.QtCore import QObject, QCoreApplication

from desktop.src.utils.constants import APP_NAME, APP_VERSION
from desktop.src.utils.logger import logger


def create_status_icon(color_hex: str = "#22c55e") -> QIcon:
    """Generates a dynamic status icon pixmap."""
    pixmap = QPixmap(32, 32)
    pixmap.fill(QColor("transparent"))
    painter = QPainter(pixmap)
    painter.setRenderHint(QPainter.RenderHint.Antialiasing)
    painter.setBrush(QColor(color_hex))
    painter.setPen(QColor("#0f172a"))
    painter.drawEllipse(4, 4, 24, 24)
    painter.end()
    return QIcon(pixmap)


class SystemTrayApp(QObject):
    def __init__(self, app: QApplication, open_dashboard_cb=None, open_wizard_cb=None):
        super().__init__()
        self.app = app
        self.open_dashboard_cb = open_dashboard_cb
        self.open_wizard_cb = open_wizard_cb
        self._dialogs = []  # keep references so dialogs aren't garbage-collected

        self.tray = QSystemTrayIcon()
        self.tray.setIcon(create_status_icon("#22c55e"))  # Green Idle
        self.tray.setToolTip(f"{APP_NAME} v{APP_VERSION} - Listening for Transfers")

        self._build_menu()
        self.tray.show()
        logger.info("System Tray icon initialized and visible.")

    def _build_menu(self):
        menu = QMenu()

        pair_action = QAction("📲 Pair a Phone", self.app)
        pair_action.triggered.connect(self.open_pairing)
        menu.addAction(pair_action)

        open_dash_action = QAction("📊 Open Dashboard", self.app)
        open_dash_action.triggered.connect(self._on_open_dashboard)
        menu.addAction(open_dash_action)

        menu.addSeparator()

        doctor_action = QAction("🩺 Run Doctor (fix problems)", self.app)
        doctor_action.triggered.connect(self.open_doctor)
        menu.addAction(doctor_action)

        restart_action = QAction("🔄 Restart Backend", self.app)
        restart_action.triggered.connect(self.restart_backend)
        menu.addAction(restart_action)

        reset_action = QAction("♻️ Reset Settings to Default", self.app)
        reset_action.triggered.connect(self.reset_settings)
        menu.addAction(reset_action)

        wizard_action = QAction("🧙 Run Setup Wizard", self.app)
        wizard_action.triggered.connect(self._on_run_wizard)
        menu.addAction(wizard_action)

        menu.addSeparator()

        quit_action = QAction("❌ Quit BLACKOUT", self.app)
        quit_action.triggered.connect(self._on_quit)
        menu.addAction(quit_action)

        self.tray.setContextMenu(menu)

    def set_status(self, state: str):
        states = {
            "idle": ("#22c55e", "🟢 Idle / Listening"),
            "downloading": ("#3b82f6", "🔵 Receiving Video..."),
            "processing": ("#eab308", "🟡 Converting Video..."),
            "publishing": ("#a855f7", "🟣 Publishing to Socials..."),
            "paused": ("#64748b", "⏸️ Receiving Paused"),
            "error": ("#ef4444", "🔴 Error State"),
        }
        color, desc = states.get(state, ("#22c55e", "Idle"))
        self.tray.setIcon(create_status_icon(color))
        self.tray.setToolTip(f"{APP_NAME} - {desc}")
        logger.info(f"Tray status changed: {state}")

    # --- one-click actions -------------------------------------------------
    def open_pairing(self):
        try:
            from desktop.src.ui.pairing_dialog import PairingDialog
            dlg = PairingDialog()
            self._dialogs.append(dlg)
            dlg.show()
            dlg.raise_()
        except Exception as e:
            logger.error(f"Could not open pairing window: {e}")

    def open_doctor(self):
        try:
            from desktop.src.ui.doctor_dialog import DoctorDialog
            dlg = DoctorDialog()
            self._dialogs.append(dlg)
            dlg.show()
            dlg.raise_()
        except Exception as e:
            logger.error(f"Could not open Doctor: {e}")

    def restart_backend(self):
        from desktop.src.ui import guide
        from desktop.src.utils import app_control
        if guide.confirm(
            None, "Restart Backend?",
            "This closes and reopens PROJECT BLACKOUT. Any in-progress transfer resumes "
            "automatically afterward. It only takes a couple of seconds.",
            ok_text="Yes, restart", emoji="🔄",
        ):
            self.set_status("paused")
            if app_control.request_restart():
                QCoreApplication.quit()
            else:
                guide.error(None, "Restart failed",
                            "Couldn't start a fresh copy automatically.",
                            ["Close BLACKOUT from the tray (Quit).",
                             "Double-click the “PROJECT BLACKOUT” shortcut, or Restart-Backend.bat."])

    def reset_settings(self):
        from desktop.src.ui import guide
        from desktop.src.core.config_manager import config_manager
        if guide.confirm(
            None, "Reset settings to default?",
            "This puts every setting back to how it started. Your current settings are "
            "backed up first, so nothing is lost. Paired phones and history are kept.",
            ok_text="Yes, reset", emoji="♻️",
        ):
            if config_manager.reset_to_defaults():
                guide.success(None, "Settings reset",
                              "All settings are back to default.",
                              ["Use “Restart Backend” so the changes take full effect."])
            else:
                guide.error(None, "Reset failed",
                            "Couldn't reset the settings automatically.",
                            ["Run the Doctor from the tray menu — it can repair the settings file."])

    def _on_open_dashboard(self):
        if self.open_dashboard_cb:
            self.open_dashboard_cb()

    def _on_run_wizard(self):
        if self.open_wizard_cb:
            self.open_wizard_cb()

    def _on_quit(self):
        from desktop.src.ui import guide
        if guide.confirm(
            None, "Quit PROJECT BLACKOUT?",
            "While closed, your laptop won't receive videos from your phone. "
            "You can reopen it any time from the Desktop shortcut.",
            ok_text="Quit", cancel_text="Keep running", emoji="❌",
        ):
            QCoreApplication.quit()
