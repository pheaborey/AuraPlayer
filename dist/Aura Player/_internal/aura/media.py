"""Track model, metadata probing and supported-media discovery."""

from __future__ import annotations

import os
import uuid
from dataclasses import dataclass, field
from pathlib import Path

import mutagen

AUDIO_EXTENSIONS = {
    ".mp3", ".wav", ".flac", ".m4a", ".mp4", ".aac", ".ogg", ".oga", ".opus",
    ".wma", ".aiff", ".aif", ".alac", ".mp2", ".mpc", ".wv", ".ape", ".amr",
    ".m4b", ".mka", ".dts", ".ac3", ".mid", ".midi", ".ts",
}

VIDEO_EXTENSIONS = {
    ".mp4", ".mkv", ".avi", ".mov", ".wmv", ".flv", ".webm", ".m4v", ".mpg",
    ".mpeg", ".3gp", ".3g2", ".vob", ".rmvb", ".rm", ".ts", ".m2ts", ".divx",
    ".asf", ".ogv", ".mts", ".f4v", ".mp4v", ".qt",
}

SUPPORTED_EXTENSIONS = AUDIO_EXTENSIONS | VIDEO_EXTENSIONS

IMAGE_EXTENSIONS = {".jpg", ".jpeg", ".png", ".webp", ".bmp", ".gif"}

# `.mp4` and `.ts` legitimately appear in both sets; a probe decides the mode.
_AMBIGUOUS = AUDIO_EXTENSIONS & VIDEO_EXTENSIONS

ART_NAMES = (
    "cover.jpg", "cover.jpeg", "cover.png", "folder.jpg", "folder.png",
    "front.jpg", "front.png", "album.jpg", "album.png", "artwork.jpg",
)


def all_supported_extensions() -> list[str]:
    return sorted(SUPPORTED_EXTENSIONS)


def is_supported(path: os.PathLike[str] | str) -> bool:
    p = Path(path)
    return p.suffix.lower() in SUPPORTED_EXTENSIONS


def is_image_file(path: os.PathLike[str] | str) -> bool:
    return Path(path).suffix.lower() in IMAGE_EXTENSIONS


def art_from_images(track_path: Path, images: list[Path]) -> bytes | None:
    """Pick the most likely cover image for a track from a pool of images.

    Preference order: matching filename in the same folder, generic cover name
    in the same folder, an image in a parent folder, then the archive's only
    image. Images are never returned as tracks themselves.
    """
    if not images:
        return None

    def read(candidate: Path) -> bytes | None:
        try:
            if candidate.stat().st_size > 12_000_000:
                return None
            return candidate.read_bytes()
        except OSError:
            return None

    folder = track_path.parent
    same_folder = [img for img in images if img.parent.resolve() == folder.resolve()]
    cover_stems = {name.split(".")[0] for name in ART_NAMES} | {"cover", "folder", "front"}
    for image in same_folder:
        if image.stem.casefold() in cover_stems or image.stem.casefold() == track_path.stem.casefold():
            data = read(image)
            if data:
                return data
    if same_folder:
        data = read(same_folder[0])
        if data:
            return data

    parents = {p.resolve() for p in track_path.parents}
    for image in images:
        if image.parent.resolve() in parents:
            data = read(image)
            if data:
                return data

    # Scoped pool (all photos from one dropped folder or archive): prefer a
    # conventional cover name, otherwise use the first readable photo. This
    # keeps arbitrarily named photos working when several images are present.
    for image in sorted(
        images,
        key=lambda p: (0 if p.stem.casefold() in cover_stems else 1,
                       str(p).lower()),
    ):
        data = read(image)
        if data:
            return data
    return None


def art_from_data(images: list[tuple[str, bytes]]) -> bytes | None:
    """Pick album art from photos held in memory (read from an archive)."""
    if not images:
        return None
    cover_stems = {name.split(".")[0] for name in ART_NAMES} | {
        "cover", "folder", "front", "album"
    }
    for name, data in sorted(
        images,
        key=lambda item: (
            0 if Path(item[0]).stem.casefold() in cover_stems else 1,
            item[0].lower(),
        ),
    ):
        if data and len(data) <= 12_000_000:
            return data
    return None


def is_video_file(path: os.PathLike[str] | str) -> bool:
    p = Path(path)
    ext = p.suffix.lower()
    if ext in VIDEO_EXTENSIONS and ext not in _AMBIGUOUS:
        return True
    if ext in AUDIO_EXTENSIONS and ext not in _AMBIGUOUS:
        return False
    # Ambiguous container: assume video unless filename hints at audio.
    name = p.stem.lower()
    if any(tag in name for tag in ("audio", "song", "music", "track")):
        return False
    return True


def _first(value) -> str:
    if value is None:
        return ""
    if isinstance(value, (list, tuple)):
        value = value[0] if value else ""
    if isinstance(value, bytes):
        return value.decode("utf-8", "replace")
    return str(value).strip()


def _extract_embedded_art(audio) -> bytes | None:
    """Return raw image bytes from common tag formats, if present."""
    if audio is None:
        return None
    tags = getattr(audio, "tags", None)
    if tags is None:
        return None

    try:  # ID3 / APIC
        if hasattr(tags, "getall"):
            frames = tags.getall("APIC")
            if frames:
                data = getattr(frames[0], "data", None)
                if data:
                    return bytes(data)
    except Exception:
        pass

    try:  # FLAC / Ogg / Vorbis pictures
        pictures = getattr(tags, "pictures", None) or getattr(audio, "pictures", None)
        if pictures:
            data = getattr(pictures[0], "data", None)
            if data:
                return bytes(data)
    except Exception:
        pass

    try:  # MP4 / M4A / ALAC covr
        if hasattr(tags, "get"):
            covr = tags.get("covr")
            if covr:
                item = covr[0]
                data = bytes(item)
                if data:
                    return data
    except Exception:
        pass

    try:  # ASF / WMA
        if hasattr(tags, "get"):
            pic = tags.get("WM/Picture")
            if pic:
                value = getattr(pic[0], "value", None)
                if value:
                    return bytes(value)
    except Exception:
        pass

    return None


def _find_sibling_art(path: Path) -> bytes | None:
    try:
        folder = path.parent
        stem_art = [
            f"{path.stem}.{ext}" for ext in ("jpg", "jpeg", "png", "webp")
        ]
        for name in stem_art + list(ART_NAMES):
            candidate = folder / name
            if candidate.is_file():
                return candidate.read_bytes()
        # Last resort: any small image in the same folder.
        for candidate in folder.iterdir():
            if candidate.suffix.lower() in {".jpg", ".jpeg", ".png", ".webp"}:
                if candidate.stat().st_size < 4_000_000:
                    return candidate.read_bytes()
    except Exception:
        pass
    return None


@dataclass(slots=True)
class Track:
    path: Path
    uid: str = field(default_factory=lambda: uuid.uuid4().hex)
    title: str = ""
    artist: str = ""
    album: str = ""
    duration_ms: int = 0
    is_video: bool = False
    artwork: bytes | None = None
    source_archive: str = ""
    group_key: str = ""
    group_label: str = ""
    group_kind: str = ""  # folder | archive | loose
    art_sources: list[Path] = field(default_factory=list)  # photos from this source
    art_data: list[tuple[str, bytes]] = field(default_factory=list)  # in-memory archive photos

    def __post_init__(self) -> None:
        self.path = Path(self.path)
        if not self.title:
            self.title = self.path.stem
        if self.is_video is False and self.duration_ms == 0 and not self.artist:
            # Probe lazily below only for tracks created without metadata.
            pass

    @property
    def display_title(self) -> str:
        return self.title or self.path.stem

    @property
    def file_name(self) -> str:
        return self.path.name

    @property
    def exists(self) -> bool:
        return self.path.is_file()

    @classmethod
    def from_path(cls, path: os.PathLike[str] | str, source_archive: str = "",
                  group_key: str = "", group_label: str = "",
                  group_kind: str = "",
                  art_sources: list[Path] | None = None,
                  art_data: list[tuple[str, bytes]] | None = None) -> "Track":
        p = Path(path)
        if not group_key:
            group_key = str(p.parent.resolve()).lower()
            group_label = p.parent.name
            group_kind = "folder"
        track = cls(
            path=p,
            title=p.stem,
            is_video=is_video_file(p),
            source_archive=source_archive,
            group_key=group_key,
            group_label=group_label,
            group_kind=group_kind,
            art_sources=list(art_sources or []),
            art_data=list(art_data or []),
        )
        track.read_metadata()
        return track

    def read_metadata(self) -> None:
        """Populate tag metadata. Safe for untagged files and videos."""
        try:
            easy = mutagen.File(self.path, easy=True)
            if easy:
                tags = easy.tags or {}
                text_title = _first(tags.get("title"))
                text_artist = _first(tags.get("artist"))
                text_album = _first(tags.get("album"))
                if text_title:
                    self.title = text_title
                if text_artist:
                    self.artist = text_artist
                if text_album:
                    self.album = text_album
                length = getattr(getattr(easy, "info", None), "length", 0) or 0
                if length:
                    self.duration_ms = int(float(length) * 1000)
        except Exception:
            pass

        try:
            full = mutagen.File(self.path)
            self.artwork = _extract_embedded_art(full)
        except Exception:
            self.artwork = None

        if not self.artwork:
            self.artwork = _find_sibling_art(self.path)

    def refresh_metadata(self) -> None:
        self.read_metadata()


def iter_media_files(folder: os.PathLike[str] | str) -> list[Path]:
    """Recursively collect supported media files from a folder."""
    found: list[Path] = []
    root = Path(folder)
    if not root.is_dir():
        return found
    for dirpath, dirnames, filenames in os.walk(root):
        dirnames[:] = [d for d in dirnames if not d.startswith(".")]
        for filename in filenames:
            candidate = Path(dirpath) / filename
            if is_supported(candidate):
                found.append(candidate)
    return sorted(found)
