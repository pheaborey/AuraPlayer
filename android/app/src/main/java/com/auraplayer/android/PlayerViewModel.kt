package com.auraplayer.android

import android.app.Application
import android.content.ComponentName
import android.content.Context
import android.content.Intent
import android.net.Uri
import android.util.Log
import androidx.core.content.ContextCompat
import androidx.lifecycle.AndroidViewModel
import androidx.lifecycle.viewModelScope
import androidx.media3.common.MediaItem
import androidx.media3.common.Player
import androidx.media3.common.util.UnstableApi
import androidx.media3.session.MediaController
import androidx.media3.session.SessionToken
import kotlinx.coroutines.Dispatchers
import kotlinx.coroutines.flow.MutableStateFlow
import kotlinx.coroutines.flow.StateFlow
import kotlinx.coroutines.flow.asStateFlow
import kotlinx.coroutines.isActive
import kotlinx.coroutines.launch
import kotlinx.coroutines.withContext

@UnstableApi
class PlayerViewModel(app: Application) : AndroidViewModel(app) {
    private val context = app.applicationContext
    private val library = MediaLibrary(context)

    private val _controller = MutableStateFlow<MediaController?>(null)
    val controller: StateFlow<MediaController?> = _controller.asStateFlow()

    private val _tracks = MutableStateFlow<List<Track>>(emptyList())
    val tracks: StateFlow<List<Track>> = _tracks.asStateFlow()

    private val _currentIndex = MutableStateFlow(-1)
    val currentIndex: StateFlow<Int> = _currentIndex.asStateFlow()

    private val _isPlaying = MutableStateFlow(false)
    val isPlaying: StateFlow<Boolean> = _isPlaying.asStateFlow()

    private val _collapsedGroups = MutableStateFlow<Set<String>>(emptySet())
    val collapsedGroups: StateFlow<Set<String>> = _collapsedGroups.asStateFlow()

    private val _status = MutableStateFlow(LibraryStatus(StatusKind.IDLE))
    val status: StateFlow<LibraryStatus> = _status.asStateFlow()

    private var hasScannedDevice = false
    private val sourcePrefs = context.getSharedPreferences("aura_sources", Context.MODE_PRIVATE)

    private val _folderSources = MutableStateFlow<List<FolderSource>>(emptyList())
    val folderSources: StateFlow<List<FolderSource>> = _folderSources.asStateFlow()

    private val playerListener = object : Player.Listener {
        override fun onIsPlayingChanged(isPlaying: Boolean) {
            _isPlaying.value = isPlaying
        }

        override fun onMediaItemTransition(mediaItem: MediaItem?, reason: Int) {
            _currentIndex.value = _controller.value?.currentMediaItemIndex ?: -1
        }

        override fun onPlaybackStateChanged(playbackState: Int) {
            _isPlaying.value = _controller.value?.isPlaying == true
        }
    }

    init {
        loadSources()
        connectController()
    }

    private fun connectController() {
        try {
            val token = SessionToken(
                context,
                ComponentName(context, PlaybackService::class.java),
            )
            val future = MediaController.Builder(context, token).buildAsync()
            future.addListener(
                {
                    try {
                        val connected = future.get()
                        connected.addListener(playerListener)
                        if (_tracks.value.isNotEmpty()) {
                            connected.setMediaItems(_tracks.value.map { MediaItem.fromUri(it.uri) })
                            connected.prepare()
                        }
                        _controller.value = connected
                    } catch (e: Exception) {
                        Log.e(TAG, "Could not connect to playback service", e)
                    }
                },
                ContextCompat.getMainExecutor(context),
            )
        } catch (e: Exception) {
            Log.e(TAG, "Could not create MediaController", e)
        }
    }

    private fun loadSources() {
        val persisted = context.contentResolver.persistedUriPermissions
            .filter { it.isReadPermission }
            .map { it.uri.toString() }
            .toSet()
        val saved = sourcePrefs.getStringSet(KEY_FOLDERS, emptySet()).orEmpty()
        val valid = saved.filter { it in persisted }.toSet()
        if (valid != saved) {
            sourcePrefs.edit().putStringSet(KEY_FOLDERS, valid).apply()
        }
        _folderSources.value = valid.mapNotNull { raw ->
            try {
                val uri = Uri.parse(raw)
                FolderSource(uri, library.displayName(uri))
            } catch (_: Exception) {
                null
            }
        }
    }

    fun scanFolderSources() {
        val sources = _folderSources.value
        if (sources.isEmpty()) return
        viewModelScope.launch(Dispatchers.IO) {
            _status.value = LibraryStatus(StatusKind.SCANNING)
            var total = 0
            for (source in sources) {
                if (!isActive) break
                total += importTree(source.uri) { isActive }
            }
            withContext(Dispatchers.Main) {
                _status.value = LibraryStatus(StatusKind.LOADED, total)
            }
        }
    }

    fun removeFolderSource(uri: Uri) {
        val remaining = sourcePrefs.getStringSet(KEY_FOLDERS, emptySet())
            .orEmpty()
            .toMutableSet()
        remaining.remove(uri.toString())
        sourcePrefs.edit().putStringSet(KEY_FOLDERS, remaining).apply()

        try {
            context.contentResolver.releasePersistableUriPermission(
                uri,
                Intent.FLAG_GRANT_READ_URI_PERMISSION,
            )
        } catch (_: Exception) {
            // Permission may already have been released by the system.
        }

        _folderSources.value = _folderSources.value.filterNot {
            it.uri.toString() == uri.toString()
        }
        removeTracks { it.groupKey == "folder:tree:$uri" }
    }

    fun removeAllFolderSources() {
        _folderSources.value.forEach { removeFolderSource(it.uri) }
    }

    fun removeGroup(key: String) {
        if (key.startsWith(FOLDER_TREE_PREFIX)) {
            val raw = key.removePrefix(FOLDER_TREE_PREFIX)
            try {
                removeFolderSource(Uri.parse(raw))
            } catch (_: Exception) {
                removeTracks { it.groupKey == key }
            }
            return
        }
        removeTracks { it.groupKey == key }
    }

    private suspend fun importTree(treeUri: Uri, isActive: () -> Boolean): Int {
        val imported = library.readTree(treeUri, isActive)
        withContext(Dispatchers.Main) { publish(imported.tracks, autoPlay = false) }
        var total = imported.tracks.size
        for (archive in imported.archives) {
            if (!isActive()) break
            val found = library.addArchive(archive.uri, archive.name, isActive)
            withContext(Dispatchers.Main) { publish(found, autoPlay = false) }
            total += found.size
        }
        return total
    }

    private fun removeTracks(predicate: (Track) -> Boolean) {
        val remaining = _tracks.value.filterNot(predicate)
        if (remaining.size == _tracks.value.size) return
        _tracks.value = remaining
        val activeKeys = remaining.map { it.groupKey }.toSet()
        _collapsedGroups.value = _collapsedGroups.value.filter { it in activeKeys }.toSet()
        _controller.value?.let { player ->
            player.setMediaItems(remaining.map { MediaItem.fromUri(it.uri) })
            player.prepare()
        }
    }

    fun scanDeviceMedia(force: Boolean = false) {
        if (hasScannedDevice && !force) return
        hasScannedDevice = true
        viewModelScope.launch(Dispatchers.IO) {
            _status.value = LibraryStatus(StatusKind.SCANNING)
            try {
                val found = library.scanDeviceMedia { isActive }
                withContext(Dispatchers.Main) {
                    publish(found, autoPlay = false)
                    _status.value = LibraryStatus(StatusKind.LOADED, found.size)
                }
            } catch (e: Exception) {
                _status.value = LibraryStatus(StatusKind.ERROR, detail = e.message.orEmpty())
            }
        }
    }

    fun addTree(treeUri: Uri) {
        try {
            context.contentResolver.takePersistableUriPermission(
                treeUri,
                Intent.FLAG_GRANT_READ_URI_PERMISSION,
            )
        } catch (_: Exception) {
            // Some providers do not allow persisted access for this tree.
        }

        val saved = sourcePrefs.getStringSet(KEY_FOLDERS, emptySet()).orEmpty().toMutableSet()
        saved.add(treeUri.toString())
        sourcePrefs.edit().putStringSet(KEY_FOLDERS, saved).apply()

        val label = library.displayName(treeUri)
        if (_folderSources.value.none { it.uri.toString() == treeUri.toString() }) {
            _folderSources.value = _folderSources.value + FolderSource(treeUri, label)
        }

        viewModelScope.launch(Dispatchers.IO) {
            _status.value = LibraryStatus(StatusKind.SCANNING)
            try {
                val total = importTree(treeUri) { isActive }
                withContext(Dispatchers.Main) {
                    _status.value = LibraryStatus(StatusKind.LOADED, total)
                }
            } catch (e: Exception) {
                _status.value = LibraryStatus(StatusKind.ERROR, detail = e.message.orEmpty())
            }
        }
    }

    fun addArchiveUris(uris: List<Uri>) {
        if (uris.isEmpty()) return
        viewModelScope.launch(Dispatchers.IO) {
            _status.value = LibraryStatus(StatusKind.SCANNING)
            var total = 0
            for (uri in uris) {
                if (!isActive) break
                val name = library.displayName(uri)
                val found = library.addArchive(uri, name) { isActive }
                withContext(Dispatchers.Main) { publish(found, autoPlay = false) }
                total += found.size
            }
            _status.value = LibraryStatus(StatusKind.LOADED, total)
        }
    }

    fun addUris(uris: List<Uri>) {
        if (uris.isEmpty()) return
        val found = uris.mapNotNull { uri ->
            val name = library.displayName(uri)
            if (!isSupportedMediaName(name)) return@mapNotNull null
            Track(
                id = "file:$uri",
                name = name.substringBeforeLast('.'),
                uri = uri,
                groupKey = "loose",
                groupLabel = "Loose files",
                groupKind = GroupKind.LOOSE,
            )
        }
        publish(found, autoPlay = true)
    }

    fun playAt(index: Int) {
        val player = _controller.value ?: return
        player.seekToDefaultPosition(index)
        player.prepare()
        player.play()
    }

    fun togglePlay() {
        val player = _controller.value ?: return
        if (player.isPlaying) {
            player.pause()
        } else if (player.mediaItemCount > 0) {
            player.play()
        }
    }

    fun next() {
        _controller.value?.seekToNextMediaItem()
    }

    fun previous() {
        _controller.value?.seekToPreviousMediaItem()
    }

    fun seekTo(positionMs: Long) {
        _controller.value?.seekTo(positionMs)
    }

    fun toggleGroup(key: String) {
        _collapsedGroups.value = if (key in _collapsedGroups.value) {
            _collapsedGroups.value - key
        } else {
            _collapsedGroups.value + key
        }
    }

    fun setAllGroupsCollapsed(collapsed: Boolean, keys: Collection<String>) {
        _collapsedGroups.value = if (collapsed) keys.toSet() else emptySet()
    }

    private fun publish(newTracks: List<Track>, autoPlay: Boolean) {
        val existingIds = _tracks.value.map { it.id }.toSet()
        val fresh = newTracks.filterNot { it.id in existingIds }
        if (fresh.isEmpty()) return

        val updated = _tracks.value + fresh
        _tracks.value = updated

        _controller.value?.let { player ->
            if (player.mediaItemCount == 0) {
                player.setMediaItems(updated.map { MediaItem.fromUri(it.uri) })
                player.prepare()
                if (autoPlay) player.play()
            } else {
                val firstNew = updated.size - fresh.size
                player.addMediaItems(fresh.map { MediaItem.fromUri(it.uri) })
                if (autoPlay) {
                    player.seekToDefaultPosition(firstNew)
                    player.play()
                }
            }
        }
    }

    override fun onCleared() {
        _controller.value?.removeListener(playerListener)
        _controller.value?.release()
        _controller.value = null
        super.onCleared()
    }

    private companion object {
        const val TAG = "AuraPlayer"
        const val KEY_FOLDERS = "folders"
        const val FOLDER_TREE_PREFIX = "folder:tree:"
    }
}
