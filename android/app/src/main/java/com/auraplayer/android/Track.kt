package com.auraplayer.android

import android.net.Uri
import java.util.Locale

enum class GroupKind { FOLDER, ARCHIVE, LOOSE }

data class Track(
    val id: String,
    val name: String,
    val uri: Uri,
    val groupKey: String,
    val groupLabel: String,
    val groupKind: GroupKind,
    val sourceName: String? = null,
    var artBytes: ByteArray? = null,
)

data class TrackGroup(
    val key: String,
    val label: String,
    val kind: GroupKind,
    val tracks: List<Track>,
)

data class NamedBytes(val name: String, val bytes: ByteArray)

data class FolderSource(val uri: Uri, val label: String)

enum class StatusKind { IDLE, SCANNING, LOADED, ERROR }

data class LibraryStatus(val kind: StatusKind, val count: Int = 0, val detail: String = "")

private val AUDIO_EXTENSIONS = setOf(
    "mp3", "wav", "flac", "m4a", "mp4", "aac", "ogg", "oga", "opus",
    "wma", "aiff", "aif", "alac", "mp2", "mpc", "wv", "ape", "amr",
    "m4b", "mka", "dts", "ac3", "mid", "midi", "ts",
)

private val VIDEO_EXTENSIONS = setOf(
    "mp4", "mkv", "avi", "mov", "wmv", "flv", "webm", "m4v", "mpg",
    "mpeg", "3gp", "3g2", "vob", "rmvb", "rm", "ts", "m2ts", "divx",
    "asf", "ogv", "mts", "f4v", "mp4v", "qt",
)

private val IMAGE_EXTENSIONS = setOf("jpg", "jpeg", "png", "webp", "bmp", "gif")
private val ARCHIVE_EXTENSIONS = setOf("zip", "rar", "7z")
private val COVER_STEMS = setOf("cover", "folder", "front", "album", "artwork")

const val MAX_IMAGE_BYTES = 12_000_000

val SUPPORTED_EXTENSIONS: Set<String> = AUDIO_EXTENSIONS + VIDEO_EXTENSIONS

private fun extension(name: String): String =
    name.substringAfterLast('.', "").lowercase(Locale.ROOT)

fun isSupportedMediaName(name: String): Boolean = extension(name) in SUPPORTED_EXTENSIONS

fun isArchiveName(name: String): Boolean = extension(name) in ARCHIVE_EXTENSIONS

fun isImageName(name: String): Boolean = extension(name) in IMAGE_EXTENSIONS

fun archiveExtension(name: String): String = extension(name)

fun chooseArt(images: List<NamedBytes>, trackStem: String = ""): ByteArray? {
    if (images.isEmpty()) return null
    val sorted = images.sortedWith(
        compareBy(
            { image ->
                val stem = image.name.substringBeforeLast('.').lowercase(Locale.ROOT)
                if (stem in COVER_STEMS || stem == trackStem.lowercase(Locale.ROOT)) 0 else 1
            },
            { it.name.lowercase(Locale.ROOT) },
        ),
    )
    return sorted.firstOrNull { it.bytes.isNotEmpty() && it.bytes.size <= MAX_IMAGE_BYTES }?.bytes
}

fun groupTracks(tracks: List<Track>): List<TrackGroup> {
    val keys = LinkedHashSet<String>()
    val labels = HashMap<String, Pair<String, GroupKind>>()
    val byKey = HashMap<String, MutableList<Track>>()
    for (track in tracks) {
        keys.add(track.groupKey)
        labels[track.groupKey] = track.groupLabel to track.groupKind
        byKey.getOrPut(track.groupKey) { mutableListOf() }.add(track)
    }
    return keys.mapNotNull { key ->
        val label = labels[key] ?: return@mapNotNull null
        val items = byKey[key] ?: return@mapNotNull null
        TrackGroup(key, label.first, label.second, items)
    }
}
