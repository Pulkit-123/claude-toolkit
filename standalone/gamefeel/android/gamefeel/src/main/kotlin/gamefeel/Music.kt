package gamefeel

import android.app.Activity
import android.app.Application
import android.content.BroadcastReceiver
import android.content.Context
import android.content.Intent
import android.content.IntentFilter
import android.media.AudioAttributes
import android.media.AudioManager
import android.media.AudioPlaybackConfiguration
import android.media.MediaPlayer
import android.os.Bundle
import android.os.Handler
import android.os.Looper

/**
 * The background loop. All state lives on the main thread. No audio focus is ever requested, so another
 * app's music is never paused or ducked; instead the loop gives way to it.
 */
internal class Music(
    private val app: Application,
    private val audio: AudioManager,
    private val output: () -> Output,
) : Application.ActivityLifecycleCallbacks {
    private val main = Handler(Looper.getMainLooper())
    private val wanted = mutableSetOf<Activity>()
    private val inFront = mutableSetOf<Activity>()
    private var player: MediaPlayer? = null
    private var released = false

    // USAGE_GAME, so our own loop and effects are never mistaken for someone else's media.
    private val attributes = AudioAttributes.Builder()
        .setUsage(AudioAttributes.USAGE_GAME)
        .setContentType(AudioAttributes.CONTENT_TYPE_MUSIC)
        .build()

    private val ringerChanged = object : BroadcastReceiver() {
        override fun onReceive(context: Context, intent: Intent) = update()
    }
    private val playbackChanged = object : AudioManager.AudioPlaybackCallback() {
        override fun onPlaybackConfigChanged(configs: MutableList<AudioPlaybackConfiguration>) = update()
    }

    init {
        app.registerActivityLifecycleCallbacks(this)
        app.registerReceiver(ringerChanged, IntentFilter(AudioManager.RINGER_MODE_CHANGED_ACTION))
        audio.registerAudioPlaybackCallback(playbackChanged, main)
    }

    fun want(screen: Activity, on: Boolean) {
        main.post {
            if (on && !screen.isDestroyed) wanted += screen else wanted -= screen
            update()
        }
    }

    fun refresh() {
        main.post(::update)
    }

    fun release() {
        if (released) return
        released = true
        app.unregisterActivityLifecycleCallbacks(this)
        app.unregisterReceiver(ringerChanged)
        audio.unregisterAudioPlaybackCallback(playbackChanged)
        stop()
    }

    private fun update() {
        if (released || !musicPlays(output(), otherAudio(), wanted, inFront)) stop() else if (player == null) start()
    }

    private fun otherAudio(): Boolean = audio.mode != AudioManager.MODE_NORMAL ||
        audio.activePlaybackConfigurations.any {
            it.audioAttributes.usage == AudioAttributes.USAGE_MEDIA || it.audioAttributes.usage == AudioAttributes.USAGE_UNKNOWN
        }

    private fun start() {
        player = MediaPlayer.create(app, R.raw.gf_music, attributes, audio.generateAudioSessionId())?.apply {
            isLooping = true
            setOnErrorListener { _, _, _ -> stop(); true }
            start()
        }
    }

    private fun stop() {
        player?.release()
        player = null
    }

    override fun onActivityResumed(activity: Activity) {
        inFront += activity
        update()
    }

    override fun onActivityPaused(activity: Activity) {
        inFront -= activity
        update()
    }

    override fun onActivityDestroyed(activity: Activity) {
        inFront -= activity
        wanted -= activity
        update()
    }

    override fun onActivityCreated(activity: Activity, savedInstanceState: Bundle?) = Unit
    override fun onActivityStarted(activity: Activity) = Unit
    override fun onActivityStopped(activity: Activity) = Unit
    override fun onActivitySaveInstanceState(activity: Activity, outState: Bundle) = Unit
}
