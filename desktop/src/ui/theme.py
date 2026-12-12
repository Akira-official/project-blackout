"""
PROJECT BLACKOUT - Shared UI theme, styles, and premium animation helpers.

One place for the color palette, button/card styles, and reusable animations
(fade-in, slide-up, pulse) so every window feels like the same polished product.
"""
from PyQt6.QtCore import QPropertyAnimation, QEasingCurve, QParallelAnimationGroup, QPoint
from PyQt6.QtWidgets import QGraphicsOpacityEffect, QWidget

# --- Palette ---------------------------------------------------------------
BG = "#0B1120"
SURFACE = "#131E33"
SURFACE_2 = "#1B2942"
ACCENT = "#00D4FF"
ACCENT_2 = "#38BDF8"
TEXT = "#F8FAFC"
MUTED = "#94A3B8"
BORDER = "#2A3B57"
OK = "#22C55E"
WARN = "#EAB308"
FAIL = "#EF4444"

STATUS_COLORS = {"ok": OK, "warn": WARN, "fail": FAIL}


# --- Stylesheets -----------------------------------------------------------
def window_css() -> str:
    return f"""
        QWidget {{ background-color: {BG}; color: {TEXT}; font-family: 'Segoe UI'; font-size: 13px; }}
        QLabel {{ color: {TEXT}; }}
        QToolTip {{ background: {SURFACE}; color: {TEXT}; border: 1px solid {BORDER}; }}
    """


def primary_button_css() -> str:
    return f"""
        QPushButton {{
            background-color: {ACCENT}; color: #04121C; font-weight: 700;
            border: none; border-radius: 10px; padding: 12px 18px; font-size: 14px;
        }}
        QPushButton:hover {{ background-color: {ACCENT_2}; }}
        QPushButton:pressed {{ background-color: #0EA5C4; }}
        QPushButton:disabled {{ background-color: {BORDER}; color: {MUTED}; }}
    """


def ghost_button_css() -> str:
    return f"""
        QPushButton {{
            background-color: transparent; color: {TEXT}; font-weight: 600;
            border: 1px solid {BORDER}; border-radius: 10px; padding: 10px 16px;
        }}
        QPushButton:hover {{ border-color: {ACCENT}; color: {ACCENT}; }}
    """


def danger_button_css() -> str:
    return f"""
        QPushButton {{
            background-color: transparent; color: {FAIL}; font-weight: 600;
            border: 1px solid {FAIL}; border-radius: 10px; padding: 10px 16px;
        }}
        QPushButton:hover {{ background-color: {FAIL}; color: white; }}
    """


def card_css() -> str:
    return f"""
        QFrame {{ background-color: {SURFACE}; border: 1px solid {BORDER}; border-radius: 14px; }}
    """


# --- Animations ------------------------------------------------------------
def fade_in(widget: QWidget, duration: int = 350):
    """Smoothly fades a widget from transparent to opaque. Keeps refs alive."""
    effect = QGraphicsOpacityEffect(widget)
    widget.setGraphicsEffect(effect)
    anim = QPropertyAnimation(effect, b"opacity", widget)
    anim.setDuration(duration)
    anim.setStartValue(0.0)
    anim.setEndValue(1.0)
    anim.setEasingCurve(QEasingCurve.Type.OutCubic)
    widget._fade_effect = effect      # prevent garbage collection
    widget._fade_anim = anim
    anim.start()
    return anim


def slide_fade_in(widget: QWidget, dy: int = 24, duration: int = 420):
    """Fades in while sliding up slightly — a premium 'settle into place' feel."""
    effect = QGraphicsOpacityEffect(widget)
    widget.setGraphicsEffect(effect)
    fade = QPropertyAnimation(effect, b"opacity", widget)
    fade.setDuration(duration)
    fade.setStartValue(0.0)
    fade.setEndValue(1.0)
    fade.setEasingCurve(QEasingCurve.Type.OutCubic)

    start_pos = widget.pos()
    move = QPropertyAnimation(widget, b"pos", widget)
    move.setDuration(duration)
    move.setStartValue(QPoint(start_pos.x(), start_pos.y() + dy))
    move.setEndValue(start_pos)
    move.setEasingCurve(QEasingCurve.Type.OutCubic)

    group = QParallelAnimationGroup(widget)
    group.addAnimation(fade)
    group.addAnimation(move)
    widget._fade_effect = effect
    widget._settle_group = group
    group.start()
    return group
