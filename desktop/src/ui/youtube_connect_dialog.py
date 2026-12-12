"""
PROJECT BLACKOUT - Guided "Connect YouTube" flow.

Walks a non-technical user click-by-click through creating their own free Google
credentials (required because the app is self-hosted — there is no shared server),
then does the one-time sign-in and shows their channel. Links open the exact
Google pages; the OAuth consent runs off the UI thread so nothing freezes.
"""
from PyQt6.QtWidgets import (
    QDialog, QVBoxLayout, QHBoxLayout, QLabel, QPushButton, QFrame, QFileDialog
)
from PyQt6.QtCore import Qt, QThread, pyqtSignal, QUrl
from PyQt6.QtGui import QDesktopServices

from desktop.src.ui import theme, guide
from desktop.src.publishing.youtube_uploader import youtube_uploader

STEPS = [
    "Open the Google Cloud Console and create a new (free) project.",
    "Enable “YouTube Data API v3” for that project.",
    "Configure the OAuth consent screen: choose “External”, and add your own Google address under “Test users”.",
    "Create credentials → “OAuth client ID” → application type “Desktop app” → Download the JSON.",
    "Below, click “Select client_secret.json” and pick that downloaded file.",
    "Click “Connect YouTube” and sign in — that's it!",
]
LINKS = [
    ("Google Cloud Console", "https://console.cloud.google.com/projectcreate"),
    ("Enable YouTube API", "https://console.cloud.google.com/apis/library/youtube.googleapis.com"),
    ("OAuth consent screen", "https://console.cloud.google.com/apis/credentials/consent"),
    ("Create credentials", "https://console.cloud.google.com/apis/credentials"),
]


class _ConnectWorker(QThread):
    done = pyqtSignal(bool, str, object)

    def run(self):
        ok, msg, info = youtube_uploader.connect_interactive()
        self.done.emit(ok, msg, info)


class YouTubeConnectDialog(QDialog):
    def __init__(self, parent=None):
        super().__init__(parent)
        self.setWindowTitle("Connect YouTube")
        self.setMinimumSize(560, 640)
        self.setStyleSheet(theme.window_css())
        self._worker = None

        root = QVBoxLayout(self)
        root.setContentsMargins(24, 22, 24, 22)
        root.setSpacing(14)

        title = QLabel("▶️  Connect Your YouTube Channel")
        title.setStyleSheet(f"font-size: 21px; font-weight: 800; color: {theme.TEXT};")
        root.addWidget(title)

        sub = QLabel("A one-time setup. Follow the steps — the buttons open each page for you.")
        sub.setWordWrap(True)
        sub.setStyleSheet(f"color: {theme.MUTED}; font-size: 13px;")
        root.addWidget(sub)

        # Steps card
        card = QFrame(); card.setStyleSheet(theme.card_css())
        cl = QVBoxLayout(card); cl.setContentsMargins(18, 14, 18, 16); cl.setSpacing(9)
        head = QLabel("How to get your credentials")
        head.setStyleSheet(f"color: {theme.MUTED}; font-weight: 700; font-size: 12px;")
        cl.addWidget(head)
        for i, step in enumerate(STEPS, 1):
            row = QLabel(f"<span style='color:{theme.ACCENT}; font-weight:800;'>{i}.</span>&nbsp;&nbsp;{step}")
            row.setTextFormat(Qt.TextFormat.RichText); row.setWordWrap(True)
            row.setStyleSheet("font-size: 13px;")
            cl.addWidget(row)
        links = QHBoxLayout(); links.setSpacing(8)
        for label, url in LINKS:
            b = QPushButton("🔗 " + label)
            b.setStyleSheet(theme.ghost_button_css())
            b.clicked.connect(lambda _, u=url: QDesktopServices.openUrl(QUrl(u)))
            links.addWidget(b)
        cl.addLayout(links)
        root.addWidget(card)

        # File picker + connect
        actions = QHBoxLayout()
        self.pick_btn = QPushButton("📁 Select client_secret.json")
        self.pick_btn.setStyleSheet(theme.ghost_button_css())
        self.pick_btn.clicked.connect(self.pick_secret)
        self.connect_btn = QPushButton("🔐 Connect YouTube")
        self.connect_btn.setStyleSheet(theme.primary_button_css())
        self.connect_btn.clicked.connect(self.do_connect)
        actions.addWidget(self.pick_btn)
        actions.addWidget(self.connect_btn)
        root.addLayout(actions)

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

    def showEvent(self, event):
        super().showEvent(event)
        theme.fade_in(self)

    def refresh_status(self):
        connected = youtube_uploader.is_connected()
        self.disconnect_btn.setVisible(connected)
        self.connect_btn.setEnabled(youtube_uploader.has_client_secret())
        if connected:
            info = youtube_uploader.get_channel_info()
            name = info.get("title") if info else None
            self.status.setText(f"✅  Connected{f' to “{name}”' if name else ''}. Videos will auto-upload to YouTube.")
            self.status.setStyleSheet(f"font-size: 14px; font-weight: 700; color: {theme.OK};")
        elif youtube_uploader.has_client_secret():
            self.status.setText("Credentials added. Click “Connect YouTube” to sign in.")
            self.status.setStyleSheet(f"font-size: 14px; font-weight: 600; color: {theme.ACCENT};")
        else:
            self.status.setText("Not connected yet. Follow the steps above, then add your file.")
            self.status.setStyleSheet(f"font-size: 14px; font-weight: 600; color: {theme.MUTED};")

    def pick_secret(self):
        path, _ = QFileDialog.getOpenFileName(self, "Select client_secret.json", "", "JSON Files (*.json)")
        if not path:
            return
        ok, msg = youtube_uploader.save_client_secret(path)
        if ok:
            self.refresh_status()
        else:
            guide.error(self, "That file didn't work", msg,
                        ["Make sure you created an OAuth client of type “Desktop app”.",
                         "Download its JSON and select that exact file."])

    def do_connect(self):
        if self._worker and self._worker.isRunning():
            return
        self.connect_btn.setEnabled(False)
        self.status.setText("🌐  Opening your browser… sign in and click “Allow”. This window will update automatically.")
        self.status.setStyleSheet(f"font-size: 14px; font-weight: 700; color: {theme.ACCENT};")
        self._worker = _ConnectWorker()
        self._worker.done.connect(self._on_connected)
        self._worker.start()

    def _on_connected(self, ok, msg, info):
        self.connect_btn.setEnabled(True)
        if ok:
            guide.success(self, "YouTube connected!", msg,
                          ["You're done — videos your phone sends will post to YouTube automatically."])
        else:
            guide.error(self, "Couldn't connect", msg,
                        ["Make sure YouTube Data API v3 is enabled for your project.",
                         "Add your Google account as a “Test user” on the consent screen.",
                         "Then click “Connect YouTube” again."])
        self.refresh_status()

    def do_disconnect(self):
        if guide.confirm(self, "Disconnect YouTube?",
                         "The app will stop uploading to YouTube until you reconnect.",
                         ok_text="Disconnect", emoji="▶️"):
            youtube_uploader.disconnect()
            self.refresh_status()
