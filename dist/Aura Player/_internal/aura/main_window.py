"""Main full-size player window."""

from __future__ import annotations

import random
import sys
from pathlib import Path

from PySide6.QtCore import (
    QItemSelectionModel, QPoint, QRect, QRectF, QSize, Qt, QThread, QTimer,
    Signal, QUrl,
)
from PySide6.QtGui import (
    QAction, QBrush, QColor, QDesktopServices, QKeySequence, QLinearGradient,
    QMouseEvent, QPainter, QPainterPath, QPixmap, QRadialGradient, QRegion,
    QShortcut,
)
from PySide6.QtWidgets import (
    QAbstractItemView, QApplication, QComboBox, QFileDialog, QHBoxLayout, QLabel,
    QLineEdit, QListWidget, QListWidgetItem, QMenu, QMessageBox, QProgressBar, QPushButton,
    QSizePolicy, QSlider, QStackedWidget, QSystemTrayIcon, QToolButton,
    QVBoxLayout, QWidget,
)

from . import theme
from .archives import (
    ArchiveError, clear_extracted_cache, extract_archive, is_archive,
)
from .config import APP_NAME, APP_VERSION, read_setting, write_setting
from .engine import PlayerEngine
from .i18n import Translator
from .media import (
    Track, all_supported_extensions, art_from_data, art_from_images,
    is_image_file, is_supported, iter_media_files,
)
from .mini_player import MiniPlayer
from .widgets import (
    CoverLabel, DropOverlay, GroupHeaderRow, IconButton, TrackRow, Waveform,
    artwork_pixmap, icon,
)


# ---------------------------------------------------------------- background
class ArtBackground(QWidget):
    """Soft album-art wash painted behind the entire interface."""

    def __init__(self, parent=None) -> None:
        super().__init__(parent)
        self._pixmap: QPixmap | None = None

    def set_artwork(self, data: bytes | None) -> None:
        if not data:
            self._pixmap = None
        else:
            from PySide6.QtGui import QImage
            image = QImage.fromData(data)
            self._pixmap = QPixmap.fromImage(image) if not image.isNull() else None
        self.update()

    def paintEvent(self, event) -> None:
        painter = QPainter(self)
        painter.setRenderHint(QPainter.RenderHint.SmoothPixmapTransform)
        painter.fillRect(self.rect(), QColor(theme.BG))

        if self._pixmap and not self._pixmap.isNull():
            area = self.rect()
            ratio = max(area.width() / self._pixmap.width(),
                        area.height() / self._pixmap.height())
            size = QSize(int(self._pixmap.width() * ratio),
                         int(self._pixmap.height() * ratio))
            x = (area.width() - size.width()) // 2
            y = (area.height() - size.height()) // 3
            painter.setOpacity(0.26)
            painter.drawPixmap(x, y, self._pixmap.scaled(
                size, Qt.AspectRatioMode.KeepAspectRatioByExpanding,
                Qt.TransformationMode.SmoothTransformation))
            painter.setOpacity(1.0)

        overlay = QLinearGradient(0, 0, 0, self.height())
        overlay.setColorAt(0, QColor(11, 11, 18, 205))
        overlay.setColorAt(0.45, QColor(11, 11, 18, 165))
        overlay.setColorAt(1, QColor(11, 11, 18, 245))
        painter.fillRect(self.rect(), QBrush(overlay))

        glow = QRadialGradient(self.width() * 0.5, 0, self.width() * 0.85)
        glow.setColorAt(0, QColor(139, 92, 246, 58))
        glow.setColorAt(1, QColor(139, 92, 246, 0))
        painter.fillRect(self.rect(), QBrush(glow))


# ------------------------------------------------------------------- scanner
class MediaScanner(QThread):
    """Scans inputs in the background and publishes batches as they finish."""

    batchReady = Signal(list, int)   # tracks, skipped in that batch
    progress = Signal(int, int)      # completed units, total units
    scanFinished = Signal(int, list)  # skipped, errors

    BATCH_SIZE = 8

    def __init__(self, paths: list[Path], parent=None) -> None:
        super().__init__(parent)
        self.paths = paths

    def run(self) -> None:
        tasks: list[tuple[str, Path, str, str, str, list[Path]]] = []
        skipped = 0
        errors: list[str] = []

        # Collect photos first so every track can be given the photos from its
        # own folder/archive (plus loose photos dropped alongside it).
        loose_images: list[Path] = []
        folder_images: dict[str, list[Path]] = {}
        for path in self.paths:
            if path.is_dir():
                folder_images[str(path.resolve()).lower()] = [
                    item for item in path.rglob("*")
                    if item.is_file() and is_image_file(item)
                ]
            elif path.is_file() and is_image_file(path):
                loose_images.append(path)

        # Work units are files plus archives found inside dropped folders.
        for path in self.paths:
            if self.isInterruptionRequested():
                break
            try:
                if path.is_dir():
                    group_key = str(path.resolve()).lower()
                    photos = folder_images[group_key]
                    for media in iter_media_files(path):
                        tasks.append(("media", media, group_key, path.name,
                                      "folder", photos))
                    for candidate in path.rglob("*"):
                        if candidate.is_file() and is_archive(candidate):
                            tasks.append(("archive", candidate, group_key,
                                          path.name, "folder", photos))
                elif is_archive(path):
                    tasks.append(("archive", path, "", "", "", loose_images))
                elif is_supported(path):
                    tasks.append(("media", path, "", "", "", loose_images))
                elif is_image_file(path):
                    pass  # artwork candidate only, never a playlist entry
                else:
                    skipped += 1
            except Exception as exc:
                errors.append(f"{path.name}: {exc}")

        total = len(tasks)
        self.progress.emit(0, total)
        buffer: list[Track] = []
        done = 0

        def flush() -> None:
            if not buffer:
                return
            self._apply_art(list(buffer))
            self.batchReady.emit(list(buffer), 0)
            buffer.clear()

        for kind, path, group_key, group_label, group_kind, photos in tasks:
            if self.isInterruptionRequested():
                break
            try:
                if kind == "media":
                    buffer.append(Track.from_path(
                        path, group_key=group_key, group_label=group_label,
                        group_kind=group_kind, art_sources=photos))
                else:
                    media, found_images = extract_archive(path)
                    archive_key = f"archive:{path.resolve()}".lower()
                    for item in media:
                        # Archive photos are held in memory; folder photos stay
                        # on disk as a fallback for archives without art.
                        buffer.append(Track.from_path(
                            item, source_archive=path.name, group_key=archive_key,
                            group_label=path.name, group_kind="archive",
                            art_sources=photos, art_data=found_images))
                    flush()  # each finished archive appears immediately
            except Exception as exc:
                errors.append(f"{path.name}: {exc}")

            done += 1
            self.progress.emit(done, total)
            if len(buffer) >= self.BATCH_SIZE:
                flush()

        flush()
        self.scanFinished.emit(skipped, errors)

    @staticmethod
    def _apply_art(batch: list[Track], images: list[Path] | None = None) -> None:
        fallback = list({str(p.resolve()).lower(): p
                         for p in (images or [])}.values())
        for track in batch:
            # Photos from this track's own folder/archive win over embedded
            # album art, even when several photos are present.
            photo = art_from_data(track.art_data)
            if photo is None:
                candidates = track.art_sources or fallback
                unique = list({str(p.resolve()).lower(): p
                               for p in candidates}.values())
                photo = art_from_images(track.path, unique)
            if photo is not None:
                track.artwork = photo


# ------------------------------------------------------------------ queue UI
class QueueList(QListWidget):
    externalPathsDropped = Signal(list)
    orderChanged = Signal()

    def __init__(self, parent=None) -> None:
        super().__init__(parent)
        self.setDragDropMode(QAbstractItemView.DragDropMode.InternalMove)
        self.setDefaultDropAction(Qt.DropAction.MoveAction)
        self.setSelectionMode(QAbstractItemView.SelectionMode.SingleSelection)

    def dragEnterEvent(self, event) -> None:
        if event.mimeData() and event.mimeData().hasUrls():
            event.acceptProposedAction()
        else:
            super().dragEnterEvent(event)

    def dragMoveEvent(self, event) -> None:
        if event.mimeData() and event.mimeData().hasUrls():
            event.acceptProposedAction()
        else:
            super().dragMoveEvent(event)

    def dropEvent(self, event) -> None:
        mime = event.mimeData()
        if mime and mime.hasUrls():
            paths = []
            for url in mime.urls():
                local = Path(url.toLocalFile())
                if local:
                    paths.append(local)
            self.externalPathsDropped.emit(paths)
            event.acceptProposedAction()
            return
        super().dropEvent(event)
        QTimer.singleShot(0, self.orderChanged.emit)


# -------------------------------------------------------------- main window
class MainWindow(QWidget):
    FONT_MODES = (
        ("default", 1.0),
        ("large", 1.18),
        ("extra", 1.36),
    )

    def __init__(self, translator: Translator, engine: PlayerEngine) -> None:
        super().__init__()
        self.t = translator
        self.engine = engine

        self.tracks: list[Track] = []
        self.current_uid: str | None = None
        self.queue: list[str] = []
        self._path_keys: set[str] = set()
        self._filter = ""
        self._collapsed_groups: set[str] = set()
        self._seeking = False
        self._pinned = bool(read_setting("always_on_top", False, bool))
        self._pending_paths: list[Path] = []
        self._scan_added = 0
        self._scanner: MediaScanner | None = None
        self._maximized = False
        self._drag_origin: QPoint | None = None
        self._saved_geometry: QRect | None = None

        self.setObjectName("Root")
        self.setWindowTitle(f"{APP_NAME} {APP_VERSION}")
        self.setWindowFlags(self.windowFlags() | Qt.WindowType.FramelessWindowHint)
        self.setAttribute(Qt.WidgetAttribute.WA_TranslucentBackground, True)
        self.setMinimumSize(940, 620)
        self.resize(1180, 760)
        self.setAcceptDrops(True)
        self.setStyleSheet(theme.stylesheet())

        self._build_ui()
        self._build_tray()
        self._connect_engine()
        self._connect_shortcuts()
        self.retranslate()

        saved_mode = read_setting("font_mode", "default")
        font_index = next((i for i, (mode, _) in enumerate(self.FONT_MODES)
                           if mode == saved_mode), 0)
        self.font_combo.blockSignals(True)
        self.font_combo.setCurrentIndex(font_index)
        self.font_combo.blockSignals(False)
        theme.set_font_scale(self.FONT_MODES[font_index][1])
        self._apply_font_styles()

        initial_volume = int(read_setting("volume", 80, int))
        self.volume_slider.setValue(initial_volume)
        self.engine.set_volume(initial_volume)

        self.mini = MiniPlayer(self.t)
        self._connect_mini()
        self.mini.set_pinned(self._pinned)

        self._center_on_screen()
        QTimer.singleShot(0, lambda: self.engine.set_video_window(self.video_surface))

    # ------------------------------------------------------------------- build
    def _build_ui(self) -> None:
        outer = QVBoxLayout(self)
        outer.setContentsMargins(0, 0, 0, 0)
        outer.setSpacing(0)

        self.bg = ArtBackground(self)
        self.bg.lower()

        # ---- title bar
        self.title_bar = QWidget()
        self.title_bar.setObjectName("TitleBar")
        self.title_bar.setFixedHeight(54)
        bar_layout = QHBoxLayout(self.title_bar)
        bar_layout.setContentsMargins(18, 0, 10, 0)
        bar_layout.setSpacing(10)

        brand = QLabel()
        brand.setPixmap(icon("music", theme.ACCENT_SOFT, 22).pixmap(QSize(22, 22)))
        self.app_title = QLabel(APP_NAME)
        self.app_title.setObjectName("AppTitle")
        self.app_tagline = QLabel()
        self.app_tagline.setObjectName("AppTagline")
        brand_text = QVBoxLayout()
        brand_text.setSpacing(0)
        brand_text.addWidget(self.app_title)
        brand_text.addWidget(self.app_tagline)
        bar_layout.addWidget(brand)
        bar_layout.addLayout(brand_text)
        bar_layout.addStretch(1)

        self.lang_btn = QToolButton()
        self.lang_btn.setObjectName("LangButton")
        self.lang_btn.setCursor(Qt.CursorShape.PointingHandCursor)
        self.lang_btn.setToolButtonStyle(Qt.ToolButtonStyle.ToolButtonTextBesideIcon)
        self.lang_btn.setIconSize(QSize(18, 18))
        self.lang_btn.clicked.connect(self._toggle_language)
        bar_layout.addWidget(self.lang_btn)

        self.font_combo = QComboBox()
        self.font_combo.setObjectName("FontCombo")
        self.font_combo.setCursor(Qt.CursorShape.PointingHandCursor)
        self.font_combo.addItems(["Default", "Large", "Extra"])
        self.font_combo.currentIndexChanged.connect(self._on_font_mode_changed)
        bar_layout.addWidget(self.font_combo)

        self.mini_btn = IconButton("mini", "", 17, 32)
        self.mini_btn.setObjectName("WindowButton")
        self.mini_btn.clicked.connect(self.switch_to_mini)
        bar_layout.addWidget(self.mini_btn)

        self.pin_btn = IconButton("pin", "", 17, 32)
        self.pin_btn.setObjectName("WindowButton")
        self.pin_btn.setCheckable(True)
        self.pin_btn.setChecked(self._pinned)
        self.pin_btn.clicked.connect(self._on_pin_clicked)
        bar_layout.addWidget(self.pin_btn)

        self.min_btn = IconButton("minimize", "", 15, 32)
        self.min_btn.setObjectName("WindowButton")
        self.min_btn.clicked.connect(self.showMinimized)
        bar_layout.addWidget(self.min_btn)

        self.max_btn = IconButton("maximize", "", 15, 32)
        self.max_btn.setObjectName("WindowButton")
        self.max_btn.clicked.connect(self._toggle_maximize)
        bar_layout.addWidget(self.max_btn)

        self.close_btn = IconButton("close", "", 16, 32)
        self.close_btn.setObjectName("CloseButton")
        self.close_btn.clicked.connect(self.quit_app)
        bar_layout.addWidget(self.close_btn)
        outer.addWidget(self.title_bar)

        # ---- content
        content = QHBoxLayout()
        content.setContentsMargins(14, 10, 14, 6)
        content.setSpacing(12)

        # library panel
        self.library_panel = QWidget()
        self.library_panel.setObjectName("Panel")
        self.library_panel.setFixedWidth(288)
        lib = QVBoxLayout(self.library_panel)
        lib.setContentsMargins(13, 14, 13, 12)
        lib.setSpacing(9)

        lib_head = QHBoxLayout()
        self.library_header = QLabel()
        self.library_header.setObjectName("PanelHeader")
        self.count_label = QLabel()
        self.count_label.setObjectName("SectionCaption")
        lib_head.addWidget(self.library_header)
        lib_head.addStretch(1)
        lib_head.addWidget(self.count_label)
        self.collapse_all_btn = IconButton("chevron_down", "", 14, 26)
        self.collapse_all_btn.clicked.connect(self._toggle_collapse_all)
        lib_head.addWidget(self.collapse_all_btn)
        lib.addLayout(lib_head)

        self.search = QLineEdit()
        self.search.setObjectName("SearchBox")
        self.search.setAcceptDrops(False)
        self.search.textChanged.connect(self._on_search)
        lib.addWidget(self.search)

        add_row = QHBoxLayout()
        add_row.setSpacing(6)
        self.add_files_btn = QPushButton()
        self.add_files_btn.setObjectName("PrimaryButton")
        self.add_files_btn.clicked.connect(self.add_files_dialog)
        self.add_folder_btn = QPushButton()
        self.add_folder_btn.setObjectName("PrimaryButton")
        self.add_folder_btn.clicked.connect(self.add_folder_dialog)
        add_row.addWidget(self.add_files_btn, 1)
        add_row.addWidget(self.add_folder_btn, 1)
        lib.addLayout(add_row)

        self.load_progress = QProgressBar()
        self.load_progress.setObjectName("LoadProgress")
        self.load_progress.setTextVisible(False)
        self.load_progress.setFixedHeight(5)
        self.load_progress.setRange(0, 100)
        self.load_progress.setValue(0)
        self.load_progress.hide()
        lib.addWidget(self.load_progress)

        self.track_list = QListWidget()
        self.track_list.setObjectName("TrackList")
        self.track_list.setSelectionMode(QAbstractItemView.SelectionMode.SingleSelection)
        self.track_list.setContextMenuPolicy(Qt.ContextMenuPolicy.CustomContextMenu)
        self.track_list.customContextMenuRequested.connect(self._track_context_menu)
        self.track_list.itemDoubleClicked.connect(self._play_from_list)
        lib.addWidget(self.track_list, 1)

        self.empty_hint = QLabel()
        self.empty_hint.setObjectName("EmptyHint")
        self.empty_hint.setWordWrap(True)
        lib.addWidget(self.empty_hint)

        bottom_lib = QHBoxLayout()
        self.status_label = QLabel()
        self.status_label.setObjectName("StatusLabel")
        self.clear_btn = QToolButton()
        self.clear_btn.clicked.connect(self.clear_playlist)
        bottom_lib.addWidget(self.status_label, 1)
        bottom_lib.addWidget(self.clear_btn)
        lib.addLayout(bottom_lib)
        content.addWidget(self.library_panel)

        # centre now-playing area
        centre = QWidget()
        centre_layout = QVBoxLayout(centre)
        centre_layout.setContentsMargins(6, 4, 6, 4)
        centre_layout.setSpacing(12)

        self.stack = QStackedWidget()
        art_page = QWidget()
        art_layout = QVBoxLayout(art_page)
        art_layout.setContentsMargins(0, 0, 0, 0)
        art_layout.setSpacing(12)
        art_layout.setAlignment(Qt.AlignmentFlag.AlignCenter)

        self.cover = CoverLabel(300, radius=24)
        art_layout.addWidget(self.cover, 0, Qt.AlignmentFlag.AlignCenter)

        self.waveform = Waveform(42, 44)
        self.waveform.setFixedWidth(300)
        art_layout.addWidget(self.waveform, 0, Qt.AlignmentFlag.AlignCenter)

        hero = QVBoxLayout()
        hero.setSpacing(3)
        self.hero_title = QLabel()
        self.hero_title.setObjectName("HeroTitle")
        self.hero_title.setAlignment(Qt.AlignmentFlag.AlignCenter)
        self.hero_artist = QLabel()
        self.hero_artist.setObjectName("HeroArtist")
        self.hero_artist.setAlignment(Qt.AlignmentFlag.AlignCenter)
        self.hero_album = QLabel()
        self.hero_album.setObjectName("HeroAlbum")
        self.hero_album.setAlignment(Qt.AlignmentFlag.AlignCenter)
        hero.addWidget(self.hero_title)
        hero.addWidget(self.hero_artist)
        hero.addWidget(self.hero_album)
        art_layout.addLayout(hero)

        self.stack.addWidget(art_page)

        video_page = QWidget()
        video_layout = QVBoxLayout(video_page)
        video_layout.setContentsMargins(0, 0, 0, 0)
        self.video_surface = QWidget()
        self.video_surface.setObjectName("VideoSurface")
        self.video_surface.setStyleSheet("background:#050509;border-radius:14px;")
        self.video_surface.setSizePolicy(QSizePolicy.Policy.Expanding,
                                         QSizePolicy.Policy.Expanding)
        video_layout.addWidget(self.video_surface)
        self.stack.addWidget(video_page)
        self.stack.setCurrentIndex(0)
        centre_layout.addWidget(self.stack, 1)
        content.addWidget(centre, 1)

        # queue panel
        self.queue_panel = QWidget()
        self.queue_panel.setObjectName("Panel")
        self.queue_panel.setFixedWidth(262)
        queue_layout = QVBoxLayout(self.queue_panel)
        queue_layout.setContentsMargins(13, 14, 13, 12)
        queue_layout.setSpacing(9)
        queue_head = QHBoxLayout()
        self.queue_header = QLabel()
        self.queue_header.setObjectName("PanelHeader")
        self.queue_clear_btn = QToolButton()
        self.queue_clear_btn.clicked.connect(self.clear_queue)
        queue_head.addWidget(self.queue_header)
        queue_head.addStretch(1)
        queue_head.addWidget(self.queue_clear_btn)
        queue_layout.addLayout(queue_head)

        self.queue_list = QueueList()
        self.queue_list.setObjectName("QueueList")
        self.queue_list.setContextMenuPolicy(Qt.ContextMenuPolicy.CustomContextMenu)
        self.queue_list.customContextMenuRequested.connect(self._queue_context_menu)
        self.queue_list.itemDoubleClicked.connect(self._play_from_queue)
        self.queue_list.externalPathsDropped.connect(self.add_paths)
        self.queue_list.orderChanged.connect(self._sync_queue_order)
        queue_layout.addWidget(self.queue_list, 1)

        self.queue_hint = QLabel()
        self.queue_hint.setObjectName("SectionCaption")
        self.queue_hint.setWordWrap(True)
        queue_layout.addWidget(self.queue_hint)
        content.addWidget(self.queue_panel)
        outer.addLayout(content, 1)

        # ---- transport bar
        transport = QWidget()
        transport.setObjectName("Transport")
        transport_layout = QVBoxLayout(transport)
        transport_layout.setContentsMargins(18, 4, 18, 12)
        transport_layout.setSpacing(6)

        seek_row = QHBoxLayout()
        self.elapsed = QLabel("00:00")
        self.elapsed.setObjectName("TimeLabel")
        self.elapsed.setAlignment(Qt.AlignmentFlag.AlignRight | Qt.AlignmentFlag.AlignVCenter)
        self.seek = QSlider(Qt.Orientation.Horizontal)
        self.seek.setObjectName("SeekSlider")
        self.seek.setRange(0, 1000)
        self.seek.sliderPressed.connect(self._seek_pressed)
        self.seek.sliderReleased.connect(self._seek_released)
        self.seek.valueChanged.connect(self._seek_changed)
        self.total = QLabel("00:00")
        self.total.setObjectName("TimeLabel")
        seek_row.addWidget(self.elapsed)
        seek_row.addWidget(self.seek, 1)
        seek_row.addWidget(self.total)
        transport_layout.addLayout(seek_row)

        control_row = QHBoxLayout()
        control_row.setSpacing(8)
        self.shuffle_btn = IconButton("shuffle", "", 18, 34)
        self.shuffle_btn.setCheckable(True)
        self.shuffle_btn.clicked.connect(self._toggle_shuffle)
        self.prev_btn = IconButton("previous", "", 21, 38)
        self.prev_btn.clicked.connect(self.previous)
        self.play_btn = IconButton("play", "", 26, 52)
        self.play_btn.setObjectName("PlayButton")
        self.play_btn.clicked.connect(self.toggle_play)
        self.next_btn = IconButton("next", "", 21, 38)
        self.next_btn.clicked.connect(self.next)
        self.repeat_btn = IconButton("repeat", "", 18, 34)
        self.repeat_btn.clicked.connect(self.cycle_repeat)

        control_row.addWidget(self.shuffle_btn)
        control_row.addSpacing(6)
        control_row.addWidget(self.prev_btn)
        control_row.addWidget(self.play_btn)
        control_row.addWidget(self.next_btn)
        control_row.addSpacing(6)
        control_row.addWidget(self.repeat_btn)
        control_row.addStretch(1)

        self.mute_btn = IconButton("volume", "", 18, 34)
        self.mute_btn.setCheckable(True)
        self.mute_btn.clicked.connect(self._toggle_mute)
        self.volume_slider = QSlider(Qt.Orientation.Horizontal)
        self.volume_slider.setObjectName("VolumeSlider")
        self.volume_slider.setRange(0, 100)
        self.volume_slider.setFixedWidth(128)
        self.volume_slider.valueChanged.connect(self._volume_changed)
        control_row.addWidget(self.mute_btn)
        control_row.addWidget(self.volume_slider)
        transport_layout.addLayout(control_row)
        outer.addWidget(transport)

        # ---- overlays
        self.drop_overlay = DropOverlay(self)
        self.drop_overlay.raise_()
        self.toast = QLabel(self)
        self.toast.setAlignment(Qt.AlignmentFlag.AlignCenter)
        self.toast.setStyleSheet(self._toast_style())
        self.toast.hide()

        self._apply_pinned_flag()

    def _build_tray(self) -> None:
        self.tray = QSystemTrayIcon(icon("music", theme.ACCENT_SOFT, 32), self)
        self.tray_menu = QMenu()
        self.tray_show_action = QAction(self)
        self.tray_play_action = QAction(self)
        self.tray_quit_action = QAction(self)
        self.tray_show_action.triggered.connect(self._toggle_tray_visibility)
        self.tray_play_action.triggered.connect(self.toggle_play)
        self.tray_quit_action.triggered.connect(self.quit_app)
        self.tray_menu.addAction(self.tray_show_action)
        self.tray_menu.addAction(self.tray_play_action)
        self.tray_menu.addSeparator()
        self.tray_menu.addAction(self.tray_quit_action)
        self.tray.setContextMenu(self.tray_menu)
        self.tray.activated.connect(self._on_tray_activated)
        self.tray.show()

    def _connect_engine(self) -> None:
        self.engine.positionChanged.connect(self._on_position)
        self.engine.stateChanged.connect(self._on_state)
        self.engine.mediaEnded.connect(self._on_ended)
        self.engine.errorOccurred.connect(self._on_error)

    def _connect_shortcuts(self) -> None:
        QShortcut(QKeySequence(Qt.Key_Space), self, self.toggle_play)
        QShortcut(QKeySequence(Qt.Key_Left), self, lambda: self.engine.seek_relative(-10000))
        QShortcut(QKeySequence(Qt.Key_Right), self, lambda: self.engine.seek_relative(10000))
        QShortcut(QKeySequence("Ctrl+Up"), self, lambda: self.volume_slider.setValue(
            self.volume_slider.value() + 5))
        QShortcut(QKeySequence("Ctrl+Down"), self, lambda: self.volume_slider.setValue(
            self.volume_slider.value() - 5))
        QShortcut(QKeySequence("Ctrl+Right"), self, self.next)
        QShortcut(QKeySequence("Ctrl+Left"), self, self.previous)

    def _connect_mini(self) -> None:
        self.mini.playToggled.connect(self.toggle_play)
        self.mini.previousRequested.connect(self.previous)
        self.mini.nextRequested.connect(self.next)
        self.mini.expandRequested.connect(self.switch_to_full)
        self.mini.closeRequested.connect(self.quit_app)
        self.mini.pinToggled.connect(self._on_pin_clicked)
        self.mini.seekRequested.connect(self._mini_seek)

    # ------------------------------------------------------------ translations
    def retranslate(self) -> None:
        # Put a Khmer-capable font first so Unicode titles render natively.
        family = ('"Noto Sans Khmer", "Segoe UI", "Khmer UI", sans-serif'
                  if self.t.is_khmer else theme.FONT_STACK)
        self.setStyleSheet(theme.stylesheet(family))
        self.setWindowTitle(f"{APP_NAME} {APP_VERSION}")
        self.app_title.setText(self.t.tr("app_name"))
        self.app_tagline.setText(self.t.tr("tagline"))
        self.lang_btn.setText("ខ្មែរ" if not self.t.is_khmer else "EN")
        self.lang_btn.setIcon(icon("flag_km" if not self.t.is_khmer else "flag_en",
                                   size=18))
        self.lang_btn.setToolTip(self.t.tr("language"))
        current_font = self.font_combo.currentIndex()
        self.font_combo.blockSignals(True)
        self.font_combo.clear()
        self.font_combo.addItems([
            self.t.tr("font_default"), self.t.tr("font_large"),
            self.t.tr("font_extra"),
        ])
        self.font_combo.setCurrentIndex(max(0, current_font))
        self.font_combo.blockSignals(False)
        self.font_combo.setToolTip(self.t.tr("font_size"))
        self._update_collapse_button()
        self.mini_btn.setToolTip(self.t.tr("mini_mode"))
        self.pin_btn.setToolTip(self.t.tr("always_top"))
        self.min_btn.setToolTip(self.t.tr("minimize"))
        self.max_btn.setToolTip(self.t.tr("maximize"))
        self.close_btn.setToolTip(self.t.tr("close"))

        self.library_header.setText(self.t.tr("library").upper())
        self.search.setPlaceholderText(self.t.tr("search_placeholder"))
        self.add_files_btn.setText("+ " + self.t.tr("add_files"))
        self.add_folder_btn.setText(self.t.tr("add_folder"))
        self.clear_btn.setToolTip(self.t.tr("clear_list"))
        self.clear_btn.setIcon(icon("trash", theme.MUTED, 16))
        self.queue_header.setText(self.t.tr("up_next").upper())
        self.queue_clear_btn.setToolTip(self.t.tr("clear_queue"))
        self.queue_clear_btn.setIcon(icon("trash", theme.MUTED, 16))
        self.queue_hint.setText(self.t.tr("queue_hint"))

        self.prev_btn.setToolTip(self.t.tr("previous"))
        self.play_btn.setToolTip(self.t.tr("play"))
        self.next_btn.setToolTip(self.t.tr("next"))
        self.mute_btn.setToolTip(self.t.tr("mute"))
        self._update_mode_buttons()
        self._update_count_label()
        self._update_empty_hint()
        self._update_hero()
        self.refresh_playlist()

        self.tray_show_action.setText(self.t.tr("tray_show"))
        self.tray_play_action.setText(self.t.tr("play"))
        self.tray_quit_action.setText(self.t.tr("tray_quit"))
        self.drop_overlay.set_text(
            self.t.tr("drop_title"),
            f"{self.t.tr('drop_subtitle')}\n{self.t.tr('drop_unsupported')}",
        )
        if hasattr(self, "mini"):
            self.mini.retranslate()
            self.mini.set_track(self.current_track())

    def _toggle_language(self) -> None:
        language = self.t.toggle()
        write_setting("language", language)
        self.retranslate()

    def _on_font_mode_changed(self, index: int) -> None:
        index = max(0, min(len(self.FONT_MODES) - 1, index))
        mode, scale = self.FONT_MODES[index]
        theme.set_font_scale(scale)
        write_setting("font_mode", mode)
        self._apply_font_styles()

    def _apply_font_styles(self) -> None:
        family = ('"Noto Sans Khmer", "Segoe UI", "Khmer UI", sans-serif'
                  if self.t.is_khmer else theme.FONT_STACK)
        self.setStyleSheet(theme.stylesheet(family))
        for widget in self.findChildren(QWidget):
            apply_styles = getattr(widget, "apply_styles", None)
            if callable(apply_styles):
                apply_styles()
        if hasattr(self, "mini"):
            self.mini.apply_styles()
        self.toast.setStyleSheet(self._toast_style())

    @staticmethod
    def _toast_style() -> str:
        return (
            f"background:rgba(24,24,38,235);color:{theme.TEXT};"
            "border:1px solid rgba(169,139,255,0.4);border-radius:10px;"
            f"padding:8px 16px;font-size:{theme.font_px(12)};"
        )

    def _update_collapse_button(self) -> None:
        keys = {t.group_key or "loose" for t in self.tracks}
        all_collapsed = bool(keys) and all(k in self._collapsed_groups for k in keys)
        self.collapse_all_btn.setIcon(icon(
            "chevron_right" if all_collapsed else "chevron_down",
            theme.MUTED, 14))
        self.collapse_all_btn.setToolTip(self.t.tr(
            "expand_all" if all_collapsed else "collapse_all"))

    def _toggle_collapse_all(self) -> None:
        keys = {t.group_key or "loose" for t in self.tracks}
        if not keys:
            return
        if all(k in self._collapsed_groups for k in keys):
            self._collapsed_groups.clear()
        else:
            self._collapsed_groups.update(keys)
        self.refresh_playlist()

    # -------------------------------------------------------------- utilities
    def _center_on_screen(self) -> None:
        screen = QApplication.primaryScreen()
        if screen:
            geometry = screen.availableGeometry()
            self.move(geometry.center().x() - self.width() // 2,
                      geometry.center().y() - self.height() // 2)

    def show_toast(self, text: str) -> None:
        self.toast.setText(text)
        self.toast.adjustSize()
        self.toast.move((self.width() - self.toast.width()) // 2,
                        self.height() - self.toast.height() - 118)
        self.toast.raise_()
        self.toast.show()
        QTimer.singleShot(3200, self.toast.hide)

    def current_track(self) -> Track | None:
        if not self.current_uid:
            return None
        for track in self.tracks:
            if track.uid == self.current_uid:
                return track
        return None

    def _track_by_uid(self, uid: str) -> Track | None:
        for track in self.tracks:
            if track.uid == uid:
                return track
        return None

    @staticmethod
    def _format_time(ms: int) -> str:
        seconds = max(0, int(ms) // 1000)
        return f"{seconds // 60:02d}:{seconds % 60:02d}"

    # ------------------------------------------------------------------- tracks
    def add_paths(self, paths: list[Path]) -> None:
        if not paths:
            return
        self._pending_paths.extend([Path(p) for p in paths])
        if self._scanner is not None and self._scanner.isRunning():
            return
        self._start_scan()

    def _start_scan(self) -> None:
        paths = self._pending_paths
        self._pending_paths = []
        if not paths:
            return
        self._scan_added = 0
        self.load_progress.setValue(0)
        self.load_progress.show()
        self.status_label.setText(self.t.tr("loading"))
        self._scanner = MediaScanner(paths, self)
        self._scanner.batchReady.connect(self._on_batch_ready)
        self._scanner.progress.connect(self._on_scan_progress)
        self._scanner.scanFinished.connect(self._on_scan_finished)
        self._scanner.start()

    def _on_batch_ready(self, batch: list[Track], skipped_delta: int) -> None:
        added = 0
        for track in batch:
            key = str(track.path.resolve()).lower()
            if key in self._path_keys:
                continue
            self._path_keys.add(key)
            self.tracks.append(track)
            added += 1
        self._scan_added += added
        if added:
            self.refresh_playlist()
            self._update_count_label()
            self._update_empty_hint()

    def _on_scan_progress(self, done: int, total: int) -> None:
        percent = int(done / total * 100) if total else 100
        self.load_progress.setValue(percent)
        self.status_label.setText(self.t.tr(
            "loading_progress", done=done, total=total, percent=percent))

    def _on_scan_finished(self, skipped: int, errors: list[str]) -> None:
        self.load_progress.hide()
        self.status_label.clear()
        if self._scan_added:
            self.show_toast(self.t.tr("added_files", n=self._scan_added, m=skipped))
        elif skipped or errors:
            self.show_toast(self.t.tr("added_files", n=0, m=skipped))
        for error in errors[:2]:
            self.show_toast(self.t.tr("archive_error", name=error.split(":")[0]))
        self._update_count_label()
        self._update_empty_hint()
        if self._pending_paths:
            self._start_scan()

    def add_files_dialog(self) -> None:
        extensions = " ".join(f"*{ext}" for ext in all_supported_extensions())
        archives = " ".join("*.zip *.rar *.7z".split())
        paths, _ = QFileDialog.getOpenFileNames(
            self, self.t.tr("add_files"), "",
            f"{self.t.tr('drop_subtitle')} ({extensions} {archives});;All Files (*.*)",
        )
        self.add_paths([Path(p) for p in paths])

    def add_folder_dialog(self) -> None:
        folder = QFileDialog.getExistingDirectory(self, self.t.tr("add_folder"))
        if folder:
            self.add_paths([Path(folder)])

    def clear_playlist(self) -> None:
        self.engine.stop()
        self.tracks.clear()
        self.queue.clear()
        self._path_keys.clear()
        self.current_uid = None
        self.refresh_playlist()
        self.refresh_queue()
        self._update_hero()
        self._update_count_label()
        self._update_empty_hint()
        self.bg.set_artwork(None)
        self.mini.set_track(None)
        if self.engine.is_playing():
            self.engine.stop()

    def _on_search(self, text: str) -> None:
        self._filter = text.strip().casefold()
        self.refresh_playlist()

    def _update_count_label(self) -> None:
        self.count_label.setText(self.t.tr("tracks_count", n=len(self.tracks)))

    def _update_empty_hint(self) -> None:
        if self.tracks:
            self.empty_hint.hide()
            self.track_list.show()
        else:
            self.empty_hint.setText(self.t.tr("no_tracks"))
            self.empty_hint.show()
            self.track_list.hide()

    def refresh_playlist(self) -> None:
        self.track_list.setUpdatesEnabled(False)
        self.track_list.clear()

        groups: dict[str, list[Track]] = {}
        labels: dict[str, tuple[str, str]] = {}
        for track in self.tracks:
            if self._filter and not any(
                value and self._filter in value.casefold()
                for value in (track.title, track.artist, track.album, track.file_name)
            ):
                continue
            key = track.group_key or "loose"
            groups.setdefault(key, []).append(track)
            labels.setdefault(key, (
                track.group_label or track.path.parent.name,
                track.group_kind or "loose",
            ))

        caption_keys = {
            "folder": "folder_group",
            "archive": "archive_group",
            "loose": "loose_group",
        }
        for key, grouped in groups.items():
            label, kind = labels[key]
            collapsed = key in self._collapsed_groups
            header_item = QListWidgetItem()
            header_item.setSizeHint(QSize(10, max(30, int(34 * theme.FONT_SCALE))))
            header_item.setData(Qt.ItemDataRole.UserRole, ("group", key))
            header_item.setFlags(Qt.ItemFlag.ItemIsEnabled)
            header = GroupHeaderRow(
                label, self.t.tr(caption_keys.get(kind, "loose_group")),
                len(grouped), kind, collapsed)
            header.clicked.connect(lambda _checked=False, k=key: self._toggle_group(k))
            self.track_list.addItem(header_item)
            self.track_list.setItemWidget(header_item, header)
            if collapsed:
                continue

            for track in grouped:
                item = QListWidgetItem()
                item.setSizeHint(QSize(10, max(50, int(54 * theme.FONT_SCALE))))
                item.setData(Qt.ItemDataRole.UserRole, track.uid)
                item.setToolTip(
                    f"{track.display_title}\n{track.artist}\n{track.file_name}")
                self.track_list.addItem(item)
                self.track_list.setItemWidget(
                    item, TrackRow(track, playing=track.uid == self.current_uid))

        if self.current_uid:
            for row in range(self.track_list.count()):
                item = self.track_list.item(row)
                if item and item.data(Qt.ItemDataRole.UserRole) == self.current_uid:
                    self.track_list.setCurrentRow(
                        row, QItemSelectionModel.SelectionFlag.NoUpdate)
                    break
        self.track_list.setUpdatesEnabled(True)
        self._update_collapse_button()

    def _toggle_group(self, key: str) -> None:
        if key in self._collapsed_groups:
            self._collapsed_groups.discard(key)
        else:
            self._collapsed_groups.add(key)
        self.refresh_playlist()

    def _group_tracks(self, key: str) -> list[Track]:
        return [t for t in self.tracks if (t.group_key or "loose") == key]

    def _group_context_menu(self, position, key: str) -> None:
        tracks = self._group_tracks(key)
        if not tracks:
            return
        menu = QMenu(self)
        play_action = menu.addAction(self.t.tr("play_group"))
        queue_action = menu.addAction(self.t.tr("queue_group"))
        toggle_action = menu.addAction(self.t.tr(
            "expand_group" if key in self._collapsed_groups else "collapse_group"))
        chosen = menu.exec(self.track_list.mapToGlobal(position))
        if chosen == play_action:
            self.play_track(tracks[0])
            self.queue.extend(t.uid for t in tracks[1:] if t.uid != self.current_uid)
            self.refresh_queue()
        elif chosen == queue_action:
            self.queue.extend(t.uid for t in tracks if t.uid != self.current_uid)
            self.refresh_queue()
        elif chosen == toggle_action:
            self._toggle_group(key)

    def refresh_queue(self) -> None:
        self.queue_list.setUpdatesEnabled(False)
        self.queue_list.clear()
        for index, uid in enumerate(self.queue, start=1):
            track = self._track_by_uid(uid)
            if not track:
                continue
            item = QListWidgetItem()
            item.setSizeHint(QSize(10, 54))
            item.setData(Qt.ItemDataRole.UserRole, uid)
            self.queue_list.addItem(item)
            self.queue_list.setItemWidget(item, TrackRow(track, number=f"{index}. "))
        self.queue_list.setUpdatesEnabled(True)

    # ---------------------------------------------------------------- playback
    def _play_from_list(self, item: QListWidgetItem) -> None:
        data = item.data(Qt.ItemDataRole.UserRole)
        if isinstance(data, tuple):
            self._toggle_group(data[1])
            return
        uid = data
        track = self._track_by_uid(uid)
        if track:
            self.play_track(track)

    def _play_from_queue(self, item: QListWidgetItem) -> None:
        uid = item.data(Qt.ItemDataRole.UserRole)
        track = self._track_by_uid(uid)
        if not track:
            return
        if uid in self.queue:
            self.queue.remove(uid)
        self.play_track(track)
        self.refresh_queue()

    def play_track(self, track: Track) -> None:
        self.current_uid = track.uid
        self.engine.play(track)
        self.engine.set_volume(self.volume_slider.value())

        self.hero_title.setText(track.display_title)
        artist = track.artist or self.t.tr("unknown_artist")
        self.hero_artist.setText(artist)
        self.hero_album.setText(track.album or self.t.tr("unknown_album"))
        self.cover.set_artwork(track.artwork)
        self.bg.set_artwork(track.artwork)
        self.mini.set_track(track)
        self.stack.setCurrentIndex(1 if track.is_video else 0)
        if track.is_video:
            QTimer.singleShot(0, lambda: self.engine.set_video_window(self.video_surface))
        self._on_state("playing")
        self.refresh_playlist()

    def toggle_play(self) -> None:
        if self.current_track() is None:
            if self.tracks:
                self.play_track(self.tracks[0])
            return
        self.engine.toggle_pause()

    def next(self) -> None:
        self._advance(auto=False)

    def previous(self) -> None:
        track = self.current_track()
        if track is None or not self.tracks:
            return
        if self.engine.position() > 3500:
            self.engine.seek(0)
            return
        index = self.tracks.index(track)
        target = self.tracks[index - 1] if index > 0 else self.tracks[-1]
        self.play_track(target)

    def _advance(self, auto: bool) -> None:
        if not self.tracks:
            return
        current = self.current_track()

        if auto and self.repeat_mode == 2 and current:  # repeat one
            self.play_track(current)
            return

        if self.queue:
            uid = self.queue.pop(0)
            track = self._track_by_uid(uid)
            self.refresh_queue()
            if track:
                self.play_track(track)
                return

        if self.shuffle_btn.isChecked():
            candidates = [t for t in self.tracks if t.uid != self.current_uid]
            if candidates:
                self.play_track(random.choice(candidates))
            return

        if current is None:
            self.play_track(self.tracks[0])
            return

        index = self.tracks.index(current)
        if index + 1 < len(self.tracks):
            self.play_track(self.tracks[index + 1])
        elif auto and self.repeat_mode == 1:
            self.play_track(self.tracks[0])
        elif not auto:
            self.play_track(self.tracks[index])  # stay on last track
        else:
            self.engine.stop()
            self._on_state("stopped")

    def _on_ended(self) -> None:
        self._advance(auto=True)

    def _on_error(self, message: str) -> None:
        self.show_toast(message)
        self._on_state("stopped")

    def _on_state(self, state: str) -> None:
        playing = state == "playing"
        self.play_btn.setIcon(icon("pause" if playing else "play", size=26))
        self.play_btn.setToolTip(self.t.tr("pause" if playing else "play"))
        self.waveform.set_active(playing)
        self.mini.set_playing(playing)
        self.tray_play_action.setText(self.t.tr("pause" if playing else "play"))
        if state in ("stopped", "ended"):
            self.stack.setCurrentIndex(0)

    # ------------------------------------------------------------------ seeking
    def _on_position(self, elapsed: int, total: int) -> None:
        if not self._seeking:
            self.seek.blockSignals(True)
            self.seek.setValue(int(elapsed / total * 1000) if total > 0 else 0)
            self.seek.blockSignals(False)
        self.elapsed.setText(self._format_time(elapsed))
        self.total.setText(self._format_time(total))
        self.mini.set_position(elapsed, total)

    def _seek_pressed(self) -> None:
        self._seeking = True
        self.mini._seeking = True

    def _seek_released(self) -> None:
        self.engine.seek(int(self.seek.value() / 1000 * self.engine.length()))
        self._seeking = False
        self.mini._seeking = False

    def _seek_changed(self, value: int) -> None:
        if self._seeking:
            self.elapsed.setText(self._format_time(
                value / 1000 * self.engine.length()))

    def _mini_seek(self, value: int) -> None:
        self.engine.seek(int(value / 1000 * self.engine.length()))

    # ------------------------------------------------------------------ volume
    def _volume_changed(self, value: int) -> None:
        self.engine.set_volume(value)
        write_setting("volume", value)
        self.mute_btn.setIcon(icon("mute" if value == 0 else "volume", theme.MUTED, 18))

    def _toggle_mute(self, checked: bool) -> None:
        self.engine.set_mute(checked)
        self.mute_btn.setIcon(icon("mute" if checked else "volume", theme.MUTED, 18))

    # --------------------------------------------------------------- play modes
    @property
    def repeat_mode(self) -> int:
        return int(read_setting("repeat_mode", 0, int))

    def cycle_repeat(self) -> None:
        mode = (self.repeat_mode + 1) % 3
        write_setting("repeat_mode", mode)
        self._update_mode_buttons()
        self.show_toast(self.t.tr(("repeat_off", "repeat_all", "repeat_one")[mode]))

    def _toggle_shuffle(self, checked: bool) -> None:
        write_setting("shuffle", bool(checked))
        self._update_mode_buttons()

    def _update_mode_buttons(self) -> None:
        self.shuffle_btn.setChecked(bool(read_setting("shuffle", False, bool)))
        mode = self.repeat_mode
        name = ("repeat", "repeat", "repeat_one")[mode]
        color = theme.MUTED if mode == 0 else theme.ACCENT_SOFT
        self.repeat_btn.setIcon(icon(name, color, 18))
        self.repeat_btn.setToolTip(self.t.tr(
            ("repeat_off", "repeat_all", "repeat_one")[mode]))
        self.shuffle_btn.setToolTip(self.t.tr("shuffle"))

    # ------------------------------------------------------------------- queue
    def _queue_track(self, uid: str, front: bool) -> None:
        if uid == self.current_uid:
            return
        if uid in self.queue:
            self.queue.remove(uid)
        if front:
            self.queue.insert(0, uid)
        else:
            self.queue.append(uid)
        self.refresh_queue()
        name = self._track_by_uid(uid)
        self.show_toast(self.t.tr("play_next" if front else "add_to_queue") +
                        (f": {name.display_title}" if name else ""))

    def clear_queue(self) -> None:
        self.queue.clear()
        self.refresh_queue()

    def _sync_queue_order(self) -> None:
        order = []
        for row in range(self.queue_list.count()):
            item = self.queue_list.item(row)
            if item:
                order.append(item.data(Qt.ItemDataRole.UserRole))
        self.queue = order
        self.refresh_queue()

    # -------------------------------------------------------------- context menu
    def _track_context_menu(self, position) -> None:
        item = self.track_list.itemAt(position)
        if not item:
            return
        data = item.data(Qt.ItemDataRole.UserRole)
        if isinstance(data, tuple) and len(data) == 2 and data[0] == "group":
            self._group_context_menu(position, data[1])
            return
        uid = data
        menu = QMenu(self)
        actions = [
            menu.addAction(self.t.tr("play_now")),
            menu.addAction(self.t.tr("play_next")),
            menu.addAction(self.t.tr("add_to_queue")),
            None,
            menu.addAction(self.t.tr("open_location")),
            menu.addAction(self.t.tr("remove_from_list")),
        ]
        chosen = menu.exec(self.track_list.mapToGlobal(position))
        track = self._track_by_uid(uid)
        if not track or not chosen:
            return
        if chosen is actions[0]:
            self.play_track(track)
        elif chosen is actions[1]:
            self._queue_track(uid, front=True)
        elif chosen is actions[2]:
            self._queue_track(uid, front=False)
        elif chosen is actions[4]:
            QDesktopServices.openUrl(QUrl.fromLocalFile(str(track.path.parent)))
        elif chosen is actions[5]:
            self._remove_track(uid)

    def _queue_context_menu(self, position) -> None:
        item = self.queue_list.itemAt(position)
        if not item:
            return
        uid = item.data(Qt.ItemDataRole.UserRole)
        menu = QMenu(self)
        play_action = menu.addAction(self.t.tr("play_now"))
        remove_action = menu.addAction(self.t.tr("remove_from_list"))
        chosen = menu.exec(self.queue_list.mapToGlobal(position))
        if chosen == play_action:
            self._play_from_queue(item)
        elif chosen == remove_action and uid in self.queue:
            self.queue.remove(uid)
            self.refresh_queue()

    def _remove_track(self, uid: str) -> None:
        track = self._track_by_uid(uid)
        if track:
            self._path_keys.discard(str(track.path.resolve()).lower())
        self.tracks = [t for t in self.tracks if t.uid != uid]
        self.queue = [q for q in self.queue if q != uid]
        if self.current_uid == uid:
            self.engine.stop()
            self.current_uid = None
            self._update_hero()
        self.refresh_playlist()
        self.refresh_queue()
        self._update_count_label()
        self._update_empty_hint()

    def _update_hero(self) -> None:
        track = self.current_track()
        if track:
            self.hero_title.setText(track.display_title)
            self.hero_artist.setText(track.artist or self.t.tr("unknown_artist"))
            self.hero_album.setText(track.album or self.t.tr("unknown_album"))
        else:
            self.hero_title.setText(self.t.tr("now_playing"))
            self.hero_artist.setText(self.t.tr("unknown_artist"))
            self.hero_album.setText(self.t.tr("unknown_album"))

    # ------------------------------------------------------------- window modes
    def _apply_pinned_flag(self) -> None:
        # setWindowFlags() hides a visible widget, so capture state first.
        was_visible = self.isVisible()
        geometry = self.geometry()
        flags = self.windowFlags()
        if self._pinned:
            flags |= Qt.WindowType.WindowStaysOnTopHint
        else:
            flags &= ~Qt.WindowType.WindowStaysOnTopHint
        self.setWindowFlags(flags)
        self.setGeometry(geometry)
        if was_visible:
            self.show()
            self.raise_()
            self.activateWindow()

    def _on_pin_clicked(self, checked: bool) -> None:
        self._pinned = bool(checked)
        write_setting("always_on_top", self._pinned)
        self.pin_btn.setChecked(self._pinned)
        self._apply_pinned_flag()
        self.mini.set_pinned(self._pinned)

    def _toggle_maximize(self) -> None:
        if self._maximized:
            self.showNormal()
            if self._saved_geometry:
                self.setGeometry(self._saved_geometry)
            self._maximized = False
        else:
            self._saved_geometry = self.geometry()
            screen = QApplication.primaryScreen()
            if screen:
                self.setGeometry(screen.availableGeometry())
            self._maximized = True
        self.max_btn.setIcon(icon("maximize" if not self._maximized else "mini",
                                  theme.MUTED, 15))

    def switch_to_mini(self) -> None:
        if self.isMaximized():
            self.showNormal()
        self.mini.set_track(self.current_track())
        self.mini.set_playing(self.engine.is_playing())
        self.mini.show()
        self.hide()

    def switch_to_full(self) -> None:
        self.show()
        self.raise_()
        self.activateWindow()
        self.mini.hide()

    def _toggle_tray_visibility(self) -> None:
        if self.isVisible():
            self.hide()
        else:
            self.show()
            self.raise_()

    def _on_tray_activated(self, reason) -> None:
        if reason == QSystemTrayIcon.ActivationReason.DoubleClick:
            self.switch_to_full()

    def quit_app(self) -> bool:
        if self.engine.is_playing():
            answer = QMessageBox.question(
                self,
                self.t.tr("confirm_exit_title"),
                self.t.tr("confirm_exit_text"),
                QMessageBox.StandardButton.Yes | QMessageBox.StandardButton.No,
                QMessageBox.StandardButton.No,
            )
            if answer != QMessageBox.StandardButton.Yes:
                return False

        write_setting("language", self.t.language)
        write_setting("always_on_top", self._pinned)
        self.engine.shutdown()
        self.tray.hide()
        clear_extracted_cache()
        QApplication.instance().quit()
        return True

    def closeEvent(self, event) -> None:
        if not self.quit_app():
            event.ignore()
            return
        event.accept()

    # ------------------------------------------------------------- drag & drop
    def dragEnterEvent(self, event) -> None:
        if event.mimeData() and event.mimeData().hasUrls():
            event.acceptProposedAction()
            self.drop_overlay.raise_()
            self.drop_overlay.show()
        else:
            super().dragEnterEvent(event)

    def dragMoveEvent(self, event) -> None:
        if event.mimeData() and event.mimeData().hasUrls():
            event.acceptProposedAction()

    def dragLeaveEvent(self, event) -> None:
        self.drop_overlay.hide()
        super().dragLeaveEvent(event)

    def dropEvent(self, event) -> None:
        self.drop_overlay.hide()
        mime = event.mimeData()
        if mime and mime.hasUrls():
            paths = []
            for url in mime.urls():
                if url.isLocalFile():
                    paths.append(Path(url.toLocalFile()))
                elif url.scheme() == "file":
                    paths.append(Path(url.path()))
            self.add_paths(paths)
            event.acceptProposedAction()

    # ------------------------------------------------------------- move/resize
    def mousePressEvent(self, event: QMouseEvent) -> None:
        if (event.button() == Qt.MouseButton.LeftButton and
                self.title_bar.geometry().contains(event.position().toPoint())):
            self._drag_origin = event.globalPosition().toPoint() - self.pos()
        super().mousePressEvent(event)

    def mouseMoveEvent(self, event: QMouseEvent) -> None:
        if (self._drag_origin is not None and
                event.buttons() & Qt.MouseButton.LeftButton and not self._maximized):
            self.move(event.globalPosition().toPoint() - self._drag_origin)
        super().mouseMoveEvent(event)

    def mouseReleaseEvent(self, event: QMouseEvent) -> None:
        self._drag_origin = None
        super().mouseReleaseEvent(event)

    def mouseDoubleClickEvent(self, event: QMouseEvent) -> None:
        if self.title_bar.geometry().contains(event.position().toPoint()):
            self._toggle_maximize()
        super().mouseDoubleClickEvent(event)

    def resizeEvent(self, event) -> None:
        super().resizeEvent(event)
        self.bg.setGeometry(self.rect())
        self.drop_overlay.setGeometry(self.rect())
        path = QPainterPath()
        path.addRoundedRect(QRectF(0, 0, self.width(), self.height()), 16, 16)
        self.setMask(QRegion(path.toFillPolygon().toPolygon()))
        if not self.toast.isHidden():
            self.toast.move((self.width() - self.toast.width()) // 2,
                            self.height() - self.toast.height() - 118)
