"""
PROJECT BLACKOUT - Lightweight PyQt6 Startup Splash Screen
"""
from PyQt6.QtWidgets import QSplashScreen
from PyQt6.QtGui import QPixmap, QColor, QPainter, QFont
from PyQt6.QtCore import Qt, QPropertyAnimation, QEasingCurve

from desktop.src.utils.constants import APP_NAME, APP_VERSION

class SplashScreen(QSplashScreen):
    def __init__(self):
        # Create lightweight canvas pixmap
        pixmap = QPixmap(420, 240)
        pixmap.fill(QColor("#0A0E17"))

        painter = QPainter(pixmap)
        painter.setRenderHint(QPainter.RenderHint.Antialiasing)

        # Draw Accent Header Border
        painter.fillRect(0, 0, 420, 6, QColor("#00D4FF"))

        # Title Text
        painter.setPen(QColor("#00D4FF"))
        painter.setFont(QFont("Segoe UI", 18, QFont.Weight.Bold))
        painter.drawText(24, 75, f"🕶️ {APP_NAME}")

        # Version & Subtitle
        painter.setPen(QColor("#94A3B8"))
        painter.setFont(QFont("Segoe UI", 10))
        painter.drawText(24, 105, f"Version {APP_VERSION} — VYOMA GROUP")
        painter.drawText(24, 160, "Initializing background P2P engine & services...")

        # Footer Accent Line
        painter.setPen(QColor("#334155"))
        painter.drawLine(24, 185, 396, 185)

        painter.setPen(QColor("#64748B"))
        painter.setFont(QFont("Segoe UI", 9))
        painter.drawText(24, 210, "Offline-First Resilient Video Transport Pipeline")

        painter.end()
        super().__init__(pixmap, Qt.WindowType.WindowStaysOnTopHint)
        self._fade = None

    def showEvent(self, event):
        super().showEvent(event)
        # Premium fade-in on appearance.
        self.setWindowOpacity(0.0)
        anim = QPropertyAnimation(self, b"windowOpacity", self)
        anim.setDuration(500)
        anim.setStartValue(0.0)
        anim.setEndValue(1.0)
        anim.setEasingCurve(QEasingCurve.Type.OutCubic)
        self._fade = anim  # keep a reference
        anim.start()
