"""Synthesises the module's seven sounds and its music loop from scratch (no samples), then encodes them as OGG."""
import math
import random
import struct
import subprocess
import tempfile
import wave
from pathlib import Path

RATE = 44100
OUT = Path(__file__).resolve().parents[1] / "android/gamefeel/src/main/res/raw"


def tone(freq, secs, gain=0.5, decay=18.0, start=0.0):
    """A sine with a soft octave, a 4 ms attack and an exponential tail, delayed by start seconds."""
    out = [0.0] * int(start * RATE)
    for i in range(int(secs * RATE)):
        t = i / RATE
        env = min(1.0, t / 0.004) * math.exp(-decay * t) * min(1.0, (secs - t) / 0.01)
        wave_value = math.sin(2 * math.pi * freq * t) + 0.25 * math.sin(4 * math.pi * freq * t)
        out.append(gain * env * wave_value / 1.25)
    return out


def swish(secs, gain, seed, start=0.0, smooth=0.5):
    """Filtered noise that rises and falls: a card moving."""
    rng = random.Random(seed)
    out, last = [0.0] * int(start * RATE), 0.0
    count = int(secs * RATE)
    for i in range(count):
        last = smooth * last + (1 - smooth) * rng.uniform(-1, 1)
        out.append(gain * last * math.sin(math.pi * i / count) ** 2)
    return out


def mix(*parts):
    out = [0.0] * max(len(p) for p in parts)
    for part in parts:
        for i, value in enumerate(part):
            out[i] += value
    return out


def music(beat=0.75, peak=0.2):
    """A quiet 24 s loop of four chords with a sparse plucked tune. Every note is added round the end of the
    loop back to its start, so the tail of the last bar is already under the first and there is no seam."""
    bar = 8 * beat
    total = int(4 * bar * RATE)
    out = [0.0] * total

    def add(samples, start):
        first = int(start * RATE)
        for i, value in enumerate(samples):
            out[(first + i) % total] += value

    def pad(freq, secs, fade=1.2):
        count = int(secs * RATE)
        return [math.sin(2 * math.pi * freq * i / RATE) * math.sin(math.pi / 2 * min(1.0, i / (fade * RATE),
                (count - i) / (fade * RATE))) ** 2 for i in range(count)]

    chords = ((130.81, 196.00, 329.63), (110.00, 164.81, 261.63), (87.31, 174.61, 220.00), (98.00, 196.00, 246.94))
    tune = (((0, 659), (3, 784), (6, 587)), ((1, 523), (4, 659)), ((0, 440), (3, 523), (5, 659)), ((2, 587), (5, 494)))
    for n, chord in enumerate(chords):
        for freq in chord:
            add(pad(freq, bar + 1.2), n * bar - 0.6)
        for step, freq in tune[n]:
            add(tone(freq, 2.2, 1.1, 2.2), n * bar + step * beat)
    scale = peak / max(abs(v) for v in out)
    return [v * scale for v in out]


SOUNDS = {
    "select": lambda: tone(880, 0.07, 0.4, 45),
    "reject": lambda: mix(tone(220, 0.12, 0.5, 14), tone(165, 0.16, 0.5, 14, 0.09)),
    "turn": lambda: mix(tone(659, 0.18, 0.4, 12), tone(988, 0.28, 0.4, 10, 0.12)),
    "win": lambda: mix(*(tone(f, 0.5, 0.35, 6, i * 0.11) for i, f in enumerate((523, 659, 784, 1047)))),
    "deal": lambda: swish(0.09, 0.9, 1),
    "play": lambda: mix(swish(0.07, 0.8, 2, smooth=0.7), tone(140, 0.09, 0.4, 40, 0.04)),
    "shuffle": lambda: mix(*(swish(0.06, 0.8, 10 + i, i * 0.045) for i in range(10))),
}


def write(name, samples, bitrate="96k"):
    with tempfile.NamedTemporaryFile(suffix=".wav") as tmp:
        with wave.open(tmp.name, "wb") as wav:
            wav.setnchannels(2)
            wav.setsampwidth(2)
            wav.setframerate(RATE)
            wav.writeframes(b"".join(struct.pack("<h", int(max(-1, min(1, v)) * 32000)) * 2 for v in samples))
        # ffmpeg's built-in Vorbis encoder is marked experimental and only takes stereo.
        subprocess.run(["ffmpeg", "-y", "-loglevel", "error", "-i", tmp.name, "-c:a", "vorbis", "-strict", "-2",
                        "-b:a", bitrate, "-fflags", "+bitexact", "-flags:a", "+bitexact", str(OUT / f"gf_{name}.ogg")],
                       check=True)


if __name__ == "__main__":
    OUT.mkdir(parents=True, exist_ok=True)
    for sound, build in SOUNDS.items():
        write(sound, build())
    write("music", music(), "64k")
