"""
PROJECT BLACKOUT - One-click "Pair a Phone" window.

Shows a big QR code + PIN with dead-simple numbered steps, and watches for the
phone to connect: the status flips from an animated "Waiting for your phone…"
to a green "Paired!" celebration automatically — no technical knowledge needed.
"""
from PyQt6.QtWidgets import (
    QDialog, QVBoxLayout, QHBoxLayout, QLabel, QPushButton, QFrame
)
from PyQt6.QtCore import Qt, QTimer
from PyQt6.QtGui import QPixmap

from desktop.src.ui import theme
from desktop.src.core.pairing import pairing_manager
from desktop.src.database.db_init import db_manager


class PairingDialog(QDialog):
    def __init__(self, parent=None):
        super().__init__(parent)
        self.setWindowTitle("Pair a Phone")
        self.setMinimumSize(460, 640)
        self.setStyleSheet(theme.window_css())
        self._baseline_devices = len(db_manager.get_paired_devices())
        self._pulse_on = False

        root = QVBoxLayout(self)
        root.setContentsMargins(24, 22, 24, 22)
        root.setSpacing(14)

        title = QLabel("📲  Pair Your Phone")
        title.setStyleSheet(f"font-size: 22px; font-weight: 800; color: {theme.TEXT};")
        title.setAlignment(Qt.AlignmentFlag.AlignCenter)
        root.addWidget(title)

        sub = QLabel("Two easy steps and you're connected. No accounts, no cables.")
        sub.setAlignment(Qt.AlignmentFlag.AlignCenter)
        sub.setStyleSheet(f"color: {theme.MUTED}; font-size: 13px;")
        sub.setWordWrap(True)
        root.addWidget(sub)

        # QR card
        qr_card = QFrame()
        qr_card.setStyleSheet(f"background: white; border-radius: 16px;")
        qc = QVBoxLayout(qr_card)
        qc.setContentsMargins(16, 16, 16, 16)
        self.qr_label = QLabel()
        self.qr_label.setAlignment(Qt.AlignmentFlag.AlignCenter)
        self.qr_label.setMinimumHeight(240)
        qc.addWidget(self.qr_label)
        root.addWidget(qr_card)

        # PIN
        self.pin_label = QLabel()
        self.pin_label.setAlignment(Qt.AlignmentFlag.AlignCenter)
        self.pin_label.setStyleSheet(f"font-size: 15px; color: {theme.TEXT};")
        root.addWidget(self.pin_label)

        # Steps card
        steps_card = QFrame()
        steps_card.setStyleSheet(theme.card_css())
        sc = QVBoxLayout(steps_card)
        sc.setContentsMargins(18, 14, 18, 14)
        sc.setSpacing(9)
        for i, step in enumerate([
            "Open the PROJECT BLACKOUT app on your phone.",
            "Tap the “Pair PC” tab.",
            "Point your phone camera at the code above.",
        ], 1):
            row = QLabel(f"<span style='color:{theme.ACCENT}; font-weight:800;'>{i}.</span>&nbsp;&nbsp;{step}")
            row.setTextFormat(Qt.TextFormat.RichText)
            row.setWordWrap(True)
            row.setStyleSheet("font-size: 13.5px;")
            sc.addWidget(row)
        root.addWidget(steps_card)

        # Status line
        self.status = QLabel("⏳  Waiting for your phone…")
        self.status.setAlignment(Qt.AlignmentFlag.AlignCenter)
        self.status.setStyleSheet(f"font-size: 15px; font-weight: 700; color: {theme.ACCENT};")
        root.addWidget(self.status)

        # Buttons
        btns = QHBoxLayout()
        self.new_btn = QPushButton("Generate New Code")
        self.new_btn.setStyleSheet(theme.ghost_button_css())
        self.new_btn.clicked.connect(self.refresh_code)
        close_btn = QPushButton("Close")
        close_btn.setStyleSheet(theme.ghost_button_css())
        close_btn.clicked.connect(self.accept)
        btns.addWidget(self.new_btn, 1)
        btns.addWidget(close_btn)
        root.addLayout(btns)

        self.refresh_code()

        # Poll for a newly paired device.
        self._poll = QTimer(self)
        self._poll.setInterval(1500)
        self._poll.timeout.connect(self._check_paired)
        self._poll.start()

        # Pulse the waiting status for a lively feel.
        self._pulse = QTimer(self)
        self._pulse.setInterval(600)
        self._pulse.timeout.connect(self._tick_pulse)
        self._pulse.start()

    def showEvent(self, event):
        super().showEvent(event)
        theme.fade_in(self)

    def refresh_code(self):
        try:
            path = pairing_manager.generate_pairing_qr()
            pix = QPixmap(str(path))
            if not pix.isNull():
                self.qr_label.setPixmap(pix.scaled(
                    250, 250, Qt.AspectRatioMode.KeepAspectRatio,
                    Qt.TransformationMode.SmoothTransformation))
            else:
                # qrcode library missing — show connection details for manual entry.
                self.qr_label.setText(
                    f"<div style='color:#0B1120;'>QR image unavailable.<br>"
                    f"On your phone, choose “paste code” and enter:<br><br>"
                    f"<b>IP:</b> {pairing_manager.server_ip}<br>"
                    f"<b>Port:</b> {pairing_manager.port}</div>")
                self.qr_label.setTextFormat(Qt.TextFormat.RichText)
        except Exception as e:
            self.qr_label.setText(f"Could not create code: {e}")
        self.pin_label.setText(
            f"On the same Wi-Fi · PIN: <b style='color:{theme.ACCENT}; font-size:20px;'>"
            f"{pairing_manager.pairing_pin}</b>")
        self.pin_label.setTextFormat(Qt.TextFormat.RichText)
        self._baseline_devices = len(db_manager.get_paired_devices())

    def _tick_pulse(self):
        self._pulse_on = not self._pulse_on
        self.status.setStyleSheet(
            f"font-size: 15px; font-weight: 700; "
            f"color: {theme.ACCENT if self._pulse_on else theme.ACCENT_2};")

    def _check_paired(self):
        try:
            devices = db_manager.get_paired_devices()
        except Exception:
            return
        if len(devices) > self._baseline_devices:
            self._pulse.stop()
            self._poll.stop()
            newest = devices[-1]
            self.status.setText(f"✅  Paired with {newest.device_name}!")
            self.status.setStyleSheet(f"font-size: 16px; font-weight: 800; color: {theme.OK};")
            theme.fade_in(self.status, 500)
            self.new_btn.setEnabled(False)
