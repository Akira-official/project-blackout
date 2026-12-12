"""
PROJECT BLACKOUT - Guided "Connect Instagram" flow.

Instagram publishing needs a Business/Creator account + a Meta app + a token.
This walks the user through it, validates what they paste, upgrades their token
to a long-lived one automatically, and shows the connected @handle.
"""
from PyQt6.QtWidgets import (
    QDialog, QVBoxLayout, QHBoxLayout, QLabel, QPushButton, QFrame, QLineEdit
)
from PyQt6.QtCore import Qt, QThread, pyqtSignal, QUrl
from PyQt6.QtGui import QDesktopServices

from desktop.src.ui import theme, guide
from desktop.src.publishing.instagram_uploader import instagram_uploader

STEPS = [
    "In the Instagram app, switch your account to Business or Creator, and link it to a Facebook Page.",
    "Open Meta for Developers and create an app (type: Business).",
    "Add the “Instagram Graph API” product to the app.",
    "In the Graph API Explorer, generate a User Token with permissions: instagram_basic, "
    "instagram_content_publish, pages_show_list, pages_read_engagement.",
    "Find your Instagram Business Account ID (Explorer → me/accounts → instagram_business_account).",
    "Paste the four values below and click “Test & Connect”.",
]
LINKS = [
    ("Meta for Developers", "https://developers.facebook.com/apps/"),
    ("Graph API Explorer", "https://developers.facebook.com/tools/explorer/"),
]


class _ConnectWorker(QThread):
    done = pyqtSignal(bool, str, object)

    def __init__(self, token, ig_id, app_id, app_secret):
        super().__init__()
        self.token, self.ig_id, self.app_id, self.app_secret = token, ig_id, app_id, app_secret

    def run(self):
        ok, msg, data = instagram_uploader.save_credentials(
            self.token, self.ig_id, self.app_id, self.app_secret)
        self.done.emit(ok, msg, data)


class InstagramConnectDialog(QDialog):
    def __init__(self, parent=None):
        super().__init__(parent)
        self.setWindowTitle("Connect Instagram")
        self.setMinimumSize(560, 720)
        self.setStyleSheet(theme.window_css())
        self._worker = None

        root = QVBoxLayout(self)
        root.setContentsMargins(24, 22, 24, 22)
        root.setSpacing(12)

        title = QLabel("📸  Connect Your Instagram")
        title.setStyleSheet(f"font-size: 21px; font-weight: 800; color: {theme.TEXT};")
        root.addWidget(title)

        sub = QLabel("A one-time setup. The buttons below open the exact pages you need.")
        sub.setWordWrap(True)
        sub.setStyleSheet(f"color: {theme.MUTED}; font-size: 13px;")
        root.addWidget(sub)

        card = QFrame(); card.setStyleSheet(theme.card_css())
        cl = QVBoxLayout(card); cl.setContentsMargins(18, 14, 18, 16); cl.setSpacing(8)
        head = QLabel("How to get your credentials")
        head.setStyleSheet(f"color: {theme.MUTED}; font-weight: 700; font-size: 12px;")
        cl.addWidget(head)
        for i, step in enumerate(STEPS, 1):
            row = QLabel(f"<span style='color:{theme.ACCENT}; font-weight:800;'>{i}.</span>&nbsp;&nbsp;{step}")
            row.setTextFormat(Qt.TextFormat.RichText); row.setWordWrap(True)
            row.setStyleSheet("font-size: 12.5px;")
            cl.addWidget(row)
        links = QHBoxLayout(); links.setSpacing(8)
        for label, url in LINKS:
            b = QPushButton("🔗 " + label)
            b.setStyleSheet(theme.ghost_button_css())
            b.clicked.connect(lambda _, u=url: QDesktopServices.openUrl(QUrl(u)))
            links.addWidget(b)
        cl.addLayout(links)
        root.addWidget(card)

        # Input fields
        self.f_app_id = self._field(root, "App ID (from your Meta app)")
        self.f_app_secret = self._field(root, "App Secret (Meta app → Settings → Basic)", password=True)
        self.f_token = self._field(root, "Access Token (from Graph API Explorer)", password=True)
        self.f_account = self._field(root, "Instagram Business Account ID")

        self.connect_btn = QPushButton("⚡ Test & Connect")
        self.connect_btn.setStyleSheet(theme.primary_button_css())
        self.connect_btn.clicked.connect(self.do_connect)
        root.addWidget(self.connect_btn)

        self.status = QLabel()
        self.status.setWordWrap(True)
        self.status.setStyleSheet(f"font-size: 14px; font-weight: 600; color: {theme.MUTED};")
        root.addWidget(self.status)

        root.addStretch()
        bottom = QHBoxLayout()
        self.disconnect_btn = QPushButton("Disconnect")
        self.disconnect_btn.setStyleSheet(theme.danger_button_css())
        self.disconnect_btn.clicked.connect(self.do_disconnect)
        close_btn = QPushButton("Close")
        close_btn.setStyleSheet(theme.ghost_button_css())
        close_btn.clicked.connect(self.accept)
        bottom.addWidget(self.disconnect_btn)
        bottom.addStretch()
        bottom.addWidget(close_btn)
        root.addLayout(bottom)

        self.refresh_status()

    def _field(self, root, label, password=False):
        lbl = QLabel(label)
        lbl.setStyleSheet(f"color: {theme.TEXT}; font-size: 12.5px; font-weight: 600;")
        root.addWidget(lbl)
        edit = QLineEdit()
        if password:
            edit.setEchoMode(QLineEdit.EchoMode.Password)
        edit.setStyleSheet(
            f"QLineEdit {{ background: {theme.SURFACE}; border: 1px solid {theme.BORDER}; "
            f"border-radius: 8px; padding: 9px; color: {theme.TEXT}; }} "
            f"QLineEdit:focus {{ border-color: {theme.ACCENT}; }}")
        root.addWidget(edit)
        return edit

    def showEvent(self, event):
        super().showEvent(event)
        theme.fade_in(self)

    def refresh_status(self):
        connected = instagram_uploader.is_connected()
        self.disconnect_btn.setVisible(connected)
        if connected:
            self.status.setText("✅  Instagram is connected. Reels will publish automatically.")
            self.status.setStyleSheet(f"font-size: 14px; font-weight: 700; color: {theme.OK};")
        else:
            self.status.setText("Not connected yet. Fill in the four values and click “Test & Connect”.")
            self.status.setStyleSheet(f"font-size: 14px; font-weight: 600; color: {theme.MUTED};")

    def do_connect(self):
        if self._worker and self._worker.isRunning():
            return
        token = self.f_token.text().strip()
        ig_id = self.f_account.text().strip()
        if not token or not ig_id:
            guide.error(self, "Missing details",
                        "Please fill in at least the Access Token and Instagram Account ID.")
            return
        self.connect_btn.setEnabled(False)
        self.status.setText("⏳  Checking your credentials with Instagram…")
        self.status.setStyleSheet(f"font-size: 14px; font-weight: 700; color: {theme.ACCENT};")
        self._worker = _ConnectWorker(token, ig_id, self.f_app_id.text().strip(), self.f_app_secret.text().strip())
        self._worker.done.connect(self._on_done)
        self._worker.start()

    def _on_done(self, ok, msg, data):
        self.connect_btn.setEnabled(True)
        if ok:
            guide.success(self, "Instagram connected!", msg,
                          ["You're done — Reels will publish automatically.",
                           "Tip: providing App ID + Secret makes the connection last ~60 days."])
        else:
            guide.error(self, "Couldn't connect", msg,
                        ["Double-check the Access Token hasn't expired.",
                         "Confirm the account is a Business/Creator linked to a Facebook Page.",
                         "Make sure the token has instagram_content_publish permission."])
        self.refresh_status()

    def do_disconnect(self):
        if guide.confirm(self, "Disconnect Instagram?",
                         "The app will stop publishing Reels until you reconnect.",
                         ok_text="Disconnect", emoji="📸"):
            instagram_uploader.disconnect()
            self.refresh_status()
