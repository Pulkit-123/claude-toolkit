package gamefeel

import android.app.Activity
import android.app.Application
import android.content.Context
import android.media.AudioAttributes
import android.media.AudioManager
import android.media.SoundPool
import android.os.Build
import android.os.VibrationAttributes
import android.os.VibrationEffect
import android.os.Vibrator

/**
 * Sound, haptics and music for card and table games. Make one per screen or app, call [release] when done.
 * The sounds load in the background, so make it before the first moment that needs one. For [music] it must
 * exist before the screen resumes (Application or Activity onCreate): a screen it never saw resume stays silent.
 */
class GameFeel(context: Context) {
    private val app = context.applicationContext
    private val prefs = app.getSharedPreferences("gamefeel", Context.MODE_PRIVATE)
    private val audio = app.getSystemService(Context.AUDIO_SERVICE) as AudioManager

    @Suppress("DEPRECATION") // VibratorManager needs API 31; this still returns the default vibrator.
    private val vibrator = app.getSystemService(Context.VIBRATOR_SERVICE) as Vibrator

    private val pool = SoundPool.Builder()
        .setMaxStreams(4)
        .setAudioAttributes(
            AudioAttributes.Builder()
                .setUsage(AudioAttributes.USAGE_GAME)
                .setContentType(AudioAttributes.CONTENT_TYPE_SONIFICATION)
                .build()
        )
        .build()

    private val sounds: Map<Cue, Int> = Cue.entries.associateWith { pool.load(app, resourceFor(it), 1) }

    /** The single switch for sound, haptics and music. Remembered across launches; on by default. */
    var enabled: Boolean
        get() = prefs.getBoolean("enabled", true)
        set(value) {
            prefs.edit().putBoolean("enabled", value).apply()
            loop.refresh()
        }

    private val loop = Music(app as Application, audio) { outputFor(enabled, ringer()) }

    /**
     * Says whether [screen] wants the background loop. It plays only while such a screen is in front, the
     * switch is on, the ringer is normal and no other app is playing. Safe to call from any thread.
     */
    fun music(screen: Activity, on: Boolean) = loop.want(screen, on)

    fun select() = perform(Cue.SELECT)
    fun reject() = perform(Cue.REJECT)
    fun turn() = perform(Cue.TURN)
    fun win() = perform(Cue.WIN)
    fun deal() = perform(Cue.DEAL)
    fun play() = perform(Cue.PLAY)
    fun shuffle() = perform(Cue.SHUFFLE)

    fun release() {
        loop.release()
        pool.release()
    }

    private fun perform(cue: Cue) {
        val output = outputFor(enabled, ringer())
        if (output.sound) sounds[cue]?.let { pool.play(it, 1f, 1f, 1, 0, 1f) }
        if (output.haptics && vibrator.hasVibrator()) vibrate(cue)
    }

    private fun ringer(): Ringer = when (audio.ringerMode) {
        AudioManager.RINGER_MODE_NORMAL -> Ringer.NORMAL
        AudioManager.RINGER_MODE_VIBRATE -> Ringer.VIBRATE
        else -> Ringer.SILENT
    }

    private fun vibrate(cue: Cue) {
        val effect = VibrationEffect.createWaveform(cue.timings, cue.strengths, -1)
        // Marked as touch feedback so the phone's own touch-vibration setting applies.
        if (Build.VERSION.SDK_INT >= 33) {
            vibrator.vibrate(effect, VibrationAttributes.createForUsage(VibrationAttributes.USAGE_TOUCH))
        } else {
            @Suppress("DEPRECATION")
            vibrator.vibrate(
                effect,
                AudioAttributes.Builder().setUsage(AudioAttributes.USAGE_ASSISTANCE_SONIFICATION).build()
            )
        }
    }

    private fun resourceFor(cue: Cue): Int = when (cue) {
        Cue.SELECT -> R.raw.gf_select
        Cue.REJECT -> R.raw.gf_reject
        Cue.TURN -> R.raw.gf_turn
        Cue.WIN -> R.raw.gf_win
        Cue.DEAL -> R.raw.gf_deal
        Cue.PLAY -> R.raw.gf_play
        Cue.SHUFFLE -> R.raw.gf_shuffle
    }
}
