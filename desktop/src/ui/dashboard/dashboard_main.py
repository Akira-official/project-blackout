"""
PROJECT BLACKOUT - Desktop Receiver Management Dashboard Window
"""
import sys
import os
import webbrowser
from PyQt6.QtWidgets import (
    QMainWindow, QWidget, QVBoxLayout, QHBoxLayout, QTabWidget,
    QTableWidget, QTableWidgetItem, QLabel, QPushButton, QTextEdit,
    QHeaderView, QMessageBox, QFrame
)
from PyQt6.QtCore import QTimer, Qt, QUrl
from PyQt6.QtGui import QColor, QFont, QDesktopServices

from desktop.src.utils.constants import APP_NAME, APP_VERSION, LOG_FILE_PATH
from desktop.src.database.db_init import db_manager
from desktop.src.core.pairing import pairing_manager
from desktop.src.core.torrent_engine import torrent_engine
from desktop.src.utils.diagnostics import export_diagnostic_report
from desktop.src.ui import theme, guide

class DashboardWindow(QMainWindow):
    def __init__(self):
        super().__init__()
        self.setWindowTitle(f"{APP_NAME} v{APP_VERSION} — Management Dashboard")
        self.resize(900, 600)
        self.init_ui()

        # Data Refresh Timer (Every 3 seconds)
        self.refresh_timer = QTimer()
        self.refresh_timer.timeout.connect(self.refresh_data)
        self.refresh_timer.start(3000)

    def init_ui(self):
        main_widget = QWidget()
        self.setCentralWidget(main_widget)
        main_layout = QVBoxLayout(main_widget)
        main_layout.setContentsMargins(12, 12, 12, 12)

        # Header Bar
        header_layout = QHBoxLayout()
        title_label = QLabel(f"🕶️ {APP_NAME} Control Center")
        title_label.setFont(QFont("Segoe UI", 16, QFont.Weight.Bold))
        title_label.setStyleSheet("color: #00D4FF;")

        self.status_badge = QLabel("● SERVER ONLINE")
        self.status_badge.setStyleSheet("color: #22C55E; font-weight: bold;")

        header_layout.addWidget(title_label)
        header_layout.addStretch()
        header_layout.addWidget(self.status_badge)
        main_layout.addLayout(header_layout)

        # Tabs
        self.tabs = QTabWidget()
        self.tabs.setStyleSheet("""
            QTabWidget::pane { border: 1px solid #334155; background: #0F172A; }
            QTabBar::tab { background: #1E293B; color: #94A3B8; padding: 8px 16px; font-weight: bold; }
            QTabBar::tab:selected { background: #00D4FF; color: #0F172A; }
        """)

        self.tab_history = QWidget()
        self.tab_pairing = QWidget()
        self.tab_accounts = QWidget()
        self.tab_logs = QWidget()
        self.tab_help = QWidget()

        self.tabs.addTab(self.tab_history, "📋 Job History")
        self.tabs.addTab(self.tab_pairing, "📱 Paired Devices")
        self.tabs.addTab(self.tab_accounts, "🔗 Publishing Accounts")
        self.tabs.addTab(self.tab_logs, "📜 Live Logs")
        self.tabs.addTab(self.tab_help, "❓ Help & Diagnostics")

        main_layout.addWidget(self.tabs)

        self.setup_history_tab()
        self.setup_pairing_tab()
        self.setup_accounts_tab()
        self.setup_logs_tab()
        self.setup_help_tab()

        # Status Bar
        nat_info = torrent_engine.detect_nat_type()
        self.statusBar().showMessage(f"Socket Port: {pairing_manager.port} | Network: {nat_info['status_text']}")

    def setup_history_tab(self):
        layout = QVBoxLayout(self.tab_history)

        self.table = QTableWidget()
        self.table.setColumnCount(6)
        self.table.setHorizontalHeaderLabels(["ID", "Title", "Status", "YouTube URL", "Instagram URL", "Created At"])
        self.table.horizontalHeader().setSectionResizeMode(QHeaderView.ResizeMode.Stretch)
        self.table.setStyleSheet("""
            QTableWidget { background-color: #0F172A; color: #F8FAFC; gridline-color: #334155; }
            QHeaderView::section { background-color: #1E293B; color: #00D4FF; font-weight: bold; border: 1px solid #334155; }
        """)
        self.table.cellDoubleClicked.connect(self.on_cell_double_clicked)
        layout.addWidget(self.table)

    def setup_pairing_tab(self):
        layout = QVBoxLayout(self.tab_pairing)

        self.devices_table = QTableWidget()
        self.devices_table.setColumnCount(4)
        self.devices_table.setHorizontalHeaderLabels(["Device ID", "Device Name", "IP Address", "Paired At"])
        self.devices_table.horizontalHeader().setSectionResizeMode(QHeaderView.ResizeMode.Stretch)
        layout.addWidget(self.devices_table)

        btn_layout = QHBoxLayout()
        btn_repair = QPushButton("🔄 Generate New Pairing QR Code")
        btn_repair.setStyleSheet("background-color: #00D4FF; color: #0F172A; font-weight: bold; padding: 8px;")
        btn_repair.clicked.connect(self.generate_new_qr)

        btn_unpair = QPushButton("❌ Unpair Selected Device")
        btn_unpair.setStyleSheet("background-color: #EF4444; color: #FFFFFF; font-weight: bold; padding: 8px;")
        btn_unpair.clicked.connect(self.unpair_device)

        btn_layout.addWidget(btn_repair)
        btn_layout.addWidget(btn_unpair)
        layout.addLayout(btn_layout)

    def setup_accounts_tab(self):
        layout = QVBoxLayout(self.tab_accounts)
        layout.setSpacing(14)
        layout.setContentsMargins(6, 6, 6, 6)

        intro = QLabel("Connect the accounts you want your videos posted to. "
                       "Each is a guided, one-time setup.")
        intro.setWordWrap(True)
        intro.setStyleSheet("color: #94A3B8; font-size: 13px;")
        layout.addWidget(intro)

        # YouTube card
        self.yt_status_lbl = QLabel()
        yt_card = self._account_card(
            "▶️  YouTube", "Auto-upload received videos to your channel.",
            self.yt_status_lbl, "🔐 Connect / Manage", self.open_youtube_connect)
        layout.addWidget(yt_card)

        # Instagram card
        self.ig_status_lbl = QLabel()
        ig_card = self._account_card(
            "📸  Instagram", "Auto-publish received videos as Reels.",
            self.ig_status_lbl, "🔐 Connect / Manage", self.open_instagram_connect)
        layout.addWidget(ig_card)

        layout.addStretch()
        self.update_account_status()

    def _account_card(self, title, desc, status_lbl, btn_text, on_click):
        from PyQt6.QtWidgets import QFrame
        card = QFrame()
        card.setStyleSheet(theme.card_css())
        v = QVBoxLayout(card)
        v.setContentsMargins(18, 16, 18, 16)
        v.setSpacing(6)
        t = QLabel(title)
        t.setStyleSheet(f"font-size: 17px; font-weight: 800; color: {theme.TEXT};")
        v.addWidget(t)
        d = QLabel(desc)
        d.setStyleSheet(f"color: {theme.MUTED}; font-size: 12.5px;")
        d.setWordWrap(True)
        v.addWidget(d)
        status_lbl.setStyleSheet(f"font-size: 13.5px; font-weight: 700; color: {theme.MUTED};")
        v.addWidget(status_lbl)
        row = QHBoxLayout()
        btn = QPushButton(btn_text)
        btn.setStyleSheet(theme.primary_button_css())
        btn.clicked.connect(on_click)
        row.addWidget(btn)
        row.addStretch()
        v.addLayout(row)
        return card

    def update_account_status(self):
        try:
            from desktop.src.publishing.youtube_uploader import youtube_uploader
            from desktop.src.publishing.instagram_uploader import instagram_uploader
            if youtube_uploader.is_connected():
                self.yt_status_lbl.setText("✅ Connected")
                self.yt_status_lbl.setStyleSheet(f"font-size: 13.5px; font-weight: 700; color: {theme.OK};")
            elif youtube_uploader.has_client_secret():
                self.yt_status_lbl.setText("◐ Credentials added — click Connect to sign in")
                self.yt_status_lbl.setStyleSheet(f"font-size: 13.5px; font-weight: 700; color: {theme.WARN};")
            else:
                self.yt_status_lbl.setText("○ Not connected")
                self.yt_status_lbl.setStyleSheet(f"font-size: 13.5px; font-weight: 700; color: {theme.MUTED};")

            if instagram_uploader.is_connected():
                self.ig_status_lbl.setText("✅ Connected")
                self.ig_status_lbl.setStyleSheet(f"font-size: 13.5px; font-weight: 700; color: {theme.OK};")
            else:
                self.ig_status_lbl.setText("○ Not connected")
                self.ig_status_lbl.setStyleSheet(f"font-size: 13.5px; font-weight: 700; color: {theme.MUTED};")
        except Exception:
            pass

    def open_youtube_connect(self):
        from desktop.src.ui.youtube_connect_dialog import YouTubeConnectDialog
        self._yt_dlg = YouTubeConnectDialog(self)
        self._yt_dlg.finished.connect(lambda _: self.update_account_status())
        self._yt_dlg.show()

    def open_instagram_connect(self):
        from desktop.src.ui.instagram_connect_dialog import InstagramConnectDialog
        self._ig_dlg = InstagramConnectDialog(self)
        self._ig_dlg.finished.connect(lambda _: self.update_account_status())
        self._ig_dlg.show()

    def setup_logs_tab(self):
        layout = QVBoxLayout(self.tab_logs)
        self.log_text = QTextEdit()
        self.log_text.setReadOnly(True)
        self.log_text.setStyleSheet("background-color: #050811; color: #38BDF8; font-family: Consolas; font-size: 11px;")
        layout.addWidget(self.log_text)

    def setup_help_tab(self):
        layout = QVBoxLayout(self.tab_help)
        layout.setSpacing(12)

        info_label = QLabel("Quick Actions — everything is one click")
        info_label.setFont(QFont("Segoe UI", 13, QFont.Weight.Bold))
        info_label.setStyleSheet("color: #00D4FF;")
        layout.addWidget(info_label)

        # One-click action grid
        row1 = QHBoxLayout()
        btn_pair = QPushButton("📲 Pair a Phone")
        btn_pair.setStyleSheet(theme.primary_button_css())
        btn_pair.clicked.connect(self.open_pairing)
        btn_doctor = QPushButton("🩺 Run Doctor")
        btn_doctor.setStyleSheet(theme.primary_button_css())
        btn_doctor.clicked.connect(self.open_doctor)
        row1.addWidget(btn_pair)
        row1.addWidget(btn_doctor)
        layout.addLayout(row1)

        row2 = QHBoxLayout()
        btn_restart = QPushButton("🔄 Restart Backend")
        btn_restart.setStyleSheet(theme.ghost_button_css())
        btn_restart.clicked.connect(self.restart_backend)
        btn_reset = QPushButton("♻️ Reset to Default")
        btn_reset.setStyleSheet(theme.ghost_button_css())
        btn_reset.clicked.connect(self.reset_settings)
        row2.addWidget(btn_restart)
        row2.addWidget(btn_reset)
        layout.addLayout(row2)

        desc = QLabel(
            "Having trouble? Run the Doctor — it checks everything and fixes common "
            "problems automatically. You can also export a diagnostic report (it hides "
            "your passwords and tokens) to share when asking for help."
        )
        desc.setStyleSheet("color: #94A3B8;")
        desc.setWordWrap(True)
        layout.addWidget(desc)

        btn_diag = QPushButton("🛠️ Export Diagnostic Report to Desktop")
        btn_diag.setStyleSheet(theme.ghost_button_css())
        btn_diag.clicked.connect(self.export_diagnostics)
        layout.addWidget(btn_diag)

        layout.addStretch()

    # --- one-click handlers ------------------------------------------------
    def open_pairing(self):
        from desktop.src.ui.pairing_dialog import PairingDialog
        self._pair_dlg = PairingDialog(self)
        self._pair_dlg.show()

    def open_doctor(self):
        from desktop.src.ui.doctor_dialog import DoctorDialog
        self._doctor_dlg = DoctorDialog(self)
        self._doctor_dlg.show()

    def restart_backend(self):
        from desktop.src.utils import app_control
        from PyQt6.QtCore import QCoreApplication
        if guide.confirm(self, "Restart Backend?",
                         "This closes and reopens PROJECT BLACKOUT. In-progress transfers "
                         "resume automatically. Takes a couple of seconds.",
                         ok_text="Yes, restart", emoji="🔄"):
            if app_control.request_restart():
                QCoreApplication.quit()
            else:
                guide.error(self, "Restart failed", "Couldn't restart automatically.",
                            ["Quit from the tray, then reopen the Desktop shortcut."])

    def reset_settings(self):
        from desktop.src.core.config_manager import config_manager
        if guide.confirm(self, "Reset settings to default?",
                         "Puts every setting back to how it started (current settings are "
                         "backed up first). Paired phones and history are kept.",
                         ok_text="Yes, reset", emoji="♻️"):
            if config_manager.reset_to_defaults():
                guide.success(self, "Settings reset", "All settings are back to default.",
                              ["Use “Restart Backend” so the changes take full effect."])
            else:
                guide.error(self, "Reset failed", "Couldn't reset settings.",
                            ["Run the Doctor — it can repair the settings file."])

    def showEvent(self, event):
        super().showEvent(event)
        theme.fade_in(self, 350)

    def export_diagnostics(self):
        try:
            path = export_diagnostic_report()
            QMessageBox.information(self, "Diagnostic Report Exported", f"Diagnostic report exported successfully to:\n{path}\n\nOpened in Notepad.")
        except Exception as e:
            QMessageBox.warning(self, "Export Failed", f"Could not export diagnostic report: {e}")

    def refresh_data(self):
        jobs = db_manager.get_all_jobs()
        self.table.setRowCount(len(jobs))
        for row, job in enumerate(jobs):
            self.table.setItem(row, 0, QTableWidgetItem(job.id[:8]))
            self.table.setItem(row, 1, QTableWidgetItem(job.title or "Untitled"))
            self.table.setItem(row, 2, QTableWidgetItem(job.status))

            yt_item = QTableWidgetItem(job.youtube_url or "N/A")
            if job.youtube_url:
                yt_item.setForeground(QColor("#38BDF8"))
            self.table.setItem(row, 3, yt_item)

            ig_item = QTableWidgetItem(job.instagram_url or "N/A")
            if job.instagram_url:
                ig_item.setForeground(QColor("#E1306C"))
            self.table.setItem(row, 4, ig_item)

            self.table.setItem(row, 5, QTableWidgetItem(job.created_at[:19]))

        devices = db_manager.get_paired_devices()
        self.devices_table.setRowCount(len(devices))
        for row, dev in enumerate(devices):
            self.devices_table.setItem(row, 0, QTableWidgetItem(dev.device_id[:8]))
            self.devices_table.setItem(row, 1, QTableWidgetItem(dev.device_name))
            self.devices_table.setItem(row, 2, QTableWidgetItem(dev.ip_address))
            self.devices_table.setItem(row, 3, QTableWidgetItem(dev.paired_at[:19]))

        if LOG_FILE_PATH.exists():
            try:
                with open(LOG_FILE_PATH, "r", encoding="utf-8") as f:
                    lines = f.readlines()
                    self.log_text.setText("".join(lines[-100:]))
            except Exception:
                pass

    def on_cell_double_clicked(self, row, col):
        if col in (3, 4):
            item = self.table.item(row, col)
            url_str = item.text()
            if url_str.startswith("http"):
                QDesktopServices.openUrl(QUrl(url_str))

    def generate_new_qr(self):
        pairing_manager.generate_pairing_qr()
        QMessageBox.information(self, "Pairing QR Regenerated", "Generated new 5-minute single-use QR Code.")

    def unpair_device(self):
        curr_row = self.devices_table.currentRow()
        if curr_row >= 0:
            dev_id_item = self.devices_table.item(curr_row, 0)
            if dev_id_item:
                db_manager.remove_paired_device(dev_id_item.text())
                QMessageBox.information(self, "Device Unpaired", "Selected device unpair command processed.")
                self.refresh_data()
