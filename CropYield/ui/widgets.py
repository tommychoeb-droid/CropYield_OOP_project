"""Hand-drawn visual components: icons, bar chart, donut chart, stat cards.

Everything is painted with QPainter, so there is no extra dependency (no Qt Charts,
no image files). Every chart receives its numbers from the database - nothing here
contains data.
"""
from __future__ import annotations

from PyQt6.QtCore import QPointF, QRectF, Qt, QSize
from PyQt6.QtGui import QBrush, QColor, QFont, QFontMetrics, QIcon, QPainter, QPainterPath, QPen, QPixmap
from PyQt6.QtWidgets import (QFrame, QGraphicsDropShadowEffect, QHBoxLayout, QLabel, QSizePolicy, QVBoxLayout,
                             QWidget)

from ui import theme


# --------------------------------------------------------------------------- icons
def make_icon(name: str, color: str = "#ffffff", size: int = 20) -> QIcon:
    """Draw a simple line icon. Names: dashboard farmers farms plots cycles harvest reports."""
    scale = 2
    pm = QPixmap(size * scale, size * scale)
    pm.setDevicePixelRatio(scale)
    pm.fill(Qt.GlobalColor.transparent)
    p = QPainter(pm)
    p.setRenderHint(QPainter.RenderHint.Antialiasing)
    pen = QPen(QColor(color), 1.7, Qt.PenStyle.SolidLine, Qt.PenCapStyle.RoundCap, Qt.PenJoinStyle.RoundJoin)
    p.setPen(pen)
    p.setBrush(Qt.BrushStyle.NoBrush)
    s = float(size)
    u = s / 20.0
    if name == "dashboard":
        for x, y, w, h in ((3, 3, 6, 8), (11, 3, 6, 4), (3, 13, 6, 4), (11, 9, 6, 8)):
            p.drawRoundedRect(QRectF(x * u, y * u, w * u, h * u), 1.5 * u, 1.5 * u)
    elif name == "farmers":
        p.drawEllipse(QPointF(10 * u, 7 * u), 3.2 * u, 3.2 * u)
        path = QPainterPath()
        path.moveTo(3.5 * u, 17 * u)
        path.cubicTo(3.5 * u, 11.5 * u, 16.5 * u, 11.5 * u, 16.5 * u, 17 * u)
        p.drawPath(path)
    elif name == "farms":
        path = QPainterPath()
        path.moveTo(3 * u, 9 * u)
        path.lineTo(10 * u, 3 * u)
        path.lineTo(17 * u, 9 * u)
        p.drawPath(path)
        p.drawRect(QRectF(5 * u, 9 * u, 10 * u, 8 * u))
        p.drawRect(QRectF(8.5 * u, 12 * u, 3 * u, 5 * u))
    elif name == "plots":
        p.drawRoundedRect(QRectF(3 * u, 3 * u, 14 * u, 14 * u), 2 * u, 2 * u)
        p.drawLine(QPointF(3 * u, 8 * u), QPointF(17 * u, 8 * u))
        p.drawLine(QPointF(3 * u, 12.5 * u), QPointF(17 * u, 12.5 * u))
        p.drawLine(QPointF(9 * u, 3 * u), QPointF(9 * u, 17 * u))
    elif name == "crops":      # a sprout: stem and two leaves
        p.drawLine(QPointF(10 * u, 17 * u), QPointF(10 * u, 8 * u))
        p.drawArc(QRectF(3 * u, 3 * u, 7 * u, 7 * u), 270 * 16, 180 * 16)
        p.drawArc(QRectF(10 * u, 3 * u, 7 * u, 7 * u), 90 * 16, 180 * 16)
        p.drawLine(QPointF(6 * u, 17 * u), QPointF(14 * u, 17 * u))
    elif name == "cycles":
        p.drawArc(QRectF(3.5 * u, 3.5 * u, 13 * u, 13 * u), 40 * 16, 270 * 16)
        path = QPainterPath()
        path.moveTo(13.5 * u, 2.5 * u)
        path.lineTo(16.5 * u, 6 * u)
        path.lineTo(12.2 * u, 7 * u)
        p.drawPath(path)
    elif name == "harvest":
        p.drawEllipse(QPointF(10 * u, 10 * u), 7 * u, 7 * u)
        path = QPainterPath()
        path.moveTo(6.5 * u, 10.2 * u)
        path.lineTo(9 * u, 12.8 * u)
        path.lineTo(13.8 * u, 7.4 * u)
        p.drawPath(path)
    elif name == "reports":
        p.drawLine(QPointF(4 * u, 16.5 * u), QPointF(16.5 * u, 16.5 * u))
        for x, h in ((5, 5), (9.2, 9), (13.4, 12)):
            p.drawRoundedRect(QRectF(x * u, (16.5 - h) * u, 2.6 * u, h * u), 0.8 * u, 0.8 * u)
    elif name == "refresh":
        p.drawArc(QRectF(4 * u, 4 * u, 12 * u, 12 * u), 30 * 16, 280 * 16)
        path = QPainterPath()
        path.moveTo(14 * u, 2.5 * u)
        path.lineTo(16.5 * u, 6.5 * u)
        path.lineTo(12 * u, 6.8 * u)
        p.drawPath(path)
    p.end()
    return QIcon(pm)


def icon_label(name: str, color: str = theme.GREEN, box: int = 40) -> QLabel:
    lab = QLabel()
    lab.setObjectName("cardIcon")
    lab.setFixedSize(box, box)
    lab.setAlignment(Qt.AlignmentFlag.AlignCenter)
    lab.setPixmap(make_icon(name, color, 22).pixmap(QSize(22, 22)))
    return lab


def soft_shadow(widget: QWidget, blur: int = 24, alpha: int = 28) -> None:
    fx = QGraphicsDropShadowEffect(widget)
    fx.setBlurRadius(blur)
    fx.setOffset(0, 4)
    fx.setColor(QColor(20, 61, 43, alpha))
    widget.setGraphicsEffect(fx)


# --------------------------------------------------------------------------- cards
class StatCard(QFrame):
    """Small KPI card: icon, big number, caption."""

    def __init__(self, label: str, icon: str):
        super().__init__()
        self.setObjectName("card")
        row = QHBoxLayout(self)
        row.setContentsMargins(16, 14, 16, 14)
        row.setSpacing(12)
        row.addWidget(icon_label(icon), 0, Qt.AlignmentFlag.AlignTop)
        col = QVBoxLayout()
        col.setSpacing(0)
        self.value = QLabel("-")
        self.value.setObjectName("cardValue")
        self.caption = QLabel(label)
        self.caption.setObjectName("cardLabel")
        self.caption.setWordWrap(True)
        col.addWidget(self.value)
        col.addWidget(self.caption)
        row.addLayout(col, 1)
        soft_shadow(self, 18, 20)

    def set_value(self, text: str) -> None:
        self.value.setText(text)


class HeroCard(QFrame):
    """The headline number (weighted actual yield)."""

    def __init__(self):
        super().__init__()
        self.setObjectName("hero")
        lay = QVBoxLayout(self)
        lay.setContentsMargins(26, 22, 26, 22)
        lay.setSpacing(2)
        self.label = QLabel("Weighted actual yield")
        self.label.setObjectName("heroLabel")
        self.value = QLabel("-")
        self.value.setObjectName("heroValue")
        self.unit = QLabel("tonnes per hectare")
        self.unit.setObjectName("heroLabel")
        self.note = QLabel("")
        self.note.setObjectName("heroNote")
        self.note.setWordWrap(True)
        for w in (self.label, self.value, self.unit):
            lay.addWidget(w)
        lay.addSpacing(6)
        lay.addWidget(self.note)
        lay.addStretch()
        soft_shadow(self, 26, 50)

    def set_values(self, value: str, note: str) -> None:
        self.value.setText(value)
        self.note.setText(note)


class Panel(QFrame):
    """White card with a title, used to hold a chart or list."""

    def __init__(self, title: str, subtitle: str = ""):
        super().__init__()
        self.setObjectName("card")
        self.lay = QVBoxLayout(self)
        self.lay.setContentsMargins(18, 14, 18, 14)
        self.lay.setSpacing(4)
        t = QLabel(title)
        t.setObjectName("sectionTitle")
        self.lay.addWidget(t)
        if subtitle:
            s = QLabel(subtitle)
            s.setObjectName("pageSub")
            s.setWordWrap(True)
            self.lay.addWidget(s)
        soft_shadow(self, 18, 20)

    def set_body(self, widget: QWidget) -> None:
        self.lay.addWidget(widget, 1)


# --------------------------------------------------------------------------- charts
def _nice_max(value: float) -> float:
    if value <= 0:
        return 1.0
    import math
    exp = 10 ** math.floor(math.log10(value))
    for m in (1, 1.5, 2, 3, 4, 5, 7.5, 10):
        if value <= m * exp:
            return m * exp
    return 10 * exp


class BarChart(QWidget):
    """Horizontal bar chart. data = [(label, value)], one bar per label."""

    def __init__(self, unit: str = "", decimals: int = 1, empty_text: str = "No data yet"):
        super().__init__()
        self.data: list = []
        self.unit = unit
        self.decimals = decimals
        self.empty_text = empty_text
        self.setMinimumHeight(190)
        self.setSizePolicy(QSizePolicy.Policy.Expanding, QSizePolicy.Policy.Expanding)

    def set_data(self, data) -> None:
        self.data = [(str(l), float(v)) for l, v in data if v is not None]
        rows = max(len(self.data), 1)
        self.setMinimumHeight(max(190, 38 * rows + 24))
        self.update()

    def paintEvent(self, _event):
        p = QPainter(self)
        p.setRenderHint(QPainter.RenderHint.Antialiasing)
        w, h = self.width(), self.height()
        if not self.data:
            p.setPen(QColor(theme.MUTED))
            p.drawText(QRectF(0, 0, w, h), Qt.AlignmentFlag.AlignCenter, self.empty_text)
            return
        font = QFont(self.font())
        font.setPointSizeF(9)
        p.setFont(font)
        fm = QFontMetrics(font)
        label_w = min(max(fm.horizontalAdvance(l) for l, _ in self.data) + 12, int(w * 0.38))
        value_w = max(fm.horizontalAdvance(f"{v:,.{self.decimals}f} {self.unit}") for _, v in self.data) + 8
        bar_x = label_w + 4
        bar_w = max(w - bar_x - value_w - 4, 40)
        top = 6
        row_h = (h - 12) / len(self.data)
        vmax = _nice_max(max(v for _, v in self.data))
        for i, (label, value) in enumerate(self.data):
            y = top + i * row_h
            bh = min(row_h * 0.52, 22)
            by = y + (row_h - bh) / 2
            p.setPen(QColor(theme.TEXT))
            text = fm.elidedText(label, Qt.TextElideMode.ElideRight, label_w - 8)
            p.drawText(QRectF(0, y, label_w, row_h), Qt.AlignmentFlag.AlignVCenter | Qt.AlignmentFlag.AlignRight, text)
            p.setPen(Qt.PenStyle.NoPen)
            p.setBrush(QColor("#eef3f0"))
            p.drawRoundedRect(QRectF(bar_x, by, bar_w, bh), bh / 2, bh / 2)
            fill = max(bar_w * (value / vmax), bh if value > 0 else 0)
            p.setBrush(QColor(theme.CHART_COLORS[i % len(theme.CHART_COLORS)]))
            if fill > 0:
                p.drawRoundedRect(QRectF(bar_x, by, fill, bh), bh / 2, bh / 2)
            p.setPen(QColor(theme.MUTED if value == 0 else theme.TEXT))
            p.drawText(QRectF(bar_x + bar_w + 6, y, value_w, row_h), Qt.AlignmentFlag.AlignVCenter | Qt.AlignmentFlag.AlignLeft,
                       f"{value:,.{self.decimals}f} {self.unit}".strip())


class DonutChart(QWidget):
    """Donut with a centre label and a legend. segments = [(label, count, colour)]."""

    def __init__(self, empty_text: str = "No plantings yet"):
        super().__init__()
        self.segments: list = []
        self.center_top = ""
        self.center_bottom = ""
        self.empty_text = empty_text
        self.setMinimumHeight(200)
        self.setSizePolicy(QSizePolicy.Policy.Expanding, QSizePolicy.Policy.Expanding)

    def set_data(self, segments, center_top: str, center_bottom: str) -> None:
        self.segments = [(l, int(c), col) for l, c, col in segments]
        self.center_top, self.center_bottom = center_top, center_bottom
        self.update()

    def paintEvent(self, _event):
        p = QPainter(self)
        p.setRenderHint(QPainter.RenderHint.Antialiasing)
        w, h = self.width(), self.height()
        total = sum(c for _, c, _ in self.segments)
        if total == 0:
            p.setPen(QColor(theme.MUTED))
            p.drawText(QRectF(0, 0, w, h), Qt.AlignmentFlag.AlignCenter, self.empty_text)
            return
        d = min(h - 12, w * 0.5, 190)
        cx, cy = 12 + d / 2, h / 2
        rect = QRectF(cx - d / 2, cy - d / 2, d, d)
        thick = d * 0.2
        start = 90 * 16
        for _, count, col in self.segments:
            if count <= 0:
                continue
            span = -int(round(360 * 16 * count / total))
            pen = QPen(QColor(col), thick, Qt.PenStyle.SolidLine, Qt.PenCapStyle.FlatCap)
            p.setPen(pen)
            p.drawArc(rect.adjusted(thick / 2, thick / 2, -thick / 2, -thick / 2), start, span)
            start += span
        big = QFont(self.font())
        big.setPointSizeF(20)
        big.setBold(True)
        p.setFont(big)
        p.setPen(QColor(theme.GREEN_DARK))
        p.drawText(QRectF(rect.x(), rect.y() + d * 0.28, d, d * 0.25), Qt.AlignmentFlag.AlignCenter, self.center_top)
        small = QFont(self.font())
        small.setPointSizeF(8.5)
        p.setFont(small)
        p.setPen(QColor(theme.MUTED))
        p.drawText(QRectF(rect.x(), rect.y() + d * 0.52, d, d * 0.2), Qt.AlignmentFlag.AlignCenter, self.center_bottom)
        # legend
        lx = cx + d / 2 + 24
        ly = cy - len(self.segments) * 13
        f = QFont(self.font())
        f.setPointSizeF(9.5)
        p.setFont(f)
        for i, (label, count, col) in enumerate(self.segments):
            y = ly + i * 28
            p.setPen(Qt.PenStyle.NoPen)
            p.setBrush(QColor(col))
            p.drawRoundedRect(QRectF(lx, y + 4, 12, 12), 3, 3)
            p.setPen(QColor(theme.TEXT))
            p.drawText(QRectF(lx + 20, y, w - lx - 24, 22), Qt.AlignmentFlag.AlignVCenter,
                       f"{label}: {count}")
