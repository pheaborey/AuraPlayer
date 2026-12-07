"""Compact floating player that stays in sync with the full window."""

from __future__ import annotations

from pathlib import Path

from PySide6.QtCore import QPoint, Qt, Signal
from PySide6.QtGui import QColor, QMouseEvent
from PySide6.QtWidgets import (
    QHBoxLayout, QLabel, QSlider, QVBoxLayout, QWidget,
)

from . import theme
from .media import Track
from .widgets import CoverLabel, IconButton, icon

from .i18n import Translator


class MiniPlayer(QWidget):
    playToggled = Signal()
    previousRequested = Signal()
    nextRequested = Signal()
    seekRequested = Signal(int)
    expandRequested = Signal()
    closeRequested = Signal()
    pinToggled = Signal(bool)

    def __init__(self, translator: Translator, parent=None) -> None:
        super().__init__(parent)
        self.t = translator
        self.setObjectName("MiniRoot")
        self.setWindowFlags(self.windowFlags() | Qt.WindowType.FramelessWindowHint)
        self.setAttribute(Qt.WidgetAttribute.WA_TranslucentBackground, True)
        self.setFixedSize(470, 148)
        self.setAcceptDrops(True)
        self._drag_origin: QPoint | None = None
        self._pinned = False

        root = QVBoxLayout(self)
        root.setContentsMargins(14, 12, 14, 12)
        root.setSpacing(8)

        top = QHBoxLayout()
        top.setSpacing(11)

        self.cover = CoverLabel(84, radius=12, glow=False)
        top.addWidget(self.cover)

        middle = QVBoxLayout()
        middle.setSpacing(4)
        self.title = QLabel(self.t.tr("unknown_title"))
        self.title.setObjectName("HeroTitle")
        self.subtitle = QLabel(self.t.tr("unknown_artist"))
        self.apply_styles()
        middle.addWidget(self.title)
        middle.addWidget(self.subtitle)
        middle.addStretch(1)
        top.addLayout(middle, 1)

        controls = QHBoxLayout()
        controls.setSpacing(6)
        self.prev_btn = IconButton("previous", self.t.tr("previous"), 18, 30)
        self.play_btn = IconButton("play", self.t.tr("play"), 22, 38)
        self.next_btn = IconButton("next", self.t.tr("next"), 18, 30)
        self.prev_btn.clicked.connect(self.previousRequested.emit)
        self.play_btn.clicked.connect(self.playToggled.emit)
        self.next_btn.clicked.connect(self.nextRequested.emit)
        controls.addWidget(self.prev_btn)
        controls.addWidget(self.play_btn)
        controls.addWidget(self.next_btn)
        top.addLayout(controls)

        self.pin_btn = IconButton("pin", self.t.tr("always_top"), 16, 28)
        self.pin_btn.setCheckable(True)
        self.pin_btn.clicked.connect(self._on_pin)
        self.expand_btn = IconButton("expand", self.t.tr("full_mode"), 16, 28)
        self.expand_btn.clicked.connect(self.expandRequested.emit)
        self.close_btn = IconButton("close", self.t.tr("close"), 16, 28)
        self.close_btn.setObjectName("CloseButton")
        self.close_btn.clicked.connect(self.closeRequested.emit)
        top.addWidget(self.pin_btn)
        top.addWidget(self.expand_btn)
        top.addWidget(self.close_btn)
        root.addLayout(top)

        self.seek = QSlider(Qt.Orientation.Horizontal)
        self.seek.setObjectName("SeekSlider")
        self.seek.setFixedHeight(12)
        self.seek.setRange(0, 1000)
        self.seek.valueChanged.connect(lambda v: self.seekRequested.emit(v))
        root.addWidget(self.seek)

        self._seeking = False

    # ------------------------------------------------------------- rendering
    def apply_styles(self) -> None:
        self.title.setStyleSheet(
            f"font-size:{theme.font_px(14)};font-weight:700;background:transparent;")
        self.subtitle.setStyleSheet(
            f"font-size:{theme.font_px(11)};color:{theme.MUTED};background:transparent;")

    def paintEvent(self, event) -> None:
        from PySide6.QtGui import QPainter, QBrush, QPen, QLinearGradient
        painter = QPainter(self)
        painter.setRenderHint(QPainter.RenderHint.Antialiasing)
        rect = self.rect().adjusted(1, 1, -1, -1)
        grad = QLinearGradient(0, 0, self.width(), self.height())
        grad.setColorAt(0, QColor("#171325"))
        grad.setColorAt(1, QColor("#0C0C14"))
        painter.setBrush(QBrush(grad))
        painter.setPen(QPen(QColor(255, 255, 255, 34), 1))
        painter.drawRoundedRect(rect, 18, 18)

    def set_track(self, track: Track | None) -> None:
        if track is None:
            self.cover.set_artwork(None)
            self.title.setText(self.t.tr("unknown_title"))
            self.subtitle.setText(self.t.tr("unknown_artist"))
            return
        self.cover.set_artwork(track.artwork)
        self.title.setText(track.display_title)
        artist = track.artist or self.t.tr("unknown_artist")
        album = track.album
        self.subtitle.setText(f"{artist}  ·  {album}" if album else artist)

    def set_playing(self, playing: bool) -> None:
        self.play_btn.setIcon(icon("pause" if playing else "play", size=22))
        self.play_btn.setToolTip(self.t.tr("pause" if playing else "play"))

    def set_position(self, elapsed: int, total: int) -> None:
        if self._seeking or total <= 0:
            return
        self.seek.blockSignals(True)
        self.seek.setValue(int(elapsed / total * 1000))
        self.seek.blockSignals(False)

    def set_pinned(self, pinned: bool) -> None:
        self._pinned = pinned
        self.pin_btn.setChecked(pinned)
        # setWindowFlags() hides a visible widget, so capture state first.
        was_visible = self.isVisible()
        position = self.pos()
        flags = self.windowFlags()
        if pinned:
            flags |= Qt.WindowType.WindowStaysOnTopHint
        else:
            flags &= ~Qt.WindowType.WindowStaysOnTopHint
        self.setWindowFlags(flags)
        self.move(position)
        if was_visible:
            self.show()
            self.raise_()

    def retranslate(self) -> None:
        self.prev_btn.setToolTip(self.t.tr("previous"))
        self.play_btn.setToolTip(self.t.tr("play"))
        self.next_btn.setToolTip(self.t.tr("next"))
        self.pin_btn.setToolTip(self.t.tr("always_top"))
        self.expand_btn.setToolTip(self.t.tr("full_mode"))
        self.close_btn.setToolTip(self.t.tr("close"))
        if self.cover.pixmap() is None:
            self.title.setText(self.t.tr("unknown_title"))
            self.subtitle.setText(self.t.tr("unknown_artist"))

    # ----------------------------------------------------------------- events
    def _on_pin(self, checked: bool) -> None:
        self.pinToggled.emit(checked)

    def mousePressEvent(self, event: QMouseEvent) -> None:
        if event.button() == Qt.MouseButton.LeftButton:
            self._drag_origin = event.globalPosition().toPoint() - self.pos()
        super().mousePressEvent(event)

    def mouseMoveEvent(self, event: QMouseEvent) -> None:
        if self._drag_origin is not None and event.buttons() & Qt.MouseButton.LeftButton:
            self.move(event.globalPosition().toPoint() - self._drag_origin)
        super().mouseMoveEvent(event)

    def mouseReleaseEvent(self, event: QMouseEvent) -> None:
        self._drag_origin = None
        super().mouseReleaseEvent(event)

    def mouseDoubleClickEvent(self, event: QMouseEvent) -> None:
        self.expandRequested.emit()
        super().mouseDoubleClickEvent(event)
