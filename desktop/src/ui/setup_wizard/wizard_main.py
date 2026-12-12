"""
PROJECT BLACKOUT - Real First-Run Setup Wizard UI (PyQt6)
"""
from PyQt6.QtWidgets import (
    QWizard, QWizardPage, QVBoxLayout, QLabel, QPushButton,
    QLineEdit, QFileDialog, QCheckBox, QMessageBox
)
from PyQt6.QtGui import QPixmap, QFont
from PyQt6.QtCore import Qt

from desktop.src.utils.constants import APP_NAME
from desktop.src.core.pairing import pairing_manager
from desktop.src.publishing.youtube_uploader import youtube_uploader
from desktop.src.publishing.instagram_uploader import instagram_uploader
from desktop.src.utils.logger import logger

class WelcomePage(QWizardPage):
    def __init__(self):
        super().__init__()
        self.setTitle("Welcome to PROJECT BLACKOUT")
        layout = QVBoxLayout()

        lbl_title = QLabel(f"🕶️ {APP_NAME}")
        lbl_title.setFont(QFont("Arial", 18, QFont.Weight.Bold))
        layout.addWidget(lbl_title)

        lbl_desc = QLabel(
            "An automated, zero-touch companion app that receives video torrents "
            "from your paired mobile device and automatically publishes them to YouTube & Instagram."
        )
        lbl_desc.setWordWrap(True)
        layout.addWidget(lbl_desc)

        self.setLayout(layout)

class PairingPage(QWizardPage):
    def __init__(self):
        super().__init__()
        self.setTitle("Step 2: Mobile Device Pairing")
        layout = QVBoxLayout()

        lbl_inst = QLabel("Scan this QR code from your BLACKOUT mobile app to pair with this PC:")
        layout.addWidget(lbl_inst)

        self.qr_label = QLabel()
        self.qr_label.setAlignment(Qt.AlignmentFlag.AlignCenter)
        layout.addWidget(self.qr_label)

        self.pin_label = QLabel()
        self.pin_label.setFont(QFont("Arial", 14, QFont.Weight.Bold))
        self.pin_label.setAlignment(Qt.AlignmentFlag.AlignCenter)
        layout.addWidget(self.pin_label)

        self.setLayout(layout)

    def initializePage(self):
        qr_path = pairing_manager.generate_pairing_qr()
        pixmap = QPixmap(str(qr_path))
        self.qr_label.setPixmap(pixmap.scaled(220, 220, Qt.AspectRatioMode.KeepAspectRatio))
        self.pin_label.setText(f"Pairing PIN: {pairing_manager.pairing_pin}")

class YouTubeSetupPage(QWizardPage):
    def __init__(self):
        super().__init__()
        self.setTitle("Step 3: YouTube Account Setup")
        layout = QVBoxLayout()

        intro = QLabel("The easiest way is the guided connect — it walks you through every step "
                       "and opens the right pages for you.")
        intro.setWordWrap(True)
        layout.addWidget(intro)
        btn_guided = QPushButton("🚀 Guided Connect (recommended)")
        btn_guided.clicked.connect(self._open_guided)
        layout.addWidget(btn_guided)

        lbl = QLabel("Or, if you already downloaded it, upload your client_secret.json file:")
        layout.addWidget(lbl)

        btn_browse = QPushButton("📁 Select client_secret.json")
        btn_browse.clicked.connect(self._browse_file)
        layout.addWidget(btn_browse)

        btn_auth = QPushButton("🔐 Authenticate with YouTube")
        btn_auth.clicked.connect(self._authenticate)
        layout.addWidget(btn_auth)

        self.status_lbl = QLabel("Status: Not configured (Optional)")
        layout.addWidget(self.status_lbl)

        self.setLayout(layout)

    def _browse_file(self):
        path, _ = QFileDialog.getOpenFileName(self, "Select YouTube Client Secret JSON", "", "JSON Files (*.json)")
        if path:
            ok, msg = youtube_uploader.save_client_secret(path)
            self.status_lbl.setText(("✅ " if ok else "⚠️ ") + msg)

    def _authenticate(self):
        ok, msg, info = youtube_uploader.connect_interactive()
        if ok:
            QMessageBox.information(self, "YouTube Connected", msg)
            self.status_lbl.setText(f"Status: ✅ {msg}")
        else:
            QMessageBox.warning(self, "YouTube", msg)

    def _open_guided(self):
        from desktop.src.ui.youtube_connect_dialog import YouTubeConnectDialog
        dlg = YouTubeConnectDialog(self)
        dlg.exec()
        if youtube_uploader.is_connected():
            self.status_lbl.setText("Status: ✅ Connected")

class InstagramSetupPage(QWizardPage):
    def __init__(self):
        super().__init__()
        self.setTitle("Step 4: Instagram Account Setup")
        layout = QVBoxLayout()

        intro = QLabel("Recommended: use the guided connect — it explains each step and validates "
                       "everything for you.")
        intro.setWordWrap(True)
        layout.addWidget(intro)
        btn_guided = QPushButton("🚀 Guided Connect (recommended)")
        btn_guided.clicked.connect(self._open_guided)
        layout.addWidget(btn_guided)

        layout.addWidget(QLabel("Or enter your details manually:"))
        layout.addWidget(QLabel("Access Token:"))
        self.txt_token = QLineEdit()
        layout.addWidget(self.txt_token)

        layout.addWidget(QLabel("Instagram Business Account ID:"))
        self.txt_account = QLineEdit()
        layout.addWidget(self.txt_account)

        btn_test = QPushButton("⚡ Test Connection")
        btn_test.clicked.connect(self._test_connection)
        layout.addWidget(btn_test)

        self.status_lbl = QLabel("Status: Not configured (Optional)")
        layout.addWidget(self.status_lbl)

        self.setLayout(layout)

    def _test_connection(self):
        token = self.txt_token.text().strip()
        account_id = self.txt_account.text().strip()

        if not token or not account_id:
            QMessageBox.warning(self, "Instagram Test", "Please provide both Access Token and Account ID.")
            return

        ok, msg, _ = instagram_uploader.save_credentials(token, account_id)
        if ok:
            QMessageBox.information(self, "Instagram", f"Success! {msg}")
            self.status_lbl.setText(f"Status: ✅ {msg}")
        else:
            QMessageBox.warning(self, "Instagram", f"Could not connect: {msg}")

    def _open_guided(self):
        from desktop.src.ui.instagram_connect_dialog import InstagramConnectDialog
        dlg = InstagramConnectDialog(self)
        dlg.exec()
        if instagram_uploader.is_connected():
            self.status_lbl.setText("Status: ✅ Connected")

class FinishPage(QWizardPage):
    def __init__(self):
        super().__init__()
        self.setTitle("Step 5: Setup Complete!")
        layout = QVBoxLayout()

        lbl = QLabel("Setup is finished! BLACKOUT will now run silently in your system tray.")
        lbl.setWordWrap(True)
        layout.addWidget(lbl)

        self.chk_autostart = QCheckBox("Launch on Windows Startup")
        self.chk_autostart.setChecked(True)
        layout.addWidget(self.chk_autostart)

        self.setLayout(layout)

class SetupWizard(QWizard):
    def __init__(self, parent=None):
        super().__init__(parent)
        self.setWindowTitle(f"{APP_NAME} - Setup Wizard")
        self.resize(550, 420)

        self.addPage(WelcomePage())
        self.addPage(PairingPage())
        self.addPage(YouTubeSetupPage())
        self.addPage(InstagramSetupPage())
        self.addPage(FinishPage())

        logger.info("Setup Wizard launched.")
