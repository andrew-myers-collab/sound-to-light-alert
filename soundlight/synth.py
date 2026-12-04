"""Synthetic test sounds. All data is made up. No real recordings are used.

Level convention: a level in dBFS is the peak level of the fundamental, so a full-scale
sine is 0 dBFS (the same scale as features.level_db). Noise levels use the same scale.
"""
import math
import os
import random

from soundlight import config as C
from soundlight import wavio

NOISE_DB = -60.0
SOUND_DB = -20.0
NOISY_DB = -55.0       # noise level of bell_noisy.wav; see README "Limits"
TWO_PI = 2 * math.pi

# name -> (length in seconds, builder name). The first three are learn input.
LEARN_FILES = ["learn_1.wav", "learn_2.wav", "learn_3.wav"]
TEST_FILES = ["bell.wav", "bell_noisy.wav", "bell_twice.wav", "other_chime.wav", "cry.wav",
              "cry_quiet.wav", "cry_short.wav", "speech_like.wav", "music_like.wav",
              "phone_ring.wav", "bell_and_cry.wav"]


def amp(db):
    return 10 ** (db / 20.0)


def noise(rng, n, db):
    sigma = amp(db) / math.sqrt(2)
    return [rng.gauss(0.0, sigma) for _ in range(n)]


def two_notes(freqs, db, scale):
    """Ding-dong or chime: two decaying notes 0.6 s apart, 2nd harmonic at -10 dB."""
    a = amp(db)
    h2 = amp(-10)
    n = int(2.5 * C.SR)
    out = [0.0] * int(3.1 * C.SR)
    for k, f in enumerate(freqs):
        off = int(0.6 * k * C.SR)
        w = TWO_PI * f * scale / C.SR
        for i in range(n):
            t = i / C.SR
            env = math.exp(-t / 0.4) * min(1.0, t / 0.005)
            out[off + i] += a * env * (math.sin(w * i) + h2 * math.sin(2 * w * i))
    return out


def cry_bout(rng, db):
    """One cry bout: f0 400 -> 550 -> 420 Hz over 1.0 s, 10 harmonics 6 dB apart, 2 % jitter."""
    a = amp(db)
    n = C.SR
    out = []
    phase = 0.0
    jit = 1.0
    ramp = int(0.02 * C.SR)
    for i in range(n):
        t = i / n
        f0 = 400 + 300 * t if t < 0.5 else 550 - 260 * (t - 0.5)
        phase += TWO_PI * f0 * jit / C.SR
        if phase >= TWO_PI:
            phase -= TWO_PI
            jit = 1.0 + rng.uniform(-0.02, 0.02)
        v = sum(0.5 ** k * math.sin((k + 1) * phase) for k in range(10))
        env = min(1.0, i / ramp, (n - 1 - i) / ramp)
        out.append(a * env * v)
    return out


def cry_parts(rng, db, bouts, start):
    return [(start + 1.4 * b, cry_bout(rng, db)) for b in range(bouts)]


def voiced(rng, f0, dur, db, harmonics):
    """A voiced syllable with 1/k harmonics and a small pitch glide."""
    a = amp(db)
    n = int(dur * C.SR)
    glide = rng.uniform(-0.1, 0.1)
    phase = 0.0
    out = []
    ramp = int(0.01 * C.SR)
    for i in range(n):
        phase += TWO_PI * f0 * (1 + glide * i / n) / C.SR
        v = sum(math.sin((k + 1) * phase) / (k + 1) for k in range(harmonics))
        out.append(a * min(1.0, i / ramp, (n - 1 - i) / ramp) * v)
    return out


def speech_like(rng, seconds):
    parts = []
    t = 1.0
    while t < seconds - 1.0:
        dur = rng.uniform(0.15, 0.3)
        parts.append((t, voiced(rng, rng.uniform(120, 220), dur, SOUND_DB, 25)))
        t += dur
        burst = rng.uniform(0.04, 0.1)
        parts.append((t, noise(rng, int(burst * C.SR), -30.0)))
        t += burst + rng.uniform(0.0, 0.15)
    return parts


def music_like():
    parts = []
    t = 1.0
    for f, dur in [(262, 2.5), (330, 3.0), (392, 4.0), (523, 2.2), (440, 3.5)]:
        a = amp(SOUND_DB)
        n = int(dur * C.SR)
        ramp = int(0.03 * C.SR)
        w = TWO_PI * f / C.SR
        note = [a * min(1.0, i / ramp, (n - 1 - i) / ramp)
                * (math.sin(w * i) + 0.5 * math.sin(2 * w * i) + 0.25 * math.sin(3 * w * i))
                for i in range(n)]
        parts.append((t, note))
        t += dur
    return parts


def phone_ring():
    a = amp(SOUND_DB)
    n = 2 * C.SR
    ramp = int(0.01 * C.SR)
    ring = [a * min(1.0, i / ramp, (n - 1 - i) / ramp)
            * (math.sin(TWO_PI * 440 * i / C.SR) + math.sin(TWO_PI * 480 * i / C.SR))
            for i in range(n)]
    return [(1.0 + 6.0 * k, ring) for k in range(3)]


def mix(rng, seconds, parts, noise_db=NOISE_DB):
    n = int(seconds * C.SR)
    x = noise(rng, n, noise_db)
    for start, s in parts:
        i0 = int(start * C.SR)
        for i, v in enumerate(s):
            if i0 + i < n:
                x[i0 + i] += v
    return x


def build(name, rng):
    """Return the samples of one named file."""
    scale = 1.0 + rng.uniform(-0.01, 0.01)
    bell = lambda: two_notes((659, 523), SOUND_DB, scale)
    if name in LEARN_FILES:
        return mix(rng, 5.0, [(1.0, bell())])
    if name == "bell.wav":
        return mix(rng, 8.0, [(3.0, bell())])
    if name == "bell_noisy.wav":
        return mix(rng, 8.0, [(3.0, bell())], NOISY_DB)
    if name == "bell_twice.wav":
        return mix(rng, 9.0, [(2.0, bell()), (5.0, bell())])
    if name == "other_chime.wav":
        return mix(rng, 8.0, [(3.0, two_notes((1046, 880), SOUND_DB, 1.0))])
    if name == "cry.wav":
        return mix(rng, 13.0, cry_parts(rng, SOUND_DB, 8, 1.0))
    if name == "cry_quiet.wav":
        return mix(rng, 13.0, cry_parts(rng, -45.0, 8, 1.0))
    if name == "cry_short.wav":
        return mix(rng, 6.0, cry_parts(rng, SOUND_DB, 2, 1.0))
    if name == "speech_like.wav":
        return mix(rng, 12.0, speech_like(rng, 12.0))
    if name == "music_like.wav":
        return mix(rng, 17.0, music_like())
    if name == "phone_ring.wav":
        return mix(rng, 16.0, phone_ring())
    if name == "bell_and_cry.wav":
        return mix(rng, 13.0, cry_parts(rng, SOUND_DB, 5, 1.0) + [(9.0, bell())])
    raise KeyError(name)


def generate(folder, seed=1):
    """Write all WAV files into folder. The same seed gives the same files."""
    os.makedirs(folder, exist_ok=True)
    paths = []
    for i, name in enumerate(LEARN_FILES + TEST_FILES):
        path = os.path.join(folder, name)
        wavio.write(path, build(name, random.Random(seed * 1000 + i)))
        paths.append(path)
    return paths
