"""Archive handling: import media from ZIP / RAR (and 7z) via drag & drop.

Media files are extracted to a local cache so VLC can play them. Photos found
inside an archive are read straight into memory for album artwork — they are
never written to disk and never added to the playlist.
"""

from __future__ import annotations

import hashlib
import os
import shutil
import subprocess
import tarfile
import time
import zipfile
from pathlib import Path

import rarfile

from .config import ARCHIVE_CACHE_DIR
from .media import is_supported

ARCHIVE_EXTENSIONS = {".zip", ".rar", ".7z"}
IMAGE_EXTENSIONS = {".jpg", ".jpeg", ".png", ".webp", ".bmp", ".gif"}
MAX_IMAGE_BYTES = 12_000_000

# Prefer the user's installed tools, fall back to Windows' built-in bsdtar.
_UNRAR_CANDIDATES = (
    r"C:\Program Files\WinRAR\UnRAR.exe",
    r"C:\Program Files (x86)\WinRAR\UnRAR.exe",
)
_TAR_CANDIDATES = (r"C:\Windows\System32\tar.exe", "tar.exe")


def _tool(candidates: tuple[str, ...]) -> str | None:
    for candidate in candidates:
        if os.path.isfile(candidate):
            return candidate
    return shutil.which(candidates[-1])


_unrar = _tool(_UNRAR_CANDIDATES)
_tar = _tool(_TAR_CANDIDATES)
if _unrar:
    rarfile.UNRAR_TOOL = _unrar
if _tar:
    rarfile.BSDTAR_TOOL = _tar


class ArchiveError(Exception):
    pass


def is_archive(path: os.PathLike[str] | str) -> bool:
    return Path(path).suffix.lower() in ARCHIVE_EXTENSIONS


def is_image(path: os.PathLike[str] | str) -> bool:
    return Path(path).suffix.lower() in IMAGE_EXTENSIONS


def _is_extractable(name: str) -> bool:
    """Only media and nested archives go to disk; images stay in memory."""
    ext = Path(name).suffix.lower()
    return ext in ARCHIVE_EXTENSIONS or is_supported(name)


def _safe_relative(name: str) -> str | None:
    cleaned = name.replace("\\", "/")
    parts = [p for p in cleaned.split("/") if p not in ("", ".", "..")]
    if not parts:
        return None
    return "/".join(parts)


def _cache_dir_for(archive: Path) -> Path:
    stat = archive.stat()
    key = f"{archive.resolve()}|{stat.st_size}|{int(stat.st_mtime)}"
    digest = hashlib.sha256(key.encode("utf-8", "surrogatepass")).hexdigest()[:20]
    target = ARCHIVE_CACHE_DIR / f"{archive.stem[:32]}_{digest}"
    target.mkdir(parents=True, exist_ok=True)
    return target


def _write_member(destination: Path, data: bytes) -> None:
    destination.parent.mkdir(parents=True, exist_ok=True)
    if destination.exists() and destination.stat().st_size == len(data):
        return
    destination.write_bytes(data)


def _extract_with_zipfile(archive: Path, root: Path) -> int:
    written = 0
    with zipfile.ZipFile(archive) as zf:
        for info in zf.infolist():
            if info.is_dir() or not _is_extractable(info.filename):
                continue
            relative = _safe_relative(info.filename)
            if not relative:
                continue
            dest = root.joinpath(*relative.split("/")).resolve()
            if not dest.is_relative_to(root.resolve()):
                continue
            try:
                _write_member(dest, zf.read(info))
                written += 1
            except (RuntimeError, OSError, zipfile.BadZipFile):
                continue
    return written


def _extract_with_rarfile(archive: Path, root: Path) -> int:
    written = 0
    with rarfile.RarFile(archive) as rf:
        for info in rf.infolist():
            if info.is_dir() or not _is_extractable(info.filename):
                continue
            relative = _safe_relative(info.filename)
            if not relative:
                continue
            dest = root.joinpath(*relative.split("/")).resolve()
            if not dest.is_relative_to(root.resolve()):
                continue
            try:
                with rf.open(info) as handle:
                    data = handle.read()
                _write_member(dest, data)
                written += 1
            except Exception:
                # Encrypted or damaged entries are skipped, not fatal.
                continue
    return written


def _extract_with_tar(archive: Path, root: Path) -> int:
    if not _tar:
        return 0
    temp = root / "__raw"
    temp.mkdir(parents=True, exist_ok=True)
    # bsdtar excludes stop photos from ever touching the disk.
    excludes: list[str] = []
    for ext in sorted(IMAGE_EXTENSIONS):
        excludes += ["--exclude", f"*{ext}"]
    try:
        result = subprocess.run(
            [_tar, "-xf", str(archive), "-C", str(temp), *excludes],
            capture_output=True,
            text=True,
            timeout=120,
            check=False,
        )
    except (OSError, subprocess.SubprocessError) as exc:
        raise ArchiveError(str(exc)) from exc
    if result.returncode != 0 and not any(temp.iterdir()):
        raise ArchiveError(result.stderr.strip() or "tar extraction failed")

    written = 0
    for source in sorted(temp.rglob("*")):
        if not source.is_file() or not _is_extractable(source.name):
            continue
        dest = root / source.relative_to(temp)
        try:
            _write_member(dest, source.read_bytes())
            written += 1
        except OSError:
            continue
    shutil.rmtree(temp, ignore_errors=True)
    return written


def _read_zip_images(archive: Path) -> list[tuple[str, bytes]]:
    found: list[tuple[str, bytes]] = []
    with zipfile.ZipFile(archive) as zf:
        for info in zf.infolist():
            if info.is_dir() or not is_image(info.filename):
                continue
            try:
                data = zf.read(info)
            except (RuntimeError, OSError, zipfile.BadZipFile):
                continue
            if data and len(data) <= MAX_IMAGE_BYTES:
                found.append((info.filename, data))
    return found


def _read_rar_images(archive: Path) -> list[tuple[str, bytes]]:
    found: list[tuple[str, bytes]] = []
    if not _unrar:
        return found
    with rarfile.RarFile(archive) as rf:
        for info in rf.infolist():
            if info.is_dir() or not is_image(info.filename):
                continue
            try:
                with rf.open(info) as handle:
                    data = handle.read()
            except Exception:
                continue
            if data and len(data) <= MAX_IMAGE_BYTES:
                found.append((info.filename, data))
    return found


def _read_tar_images(archive: Path) -> list[tuple[str, bytes]]:
    found: list[tuple[str, bytes]] = []
    try:
        with tarfile.open(archive, "r:*") as tf:
            for member in tf.getmembers():
                if not member.isfile() or not is_image(member.name):
                    continue
                handle = tf.extractfile(member)
                if handle is None:
                    continue
                data = handle.read()
                if data and len(data) <= MAX_IMAGE_BYTES:
                    found.append((member.name, data))
    except Exception:
        pass
    return found


def read_archive_images(archive: os.PathLike[str] | str) -> list[tuple[str, bytes]]:
    """Read photos from an archive into memory without extracting them."""
    path = Path(archive)
    ext = path.suffix.lower()
    try:
        if ext == ".zip":
            return _read_zip_images(path)
        if ext == ".rar":
            return _read_rar_images(path)
        if _tar:
            return _read_tar_images(path)
    except Exception:
        return []
    return []


def _collect_files(root: Path, extensions: set[str] | None = None) -> list[Path]:
    files: list[Path] = []
    for item in sorted(root.rglob("*")):
        if not item.is_file() or "__raw" in item.parts:
            continue
        if extensions is not None:
            if item.suffix.lower() not in extensions:
                continue
        elif not _is_extractable(item.name):
            continue
        files.append(item)
    seen: set[str] = set()
    unique: list[Path] = []
    for item in files:
        key = str(item).lower()
        if key not in seen:
            seen.add(key)
            unique.append(item)
    return unique


def _unique(items: list[Path]) -> list[Path]:
    seen: set[str] = set()
    result: list[Path] = []
    for item in items:
        key = str(item).lower()
        if key not in seen:
            seen.add(key)
            result.append(item)
    return result


def _unique_images(items: list[tuple[str, bytes]]) -> list[tuple[str, bytes]]:
    seen: set[str] = set()
    result: list[tuple[str, bytes]] = []
    for name, data in items:
        key = name.lower()
        if key not in seen:
            seen.add(key)
            result.append((name, data))
    return result


def _finish(root: Path, depth: int,
            images: list[tuple[str, bytes]]) -> tuple[list[Path], list[tuple[str, bytes]]]:
    media = _collect_files(root)
    if depth < _MAX_NESTING:
        for nested in (p for p in _collect_files(root) if is_archive(p)):
            try:
                nested_media, nested_images = extract_archive(nested, depth + 1)
            except ArchiveError:
                continue
            media.extend(nested_media)
            images = images + nested_images
    return _unique(media), _unique_images(images)


_MAX_NESTING = 2


def extract_archive(
    archive: os.PathLike[str] | str,
    depth: int = 0,
) -> tuple[list[Path], list[tuple[str, bytes]]]:
    """Return ``(media_files, photos)`` from an archive.

    ``photos`` are ``(name, data)`` pairs held in memory, never disk paths.
    """
    path = Path(archive)
    if not path.is_file():
        raise ArchiveError(f"Not a file: {path}")
    root = _cache_dir_for(path)

    media = _collect_files(root)
    if media:
        return _finish(root, depth, read_archive_images(path))

    ext = path.suffix.lower()
    errors: list[str] = []
    if ext == ".zip":
        try:
            if _extract_with_zipfile(path, root):
                return _finish(root, depth, read_archive_images(path))
        except Exception as exc:
            errors.append(str(exc))
    elif ext == ".rar":
        if _unrar:
            try:
                if _extract_with_rarfile(path, root):
                    return _finish(root, depth, read_archive_images(path))
            except Exception as exc:
                errors.append(str(exc))
        else:
            errors.append("UnRAR tool not found")

    if _tar:
        try:
            if _extract_with_tar(path, root):
                return _finish(root, depth, read_archive_images(path))
        except ArchiveError as exc:
            errors.append(str(exc))

    raise ArchiveError("; ".join(errors) or "Unsupported archive")


def extract_media(archive: os.PathLike[str] | str, depth: int = 0) -> list[Path]:
    """Backward-compatible wrapper returning only playable media files."""
    return extract_archive(archive, depth)[0]


def purge_cached_images() -> int:
    """Remove photos left on disk by older builds. Returns files removed."""
    removed = 0
    for item in ARCHIVE_CACHE_DIR.rglob("*"):
        if item.is_file() and is_image(item):
            try:
                item.unlink()
                removed += 1
            except OSError:
                pass
    return removed


def clear_extracted_cache() -> None:
    """Delete all extracted media, e.g. when the app exits.

    Windows can briefly keep a file locked after VLC releases it, so retry a
    few times before giving up on any remaining entries.
    """
    if not ARCHIVE_CACHE_DIR.exists():
        return
    for _ in range(4):
        shutil.rmtree(ARCHIVE_CACHE_DIR, ignore_errors=True)
        if (not ARCHIVE_CACHE_DIR.exists()
                or not any(ARCHIVE_CACHE_DIR.iterdir())):
            break
        time.sleep(0.15)
    ARCHIVE_CACHE_DIR.mkdir(parents=True, exist_ok=True)
