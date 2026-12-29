"""Programmatic vector icon generator for Titus Recovery Software."""

from __future__ import annotations

from PyQt6.QtCore import Qt, QRectF
from PyQt6.QtGui import QColor, QIcon, QLinearGradient, QPainter, QPainterPath, QPen, QPixmap


def get_app_pixmap(size: int = 64) -> QPixmap:
    """Render a crisp Titus Recovery Software shield+disk-arc emblem."""
    pm = QPixmap(size, size)
    pm.fill(Qt.GlobalColor.transparent)
    painter = QPainter(pm)
    painter.setRenderHint(QPainter.RenderHint.Antialiasing)

    grad = QLinearGradient(0, 0, size, size)
    grad.setColorAt(0.0, QColor("#2563eb"))
    grad.setColorAt(1.0, QColor("#10b981"))

    margin = size * 0.08
    rect = QRectF(margin, margin, size - 2 * margin, size - 2 * margin)
    painter.setBrush(grad)
    painter.setPen(Qt.PenStyle.NoPen)
    painter.drawRoundedRect(rect, size * 0.24, size * 0.24)

    # Recovery arc
    pen = QPen(QColor("#ffffff"))
    pen.setWidthF(max(2.0, size * 0.10))
    pen.setCapStyle(Qt.PenCapStyle.RoundCap)
    painter.setPen(pen)
    arc_rect = QRectF(size * 0.24, size * 0.24, size * 0.52, size * 0.52)
    painter.drawArc(arc_rect, 40 * 16, 265 * 16)

    # Arrowhead at top-right of arc
    arrow = QPainterPath()
    cx, cy = size * 0.72, size * 0.30
    s = size * 0.12
    arrow.moveTo(cx, cy - s * 0.6)
    arrow.lineTo(cx + s * 0.7, cy + s * 0.35)
    arrow.lineTo(cx - s * 0.45, cy + s * 0.45)
    arrow.closeSubpath()
    painter.setBrush(QColor("#ffffff"))
    painter.setPen(Qt.PenStyle.NoPen)
    painter.drawPath(arrow)

    painter.end()
    return pm


def get_app_icon() -> QIcon:
    icon = QIcon()
    for sz in (16, 24, 32, 48, 64):
        icon.addPixmap(get_app_pixmap(sz))
    return icon
