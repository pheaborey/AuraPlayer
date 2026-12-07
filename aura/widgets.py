"""Reusable custom widgets and vector icons."""

from __future__ import annotations

import hashlib
import math
import random
from pathlib import Path

from PySide6.QtCore import QByteArray, QPointF, QRectF, QSize, Qt, QTimer, Signal
from PySide6.QtGui import (
    QBrush, QColor, QFont, QFontMetrics, QIcon, QImage, QLinearGradient,
    QPainter, QPainterPath, QPen, QPixmap, QPolygonF,
)
from PySide6.QtWidgets import (
    QApplication, QGraphicsDropShadowEffect, QHBoxLayout, QLabel,
    QListWidgetItem, QSizePolicy, QToolButton, QVBoxLayout, QWidget,
)

from . import theme
from .media import Track

_PIXMAP_CACHE: dict[str, QPixmap] = {}


# --------------------------------------------------------------------------- icons
def icon(name: str, color: str = "#EDEBF6", size: int = 24) -> QIcon:
    # Draw at 2x for smooth edges, then let QIcon scale the *whole* pixmap
    # down. Setting a device pixel ratio here makes QIcon crop instead.
    scale = 2
    pixmap = QPixmap(size * scale, size * scale)
    pixmap.fill(Qt.GlobalColor.transparent)

    painter = QPainter(pixmap)
    painter.setRenderHint(QPainter.RenderHint.Antialiasing)
    painter.scale(scale, scale)
    c = QColor(color)
    painter.setPen(QPen(c, 1.9, Qt.PenStyle.SolidLine, Qt.PenCapStyle.RoundCap,
                        Qt.PenJoinStyle.RoundJoin))
    painter.setBrush(c)
    s = float(size)

    def poly(points) -> QPolygonF:
        return QPolygonF([QPointF(s * x, s * y) for x, y in points])

    def triangle(points) -> None:
        painter.drawPolygon(poly(points))

    if name in ("flag_en", "flag_km"):
        # Small rounded national flags used by the language switch button.
        painter.setPen(Qt.PenStyle.NoPen)
        clip = QPainterPath()
        clip.addRoundedRect(QRectF(0, 0, s, s), s * .12, s * .12)
        painter.save()
        painter.setClipPath(clip)
        if name == "flag_en":
            stripe_h = s / 13
            for index in range(13):
                painter.fillRect(
                    QRectF(0, stripe_h * index, s, stripe_h + 0.7),
                    QColor("#B31942" if index % 2 == 0 else "#FFFFFF"),
                )
            painter.fillRect(QRectF(0, 0, s * .44, stripe_h * 7),
                             QColor("#0A3161"))
            for row in range(4):
                for col in range(5):
                    x = s * (.05 + col * .085 + (row % 2) * .042)
                    y = s * (.055 + row * .115)
                    painter.fillRect(QRectF(x, y, s * .022, s * .022),
                                     QColor("#FFFFFF"))
        else:
            band_h = s / 4
            painter.fillRect(QRectF(0, 0, s, band_h), QColor("#003C71"))
            painter.fillRect(QRectF(0, band_h, s, band_h * 2), QColor("#AA1B23"))
            painter.fillRect(QRectF(0, band_h * 3, s, band_h), QColor("#003C71"))
            temple = QColor("#F4F1E8")
            painter.setBrush(temple)
            painter.fillRect(QRectF(s * .34, s * .68, s * .32, s * .045), temple)
            painter.fillRect(QRectF(s * .40, s * .60, s * .20, s * .08), temple)
            painter.drawPolygon(poly([(0.50, 0.38), (0.44, 0.60), (0.56, 0.60)]))
            painter.fillRect(QRectF(s * .485, s * .29, s * .03, s * .11), temple)
            painter.fillRect(QRectF(s * .29, s * .64, s * .04, s * .06), temple)
            painter.fillRect(QRectF(s * .67, s * .64, s * .04, s * .06), temple)
        painter.restore()
        painter.setPen(QPen(QColor(255, 255, 255, 140), 1.0))
        painter.setBrush(Qt.BrushStyle.NoBrush)
        painter.drawRoundedRect(QRectF(.5, .5, s - 1, s - 1), s * .12, s * .12)
        painter.end()
        return QIcon(pixmap)

    if name == "play":
        triangle([(0.33, 0.21), (0.80, 0.50), (0.33, 0.79)])
    elif name == "pause":
        painter.drawRoundedRect(QRectF(s * .29, s * .20, s * .15, s * .60), s * .025, s * .025)
        painter.drawRoundedRect(QRectF(s * .56, s * .20, s * .15, s * .60), s * .025, s * .025)
    elif name == "previous":
        painter.drawLine(QPointF(s * .22, s * .23), QPointF(s * .22, s * .77))
        triangle([(0.80, 0.23), (0.34, 0.50), (0.80, 0.77)])
    elif name == "next":
        painter.drawLine(QPointF(s * .78, s * .23), QPointF(s * .78, s * .77))
        triangle([(0.20, 0.23), (0.66, 0.50), (0.20, 0.77)])
    elif name == "stop":
        painter.drawRoundedRect(QRectF(s * .27, s * .27, s * .46, s * .46), s * .05, s * .05)
    elif name in ("volume", "mute"):
        triangle([(0.14, 0.39), (0.30, 0.39), (0.49, 0.21), (0.49, 0.79),
                  (0.30, 0.61), (0.14, 0.61)])
        painter.setBrush(Qt.BrushStyle.NoBrush)
        if name == "volume":
            painter.drawArc(QRectF(s * .54, s * .25, s * .32, s * .50), -58 * 16, 116 * 16)
            painter.drawArc(QRectF(s * .63, s * .34, s * .18, s * .32), -58 * 16, 116 * 16)
        else:
            painter.drawLine(QPointF(s * .60, s * .38), QPointF(s * .84, s * .62))
            painter.drawLine(QPointF(s * .84, s * .38), QPointF(s * .60, s * .62))
    elif name == "shuffle":
        painter.setBrush(Qt.BrushStyle.NoBrush)
        p1 = QPainterPath(QPointF(s * .16, s * .28))
        p1.cubicTo(QPointF(s * .45, s * .28), QPointF(s * .55, s * .72), QPointF(s * .84, s * .72))
        p2 = QPainterPath(QPointF(s * .16, s * .72))
        p2.cubicTo(QPointF(s * .45, s * .72), QPointF(s * .55, s * .28), QPointF(s * .84, s * .28))
        painter.drawPath(p1)
        painter.drawPath(p2)
        painter.setBrush(c)
        triangle([(0.84, 0.66), (0.72, 0.70), (0.78, 0.58)])
        triangle([(0.84, 0.34), (0.72, 0.30), (0.78, 0.42)])
    elif name in ("repeat", "repeat_one"):
        painter.setBrush(Qt.BrushStyle.NoBrush)
        painter.drawArc(QRectF(s * .16, s * .18, s * .68, s * .64), 42 * 16, 285 * 16)
        painter.setBrush(c)
        triangle([(0.84, 0.40), (0.70, 0.35), (0.76, 0.49)])
        if name == "repeat_one":
            font = QFont(theme.FONT_STACK.split(",")[0].strip('"'))
            font.setBold(True)
            font.setPointSizeF(max(8, s * .30))
            painter.setFont(font)
            painter.drawText(QRectF(s * .30, s * .28, s * .42, s * .44),
                             Qt.AlignmentFlag.AlignCenter, "1")
    elif name == "pin":
        painter.setBrush(Qt.BrushStyle.NoBrush)
        painter.drawEllipse(QRectF(s * .38, s * .14, s * .24, s * .24))
        painter.drawLine(QPointF(s * .50, s * .38), QPointF(s * .50, s * .86))
        painter.drawLine(QPointF(s * .32, s * .86), QPointF(s * .68, s * .86))
        painter.drawLine(QPointF(s * .34, s * .60), QPointF(s * .66, s * .60))
    elif name == "mini":
        painter.setBrush(Qt.BrushStyle.NoBrush)
        painter.drawRoundedRect(QRectF(s * .10, s * .24, s * .80, s * .52), s * .07, s * .07)
        painter.setBrush(c)
        painter.drawRoundedRect(QRectF(s * .16, s * .34, s * .20, s * .32), s * .04, s * .04)
        painter.drawRoundedRect(QRectF(s * .44, s * .40, s * .36, s * .06), s * .02, s * .02)
        painter.drawRoundedRect(QRectF(s * .44, s * .54, s * .24, s * .06), s * .02, s * .02)
    elif name == "expand":
        painter.setBrush(Qt.BrushStyle.NoBrush)
        painter.drawRoundedRect(QRectF(s * .17, s * .17, s * .66, s * .66), s * .08, s * .08)
        painter.setBrush(c)
        triangle([(0.50, 0.30), (0.40, 0.42), (0.60, 0.42)])
        triangle([(0.50, 0.70), (0.40, 0.58), (0.60, 0.58)])
        triangle([(0.30, 0.50), (0.42, 0.40), (0.42, 0.60)])
        triangle([(0.70, 0.50), (0.58, 0.40), (0.58, 0.60)])
    elif name == "close":
        painter.drawLine(QPointF(s * .24, s * .24), QPointF(s * .76, s * .76))
        painter.drawLine(QPointF(s * .76, s * .24), QPointF(s * .24, s * .76))
    elif name == "minimize":
        painter.drawLine(QPointF(s * .20, s * .52), QPointF(s * .80, s * .52))
    elif name == "maximize":
        painter.setBrush(Qt.BrushStyle.NoBrush)
        painter.drawRect(QRectF(s * .22, s * .20, s * .56, s * .60))
    elif name == "folder":
        p = QPainterPath()
        p.moveTo(s * .12, s * .26)
        p.lineTo(s * .42, s * .26)
        p.lineTo(s * .52, s * .38)
        p.lineTo(s * .88, s * .38)
        p.lineTo(s * .88, s * .78)
        p.lineTo(s * .12, s * .78)
        p.closeSubpath()
        painter.drawPath(p)
    elif name == "plus":
        painter.drawLine(QPointF(s * .50, s * .20), QPointF(s * .50, s * .80))
        painter.drawLine(QPointF(s * .20, s * .50), QPointF(s * .80, s * .50))
    elif name == "trash":
        painter.setBrush(Qt.BrushStyle.NoBrush)
        painter.drawRoundedRect(QRectF(s * .24, s * .30, s * .52, s * .52), s * .06, s * .06)
        painter.drawLine(QPointF(s * .18, s * .30), QPointF(s * .82, s * .30))
        painter.drawLine(QPointF(s * .40, s * .22), QPointF(s * .60, s * .22))
    elif name == "music":
        painter.drawEllipse(QRectF(s * .20, s * .66, s * .24, s * .18))
        painter.drawLine(QPointF(s * .44, s * .72), QPointF(s * .44, s * .22))
        p = QPainterPath(QPointF(s * .44, s * .22))
        p.cubicTo(QPointF(s * .66, s * .26), QPointF(s * .76, s * .38), QPointF(s * .68, s * .54))
        painter.drawPath(p)
    elif name == "globe":
        painter.setBrush(Qt.BrushStyle.NoBrush)
        painter.drawEllipse(QRectF(s * .16, s * .16, s * .68, s * .68))
        painter.drawEllipse(QRectF(s * .36, s * .16, s * .28, s * .68))
        painter.drawLine(QPointF(s * .18, s * .50), QPointF(s * .82, s * .50))
    elif name == "video":
        painter.drawRoundedRect(QRectF(s * .12, s * .24, s * .76, s * .52), s * .08, s * .08)
        painter.setPen(QPen(QColor(theme.BG), 1.4))
        triangle([(0.44, 0.36), (0.68, 0.50), (0.44, 0.64)])
    elif name == "search":
        painter.setBrush(Qt.BrushStyle.NoBrush)
        painter.drawEllipse(QRectF(s * .18, s * .16, s * .46, s * .46))
        painter.drawLine(QPointF(s * .52, s * .52), QPointF(s * .82, s * .82))
    elif name == "queue":
        for y in (0.28, 0.50, 0.72):
            painter.drawRoundedRect(QRectF(s * .20, s * y, s * .44, s * .07), s * .02, s * .02)
            painter.drawEllipse(QRectF(s * .72, s * (y - .02), s * .10, s * .10))
    elif name == "archive":
        painter.setBrush(Qt.BrushStyle.NoBrush)
        painter.drawRoundedRect(QRectF(s * .14, s * .26, s * .72, s * .58), s * .05, s * .05)
        painter.setBrush(c)
        painter.drawRoundedRect(QRectF(s * .12, s * .17, s * .76, s * .16), s * .04, s * .04)
        painter.setBrush(Qt.BrushStyle.NoBrush)
        painter.drawLine(QPointF(s * .40, s * .48), QPointF(s * .60, s * .48))
    elif name == "chevron_down":
        triangle([(0.24, 0.38), (0.76, 0.38), (0.50, 0.70)])
    elif name == "chevron_right":
        triangle([(0.38, 0.24), (0.38, 0.76), (0.70, 0.50)])
    else:
        painter.drawEllipse(QRectF(s * .25, s * .25, s * .50, s * .50))

    painter.end()
    return QIcon(pixmap)


class IconButton(QToolButton):
    def __init__(self, icon_name: str, tooltip: str = "", size: int = 24,
                 button_size: int = 36, parent=None) -> None:
        super().__init__(parent)
        self._button_size = button_size
        self.setIcon(icon(icon_name, size=size))
        self.setIconSize(QSize(size, size))
        self.setFixedSize(button_size, button_size)
        self.setToolTip(tooltip)
        self.setCursor(Qt.CursorShape.PointingHandCursor)
        self.setFocusPolicy(Qt.FocusPolicy.NoFocus)

    def sizeHint(self) -> QSize:
        # Layouts use sizeHint(), not fixedSize(), when distributing space.
        return QSize(self._button_size, self._button_size)


# ------------------------------------------------------------------- artwork
def artwork_pixmap(data: bytes | None, size: int, radius: float = 14.0) -> QPixmap:
    """Return a rounded, aspect-filled pixmap; uses a memory cache."""
    key = f"{hashlib.blake2b(data or b'', digest_size=12).hexdigest()}_{size}_{radius}"
    cached = _PIXMAP_CACHE.get(key)
    if cached is not None:
        return cached

    if data:
        image = QImage.fromData(QByteArray(data))
    else:
        image = QImage()

    target = QPixmap(size, size)
    target.fill(Qt.GlobalColor.transparent)
    painter = QPainter(target)
    painter.setRenderHint(QPainter.RenderHint.Antialiasing)
    painter.setRenderHint(QPainter.RenderHint.SmoothPixmapTransform)

    if not image.isNull():
        scaled = image.scaled(size, size, Qt.AspectRatioMode.KeepAspectRatioByExpanding,
                              Qt.TransformationMode.SmoothTransformation)
        x = (scaled.width() - size) // 2
        y = (scaled.height() - size) // 2
        source = scaled.copy(x, y, size, size)
        mask = QImage(size, size, QImage.Format.Format_ARGB32)
        mask.fill(Qt.GlobalColor.transparent)
        mp = QPainter(mask)
        mp.setRenderHint(QPainter.RenderHint.Antialiasing)
        mp.setBrush(QColor(255, 255, 255))
        mp.setPen(Qt.PenStyle.NoPen)
        mp.drawRoundedRect(QRectF(0, 0, size, size), radius, radius)
        mp.end()

        painter.drawPixmap(0, 0, QPixmap.fromImage(source))
        # Qt 6 has no QImage.setAlphaChannel(); use destination-in compositing.
        painter.setCompositionMode(
            QPainter.CompositionMode.CompositionMode_DestinationIn)
        painter.drawImage(0, 0, mask)
        painter.setCompositionMode(
            QPainter.CompositionMode.CompositionMode_SourceOver)
    else:
        gradient = QPainterPath()
        gradient.addRoundedRect(QRectF(0, 0, size, size), radius, radius)
        grad = QLinearGradient(0, 0, size, size)
        grad.setColorAt(0, QColor("#2A1D4A"))
        grad.setColorAt(1, QColor("#122338"))
        painter.fillPath(gradient, QBrush(grad))
        note = icon("music", "#BBA6FF", max(20, int(size * .42)))
        note_rect = QRectF(size * .28, size * .28, size * .44, size * .44)
        painter.drawPixmap(note_rect.toRect(), note.pixmap(note_rect.size().toSize()))
    painter.end()

    _PIXMAP_CACHE[key] = target
    return target


class CoverLabel(QLabel):
    """Album art label that keeps its rounded pixmap sharp across resizes."""

    def __init__(self, size: int = 320, radius: float = 22.0, glow: bool = True,
                 parent=None) -> None:
        super().__init__(parent)
        self._size = size
        self._radius = radius
        self._data: bytes | None = None
        self.setFixedSize(size, size)
        self.setAlignment(Qt.AlignmentFlag.AlignCenter)
        if glow:
            shadow = QGraphicsDropShadowEffect(self)
            shadow.setBlurRadius(46)
            shadow.setOffset(0, 12)
            shadow.setColor(QColor(124, 62, 255, 150))
            self.setGraphicsEffect(shadow)

    def set_artwork(self, data: bytes | None) -> None:
        self._data = data
        self.setPixmap(artwork_pixmap(data, self._size, self._radius))

    def resizeEvent(self, event) -> None:
        super().resizeEvent(event)
        if self._data or self.pixmap() is not None:
            self.setPixmap(artwork_pixmap(self._data, self.width(), self._radius))


# ------------------------------------------------------------------ waveform
class Waveform(QWidget):
    """Small animated equalizer used as a 'now playing' indicator."""

    def __init__(self, bars: int = 36, height: int = 56, parent=None) -> None:
        super().__init__(parent)
        self.setFixedHeight(height)
        self._bars = bars
        self._values = [random.uniform(.08, .22) for _ in range(bars)]
        self._targets = list(self._values)
        self._active = False
        self._timer = QTimer(self)
        self._timer.setInterval(90)
        self._timer.timeout.connect(self._tick)

    def set_active(self, active: bool) -> None:
        self._active = active
        if active:
            self._timer.start()
        else:
            self._timer.stop()
            self._targets = [0.06 for _ in range(self._bars)]
            self.update()

    def _tick(self) -> None:
        for i in range(self._bars):
            if random.random() < 0.35:
                wave = 0.5 + 0.5 * math.sin((i / self._bars) * math.pi)
                self._targets[i] = random.uniform(0.10, 0.30 + 0.62 * wave)
        self.update()

    def paintEvent(self, event) -> None:
        painter = QPainter(self)
        painter.setRenderHint(QPainter.RenderHint.Antialiasing)
        width = self.width()
        height = self.height()
        gap = 3
        bar_w = max(2, (width - gap * (self._bars - 1)) / self._bars)
        for i, value in enumerate(self._values):
            self._values[i] += (self._targets[i] - value) * 0.22
            h = max(3, self._values[i] * height)
            x = i * (bar_w + gap)
            y = (height - h) / 2
            color = QColor(theme.ACCENT) if i % 3 else QColor(theme.ACCENT_2)
            color.setAlpha(210)
            painter.setBrush(color)
            painter.setPen(Qt.PenStyle.NoPen)
            painter.drawRoundedRect(QRectF(x, y, bar_w, h), bar_w / 2, bar_w / 2)


# ---------------------------------------------------------------- drop layer
class DropOverlay(QWidget):
    def __init__(self, parent=None) -> None:
        super().__init__(parent)
        self.setAttribute(Qt.WidgetAttribute.WA_TransparentForMouseEvents, True)
        self.setAcceptDrops(False)
        self.hide()
        layout = QVBoxLayout(self)
        layout.setAlignment(Qt.AlignmentFlag.AlignCenter)
        self.title = QLabel()
        self.title.setObjectName("DropTitle")
        self.subtitle = QLabel()
        self.apply_styles()
        layout.addWidget(self.title)
        layout.addWidget(self.subtitle)

    def apply_styles(self) -> None:
        self.title.setStyleSheet(
            f"font-size:{theme.font_px(26)};font-weight:700;color:{theme.TEXT};"
            "background:transparent;"
        )
        self.subtitle.setStyleSheet(
            f"font-size:{theme.font_px(13)};color:{theme.MUTED};background:transparent;"
        )

    def paintEvent(self, event) -> None:
        painter = QPainter(self)
        painter.fillRect(self.rect(), QColor(11, 11, 18, 226))
        pen = QPen(QColor(theme.ACCENT), 3)
        painter.setPen(pen)
        painter.setBrush(Qt.BrushStyle.NoBrush)
        margin = 16
        painter.drawRoundedRect(self.rect().adjusted(margin, margin, -margin, -margin),
                                22, 22)

    def set_text(self, title: str, subtitle: str) -> None:
        self.title.setText(title)
        self.subtitle.setText(subtitle)


# ------------------------------------------------------------- list rows
class GroupHeaderRow(QWidget):
    """Collapsible header for a folder / archive group in the playlist."""

    clicked = Signal()

    def __init__(self, label: str, caption: str, count: int, kind: str,
                 collapsed: bool, parent=None) -> None:
        super().__init__(parent)
        self.setFixedHeight(34)
        self.setCursor(Qt.CursorShape.PointingHandCursor)
        layout = QHBoxLayout(self)
        layout.setContentsMargins(6, 2, 6, 2)
        layout.setSpacing(7)

        self.chevron = QLabel()
        chevron_name = "chevron_right" if collapsed else "chevron_down"
        self.chevron.setPixmap(icon(chevron_name, theme.MUTED, 14).pixmap(QSize(14, 14)))
        layout.addWidget(self.chevron)

        kind_icon = "archive" if kind == "archive" else "folder"
        source_icon = QLabel()
        source_icon.setPixmap(icon(kind_icon, theme.ACCENT_SOFT, 15).pixmap(QSize(15, 15)))
        layout.addWidget(source_icon)

        self.label = QLabel(f"{caption}: {label}")
        self.label.setWordWrap(False)
        layout.addWidget(self.label, 1)

        self.count = QLabel(str(count))
        layout.addWidget(self.count)
        self.apply_styles()

    def apply_styles(self) -> None:
        self.label.setStyleSheet(
            f"font-size:{theme.font_px(11)};font-weight:700;color:#D5D2E8;"
            "background:transparent;")
        self.count.setStyleSheet(
            f"font-size:{theme.font_px(10)};color:{theme.MUTED};"
            "background:rgba(255,255,255,0.06);border-radius:8px;padding:2px 7px;"
        )

    def mousePressEvent(self, event) -> None:
        self.clicked.emit()
        super().mousePressEvent(event)


class TrackRow(QWidget):
    """A rich list row used by both the playlist and the queue."""

    def __init__(self, track: Track, number: str = "", playing: bool = False,
                 parent=None) -> None:
        super().__init__(parent)
        self.track = track
        layout = QHBoxLayout(self)
        layout.setContentsMargins(8, 5, 8, 5)
        layout.setSpacing(10)

        self.cover = QLabel()
        self.cover.setFixedSize(40, 40)
        self.cover.setScaledContents(False)
        self.cover.setPixmap(artwork_pixmap(track.artwork, 40, 9))
        layout.addWidget(self.cover)

        text = QVBoxLayout()
        text.setSpacing(2)
        self._playing = playing
        self._title_text = track.display_title
        self._subtitle_text = f"{number}{track.artist or track.album or track.file_name}"
        self.title = QLabel(self._title_text)
        self.title.setMaximumWidth(210)
        self.title.setWordWrap(False)
        self.title.setTextInteractionFlags(Qt.TextInteractionFlag.NoTextInteraction)
        self.subtitle = QLabel(self._subtitle_text)
        self.subtitle.setMaximumWidth(210)
        self.subtitle.setWordWrap(False)
        text.addWidget(self.title)
        text.addWidget(self.subtitle)
        layout.addLayout(text, 1)

        duration = track.duration_ms // 1000
        if duration > 0:
            label = f"{duration // 60:02d}:{duration % 60:02d}"
        else:
            label = "–:–"
        self.time = QLabel(label)
        self.time.setAlignment(Qt.AlignmentFlag.AlignRight | Qt.AlignmentFlag.AlignVCenter)
        layout.addWidget(self.time)
        self.setSizePolicy(QSizePolicy.Policy.Expanding, QSizePolicy.Policy.Fixed)
        self.apply_styles()

    def apply_styles(self) -> None:
        self.title.setStyleSheet(
            f"font-size:{theme.font_px(12)};font-weight:600;"
            f"color:{'#B9A0FF' if self._playing else '#EDEBF6'};background:transparent;"
        )
        self.subtitle.setStyleSheet(
            f"font-size:{theme.font_px(10)};color:{theme.MUTED};background:transparent;")
        self.time.setStyleSheet(
            f"font-size:{theme.font_px(10)};color:{theme.MUTED};background:transparent;")

    def resizeEvent(self, event) -> None:
        super().resizeEvent(event)
        for label, full_text in ((self.title, self._title_text),
                                 (self.subtitle, self._subtitle_text)):
            metrics = QFontMetrics(label.font())
            label.setText(metrics.elidedText(
                full_text, Qt.TextElideMode.ElideRight, max(40, label.width())))


def make_row_item(track: Track, number: str = "", playing: bool = False):
    """Return ``(item, row_widget)`` for insertion into a ``QListWidget``."""
    item = QListWidgetItem()
    item.setSizeHint(QSize(10, 54))
    item.setData(Qt.ItemDataRole.UserRole, track.uid)
    item.setToolTip(f"{track.display_title}\n{track.artist}\n{track.file_name}")
    return item, TrackRow(track, number, playing)
