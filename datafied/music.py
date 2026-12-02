"""Background music for Reels, composed by code, so Datafied owns it and nothing can be claimed for copyright.

A calm instrumental: a soft chord pad, a low bass note and a gentle plucked arpeggio, with a little echo.
Each post gets its own key, progression and tempo (seeded by the post), so Reels do not all sound the same.
"""

import random
import wave

import numpy as np

RATE = 44100
PROGRESSIONS = [  # scale degrees (semitones above the key) of four chords: root, third, fifth
    [(0, 4, 7), (7, 11, 14), (9, 12, 16), (5, 9, 12)],    # I  V  vi IV
    [(9, 12, 16), (5, 9, 12), (0, 4, 7), (7, 11, 14)],    # vi IV I  V
    [(0, 4, 7), (9, 12, 16), (5, 9, 12), (7, 11, 14)],    # I  vi IV V
    [(0, 4, 7), (5, 9, 12), (9, 12, 16), (7, 11, 14)],    # I  IV vi V
]


def _freq(midi):
    return 440.0 * 2 ** ((midi - 69) / 12)


def _env(n, attack, release):
    e = np.ones(n)
    a, r = min(int(attack * RATE), n // 2), min(int(release * RATE), n // 2)
    e[:a] = np.linspace(0, 1, a)
    e[n - r:] = np.linspace(1, 0, r)
    return e


def _pad(midis, seconds):
    t = np.arange(int(seconds * RATE)) / RATE
    out = np.zeros_like(t)
    for m in midis:
        f = _freq(m)
        for detune in (-0.12, 0.0, 0.12):  # three slightly detuned voices make it warm, not buzzy
            ff = f * 2 ** (detune / 12)
            out += np.sin(2 * np.pi * ff * t) + 0.25 * np.sin(4 * np.pi * ff * t)
    return out * _env(len(t), 0.9, 0.9) / (len(midis) * 3)


def _pluck(midi, seconds):
    t = np.arange(int(seconds * RATE)) / RATE
    f = _freq(midi)
    tone = np.sin(2 * np.pi * f * t) + 0.3 * np.sin(4 * np.pi * f * t) + 0.1 * np.sin(6 * np.pi * f * t)
    return tone * np.exp(-t * 4.5) * _env(len(t), 0.004, 0.05)


def compose(seconds, seed, path):
    """Writes a WAV of `seconds` length to `path`."""
    rng = random.Random(seed)
    key = 48 + rng.choice([0, 2, 3, 5, 7, 9])  # C3 .. A3
    prog = rng.choice(PROGRESSIONS)
    bpm = rng.choice([72, 76, 80, 84])
    beat = 60 / bpm
    bar = 4 * beat
    n = int(seconds * RATE)
    mix = np.zeros(n + RATE * 8)  # room for the last chord and echo to ring past the end
    pattern = rng.choice([[0, 1, 2, 1], [0, 2, 1, 2], [0, 1, 2, 3]])
    t0, i = 0.0, 0
    while t0 < seconds:
        chord = prog[i % len(prog)]
        start = int(t0 * RATE)
        pad = _pad([key + 12 + c for c in chord], bar + 0.8)
        mix[start:start + len(pad)] += 0.55 * pad
        bass = _pad([key - 12 + chord[0]], bar + 0.5)
        mix[start:start + len(bass)] += 0.35 * bass
        for b in range(8):  # eighth-note arpeggio
            note = key + 24 + (list(chord) + [chord[0] + 12])[pattern[b % 4]]
            s = start + int(b * beat / 2 * RATE)
            p = _pluck(note, 1.2)
            mix[s:s + len(p)] += 0.22 * p
        t0 += bar
        i += 1
    mix = mix[:n]
    echo = int(0.32 * RATE)  # simple echo for space
    wet = np.zeros_like(mix)
    wet[echo:] = mix[:-echo] * 0.3
    wet[2 * echo:] += mix[:-2 * echo] * 0.12
    mix = mix + wet
    mix *= _env(n, 1.5, 2.5)
    mix = mix / (np.max(np.abs(mix)) or 1) * 0.6  # leave headroom; Instagram normalises loudness
    pcm = (mix * 32767).astype(np.int16)
    stereo = np.repeat(pcm[:, None], 2, axis=1)
    with wave.open(str(path), "wb") as w:
        w.setnchannels(2)
        w.setsampwidth(2)
        w.setframerate(RATE)
        w.writeframes(stereo.tobytes())
    return path
