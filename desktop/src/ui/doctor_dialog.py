"""
PROJECT BLACKOUT - "Doctor" window: one-click diagnose & auto-repair with a
friendly, animated results view. Runs the checks off the UI thread so the
window never freezes.
"""
from PyQt6.QtWidgets import (
    QDialog, QVBoxLayout, QHBoxLayout, QLabel, QPushButton, QFrame,
    QScrollArea, QWidget
)
from PyQt6.QtCore import Qt, QThread, pyqtSignal, QTimer

from desktop.src.ui import theme
from desktop.src.utils import doctor as doctor_engine


class _DoctorWorker(QThread):
    finished_report = pyqtSignal(dict)

    def __init__(self, auto_fix: bool):
        super().__init__()
        self.auto_fix = auto_fix

    def run(self):
        report = doctor_engine.run_diagnostics(auto_fix=self.auto_fix)
        self.finished_report.emit(report)


class DoctorDialog(QDialog):
    def __init__(self, parent=None):
        super().__init__(parent)
        self.setWindowTitle("BLACKOUT Doctor")
        self.setMinimumSize(560, 560)
        self.setStyleSheet(theme.window_css())
        self._worker = None
        self._pulse_on = False

        root = QVBoxLayout(self)
        root.setContentsMargins(22, 22, 22, 22)
        root.setSpacing(14)

        title = QLabel("🩺  BLACKOUT Doctor")
        title.setStyleSheet(f"font-size: 22px; font-weight: 800; color: {theme.TEXT};")
        root.addWidget(title)

        subtitle = QLabel("Checks your setup and fixes common problems automatically. "
                          "Safe to run any time.")
        subtitle.setWordWrap(True)
        subtitle.setStyleSheet(f"color: {theme.MUTED}; font-size: 13px;")
        root.addWidget(subtitle)

        # Summary banner
        self.banner = QLabel("Press the button below to run a full check-up.")
        self.banner.setWordWrap(True)
        self.banner.setStyleSheet(
            f"background: {theme.SURFACE}; border: 1px solid {theme.BORDER}; "
            f"border-radius: 12px; padding: 14px; font-size: 14px; font-weight: 600;")
        root.addWidget(self.banner)

        # Results scroll area
        self.scroll = QScrollArea()
        self.scroll.setWidgetResizable(True)
        self.scroll.setStyleSheet("QScrollArea { border: none; }")
        self.results_host = QWidget()
        self.results_layout = QVBoxLayout(self.results_host)
        self.results_layout.setContentsMargins(0, 0, 0, 0)
        self.results_layout.setSpacing(10)
        self.results_layout.addStretch()
        self.scroll.setWidget(self.results_host)
        root.addWidget(self.scroll, 1)

        # Buttons
        btns = QHBoxLayout()
        self.run_btn = QPushButton("🔧  Run Diagnostics & Auto-Fix")
        self.run_btn.setStyleSheet(theme.primary_button_css())
        self.run_btn.clicked.connect(lambda: self.run_doctor(auto_fix=True))
        close_btn = QPushButton("Close")
        close_btn.setStyleSheet(theme.ghost_button_css())
        close_btn.clicked.connect(self.accept)
        btns.addWidget(self.run_btn, 1)
        btns.addWidget(close_btn)
        root.addLayout(btns)

        # Pulse timer for the "checking..." state
        self._pulse = QTimer(self)
        self._pulse.setInterval(500)
        self._pulse.timeout.connect(self._tick_pulse)

    def showEvent(self, event):
        super().showEvent(event)
        theme.fade_in(self)
        # Auto-run a quick diagnose (no changes) as soon as it opens.
        QTimer.singleShot(250, lambda: self.run_doctor(auto_fix=False))

    # --- running -----------------------------------------------------------
    def run_doctor(self, auto_fix: bool):
        if self._worker and self._worker.isRunning():
            return
        self.run_btn.setEnabled(False)
        self.banner.setText("🔍  Checking your setup…")
        self.banner.setStyleSheet(
            f"background: {theme.SURFACE}; border: 1px solid {theme.ACCENT}; "
            f"border-radius: 12px; padding: 14px; font-size: 14px; font-weight: 700; color: {theme.ACCENT};")
        self._pulse.start()
        self._clear_results()

        self._worker = _DoctorWorker(auto_fix)
        self._worker.finished_report.connect(self._on_report)
        self._worker.start()

    def _tick_pulse(self):
        self._pulse_on = not self._pulse_on
        dots = "…" if self._pulse_on else "  "
        self.banner.setText(f"🔍  Checking your setup{dots}")

    def _on_report(self, report: dict):
        self._pulse.stop()
        self.run_btn.setEnabled(True)
        summary = report["summary"]
        counts = report["counts"]

        if summary == doctor_engine.OK:
            self.banner.setText("✅  Everything looks great — you're all set!")
            color = theme.OK
        elif summary == doctor_engine.WARN:
            self.banner.setText(f"🟡  Mostly good. {counts['warn']} minor note(s) — nothing blocking.")
            color = theme.WARN
        else:
            self.banner.setText(f"🔴  {counts['fail']} issue(s) need attention. See details below.")
            color = theme.FAIL
        self.banner.setStyleSheet(
            f"background: {theme.SURFACE}; border: 1px solid {color}; border-radius: 12px; "
            f"padding: 14px; font-size: 14px; font-weight: 700; color: {color};")

        for i, check in enumerate(report["checks"]):
            row = self._make_row(check)
            self.results_layout.insertWidget(self.results_layout.count() - 1, row)
            QTimer.singleShot(60 * i, lambda r=row: theme.fade_in(r, 300))

    def _make_row(self, check: dict) -> QFrame:
        status = check["status"] if not check.get("fixed") else doctor_engine.OK
        color = theme.STATUS_COLORS.get(status, theme.MUTED)
        card = QFrame()
        card.setStyleSheet(theme.card_css())
        lay = QHBoxLayout(card)
        lay.setContentsMargins(14, 12, 14, 12)
        lay.setSpacing(12)

        dot = QLabel("●")
        dot.setStyleSheet(f"color: {color}; font-size: 18px;")
        dot.setFixedWidth(18)
        lay.addWidget(dot, 0, Qt.AlignmentFlag.AlignTop)

        text = QVBoxLayout()
        text.setSpacing(3)
        name = QLabel(check["name"] + ("  ·  fixed" if check.get("fixed") else ""))
        name.setStyleSheet(f"font-weight: 700; font-size: 14px; color: {theme.TEXT};")
        msg = QLabel(check["message"])
        msg.setWordWrap(True)
        msg.setStyleSheet(f"color: {theme.MUTED}; font-size: 12.5px;")
        text.addWidget(name)
        text.addWidget(msg)
        if check.get("fix_action") and not check.get("fixed") and status != doctor_engine.OK:
            hint = QLabel("→ " + check["fix_action"])
            hint.setWordWrap(True)
            hint.setStyleSheet(f"color: {theme.ACCENT_2}; font-size: 12px;")
            text.addWidget(hint)
        lay.addLayout(text, 1)
        return card

    def _clear_results(self):
        while self.results_layout.count() > 1:
            item = self.results_layout.takeAt(0)
            w = item.widget()
            if w:
                w.deleteLater()
