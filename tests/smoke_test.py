"""Headless smoke test for the core Aura Player workflows."""

from __future__ import annotations

import math
import os
import sys
import tempfile
import time
import wave
import zipfile
from pathlib import Path

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")
if hasattr(sys.stdout, "reconfigure"):
    sys.stdout.reconfigure(encoding="utf-8")
sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from PySide6.QtCore import Qt  # noqa: E402
from PySide6.QtWidgets import QApplication, QMessageBox, QToolButton  # noqa: E402

from aura import theme  # noqa: E402
from aura.archives import _cache_dir_for  # noqa: E402
from aura.config import ARCHIVE_CACHE_DIR  # noqa: E402
from aura.engine import PlayerEngine  # noqa: E402
from aura.i18n import Translator  # noqa: E402
from aura.main_window import MainWindow, MediaScanner  # noqa: E402
from aura.media import Track  # noqa: E402


def make_wav(path: Path) -> None:
    with wave.open(str(path), "wb") as wav:
        wav.setnchannels(1)
        wav.setsampwidth(2)
        wav.setframerate(8000)
        frames = bytearray()
        for i in range(4000):
            value = int(5000 * math.sin(2 * math.pi * 440 * i / 8000))
            frames += value.to_bytes(2, "little", signed=True)
        wav.writeframes(frames)


def playlist_rows(window: MainWindow):
    groups, tracks = [], 0
    for row in range(window.track_list.count()):
        data = window.track_list.item(row).data(Qt.ItemDataRole.UserRole)
        if isinstance(data, tuple):
            groups.append(data[1])
        else:
            tracks += 1
    return groups, tracks


def pump(app: QApplication, window: MainWindow, seconds: float = 2.0) -> None:
    deadline = time.time() + seconds
    while time.time() < deadline:
        app.processEvents()
        if window._scanner is None or not window._scanner.isRunning():
            # Queued batch/progress signals may still be pending.
            for _ in range(40):
                app.processEvents()
            return
        time.sleep(0.02)


def main() -> int:
    app = QApplication.instance() or QApplication([])
    translator = Translator("en")
    engine = PlayerEngine()
    window = MainWindow(translator, engine)
    window.show()

    with tempfile.TemporaryDirectory() as tmp:
        root = Path(tmp)
        music = root / "music"
        music.mkdir()
        make_wav(music / "plain_test.wav")
        make_wav(music / "ភាសាខ្មែរ_បទសាកល្បង.wav")  # Khmer Unicode filename

        from PIL import Image
        cover = root / "cover.jpg"
        Image.new("RGB", (48, 48), (140, 70, 200)).save(cover, "JPEG")

        archive = root / "album.zip"
        with zipfile.ZipFile(archive, "w") as zf:
            zf.write(music / "plain_test.wav", "inside/zip_track.wav")
            zf.write(cover, "inside/cover.jpg")
            zf.writestr("inside/notes.txt", "should be ignored")

        window.add_paths([music])
        pump(app, window)
        assert window.load_progress.isHidden(), "progress bar did not finish"
        assert window.status_label.text() == "", "loading status was not cleared"
        assert window.tracks and len(window.tracks) >= 2, "folder import failed"
        khmer = [t for t in window.tracks if "ភាសាខ្មែរ" in t.display_title]
        assert khmer, "Khmer filename was not preserved"
        groups, visible = playlist_rows(window)
        assert len(groups) == 1 and visible == 2, "folder grouping failed"

        before = len(window.tracks)
        window.add_paths([archive])
        pump(app, window)
        assert len(window.tracks) > before, "ZIP import failed"
        assert all("notes.txt" not in t.file_name for t in window.tracks)
        assert all(t.path.suffix.lower() not in {".jpg", ".png", ".txt"}
                   for t in window.tracks), "image/text file added to playlist"
        zipped = [t for t in window.tracks if t.file_name == "zip_track.wav"]
        assert zipped and zipped[0].artwork, "archive cover art was not applied"
        assert zipped[0].artwork == cover.read_bytes(), (
            "in-memory archive photo was not used for album art")
        archive_cache = _cache_dir_for(archive)
        cached_photos = [p for p in archive_cache.rglob("*")
                         if p.is_file() and p.suffix.lower() in {".jpg", ".png"}]
        assert not cached_photos, "archive photo was written to the cache"

        # A photo in the folder/archive replaces embedded album art; embedded
        # art is kept when no photo exists.
        sample = Track(music / "plain_test.wav")
        sample.artwork = b"EMBEDDED-ART"
        MediaScanner._apply_art([sample], [cover])
        assert sample.artwork == cover.read_bytes(), (
            "folder photo did not replace embedded album art")
        fallback = Track(music / "plain_test.wav")
        fallback.artwork = b"EMBEDDED-ART"
        MediaScanner._apply_art([fallback], [])
        assert fallback.artwork == b"EMBEDDED-ART", (
            "embedded art was lost when no folder photo exists")

        # Several photos in a sibling subfolder still supply artwork.
        art_dir = root / "photos"
        art_dir.mkdir()
        photos = []
        for index in range(2):
            photo = art_dir / f"photo{index}.jpg"
            Image.new("RGB", (16, 16), (index * 100, 10, 30)).save(photo, "JPEG")
            photos.append(photo)
        sibling = Track(music / "plain_test.wav")
        sibling.artwork = b"EMBEDDED-ART"
        sibling.art_sources = photos
        MediaScanner._apply_art([sibling])
        assert sibling.artwork == photos[0].read_bytes(), (
            "multiple sibling photos were not used for album art")

        groups, visible = playlist_rows(window)
        assert len(groups) == 2 and visible == 3, "archive grouping failed"
        first_group = groups[0]
        window._toggle_group(first_group)
        _, collapsed_visible = playlist_rows(window)
        assert collapsed_visible == 1, "collapse did not hide grouped tracks"
        window._toggle_group(first_group)
        _, expanded_visible = playlist_rows(window)
        assert expanded_visible == 3, "expand did not restore grouped tracks"

        # Collapse-all / expand-all
        window._toggle_collapse_all()
        _, collapsed_all = playlist_rows(window)
        assert collapsed_all == 0, "collapse all failed"
        window._toggle_collapse_all()
        _, expanded_all = playlist_rows(window)
        assert expanded_all == 3, "expand all failed"

        # Font size selector
        window.font_combo.setCurrentIndex(2)
        assert theme.FONT_SCALE > 1.3, "extra font size not applied"
        window.font_combo.setCurrentIndex(0)
        assert theme.FONT_SCALE == 1.0, "default font size not restored"

        # Multiple archives must arrive in separate batches, not all at once.
        original_batch = window._on_batch_ready
        batches: list[int] = []

        def record_batch(batch, skipped):
            batches.append(len(batch))
            original_batch(batch, skipped)

        window._on_batch_ready = record_batch
        zips = root / "many_zips"
        zips.mkdir()
        for number in range(3):
            wav = root / f"batch_{number}.wav"
            make_wav(wav)
            with zipfile.ZipFile(zips / f"disc{number}.zip", "w") as zf:
                zf.write(wav, f"track_{number}.wav")
        window.add_paths([zips])
        pump(app, window)
        assert len(batches) >= 3, "archives were not streamed in separate batches"
        window._on_batch_ready = original_batch

        # Bilingual toggle (with flag on the switch button)
        assert not window.lang_btn.icon().isNull(), "language flag icon missing"
        window._toggle_language()
        assert translator.language == "km"
        assert "បណ្ណាល័យ" in window.library_header.text(), "Khmer UI not applied"
        assert window.lang_btn.text() == "EN", "language switch label did not update"
        window._toggle_language()
        assert translator.language == "en"
        assert window.lang_btn.text() == "ខ្មែរ", "language switch label did not restore"

        # Always-on-top must not hide the window
        window._on_pin_clicked(True)
        assert window.isVisible(), "pinning hid the full window"
        assert window.windowFlags() & Qt.WindowType.WindowStaysOnTopHint

        # Mini player round trip (pin sync included)
        window.switch_to_mini()
        assert window.mini.isVisible(), "mini player did not open"
        mini_buttons = window.mini.findChildren(QToolButton)
        assert mini_buttons, "mini player controls missing"
        for button in mini_buttons:
            assert button.sizeHint() == button.size(), (
                "mini button sizeHint does not match its fixed size")
        for i, first in enumerate(mini_buttons):
            a = first.geometry()
            for second in mini_buttons[i + 1:]:
                b = second.geometry()
                if a.y() < b.bottom() and b.y() < a.bottom():
                    assert a.right() < b.left() or b.right() < a.left(), (
                        "mini buttons overlap horizontally")
        window.mini.set_pinned(True)
        assert window.mini.isVisible(), "pinning hid the mini player"
        assert window.mini.windowFlags() & Qt.WindowType.WindowStaysOnTopHint
        window.switch_to_full()
        assert window.isVisible() and not window.mini.isVisible()
        window._on_pin_clicked(False)
        assert window.isVisible(), "unpinning hid the full window"
        assert not (window.windowFlags() & Qt.WindowType.WindowStaysOnTopHint)

        # Queue actions
        uid = window.tracks[1].uid
        window._queue_track(uid, front=True)
        assert window.queue and window.queue[0] == uid, "Play next queue failed"

        # Playback through VLC
        window.play_track(window.tracks[0])
        time.sleep(0.8)
        app.processEvents()
        assert engine.state() is not None, "VLC state unavailable"

        print("SMOKE TEST OK")
        print(f"  tracks imported: {len(window.tracks)}")
        print(f"  khmer title: {khmer[0].display_title}")
        print(f"  VLC state: {engine.state()}")

        # Exit confirmation: asked while playing, cancel keeps the app alive,
        # and no dialog is shown once playback has stopped.
        original_question = QMessageBox.question
        original_is_playing = engine.is_playing
        original_quit = app.quit
        dialog_calls: list[tuple] = []
        quit_calls: list[bool] = []

        QMessageBox.question = staticmethod(
            lambda *args, **kwargs: (
                dialog_calls.append(args),
                QMessageBox.StandardButton.No,
            )[1]
        )
        app.quit = lambda: quit_calls.append(True)
        engine.is_playing = lambda: True
        try:
            assert window.quit_app() is False, "canceled exit should not quit"
            assert len(dialog_calls) == 1, "confirmation missing while playing"
            assert not quit_calls, "app quit after user canceled"
        finally:
            engine.is_playing = lambda: False
        try:
            assert window.quit_app() is True, "exit should proceed when stopped"
            assert len(dialog_calls) == 1, "confirmation shown while stopped"
            assert quit_calls == [True], "app.quit was not called on confirmed exit"
            assert not any(ARCHIVE_CACHE_DIR.iterdir()), (
                "extracted cache was not cleared on exit")
        finally:
            QMessageBox.question = original_question
            engine.is_playing = original_is_playing
            app.quit = original_quit

    engine.shutdown()
    app.quit()
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
