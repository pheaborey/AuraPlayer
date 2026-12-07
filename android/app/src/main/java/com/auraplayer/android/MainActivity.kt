package com.auraplayer.android

import android.Manifest
import android.content.Intent
import android.graphics.BitmapFactory
import android.net.Uri
import android.os.Build
import android.os.Bundle
import androidx.activity.ComponentActivity
import androidx.activity.compose.rememberLauncherForActivityResult
import androidx.activity.compose.setContent
import androidx.activity.result.contract.ActivityResultContracts
import androidx.compose.foundation.Image
import androidx.compose.foundation.background
import androidx.compose.foundation.clickable
import androidx.compose.foundation.layout.Arrangement
import androidx.compose.foundation.layout.Box
import androidx.compose.foundation.layout.BoxWithConstraints
import androidx.compose.foundation.layout.Column
import androidx.compose.foundation.layout.ColumnScope
import androidx.compose.foundation.layout.PaddingValues
import androidx.compose.foundation.layout.Row
import androidx.compose.foundation.layout.RowScope
import androidx.compose.foundation.layout.Spacer
import androidx.compose.foundation.layout.fillMaxSize
import androidx.compose.foundation.layout.fillMaxWidth
import androidx.compose.foundation.layout.height
import androidx.compose.foundation.layout.heightIn
import androidx.compose.foundation.layout.padding
import androidx.compose.foundation.layout.size
import androidx.compose.foundation.layout.statusBarsPadding
import androidx.compose.foundation.layout.width
import androidx.compose.foundation.lazy.LazyColumn
import androidx.compose.foundation.lazy.items
import androidx.compose.foundation.shape.CircleShape
import androidx.compose.foundation.shape.RoundedCornerShape
import androidx.compose.material.icons.Icons
import androidx.compose.material.icons.automirrored.filled.QueueMusic
import androidx.compose.material.icons.filled.Add
import androidx.compose.material.icons.filled.Delete
import androidx.compose.material.icons.automirrored.filled.KeyboardArrowRight
import androidx.compose.material.icons.filled.Folder
import androidx.compose.material.icons.filled.KeyboardArrowDown
import androidx.compose.material.icons.filled.Pause
import androidx.compose.material.icons.filled.PlayArrow
import androidx.compose.material.icons.filled.Search
import androidx.compose.material.icons.filled.SkipNext
import androidx.compose.material.icons.filled.SkipPrevious
import androidx.compose.material3.Button
import androidx.compose.material3.ButtonDefaults
import androidx.compose.material3.Card
import androidx.compose.material3.AlertDialog
import androidx.compose.material3.CardDefaults
import androidx.compose.material3.FilledTonalButton
import androidx.compose.material3.Icon
import androidx.compose.material3.IconButton
import androidx.compose.material3.MaterialTheme
import androidx.compose.material3.Slider
import androidx.compose.material3.Text
import androidx.compose.material3.TextButton
import androidx.compose.runtime.Composable
import androidx.compose.runtime.LaunchedEffect
import androidx.compose.runtime.collectAsState
import androidx.compose.runtime.getValue
import androidx.compose.runtime.mutableStateOf
import androidx.compose.runtime.remember
import androidx.compose.runtime.saveable.rememberSaveable
import androidx.compose.runtime.setValue
import androidx.compose.ui.Alignment
import androidx.compose.ui.Modifier
import androidx.compose.ui.draw.clip
import androidx.compose.ui.graphics.Brush
import androidx.compose.ui.graphics.Color
import androidx.compose.ui.graphics.asImageBitmap
import androidx.compose.ui.graphics.vector.ImageVector
import androidx.compose.ui.layout.ContentScale
import androidx.compose.ui.res.painterResource
import androidx.compose.ui.text.font.FontWeight
import androidx.compose.ui.text.style.TextOverflow
import androidx.compose.ui.unit.Dp
import androidx.compose.ui.unit.dp
import androidx.compose.ui.unit.sp
import androidx.lifecycle.viewmodel.compose.viewModel
import kotlinx.coroutines.delay

class MainActivity : ComponentActivity() {
    override fun onCreate(savedInstanceState: Bundle?) {
        super.onCreate(savedInstanceState)

        if (getSharedPreferences(CRASH_PREFS, MODE_PRIVATE)
                .getString(KEY_REPORT, null) != null
        ) {
            startActivity(Intent(this, CrashActivity::class.java))
            finish()
            return
        }

        val preferences = getSharedPreferences("aura", MODE_PRIVATE)

        setContent {
            val viewModel: PlayerViewModel = viewModel()
            var language by rememberSaveable {
                mutableStateOf(
                    if (preferences.getString("language", "en") == "km") Language.KM
                    else Language.EN,
                )
            }
            LaunchedEffect(language) {
                preferences.edit().putString("language", language.code).apply()
            }

            val labels = strings(language)
            AuraTheme {
                val permissions = rememberLauncherForActivityResult(
                    ActivityResultContracts.RequestMultiplePermissions(),
                ) { results ->
                    val mediaGranted = results
                        .filterKeys { it != Manifest.permission.POST_NOTIFICATIONS }
                        .values
                        .any { it }
                    if (mediaGranted) {
                        viewModel.scanFolderSources()
                    }
                }
                val pickFiles = rememberLauncherForActivityResult(
                    ActivityResultContracts.OpenMultipleDocuments(),
                ) { uris -> viewModel.addUris(uris) }
                val pickFolder = rememberLauncherForActivityResult(
                    ActivityResultContracts.OpenDocumentTree(),
                ) { uri ->
                    if (uri != null) viewModel.addTree(uri)
                }
                val pickArchives = rememberLauncherForActivityResult(
                    ActivityResultContracts.OpenMultipleDocuments(),
                ) { uris -> viewModel.addArchiveUris(uris) }

                LaunchedEffect(Unit) {
                    permissions.launch(requiredPermissions())
                }

                PlayerScreen(
                    viewModel = viewModel,
                    labels = labels,
                    language = language,
                    onToggleLanguage = {
                        language = if (language == Language.EN) Language.KM else Language.EN
                    },
                    onPickMedia = { pickFiles.launch(arrayOf("audio/*", "video/*")) },
                    onScanDevice = { viewModel.scanDeviceMedia(force = true) },
                    onScanFolders = { viewModel.scanFolderSources() },
                    onAddFolder = { pickFolder.launch(null) },
                    onRemoveSource = { viewModel.removeFolderSource(it) },
                    onRemoveAllSources = { viewModel.removeAllFolderSources() },
                    onRemoveGroup = { viewModel.removeGroup(it) },
                    onAddArchive = { pickArchives.launch(arrayOf("*/*")) },
                )
            }
        }
    }
}

private fun requiredPermissions(): Array<String> {
    val result = mutableListOf<String>()
    if (Build.VERSION.SDK_INT >= 33) {
        result += Manifest.permission.READ_MEDIA_AUDIO
        result += Manifest.permission.READ_MEDIA_VIDEO
    } else {
        result += Manifest.permission.READ_EXTERNAL_STORAGE
    }
    result += Manifest.permission.POST_NOTIFICATIONS
    return result.toTypedArray()
}

@Composable
private fun PlayerScreen(
    viewModel: PlayerViewModel,
    labels: UiStrings,
    language: Language,
    onToggleLanguage: () -> Unit,
    onPickMedia: () -> Unit,
    onScanDevice: () -> Unit,
    onScanFolders: () -> Unit,
    onAddFolder: () -> Unit,
    onRemoveSource: (Uri) -> Unit,
    onRemoveAllSources: () -> Unit,
    onRemoveGroup: (String) -> Unit,
    onAddArchive: () -> Unit,
) {
    val controller by viewModel.controller.collectAsState()
    val tracks by viewModel.tracks.collectAsState()
    val currentIndex by viewModel.currentIndex.collectAsState()
    val isPlaying by viewModel.isPlaying.collectAsState()
    val collapsed by viewModel.collapsedGroups.collectAsState()
    val status by viewModel.status.collectAsState()
    val folderSources by viewModel.folderSources.collectAsState()
    var showSources by remember { mutableStateOf(false) }

    val groups = remember(tracks) { groupTracks(tracks) }
    val onPlayTrack: (Track) -> Unit = { track ->
        val index = tracks.indexOf(track)
        if (index >= 0) viewModel.playAt(index)
    }

    var position by remember { mutableStateOf(0L) }
    var duration by remember { mutableStateOf(0L) }
    LaunchedEffect(controller) {
        while (true) {
            position = controller?.currentPosition ?: 0L
            duration = controller?.duration?.takeIf { it > 0 } ?: 0L
            delay(250L)
        }
    }

    val currentTrack = tracks.getOrNull(currentIndex)

    BoxWithConstraints(
        modifier = Modifier
            .fillMaxSize()
            .background(
                Brush.verticalGradient(
                    listOf(Color(0xFF070B14), Color(0xFF0B1730), Color(0xFF07101F)),
                ),
            ),
    ) {
        val compact = maxHeight < 760.dp
        val veryCompact = maxHeight < 680.dp
        val outerPadding = if (compact) 12.dp else 20.dp
        val gap = if (compact) 8.dp else 12.dp
        val playerHeight = if (veryCompact) 104.dp else if (compact) 116.dp else 136.dp

        Column(
            modifier = Modifier
                .fillMaxSize()
                .statusBarsPadding()
                .padding(outerPadding),
        ) {
            Row(
                modifier = Modifier.fillMaxWidth(),
                verticalAlignment = Alignment.CenterVertically,
            ) {
                Column(modifier = Modifier.weight(1f)) {
                    Text(
                        text = labels.appName,
                        style = if (compact) {
                            MaterialTheme.typography.titleLarge
                        } else {
                            MaterialTheme.typography.headlineMedium
                        },
                        color = Color.White,
                    )
                    if (!compact) {
                        Text(
                            text = labels.subtitle,
                            style = MaterialTheme.typography.bodyMedium,
                            color = MaterialTheme.colorScheme.onSurfaceVariant,
                        )
                    }
                }
                IconButton(
                    onClick = { showSources = true },
                    modifier = Modifier.size(40.dp),
                ) {
                    Icon(
                        imageVector = Icons.Filled.Folder,
                        contentDescription = labels.sources,
                        tint = Color(0xFF6FB6FF),
                    )
                }
                Spacer(modifier = Modifier.width(4.dp))
                Button(
                    onClick = onToggleLanguage,
                    shape = RoundedCornerShape(16.dp),
                    colors = ButtonDefaults.buttonColors(
                        containerColor = Color(0xFF1B2740),
                    ),
                ) {
                    Text(text = language.flag, fontSize = 18.sp)
                    Spacer(modifier = Modifier.width(8.dp))
                    Text(text = language.label)
                }
            }

            Spacer(modifier = Modifier.height(gap))
            PlayerCard(
                track = currentTrack,
                viewModel = viewModel,
                labels = labels,
                isPlaying = isPlaying,
                position = position,
                duration = duration,
                height = playerHeight,
                compact = compact,
            )

            if (status.kind != StatusKind.IDLE) {
                Spacer(modifier = Modifier.height(if (compact) 4.dp else 8.dp))
                val message = when (status.kind) {
                    StatusKind.SCANNING -> labels.scanning
                    StatusKind.LOADED -> labels.loadedFormat.format(status.count)
                    StatusKind.ERROR -> labels.errorPrefix.format(status.detail)
                    StatusKind.IDLE -> ""
                }
                Text(
                    text = message,
                    fontSize = if (compact) 10.sp else 12.sp,
                    color = if (status.kind == StatusKind.ERROR) {
                        Color(0xFFFF6B6B)
                    } else {
                        Color(0xFFAAB9D6)
                    },
                    maxLines = 1,
                    overflow = TextOverflow.Ellipsis,
                )
            }

            Spacer(modifier = Modifier.height(gap))
            QueueCard(
                tracks = tracks,
                groups = groups,
                collapsed = collapsed,
                labels = labels,
                onToggleGroup = viewModel::toggleGroup,
                onPlayTrack = onPlayTrack,
                onCollapseAll = { value, keys ->
                    viewModel.setAllGroupsCollapsed(value, keys)
                },
                onRemoveGroup = onRemoveGroup,
                compact = compact,
            )

            Spacer(modifier = Modifier.height(gap))
            Row(
                modifier = Modifier.fillMaxWidth(),
                horizontalArrangement = Arrangement.spacedBy(8.dp),
            ) {
                ActionButton(
                    icon = Icons.Filled.Search,
                    label = labels.scanAllDevice,
                    onClick = onScanDevice,
                    containerColor = Color(0xFF1B2740),
                )
                ActionButton(
                    icon = Icons.Filled.Folder,
                    label = labels.addArchive,
                    onClick = onAddArchive,
                    containerColor = Color(0xFF1B2740),
                )
                ActionButton(
                    icon = Icons.Filled.Add,
                    label = labels.addMedia,
                    onClick = onPickMedia,
                    containerColor = Color(0xFFD32B2F),
                )
            }
        }

        if (showSources) {
            AlertDialog(
                onDismissRequest = { showSources = false },
                title = { Text(text = labels.sources, color = Color.White) },
                text = {
                    SourcesPanel(
                        sources = folderSources,
                        labels = labels,
                        onAddFolder = {
                            showSources = false
                            onAddFolder()
                        },
                        onScanFolders = {
                            showSources = false
                            onScanFolders()
                        },
                        onRemoveSource = onRemoveSource,
                        onRemoveAll = onRemoveAllSources,
                    )
                },
                confirmButton = {
                    TextButton(onClick = { showSources = false }) {
                        Text(text = labels.continueLabel)
                    }
                },
            )
        }
    }
}

@Composable
private fun RowScope.ActionButton(
    icon: ImageVector,
    label: String,
    onClick: () -> Unit,
    containerColor: Color,
) {
    Button(
        onClick = onClick,
        modifier = Modifier.weight(1f),
        shape = RoundedCornerShape(12.dp),
        colors = ButtonDefaults.buttonColors(containerColor = containerColor),
        contentPadding = PaddingValues(horizontal = 4.dp, vertical = 6.dp),
    ) {
        Icon(
            imageVector = icon,
            contentDescription = null,
            modifier = Modifier.size(16.dp),
        )
        Spacer(modifier = Modifier.width(4.dp))
        Text(
            text = label,
            fontSize = 10.sp,
            maxLines = 1,
            overflow = TextOverflow.Ellipsis,
        )
    }
}

@Composable
private fun PlayerCard(
    track: Track?,
    viewModel: PlayerViewModel,
    labels: UiStrings,
    isPlaying: Boolean,
    position: Long,
    duration: Long,
    height: Dp,
    compact: Boolean,
) {
    val artSize = if (compact) 58.dp else 72.dp
    val playSize = if (compact) 34.dp else 40.dp
    val smallIcon = if (compact) 16.dp else 20.dp
    Card(
        modifier = Modifier
            .fillMaxWidth()
            .height(height),
        shape = RoundedCornerShape(if (compact) 20.dp else 24.dp),
        colors = CardDefaults.cardColors(containerColor = Color(0xFF111A2C)),
    ) {
        Box(
            modifier = Modifier
                .fillMaxSize()
                .background(
                    Brush.linearGradient(
                        listOf(Color(0xFF123A78), Color(0xFF7A1F2B)),
                    ),
                ),
        ) {
            Row(
                modifier = Modifier
                    .fillMaxSize()
                    .padding(horizontal = if (compact) 12.dp else 16.dp, vertical = 8.dp),
                verticalAlignment = Alignment.CenterVertically,
            ) {
                val art = track?.artBytes
                val bitmap = remember(art) {
                    if (art == null) {
                        null
                    } else {
                        BitmapFactory.decodeByteArray(
                            art,
                            0,
                            art.size,
                            BitmapFactory.Options().apply { inSampleSize = 2 },
                        )
                    }
                }
                if (bitmap != null) {
                    Image(
                        bitmap = bitmap.asImageBitmap(),
                        contentDescription = null,
                        modifier = Modifier
                            .size(artSize)
                            .clip(CircleShape),
                        contentScale = ContentScale.Crop,
                    )
                } else {
                    Image(
                        painter = painterResource(R.drawable.ic_launcher_hero),
                        contentDescription = null,
                        modifier = Modifier
                            .size(artSize)
                            .clip(CircleShape),
                        contentScale = ContentScale.Crop,
                    )
                }
                Spacer(modifier = Modifier.width(if (compact) 8.dp else 12.dp))
                Column(modifier = Modifier.weight(1f)) {
                    Text(
                        text = labels.nowPlaying,
                        fontSize = if (compact) 9.sp else 10.sp,
                        fontWeight = FontWeight.Bold,
                        color = Color(0xFFD7E6FF),
                    )
                    Text(
                        text = track?.name ?: labels.nothingPlaying,
                        color = Color.White,
                        fontSize = if (compact) 14.sp else 16.sp,
                        fontWeight = FontWeight.Bold,
                        maxLines = 1,
                        overflow = TextOverflow.Ellipsis,
                    )
                    if (track?.sourceName != null) {
                        Text(
                            text = track.sourceName.orEmpty(),
                            color = Color(0xFFD7E6FF),
                            fontSize = 9.sp,
                            maxLines = 1,
                            overflow = TextOverflow.Ellipsis,
                        )
                    }
                    Row(
                        modifier = Modifier.fillMaxWidth(),
                        verticalAlignment = Alignment.CenterVertically,
                    ) {
                        IconButton(
                            onClick = { viewModel.previous() },
                            modifier = Modifier.size(if (compact) 28.dp else 32.dp),
                        ) {
                            Icon(
                                Icons.Filled.SkipPrevious,
                                contentDescription = "Previous",
                                modifier = Modifier.size(smallIcon),
                            )
                        }
                        Spacer(modifier = Modifier.width(2.dp))
                        FilledTonalButton(
                            onClick = { viewModel.togglePlay() },
                            modifier = Modifier.size(playSize),
                            shape = CircleShape,
                            contentPadding = PaddingValues(0.dp),
                        ) {
                            Icon(
                                imageVector = if (isPlaying) {
                                    Icons.Filled.Pause
                                } else {
                                    Icons.Filled.PlayArrow
                                },
                                contentDescription = if (isPlaying) labels.pause else labels.play,
                                modifier = Modifier.size(if (compact) 18.dp else 22.dp),
                            )
                        }
                        Spacer(modifier = Modifier.width(2.dp))
                        IconButton(
                            onClick = { viewModel.next() },
                            modifier = Modifier.size(if (compact) 28.dp else 32.dp),
                        ) {
                            Icon(
                                Icons.Filled.SkipNext,
                                contentDescription = "Next",
                                modifier = Modifier.size(smallIcon),
                            )
                        }
                        Spacer(modifier = Modifier.weight(1f))
                        Text(
                            text = "${formatTime(position)} / ${formatTime(duration)}",
                            color = Color(0xFFD7E6FF),
                            fontSize = 9.sp,
                            maxLines = 1,
                            overflow = TextOverflow.Ellipsis,
                        )
                    }
                    Slider(
                        value = if (duration > 0) {
                            position.coerceAtMost(duration).toFloat()
                        } else {
                            0f
                        },
                        onValueChange = { viewModel.seekTo(it.toLong()) },
                        valueRange = 0f..duration.coerceAtLeast(1).toFloat(),
                        enabled = duration > 0,
                        modifier = Modifier.height(if (compact) 20.dp else 28.dp),
                    )
                }
            }
        }
    }
}

@Composable
private fun SourcesPanel(
    sources: List<FolderSource>,
    labels: UiStrings,
    onAddFolder: () -> Unit,
    onScanFolders: () -> Unit,
    onRemoveSource: (Uri) -> Unit,
    onRemoveAll: () -> Unit,
) {
    Column {
        Row(
            modifier = Modifier.fillMaxWidth(),
            horizontalArrangement = Arrangement.spacedBy(4.dp),
            verticalAlignment = Alignment.CenterVertically,
        ) {
            TextButton(onClick = onAddFolder, modifier = Modifier.weight(1f)) {
                Text(
                    text = labels.addFolder,
                    fontSize = 10.sp,
                    maxLines = 1,
                    overflow = TextOverflow.Ellipsis,
                )
            }
            TextButton(onClick = onScanFolders, modifier = Modifier.weight(1f)) {
                Text(
                    text = labels.scanFolders,
                    fontSize = 10.sp,
                    maxLines = 1,
                    overflow = TextOverflow.Ellipsis,
                )
            }
            if (sources.isNotEmpty()) {
                TextButton(onClick = onRemoveAll, modifier = Modifier.weight(1f)) {
                    Text(
                        text = labels.removeAll,
                        fontSize = 10.sp,
                        maxLines = 1,
                        overflow = TextOverflow.Ellipsis,
                    )
                }
            }
        }
        if (sources.isEmpty()) {
            Text(
                text = labels.noFolders,
                color = MaterialTheme.colorScheme.onSurfaceVariant,
                fontSize = 12.sp,
                modifier = Modifier.padding(vertical = 12.dp),
            )
        } else {
            LazyColumn(modifier = Modifier.fillMaxWidth().heightIn(max = 260.dp)) {
                items(
                    items = sources,
                    key = { source -> source.uri.toString() },
                ) { source ->
                    Row(
                        modifier = Modifier
                            .fillMaxWidth()
                            .padding(vertical = 4.dp),
                        verticalAlignment = Alignment.CenterVertically,
                    ) {
                        Text(
                            text = source.label,
                            color = Color(0xFFD7E6FF),
                            fontSize = 12.sp,
                            maxLines = 1,
                            overflow = TextOverflow.Ellipsis,
                            modifier = Modifier.weight(1f),
                        )
                        IconButton(
                            onClick = { onRemoveSource(source.uri) },
                            modifier = Modifier.size(32.dp),
                        ) {
                            Icon(
                                Icons.Filled.Delete,
                                contentDescription = labels.remove,
                                tint = Color(0xFFFF6B6B),
                                modifier = Modifier.size(16.dp),
                            )
                        }
                    }
                }
            }
        }
    }
}

@Composable
private fun ColumnScope.QueueCard(
    tracks: List<Track>,
    groups: List<TrackGroup>,
    collapsed: Set<String>,
    labels: UiStrings,
    onToggleGroup: (String) -> Unit,
    onPlayTrack: (Track) -> Unit,
    onCollapseAll: (Boolean, Collection<String>) -> Unit,
    onRemoveGroup: (String) -> Unit,
    compact: Boolean,
) {
    Card(
        modifier = Modifier
            .fillMaxWidth()
            .weight(1f),
        shape = RoundedCornerShape(20.dp),
        colors = CardDefaults.cardColors(containerColor = Color(0x99111A2C)),
    ) {
        Column(
            modifier = Modifier
                .fillMaxSize()
                .padding(if (compact) 10.dp else 14.dp),
        ) {
            Row(verticalAlignment = Alignment.CenterVertically) {
                Icon(
                    Icons.AutoMirrored.Filled.QueueMusic,
                    contentDescription = null,
                    tint = Color(0xFF6FB6FF),
                )
                Spacer(modifier = Modifier.width(8.dp))
                Text(
                    text = labels.queue,
                    style = if (compact) {
                        MaterialTheme.typography.titleMedium
                    } else {
                        MaterialTheme.typography.titleLarge
                    },
                    color = Color.White,
                )
                Spacer(modifier = Modifier.weight(1f))
                val allCollapsed = groups.isNotEmpty() && groups.all { it.key in collapsed }
                TextButton(
                    onClick = { onCollapseAll(!allCollapsed, groups.map { it.key }) },
                ) {
                    Text(
                        text = if (allCollapsed) labels.expandAll else labels.collapseAll,
                        fontSize = 11.sp,
                    )
                }
            }
            Spacer(modifier = Modifier.height(6.dp))

            if (groups.isEmpty()) {
                Box(modifier = Modifier.fillMaxSize(), contentAlignment = Alignment.Center) {
                    Text(
                        text = labels.emptyQueue,
                        color = MaterialTheme.colorScheme.onSurfaceVariant,
                        fontSize = 12.sp,
                    )
                }
            } else {
                LazyColumn(modifier = Modifier.fillMaxSize()) {
                    for (group in groups) {
                        item(key = "header:${group.key}") {
                            GroupHeader(
                                group = group,
                                collapsed = group.key in collapsed,
                                labels = labels,
                                onToggle = { onToggleGroup(group.key) },
                                onPlay = { group.tracks.firstOrNull()?.let(onPlayTrack) },
                                onRemove = { onRemoveGroup(group.key) },
                                compact = compact,
                            )
                        }
                        if (group.key !in collapsed) {
                            items(
                                items = group.tracks,
                                key = { track -> "track:${track.id}" },
                            ) { track ->
                                TrackRow(
                                    track = track,
                                    index = tracks.indexOf(track) + 1,
                                    labels = labels,
                                    onClick = { onPlayTrack(track) },
                                )
                            }
                        }
                    }
                }
            }
        }
    }
}

@Composable
private fun GroupHeader(
    group: TrackGroup,
    collapsed: Boolean,
    labels: UiStrings,
    onToggle: () -> Unit,
    onPlay: () -> Unit,
    onRemove: () -> Unit,
    compact: Boolean,
) {
    val actionSize = if (compact) 28.dp else 32.dp
    Row(
        modifier = Modifier
            .fillMaxWidth()
            .padding(vertical = if (compact) 4.dp else 8.dp),
        verticalAlignment = Alignment.CenterVertically,
    ) {
        IconButton(
            onClick = onToggle,
            modifier = Modifier.size(actionSize),
        ) {
            Icon(
                imageVector = if (collapsed) {
                    Icons.AutoMirrored.Filled.KeyboardArrowRight
                } else {
                    Icons.Filled.KeyboardArrowDown
                },
                contentDescription = null,
                tint = Color(0xFF6FB6FF),
            )
        }
        Column(
            modifier = Modifier
                .weight(1f)
                .clickable(onClick = onToggle),
        ) {
            Text(
                text = if (group.kind == GroupKind.LOOSE) labels.looseGroup else group.label,
                color = Color.White,
                fontSize = if (compact) 12.sp else 14.sp,
                fontWeight = FontWeight.Bold,
                maxLines = 1,
                overflow = TextOverflow.Ellipsis,
            )
            val kind = when (group.kind) {
                GroupKind.FOLDER -> labels.folderGroup
                GroupKind.ARCHIVE -> labels.archiveGroup
                GroupKind.LOOSE -> labels.looseGroup
            }
            Text(
                text = "$kind · ${group.tracks.size} ${labels.tracksSuffix}",
                color = Color(0xFFAAB9D6),
                fontSize = 11.sp,
            )
        }
        IconButton(
            onClick = onPlay,
            modifier = Modifier.size(actionSize),
        ) {
            Icon(
                Icons.Filled.PlayArrow,
                contentDescription = labels.playGroup,
                tint = Color(0xFF6FB6FF),
                modifier = Modifier.size(if (compact) 18.dp else 24.dp),
            )
        }
        IconButton(
            onClick = onRemove,
            modifier = Modifier.size(actionSize),
        ) {
            Icon(
                Icons.Filled.Delete,
                contentDescription = labels.remove,
                tint = Color(0xFFFF6B6B),
                modifier = Modifier.size(if (compact) 18.dp else 24.dp),
            )
        }
    }
}

@Composable
private fun TrackRow(
    track: Track,
    index: Int,
    labels: UiStrings,
    onClick: () -> Unit,
) {
    Row(
        modifier = Modifier
            .fillMaxWidth()
            .clickable(onClick = onClick)
            .background(Color(0x22FFFFFF), RoundedCornerShape(10.dp))
            .padding(horizontal = 10.dp, vertical = 8.dp),
        verticalAlignment = Alignment.CenterVertically,
    ) {
        Text(
            text = "$index.",
            color = Color(0xFF6FB6FF),
            fontSize = 11.sp,
        )
        Spacer(modifier = Modifier.width(8.dp))
        Column(modifier = Modifier.weight(1f)) {
            Text(
                text = track.name,
                color = Color.White,
                fontSize = 13.sp,
                maxLines = 1,
                overflow = TextOverflow.Ellipsis,
            )
            if (track.sourceName != null) {
                Text(
                    text = track.sourceName.orEmpty(),
                    color = Color(0xFFAAB9D6),
                    fontSize = 10.sp,
                    maxLines = 1,
                    overflow = TextOverflow.Ellipsis,
                )
            }
        }
    }
}

private fun formatTime(milliseconds: Long): String {
    val seconds = milliseconds / 1000
    return "%d:%02d".format(seconds / 60, seconds % 60)
}
