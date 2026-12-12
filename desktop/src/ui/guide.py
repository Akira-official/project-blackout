"""
PROJECT BLACKOUT - Friendly guiding popups for non-technical users.

Instead of terse error boxes, these dialogs explain what's happening in plain
language and, when useful, give clear numbered steps ("What to do"). One helper
set is reused everywhere so guidance looks and feels consistent.
"""
from typing import List, Optional
from PyQt6.QtWidgets import (
    QDialog, QVBoxLayout, QHBoxLayout, QLabel, QPushButton, QFrame, QWidget
)
from PyQt6.QtCore import Qt

from desktop.src.ui import theme


class GuideDialog(QDialog):
    def __init__(self, title: str, message: str, steps: Optional[List[str]] = None,
                 emoji: str = "💡", accent: str = theme.ACCENT,
                 ok_text: str = "Got it", cancel_text: Optional[str] = None, parent=None):
        super().__init__(parent)
        self.setWindowTitle(title)
        self.setMinimumWidth(460)
        self.setStyleSheet(theme.window_css())

        root = QVBoxLayout(self)
        root.setContentsMargins(0, 0, 0, 0)
        root.setSpacing(0)

        # Accent header strip with big emoji + title.
        header = QFrame()
        header.setStyleSheet(f"background-color: {theme.SURFACE}; border-top-left-radius: 0; "
                             f"border-bottom: 2px solid {accent};")
        h = QHBoxLayout(header)
        h.setContentsMargins(20, 18, 20, 18)
        icon = QLabel(emoji)
        icon.setStyleSheet("font-size: 30px;")
        title_lbl = QLabel(title)
        title_lbl.setStyleSheet(f"font-size: 18px; font-weight: 800; color: {theme.TEXT};")
        title_lbl.setWordWrap(True)
        h.addWidget(icon)
        h.addSpacing(12)
        h.addWidget(title_lbl, 1)
        root.addWidget(header)

        body = QVBoxLayout()
        body.setContentsMargins(24, 20, 24, 20)
        body.setSpacing(14)

        msg = QLabel(message)
        msg.setWordWrap(True)
        msg.setStyleSheet(f"font-size: 14px; color: {theme.TEXT}; line-height: 150%;")
        body.addWidget(msg)

        if steps:
            steps_box = QFrame()
            steps_box.setStyleSheet(theme.card_css())
            sb = QVBoxLayout(steps_box)
            sb.setContentsMargins(16, 14, 16, 14)
            sb.setSpacing(10)
            label = QLabel("What to do:")
            label.setStyleSheet(f"color: {theme.MUTED}; font-weight: 700; font-size: 12px;")
            sb.addWidget(label)
            for i, step in enumerate(steps, 1):
                row = QLabel(f"<span style='color:{accent}; font-weight:800;'>{i}.</span>&nbsp;&nbsp;{step}")
                row.setWordWrap(True)
                row.setStyleSheet("font-size: 13.5px;")
                row.setTextFormat(Qt.TextFormat.RichText)
                sb.addWidget(row)
            body.addWidget(steps_box)

        root.addLayout(body)

        # Buttons
        btn_row = QHBoxLayout()
        btn_row.setContentsMargins(24, 0, 24, 22)
        btn_row.addStretch()
        if cancel_text:
            cancel = QPushButton(cancel_text)
            cancel.setStyleSheet(theme.ghost_button_css())
            cancel.setMinimumWidth(120)
            cancel.clicked.connect(self.reject)
            btn_row.addWidget(cancel)
        ok = QPushButton(ok_text)
        ok.setStyleSheet(theme.primary_button_css())
        ok.setMinimumWidth(140)
        ok.setDefault(True)
        ok.clicked.connect(self.accept)
        btn_row.addWidget(ok)
        root.addLayout(btn_row)

    def showEvent(self, event):
        super().showEvent(event)
        theme.slide_fade_in(self)


# --- Convenience helpers ---------------------------------------------------
def guide(parent, title: str, message: str, steps: Optional[List[str]] = None, emoji: str = "💡"):
    GuideDialog(title, message, steps, emoji=emoji, parent=parent).exec()


def success(parent, title: str, message: str, steps: Optional[List[str]] = None):
    GuideDialog(title, message, steps, emoji="✅", accent=theme.OK, parent=parent).exec()


def error(parent, title: str, message: str, what_to_do: Optional[List[str]] = None):
    GuideDialog(title, message, what_to_do, emoji="⚠️", accent=theme.FAIL,
                ok_text="OK", parent=parent).exec()


def confirm(parent, title: str, message: str, ok_text: str = "Yes, continue",
            cancel_text: str = "Cancel", emoji: str = "❓") -> bool:
    dlg = GuideDialog(title, message, emoji=emoji, ok_text=ok_text,
                      cancel_text=cancel_text, parent=parent)
    return dlg.exec() == QDialog.DialogCode.Accepted
