"""应用与模块图标:用 QPainter 现场绘制,不依赖图片资源。"""

from __future__ import annotations

from PySide6.QtCore import QRectF, Qt
from PySide6.QtGui import QColor, QFont, QIcon, QLinearGradient, QPainter, QPixmap

from .theme import MODULE_ACCENTS, MODULE_GLYPHS


def _rounded_icon(glyph: str, gradient: bool, color_a: str, color_b: str,
                  fg: str = "white", size: int = 64,
                  font_ratio: float = 0.50) -> QIcon:
    pix = QPixmap(size, size)
    pix.fill(Qt.GlobalColor.transparent)
    painter = QPainter(pix)
    painter.setRenderHint(QPainter.RenderHint.Antialiasing)
    rect = QRectF(2.5, 2.5, size - 5, size - 5)
    if gradient:
        grad = QLinearGradient(rect.topLeft(), rect.bottomRight())
        grad.setColorAt(0.0, QColor(color_a))
        grad.setColorAt(1.0, QColor(color_b))
        painter.setBrush(grad)
    else:
        painter.setBrush(QColor(color_a))
    painter.setPen(Qt.PenStyle.NoPen)
    painter.drawRoundedRect(rect, size * 0.25, size * 0.25)
    painter.setPen(QColor(fg))
    font = QFont("Microsoft YaHei", max(8, round(size * font_ratio)),
                 QFont.Weight.Bold)
    painter.setFont(font)
    painter.drawText(pix.rect(), Qt.AlignmentFlag.AlignCenter, glyph)
    painter.end()
    return QIcon(pix)


def app_icon() -> QIcon:
    """应用图标:靛蓝→紫罗兰渐变,白色 C。"""
    return _rounded_icon("C", True, "#5b6cf5", "#8b5cf6", size=64, font_ratio=0.54)


def module_icon(mode: str, dark: bool = False, size: int = 64) -> QIcon:
    variant = "dark" if dark else "light"
    accent = MODULE_ACCENTS.get(mode, MODULE_ACCENTS["calculus"])[variant]
    glyph = MODULE_GLYPHS.get(mode, "=")
    return _rounded_icon(glyph, False, accent["accent"], accent["accent"],
                         size=size, font_ratio=0.46)
