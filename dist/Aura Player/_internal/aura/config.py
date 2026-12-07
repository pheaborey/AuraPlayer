"""Application-wide constants and persistent settings helpers."""

from __future__ import annotations

import os
from pathlib import Path

from PySide6.QtCore import QSettings

APP_NAME = "Aura Player"
ORG_NAME = "AuraPlayer"
APP_VERSION = "1.0.0"

_BASE_DIR = Path(os.getenv("LOCALAPPDATA") or os.getenv("APPDATA") or Path.home())
DATA_DIR = _BASE_DIR / "AuraPlayer"
CACHE_DIR = DATA_DIR / "cache"
ARCHIVE_CACHE_DIR = CACHE_DIR / "archives"
LOG_DIR = DATA_DIR / "logs"

for _d in (DATA_DIR, CACHE_DIR, ARCHIVE_CACHE_DIR, LOG_DIR):
    _d.mkdir(parents=True, exist_ok=True)


def settings() -> QSettings:
    return QSettings(str(DATA_DIR / "settings.ini"), QSettings.Format.IniFormat)


def read_setting(key: str, default, type_hint=None):
    s = settings()
    if type_hint is int:
        return s.value(key, default, type=int)
    if type_hint is bool:
        return s.value(key, default, type=bool)
    return s.value(key, default)


def write_setting(key: str, value) -> None:
    settings().setValue(key, value)
    settings().sync()
