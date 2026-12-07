# Aura Player — Android subproject

Native Android port of Aura Player, built with **Kotlin + Jetpack Compose +
Media3 (ExoPlayer)**. It is a separate project; the Windows/PySide6 app in the
parent folder is unchanged.

## Included

- Audio and video playback via Media3 ExoPlayer
- **Select folders first**: add specific folders through Android's file picker; only those folders are scanned automatically on later launches
- **No automatic full-device scan**: full internal/external storage scan is manual via **Scan all device**
- **Add archive**: imports ZIP, RAR and 7z archives as their own groups
- **Remove sources**: remove a saved folder or all saved folders; remove an individual group with the delete button in its header
- Playlist grouped by folder / archive / loose files, with collapsible group headers
- Group play button, click-to-play, previous/next, play/pause, seek and time display
- Photos inside folders/archives are used as cover art and are never added as tracks
- Extracted archive media is kept in the app cache and cleared on every app start
- Background playback through a Media3 media session service
- English / ខ្មែរ interface toggle with flag button, remembered between runs
- Compact player: album art, track info and play/seek controls share one row to free space for **Up next**
- Folder sources are managed in a dialog opened from the folder button; they no longer take space in the main screen
- Shared Khmer-flag/media launcher icon

RAR reading uses the pure-Java junrar library; password-protected and damaged
archives are skipped rather than failing the whole import.

## Requirements

- JDK 17 or newer (JDK 21 works)
- Android SDK Platform 35 and Build Tools 35+ at `%LOCALAPPDATA%\Android\Sdk`
- Internet access on the first build (Gradle and Maven dependencies)

`local.properties` and the Gradle wrapper are already included.

## Build

```bat
build_apk.bat
```

Output: `dist\AuraPlayer-debug.apk`

Signed release build:

```bat
build_apk.bat release
```

Output: `dist\AuraPlayer-release.apk`

It is signed with the local `app\aura-release.jks` debug/publishing key
configured in `keystore.properties`. For real Play Store publishing, generate
your own keystore and keep its passwords private.

## Install

Copy `dist\AuraPlayer-release.apk` to the phone and open it, or with `adb`:

```bat
adb install -r dist\AuraPlayer-release.apk
```

Version 1.1.3 keeps the same signing key as earlier builds, so it installs as an
update. It merges the player into one row and moves folder selection into a
dialog. If the device has an older APK signed with a different key, uninstall it
first.

On first launch, Aura Player asks for media and notification permissions but does
not scan the whole device. Tap the folder button in the top bar to open the
**Folders** dialog, choose **Add folder** to select the folders you want, then
use **Scan folders** to scan only those saved folders. Granting permissions on a
later launch also scans only the saved folders. **Scan all device** remains
available as a manual opt-in. Use the delete icons in the dialog or in a group
header to remove a saved folder or its tracks. **Add archive** imports ZIP/RAR/7z
files.

## If the app crashes

Version 1.0.1 saves a crash report on the device. Open Aura Player again after a
crash; a report screen will appear with **Copy report** and **Share report**
buttons. Send that text to the developer. Press **Continue** to enter the app.

## Regenerate launcher icons

The Android icons are generated from the shared Windows icon:

```bat
python generate_icons.py
```

## Project layout

```text
android/
  app/src/main/java/com/auraplayer/android/   Kotlin UI, view model, service
  app/src/main/res/                           manifests, themes, launcher icons
  gradle/wrapper/                             Gradle wrapper
  build_apk.bat                               one-command APK build
  dist/                                       built APKs
```
