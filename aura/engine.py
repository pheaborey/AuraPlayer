"""VLC-backed playback engine exposed through Qt signals."""

from __future__ import annotations

import os
import sys
from pathlib import Path

from PySide6.QtCore import QObject, QTimer, Signal

from .media import Track


def _prepare_vlc_environment() -> str | None:
    app_dir = Path(sys.executable).parent
    package_dir = Path(__file__).resolve().parent.parent
    candidates = [
        str(app_dir),
        str(package_dir),
        r"C:\Program Files\VideoLAN\VLC",
        r"C:\Program Files (x86)\VideoLAN\VLC",
        os.getenv("VLC_DIR") or "",
    ]
    for raw in candidates:
        if not raw:
            continue
        directory = Path(raw)
        if not (directory / "libvlc.dll").is_file():
            continue
        os.environ["PATH"] = str(directory) + os.pathsep + os.environ.get("PATH", "")
        os.environ["VLC_PLUGIN_PATH"] = str(directory / "plugins")
        if sys.platform == "win32" and hasattr(os, "add_dll_directory"):
            try:
                os.add_dll_directory(str(directory))
            except OSError:
                pass
        return str(directory)
    return None


VLC_DIR = _prepare_vlc_environment()

try:
    import vlc
except ImportError as exc:  # pragma: no cover - depends on host machine
    raise RuntimeError(
        "python-vlc could not be loaded. Install VLC from videolan.org and "
        "then pip install python-vlc."
    ) from exc


class PlayerEngine(QObject):
    """Thin, thread-safe wrapper around ``libvlc``."""

    positionChanged = Signal(int, int)          # elapsed ms, total ms
    stateChanged = Signal(str)                  # playing / paused / stopped / ended
    mediaEnded = Signal()
    errorOccurred = Signal(str)
    volumeChanged = Signal(int)
    volumeRangeChanged = Signal()

    def __init__(self, parent: QObject | None = None) -> None:
        super().__init__(parent)
        self._callbacks: list = []
        self.instance = vlc.Instance(
            "--no-video-title-show",
            "--no-osd",
            "--quiet",
            "--no-qt-privacy-ask",
        )
        if self.instance is None:
            raise RuntimeError("Could not create a VLC instance")
        self.player = self.instance.media_player_new()
        if self.player is None:
            raise RuntimeError("Could not create a VLC media player")

        manager = self.player.event_manager()

        def ended(event) -> None:
            self.mediaEnded.emit()
            self.stateChanged.emit("ended")

        def errored(event) -> None:
            self.errorOccurred.emit("This file could not be played")
            self.stateChanged.emit("stopped")

        def playing(event) -> None:
            self.stateChanged.emit("playing")

        def paused(event) -> None:
            self.stateChanged.emit("paused")

        def stopped(event) -> None:
            self.stateChanged.emit("stopped")

        for signal, callback in (
            (vlc.EventType.MediaPlayerEndReached, ended),
            (vlc.EventType.MediaPlayerEncounteredError, errored),
            (vlc.EventType.MediaPlayerPlaying, playing),
            (vlc.EventType.MediaPlayerPaused, paused),
            (vlc.EventType.MediaPlayerStopped, stopped),
        ):
            manager.event_attach(signal, callback)
            self._callbacks.append(callback)  # keep references alive

        self._timer = QTimer(self)
        self._timer.setInterval(220)
        self._timer.timeout.connect(self._emit_position)
        self._volume = 80

    # ------------------------------------------------------------------ setup
    def set_video_window(self, widget) -> None:
        if widget is None or not hasattr(widget, "winId"):
            return
        try:
            self.player.set_hwnd(int(widget.winId()))
        except Exception:
            pass

    # --------------------------------------------------------------- playback
    def play(self, track: Track) -> None:
        media = self.instance.media_new_path(str(track.path))
        if media is None:
            self.errorOccurred.emit("This file could not be played")
            return
        if not track.is_video:
            media.add_option(":no-video")
        self.player.set_media(media)
        self.player.play()
        self._timer.start()

    def toggle_pause(self) -> None:
        if self.is_playing():
            self.player.pause()
        else:
            self.player.play()
            self._timer.start()

    def pause(self) -> None:
        if self.is_playing():
            self.player.pause()

    def resume(self) -> None:
        if not self.is_playing():
            self.player.play()

    def stop(self) -> None:
        self.player.stop()
        self._timer.stop()
        self.positionChanged.emit(0, 0)

    def seek(self, milliseconds: int) -> None:
        try:
            self.player.set_time(int(milliseconds))
        except Exception:
            pass

    def seek_relative(self, milliseconds: int) -> None:
        self.seek(max(0, self.position() + milliseconds))

    # ---------------------------------------------------------------- volume
    def set_volume(self, value: int) -> None:
        value = max(0, min(100, int(value)))
        self._volume = value
        result = self.player.audio_set_volume(value)
        if result == -1:
            # libvlc sometimes reports -1 before the audio output exists.
            self.player.audio_set_volume(value)
        self.volumeChanged.emit(value)

    def volume(self) -> int:
        value = self.player.audio_get_volume()
        if value is None or value < 0:
            return self._volume
        self._volume = int(value)
        return self._volume

    def set_mute(self, muted: bool) -> None:
        self.player.audio_set_mute(bool(muted))

    def is_muted(self) -> bool:
        return bool(self.player.audio_get_mute())

    # ----------------------------------------------------------------- state
    def is_playing(self) -> bool:
        try:
            return bool(self.player.is_playing())
        except Exception:
            return False

    def state(self):
        try:
            return self.player.get_state()
        except Exception:
            return None

    def position(self) -> int:
        try:
            return int(self.player.get_time() or 0)
        except Exception:
            return 0

    def length(self) -> int:
        try:
            return int(self.player.get_length() or 0)
        except Exception:
            return 0

    def _emit_position(self) -> None:
        self.positionChanged.emit(self.position(), self.length())

    def shutdown(self) -> None:
        self._timer.stop()
        try:
            self.player.stop()
            self.player.release()
            self.instance.release()
        except Exception:
            pass
