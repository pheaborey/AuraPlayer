# Aura Player

A modern bilingual (English / ខ្មែរ) music and video player for Windows, built with
PySide6 and powered by VLC.

## Features

- **Modern glassy UI** — frameless window, album-art background wash, animated
  equalizer, rounded panels and custom vector icons.
- **Always on top** — one-click pin that also applies to the mini player.
- **Mini player** — compact floating bar with artwork, seek and transport controls;
  buttons are correctly spaced so *Play* never overlaps *Next*.
- **Exit confirmation** — closing the app while music is playing asks for
  confirmation (bilingual dialog); choosing *No* keeps the player running.
- **Audio + video** — VLC engine plays MP3, FLAC, M4A, WAV, OGG, WMA, MP4, MKV,
  AVI, MOV, WebM and many more formats.
- **Drag & drop sources**
  - individual audio/video files
  - whole folders (scanned recursively)
  - `.zip`, `.rar` and `.7z` archives (only media files are extracted to a local
    cache; photos are read into memory and never written to disk)
  - only supported media files are added to the playlist — `.jpg`, `.png`,
    `.webp`, `.bmp` and `.gif` files inside an archive are used as album art
    for the tracks in that archive and are never added as playlist entries
  - all other unsupported files are skipped silently
- **Khmer Unicode** — Khmer titles, artists and albums render correctly using the
  bundled Windows Noto Sans Khmer / Khmer UI font fallback.
- **Professional artwork** — photos from the dropped folder or archive are
  scoped to their own tracks and replace embedded album art, even when the
  photos have arbitrary names, live in a different subfolder, or there are
  several of them. Otherwise embedded cover art (ID3 APIC, FLAC/Vorbis pictures,
  MP4 `covr`, WMA pictures) and folder-art fallbacks (`cover.jpg`, `folder.jpg`, …)
  are used.
- **Progressive import** — a folder containing many archives is streamed: each
  finished ZIP/RAR appears in the playlist immediately while the rest keep
  loading. A slim progress bar and `done/total · %` counter show the status.
- **Grouped playlist** — tracks are grouped by the folder or archive they came
  from. Click a group header to collapse/expand it; right-click a header to
  *Play group*, *Add group to queue*, or toggle collapse. Search filters inside
  groups.
- **Up Next queue** — right-click any track to *Play next* or *Add to queue*,
  reorder by dragging, plus shuffle and repeat off/all/one.
- **Two languages** — instant EN / ខ្មែរ toggle with a flag on the switch button;
  choice is remembered.
- **Font size selector** — Default / Large / Extra, next to the language button;
  scales the whole interface and is remembered.
- **Collapse all** — small chevron button in the library header collapses or
  expands every playlist group at once.

## Requirements

- Windows 10/11
- [VLC 3.x](https://www.videolan.org/vlc/) installed (64-bit recommended)
- Python 3.10+ (only for running from source)

## Run from source

```bat
pip install -r requirements.txt
python main.py
```

Or simply double-click `run.bat`.

## Build a standalone exe

```bat
build_exe.bat
```

Output: `dist\Aura Player\Aura Player.exe`

The build relies on VLC being installed on the target machine. For a fully
portable bundle, copy `libvlc.dll`, `libvlccore.dll` and the VLC `plugins`
folder next to the generated executable (or add them with PyInstaller
`--add-binary` flags).

## Build a setup EXE (installer)

```bat
build_setup.bat
```

Output: `installer\dist\Aura Player Setup.exe`

The setup EXE, the app EXE, the uninstaller, and the installed shortcuts all
use `installer\assets\aura.ico` — a Khmer flag (blue/red/blue with Angkor Wat)
combined with a play badge and equalizer bars. Regenerate it with
`python installer\assets\make_icon.py`.

The setup installs **per user** to `%LOCALAPPDATA%\Programs\Aura Player` (no
administrator prompt), creates desktop and Start Menu shortcuts, and registers
an *Uninstall Aura Player* entry. It detects VLC during setup and warns if VLC
is missing; VLC still has to be installed before playback works.

Silent install example:

```bat
"Aura Player Setup.exe" --silent --dir "D:\Apps\Aura Player"
```

Add `--no-desktop` or `--no-startmenu` to skip those shortcuts. The installed
`uninstall.exe` supports `--silent --yes`. Settings and cache in
`%LOCALAPPDATA%\AuraPlayer` are kept after uninstall.

## Android subproject

A native Android port lives in [`android/`](android/README.md). It uses Kotlin,
Jetpack Compose and Media3, and builds an installable APK on Windows with the
existing Android SDK:

```bat
cd android
build_apk.bat
```

Output: `android\dist\AuraPlayer-debug.apk`. The first APK includes local
audio/video playback, playlist controls, background playback, the shared
Khmer-flag/media icon, and an English / ខ្មែរ toggle. Use
`build_apk.bat release` for a signed release APK.

## Keyboard shortcuts

| Shortcut | Action |
| --- | --- |
| `Space` | Play / pause |
| `←` / `→` | Seek −10s / +10s |
| `Ctrl + ←` / `Ctrl + →` | Previous / next track |
| `Ctrl + ↑` / `Ctrl + ↓` | Volume up / down |

## Notes

- Extracted media files are cached in `%LOCALAPPDATA%\AuraPlayer\cache` while
  the app runs. The entire cache is cleared on normal exit, and again on startup
  as a safety net for force-quits. Photos are never cached.
- Settings (language, volume, always-on-top, repeat, shuffle) are stored in
  `%LOCALAPPDATA%\AuraPlayer\settings.ini`.
- Encrypted or damaged archive entries are skipped without interrupting the rest.
