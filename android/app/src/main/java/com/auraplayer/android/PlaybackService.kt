package com.auraplayer.android

import android.util.Log
import androidx.media3.common.util.UnstableApi
import androidx.media3.exoplayer.ExoPlayer
import androidx.media3.session.MediaSession
import androidx.media3.session.MediaSessionService

@UnstableApi
class PlaybackService : MediaSessionService() {
    private var player: ExoPlayer? = null
    private var session: MediaSession? = null

    override fun onCreate() {
        super.onCreate()
        try {
            player = ExoPlayer.Builder(this).build()
            session = MediaSession.Builder(this, player!!).build()
        } catch (e: Exception) {
            Log.e(TAG, "Could not start playback service", e)
            stopSelf()
        }
    }

    override fun onGetSession(controllerInfo: MediaSession.ControllerInfo): MediaSession? = session

    override fun onDestroy() {
        try {
            session?.release()
            player?.release()
        } catch (e: Exception) {
            Log.w(TAG, "Error while releasing playback service", e)
        }
        session = null
        player = null
        super.onDestroy()
    }

    private companion object {
        const val TAG = "AuraPlayback"
    }
}
