package gamefeel

/** What each moment feels like: a vibration as off/on millisecond pairs with a strength per step. */
enum class Cue(val timings: LongArray, val strengths: IntArray) {
    SELECT(longArrayOf(0, 12), intArrayOf(0, 80)),
    REJECT(longArrayOf(0, 35, 60, 35), intArrayOf(0, 200, 0, 200)),
    TURN(longArrayOf(0, 25, 90, 25), intArrayOf(0, 120, 0, 160)),
    WIN(longArrayOf(0, 30, 70, 30, 70, 80), intArrayOf(0, 120, 0, 160, 0, 255)),
    DEAL(longArrayOf(0, 8), intArrayOf(0, 60)),
    PLAY(longArrayOf(0, 18), intArrayOf(0, 140)),
    SHUFFLE(longArrayOf(0, 10, 35, 10, 35, 10, 35, 10), intArrayOf(0, 70, 0, 70, 0, 70, 0, 70))
}

/** The phone's own ringer switch. */
enum class Ringer { NORMAL, VIBRATE, SILENT }

data class Output(val sound: Boolean, val haptics: Boolean)

/** The one rule: our toggle turns off both; the phone's switch can only take more away. */
fun outputFor(enabled: Boolean, ringer: Ringer): Output = Output(
    sound = enabled && ringer == Ringer.NORMAL,
    haptics = enabled && ringer != Ringer.SILENT
)

/**
 * Music follows the same rule as the other sounds, and also needs a screen that asked for it to be in front
 * and nobody else's audio playing.
 */
fun <S> musicPlays(output: Output, otherAudio: Boolean, wanted: Set<S>, inFront: Set<S>): Boolean =
    output.sound && !otherAudio && wanted.any { it in inFront }
