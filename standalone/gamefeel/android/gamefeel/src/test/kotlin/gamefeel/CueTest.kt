package gamefeel

import java.io.File
import kotlin.test.Test
import kotlin.test.assertEquals
import kotlin.test.assertFalse
import kotlin.test.assertTrue

class CueTest {
    @Test fun toggleOffSilencesBoth() {
        Ringer.entries.forEach { assertEquals(Output(false, false), outputFor(false, it)) }
    }

    @Test fun phoneSwitchIsRespected() {
        assertEquals(Output(true, true), outputFor(true, Ringer.NORMAL))
        assertEquals(Output(false, true), outputFor(true, Ringer.VIBRATE))
        assertEquals(Output(false, false), outputFor(true, Ringer.SILENT))
    }

    @Test fun everyVibrationIsValidAndShort() {
        Cue.entries.forEach { cue ->
            assertEquals(cue.timings.size, cue.strengths.size, cue.name)
            assertTrue(cue.strengths.all { it in 0..255 }, cue.name)
            assertTrue(cue.timings.sum() in 1..400, cue.name)
        }
    }

    @Test fun everyCueHasAnOggFile() {
        Cue.entries.forEach {
            val file = File("src/main/res/raw/gf_${it.name.lowercase()}.ogg")
            assertEquals("OggS", file.readBytes().copyOf(4).decodeToString(), file.path)
        }
    }

    @Test fun musicNeedsAWantingScreenInFront() {
        val on = outputFor(true, Ringer.NORMAL)
        assertTrue(musicPlays(on, false, setOf("lobby"), setOf("lobby")))
        assertFalse(musicPlays(on, false, emptySet(), setOf("lobby")))
        assertFalse(musicPlays(on, false, setOf("lobby"), emptySet()), "in the background")
        assertFalse(musicPlays(on, false, setOf("lobby"), setOf("join")), "another screen is over it")
    }

    @Test fun musicObeysTheOneSwitchTheRingerAndOtherAudio() {
        val screen = setOf("lobby")
        Ringer.entries.forEach { assertFalse(musicPlays(outputFor(false, it), false, screen, screen)) }
        assertFalse(musicPlays(outputFor(true, Ringer.VIBRATE), false, screen, screen))
        assertFalse(musicPlays(outputFor(true, Ringer.SILENT), false, screen, screen))
        assertFalse(musicPlays(outputFor(true, Ringer.NORMAL), true, screen, screen))
    }

    @Test fun theLoopIsASmallOggFile() {
        val file = File("src/main/res/raw/gf_music.ogg")
        assertEquals("OggS", file.readBytes().copyOf(4).decodeToString())
        assertTrue(file.length() < 200 * 1024, "${file.length()} bytes")
    }
}
