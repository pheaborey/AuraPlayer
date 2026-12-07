package com.auraplayer.android

import android.content.ContentUris
import android.content.Context
import android.net.Uri
import android.os.Build
import android.provider.DocumentsContract
import android.provider.MediaStore
import android.provider.OpenableColumns
import com.github.junrar.Archive
import org.apache.commons.compress.archivers.sevenz.SevenZFile
import java.io.ByteArrayOutputStream
import java.io.File
import java.io.InputStream
import java.security.MessageDigest
import java.util.Locale
import java.util.zip.ZipFile

data class DocumentRef(val uri: Uri, val name: String)

data class TreeImport(val tracks: List<Track>, val archives: List<DocumentRef>)

class MediaLibrary(private val context: Context) {
    private val resolver = context.contentResolver

    fun displayName(uri: Uri): String {
        try {
            resolver.query(
                uri,
                arrayOf(OpenableColumns.DISPLAY_NAME),
                null,
                null,
                null,
            )?.use { cursor ->
                if (cursor.moveToFirst()) {
                    val index = cursor.getColumnIndex(OpenableColumns.DISPLAY_NAME)
                    if (index >= 0) {
                        cursor.getString(index)?.let { return it }
                    }
                }
            }
        } catch (_: Exception) {
            // Fall through to provider-specific identifiers.
        }
        val id = try {
            DocumentsContract.getDocumentId(uri)
        } catch (_: Exception) {
            uri.lastPathSegment
        }
        return id?.substringAfterLast('/')?.substringAfterLast(':') ?: "Media"
    }

    fun clearArchiveCache() {
        File(context.cacheDir, ARCHIVE_CACHE).deleteRecursively()
    }

    fun scanDeviceMedia(isActive: () -> Boolean): List<Track> {
        val tracks = mutableListOf<Track>()
        tracks += scanMediaStore(audio = true, isActive = isActive)
        tracks += scanMediaStore(audio = false, isActive = isActive)
        return tracks.distinctBy { it.id }
    }

    private fun scanMediaStore(audio: Boolean, isActive: () -> Boolean): List<Track> {
        val projection = mutableListOf(
            MediaStore.MediaColumns._ID,
            MediaStore.MediaColumns.DISPLAY_NAME,
            MediaStore.MediaColumns.DATE_ADDED,
            MediaStore.MediaColumns.SIZE,
        )
        val hasRelativePath = Build.VERSION.SDK_INT >= 29
        if (hasRelativePath) {
            projection += MediaStore.MediaColumns.RELATIVE_PATH
            projection += MediaStore.MediaColumns.BUCKET_DISPLAY_NAME
        }
        if (audio) {
            projection += MediaStore.Audio.Media.TITLE
            projection += MediaStore.Audio.Media.ARTIST
            projection += MediaStore.Audio.Media.DURATION
        } else {
            projection += MediaStore.Video.Media.TITLE
            projection += MediaStore.Video.Media.DURATION
        }

        val bases = if (audio) {
            listOf(
                MediaStore.Audio.Media.EXTERNAL_CONTENT_URI,
                MediaStore.Audio.Media.INTERNAL_CONTENT_URI,
            )
        } else {
            listOf(
                MediaStore.Video.Media.EXTERNAL_CONTENT_URI,
                MediaStore.Video.Media.INTERNAL_CONTENT_URI,
            )
        }

        val result = mutableListOf<Track>()
        for (base in bases) {
            if (!isActive()) break
            try {
                resolver.query(
                    base,
                    projection.toTypedArray(),
                    null,
                    null,
                    "${MediaStore.MediaColumns.DATE_ADDED} DESC",
                )?.use { cursor ->
                    while (cursor.moveToNext() && isActive()) {
                        val displayName = cursor.string(MediaStore.MediaColumns.DISPLAY_NAME)
                            ?: continue
                        if (!isSupportedMediaName(displayName)) continue

                        val id = cursor.string(MediaStore.MediaColumns._ID) ?: continue
                        val mediaId = id.toLongOrNull() ?: continue
                        val uri = ContentUris.withAppendedId(base, mediaId)

                        val relative = if (hasRelativePath) {
                            cursor.string(MediaStore.MediaColumns.RELATIVE_PATH).orEmpty()
                        } else {
                            ""
                        }
                        val bucket = if (hasRelativePath) {
                            cursor.string(MediaStore.MediaColumns.BUCKET_DISPLAY_NAME).orEmpty()
                        } else {
                            ""
                        }
                        val folderPath = relative.trim('/')
                            .ifEmpty { bucket }
                            .ifEmpty { "Device media" }
                        val groupLabel = folderPath.substringAfterLast('/', folderPath)
                            .ifEmpty { folderPath }

                        val title = cursor.string(
                            if (audio) MediaStore.Audio.Media.TITLE else MediaStore.Video.Media.TITLE,
                        )?.takeIf { it.isNotBlank() }
                            ?: displayName.substringBeforeLast('.')

                        result += Track(
                            id = "device:$uri",
                            name = title,
                            uri = uri,
                            groupKey = "folder:$folderPath",
                            groupLabel = groupLabel,
                            groupKind = GroupKind.FOLDER,
                        )
                    }
                }
            } catch (_: Exception) {
                // One volume may be unavailable; keep scanning the others.
            }
        }
        return result
    }

    fun readTree(treeUri: Uri, isActive: () -> Boolean): TreeImport {
        val rootLabel = displayName(treeUri)
        val docs = collectDocuments(treeUri, isActive)
        val imageCache = HashMap<String, List<NamedBytes>>()
        val tracks = mutableListOf<Track>()
        val archives = mutableListOf<DocumentRef>()
        val groupKey = "folder:tree:$treeUri"

        for (doc in docs) {
            if (!isActive()) break
            when {
                isImageName(doc.name) -> Unit

                isArchiveName(doc.name) -> archives += DocumentRef(doc.uri, doc.name)

                isSupportedMediaName(doc.name) -> {
                    val images = imageCache.getOrPut(doc.parentId) {
                        docs.asSequence()
                            .filter { it.parentId == doc.parentId && isImageName(it.name) }
                            .mapNotNull { image ->
                                readImageBytes(image.uri)?.let { NamedBytes(image.name, it) }
                            }
                            .toList()
                    }
                    tracks += Track(
                        id = "tree:${doc.id}",
                        name = doc.name.substringBeforeLast('.'),
                        uri = doc.uri,
                        groupKey = groupKey,
                        groupLabel = rootLabel,
                        groupKind = GroupKind.FOLDER,
                        artBytes = chooseArt(images, doc.name.substringBeforeLast('.')),
                    )
                }
            }
        }
        return TreeImport(tracks.distinctBy { it.id }, archives)
    }

    private fun collectDocuments(treeUri: Uri, isActive: () -> Boolean): List<DocumentNode> {
        val rootId = try {
            DocumentsContract.getTreeDocumentId(treeUri)
        } catch (_: Exception) {
            return emptyList()
        }
        val result = mutableListOf<DocumentNode>()

        fun walk(parentId: String, depth: Int) {
            if (depth > MAX_TREE_DEPTH || result.size >= MAX_TREE_DOCS || !isActive()) return
            val childrenUri = DocumentsContract.buildChildDocumentsUriUsingTree(treeUri, parentId)
            try {
                resolver.query(
                    childrenUri,
                    arrayOf(
                        DocumentsContract.Document.COLUMN_DOCUMENT_ID,
                        DocumentsContract.Document.COLUMN_DISPLAY_NAME,
                        DocumentsContract.Document.COLUMN_MIME_TYPE,
                    ),
                    null,
                    null,
                    null,
                )?.use { cursor ->
                    while (cursor.moveToNext() && result.size < MAX_TREE_DOCS && isActive()) {
                        val id = cursor.string(DocumentsContract.Document.COLUMN_DOCUMENT_ID)
                            ?: continue
                        val name = cursor.string(DocumentsContract.Document.COLUMN_DISPLAY_NAME)
                            ?: id
                        val mime = cursor.string(DocumentsContract.Document.COLUMN_MIME_TYPE)
                            .orEmpty()
                        val uri = DocumentsContract.buildDocumentUriUsingTree(treeUri, id)
                        result += DocumentNode(id, name, mime, uri, parentId)
                        if (mime == DocumentsContract.Document.MIME_TYPE_DIR) {
                            walk(id, depth + 1)
                        }
                    }
                }
            } catch (_: Exception) {
                // A child directory may be inaccessible; skip it.
            }
        }

        walk(rootId, 0)
        return result
    }

    fun readImageBytes(uri: Uri): ByteArray? {
        try {
            resolver.openInputStream(uri)?.use { input ->
                return readLimited(input, MAX_IMAGE_BYTES)
            }
        } catch (_: Exception) {
            // Unreadable image is ignored.
        }
        return null
    }

    fun addArchive(uri: Uri, name: String, isActive: () -> Boolean): List<Track> {
        val cacheRoot = File(context.cacheDir, ARCHIVE_CACHE)
        cacheRoot.mkdirs()
        val extension = archiveExtension(name).ifEmpty { "bin" }
        val target = File(cacheRoot, "${shortHash("$uri|$name")}.$extension")
        try {
            resolver.openInputStream(uri)?.use { input ->
                target.outputStream().use { output -> input.copyTo(output) }
            } ?: return emptyList()
        } catch (_: Exception) {
            return emptyList()
        }
        return extractArchiveFile(target, name, 0, isActive)
    }

    private fun extractArchiveFile(
        file: File,
        label: String,
        depth: Int,
        isActive: () -> Boolean,
    ): List<Track> {
        if (depth > MAX_ARCHIVE_DEPTH || !isActive()) return emptyList()

        val extension = archiveExtension(label)
        val key = shortHash("${file.absolutePath}|${file.length()}|$label")
        val outputRoot = File(context.cacheDir, "$ARCHIVE_CACHE/$key")
        outputRoot.mkdirs()
        val groupKey = "archive:$key"
        val tracks = mutableListOf<Track>()
        val images = mutableListOf<NamedBytes>()

        fun handleEntry(name: String, input: InputStream, index: Int) {
            when {
                isImageName(name) -> {
                    readLimited(input, MAX_IMAGE_BYTES)?.let { images += NamedBytes(name, it) }
                }

                isArchiveName(name) -> {
                    val nested = uniqueFile(outputRoot, index, name)
                    input.use { source -> nested.outputStream().use { source.copyTo(it) } }
                    if (depth < MAX_ARCHIVE_DEPTH) {
                        tracks += extractArchiveFile(nested, name, depth + 1, isActive)
                    }
                }

                isSupportedMediaName(name) -> {
                    val mediaFile = uniqueFile(outputRoot, index, name)
                    input.use { source -> mediaFile.outputStream().use { source.copyTo(it) } }
                    tracks += Track(
                        id = "archive:$groupKey:$index",
                        name = name.substringBeforeLast('.'),
                        uri = Uri.fromFile(mediaFile),
                        groupKey = groupKey,
                        groupLabel = label,
                        groupKind = GroupKind.ARCHIVE,
                        sourceName = label,
                    )
                }
            }
        }

        try {
            when (extension) {
                "zip" -> ZipFile(file).use { zip ->
                    val entries = zip.entries().toList()
                    entries.forEachIndexed { index, entry ->
                        if (!isActive()) return@forEachIndexed
                        if (entry.isDirectory) return@forEachIndexed
                        zip.getInputStream(entry).use { handleEntry(entry.name, it, index) }
                    }
                }

                "rar" -> {
                    val archive = Archive(file)
                    try {
                        archive.fileHeaders.forEachIndexed { index, header ->
                            if (!isActive()) return@forEachIndexed
                            if (header.isDirectory) return@forEachIndexed
                            val input = archive.getInputStream(header) ?: return@forEachIndexed
                            handleEntry(header.fileName ?: "track_$index", input, index)
                        }
                    } finally {
                        archive.close()
                    }
                }

                "7z" -> {
                    @Suppress("DEPRECATION")
                    SevenZFile(file).use { sevenZ ->
                        var index = 0
                        var entry = sevenZ.nextEntry
                        while (entry != null && isActive()) {
                            if (!entry.isDirectory) {
                                val name = entry.name ?: "track_$index"
                                sevenZ.getInputStream(entry).use { handleEntry(name, it, index) }
                            }
                            index += 1
                            entry = sevenZ.nextEntry
                        }
                    }
                }
            }
        } catch (_: Exception) {
            // Damaged, encrypted or unsupported archives contribute no tracks.
        }

        tracks.forEach { track ->
            track.artBytes = chooseArt(images, track.name.lowercase(Locale.ROOT))
        }
        return tracks.distinctBy { it.id }
    }

    private fun readLimited(input: InputStream, limit: Int): ByteArray? {
        val output = ByteArrayOutputStream()
        val buffer = ByteArray(16 * 1024)
        var total = 0
        while (true) {
            val read = input.read(buffer)
            if (read < 0) break
            total += read
            if (total > limit) return null
            output.write(buffer, 0, read)
        }
        val data = output.toByteArray()
        return if (data.isEmpty()) null else data
    }

    private fun uniqueFile(root: File, index: Int, name: String): File {
        val clean = name.replace('\\', '/')
            .split('/')
            .filter { it.isNotBlank() && it !in setOf(".", "..") }
            .lastOrNull()
            ?: "media"
        val base = clean.substringBeforeLast('.', clean).take(48).ifEmpty { "media" }
        val extension = clean.substringAfterLast('.', "").take(8)
        val suffix = if (extension.isBlank()) "" else ".$extension"
        var candidate = File(root, "${index}_${base}$suffix")
        var counter = 1
        while (candidate.exists()) {
            candidate = File(root, "${index}_${base}_${counter}$suffix")
            counter += 1
        }
        return candidate
    }

    private fun shortHash(input: String): String {
        val digest = MessageDigest.getInstance("SHA-256").digest(input.toByteArray())
        return digest.joinToString("") { "%02x".format(it.toInt() and 0xff) }.take(16)
    }

    private fun android.database.Cursor.string(column: String): String? {
        val index = getColumnIndex(column)
        if (index < 0) return null
        return getString(index)
    }

    private data class DocumentNode(
        val id: String,
        val name: String,
        val mime: String,
        val uri: Uri,
        val parentId: String,
    )

    private companion object {
        const val ARCHIVE_CACHE = "archives"
        const val MAX_TREE_DEPTH = 12
        const val MAX_TREE_DOCS = 8000
        const val MAX_ARCHIVE_DEPTH = 2
    }
}
