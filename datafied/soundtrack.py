"""Soundtracks for animated Reels, composed by code, so Datafied owns them and nothing can be claimed.

Two layers:
  music    a short loop in a mood that fits the post: "tech" for AI, "steady" for money and most topics,
           "warm" for history, "calm" for serious health topics (deaths, disease, mental health, hunger)
  effects  timed to the animation, read from the page itself: a whoosh on every wipe, a soft tick as each
           ranked row lands, a low impact when #1 arrives, a rising tone while a line draws, a chime on the
           final badge

Everything is seeded by the post, so a Reel always gets the same sound, and different posts sound different.
"""

import random
import re
import wave
from pathlib import Path

import numpy as np

RATE = 44100
LAST_TRACK = {}

SERIOUS = re.compile(r"mortality|death|depress|mental|suicide|hiv|tubercul|malaria|homicide|poverty|undernour|"
                     r"underweight|hunger|uninsured|cost-barrier|poor-health|diabetes|obesity|smoking|vaping|"
                     r"binge|alcohol|pollution|road", re.I)

MOODS = {  # bpm, scale (semitones), drums, brightness 0..1, arpeggio speed (notes per beat)
    "tech":   {"bpm": (104, 112), "minor": True,  "kick": True,  "hat": True,  "bright": 0.9, "arp": 4},
    "steady": {"bpm": (88, 96),   "minor": False, "kick": True,  "hat": False, "bright": 0.6, "arp": 2},
    "warm":   {"bpm": (74, 80),   "minor": False, "kick": False, "hat": False, "bright": 0.45, "arp": 2},
    "calm":   {"bpm": (66, 72),   "minor": True,  "kick": False, "hat": False, "bright": 0.3, "arp": 1},
}
PROG_MAJOR = [(0, 4, 7), (9, 12, 16), (5, 9, 12), (7, 11, 14)]   # I vi IV V
PROG_MINOR = [(0, 3, 7), (8, 12, 15), (3, 7, 10), (10, 14, 17)]  # i VI III VII


def mood_for(topic_id, theme):
    if theme == "AI":
        return "tech"
    if theme == "History":
        return "warm"
    if SERIOUS.search(topic_id):
        return "calm"
    return "steady"


def _f(midi):
    return 440.0 * 2 ** ((midi - 69) / 12)


def _lowpass(x, cutoff):
    """One-pole low-pass filter."""
    a = np.exp(-2 * np.pi * cutoff / RATE)
    y = np.empty_like(x)
    acc = 0.0
    for i in range(len(x)):  # fine for the few short buffers used here
        acc = (1 - a) * x[i] + a * acc
        y[i] = acc
    return y


def _lp_fast(x, cutoff):
    """Low-pass via FFT, for long buffers."""
    spec = np.fft.rfft(x)
    freqs = np.fft.rfftfreq(len(x), 1 / RATE)
    spec *= 1 / np.sqrt(1 + (freqs / cutoff) ** 4)
    return np.fft.irfft(spec, len(x))


def _env(n, a, r):
    e = np.ones(n)
    ai, ri = min(int(a * RATE), n // 2), min(int(r * RATE), n // 2)
    if ai:
        e[:ai] = np.linspace(0, 1, ai)
    if ri:
        e[n - ri:] = np.linspace(1, 0, ri)
    return e


def _add(buf, start, sig, gain=1.0):
    i = int(start * RATE)
    if i >= len(buf) or i + len(sig) <= 0:
        return
    j = min(len(buf), i + len(sig))
    buf[max(i, 0):j] += gain * sig[max(0, -i):j - i]


# ---------- instruments ----------

def pad(midis, secs, bright):
    t = np.arange(int(secs * RATE)) / RATE
    out = np.zeros_like(t)
    for m in midis:
        for det in (-0.08, 0.0, 0.08):
            f = _f(m) * 2 ** (det / 12)
            out += np.sin(2 * np.pi * f * t) + 0.35 * bright * np.sin(4 * np.pi * f * t + 0.3)
    return out * _env(len(t), 0.6, 0.7) / (3 * len(midis))


def pluck(midi, secs=0.9, bright=0.6):
    t = np.arange(int(secs * RATE)) / RATE
    f = _f(midi)
    tone = np.sin(2 * np.pi * f * t) + bright * 0.4 * np.sin(4 * np.pi * f * t) + bright * 0.15 * np.sin(6 * np.pi * f * t)
    return tone * np.exp(-t * (6 - 2 * bright)) * _env(len(t), 0.003, 0.04)


def bass(midi, secs):
    t = np.arange(int(secs * RATE)) / RATE
    f = _f(midi)
    return (np.sin(2 * np.pi * f * t) + 0.2 * np.sin(4 * np.pi * f * t)) * _env(len(t), 0.02, 0.15)


def kick():
    t = np.arange(int(0.35 * RATE)) / RATE
    f = 45 + 95 * np.exp(-t * 28)
    return np.sin(2 * np.pi * np.cumsum(f) / RATE) * np.exp(-t * 9)


def hat(rng):
    n = int(0.05 * RATE)
    noise = np.array([rng.uniform(-1, 1) for _ in range(n)])
    hp = noise - _lowpass(noise, 6000)
    return hp * np.exp(-np.arange(n) / RATE * 70)


def whoosh(rng, secs=0.6):
    n = int(secs * RATE)
    noise = np.array([rng.uniform(-1, 1) for _ in range(n)])
    t = np.arange(n) / RATE
    # a band of noise whose centre sweeps up then down, with a bell-shaped level
    lo = _lowpass(noise, 900)
    hi = _lowpass(noise, 4500) - lo
    sweep = np.sin(np.pi * t / secs)
    return (lo * (1 - sweep) * 0.6 + hi * sweep) * sweep ** 1.5


def tick(midi):
    t = np.arange(int(0.12 * RATE)) / RATE
    f = _f(midi)
    return (np.sin(2 * np.pi * f * t) + 0.5 * np.sin(2 * np.pi * 2 * f * t)) * np.exp(-t * 45)


def impact(rng):
    t = np.arange(int(1.4 * RATE)) / RATE
    boom = np.sin(2 * np.pi * (38 + 60 * np.exp(-t * 12)) * t) * np.exp(-t * 3.2)
    n = int(0.25 * RATE)
    burst = np.zeros_like(t)
    burst[:n] = _lowpass(np.array([rng.uniform(-1, 1) for _ in range(n)]), 2500) * np.exp(-np.arange(n) / RATE * 18)
    shimmer = (np.sin(2 * np.pi * 1318.5 * t) + np.sin(2 * np.pi * 1975.5 * t)) * np.exp(-t * 2.5) * 0.12
    return boom + 0.6 * burst + shimmer


def riser(secs):
    t = np.arange(int(secs * RATE)) / RATE
    f = 220 * 2 ** (t / secs * 1.0)
    tone = np.sin(2 * np.pi * np.cumsum(f) / RATE) + 0.3 * np.sin(2 * np.pi * np.cumsum(2 * f) / RATE)
    return tone * (t / secs) ** 2 * _env(len(t), 0.0, 0.08) * 0.35


def chime(midi):
    t = np.arange(int(1.2 * RATE)) / RATE
    f = _f(midi)
    return (np.sin(2 * np.pi * f * t) + 0.5 * np.sin(2 * np.pi * 1.5 * f * t) + 0.3 * np.sin(2 * np.pi * 2 * f * t)) * np.exp(-t * 3.5)


# ---------- composition ----------

def events_from_page(html):
    """Sound cues from the animated page: (time, kind). Wipes, ranked rows, #1, the line, the end badge."""
    ev = []
    for at in re.findall(r"class='wipe' data-at='([\d.]+)'", html):
        ev.append((float(at) - 0.3, "whoosh"))
    for t0, anim in re.findall(r"class='row[^']*' data-in='([\d.]+)' data-dur='[\d.]+' data-anim='(drop|punch)'", html):
        ev.append((float(t0) + 0.08, "impact" if anim == "punch" else "tick"))
    m = re.search(r'const LINE = (\{.*?\});', html)
    if m:
        import json
        line = json.loads(m.group(1))
        ev.append((line["start"], f"riser:{line['dur']}"))
        ev.append((line["start"] + line["dur"] + 0.7, "chime"))
    m = re.search(r'const MAP = (\{.*?\});', html)
    if m:
        import json
        mp = json.loads(m.group(1))
        n = len(re.findall(r"<span><i style='background:", html))
        ev += [(mp["start"] + b * mp["step"], "maptick") for b in range(n)]
    for at, kind in re.findall(r"data-in='([\d.]+)'[^>]*?data-sfx='([^']+)'", html):  # charts.py cues
        ev.append((float(at), kind))
    hl = re.search(r"class='w hl' data-in='([\d.]+)'", html)
    if hl:
        ev.append((float(hl.group(1)), "pop"))
    return sorted(ev)


MUSIC = Path(__file__).resolve().parent.parent / "brand" / "music"  # optional licensed tracks: music/<mood>/*.mp3


def library_track(mood, seed):
    """A licensed track for this mood from brand/music/<mood>/ (mp3, wav, m4a), chosen by the post's seed,
    or None when the folder is empty. Tracks must be free for commercial social-media use without credit."""
    folder = MUSIC / mood
    tracks = sorted(t for t in folder.glob("*") if t.suffix.lower() in (".mp3", ".wav", ".m4a")) if folder.exists() else []
    return random.Random(seed).choice(tracks) if tracks else None


def _load_track(track, seconds):
    """Decodes a track to mono samples at RATE, from a seeded start point, trimmed to `seconds`."""
    import subprocess
    import imageio_ffmpeg
    raw = subprocess.run([imageio_ffmpeg.get_ffmpeg_exe(), "-v", "error", "-i", str(track), "-f", "s16le", "-ac", "1",
                          "-ar", str(RATE), "-"], capture_output=True, check=True).stdout
    x = np.frombuffer(raw, dtype=np.int16).astype(float) / 32768
    n = int(seconds * RATE)
    if len(x) < n:  # loop a short track
        x = np.tile(x, n // max(len(x), 1) + 1)
    start = 0 if len(x) < n * 1.5 else int(len(x) * 0.15)  # skip a long intro
    return x[start:start + n]


def compose(seconds, mood, seed, events, path):
    rng = random.Random(seed)
    LAST_TRACK.clear()
    track = library_track(mood, seed)
    m = MOODS[mood]
    bpm = rng.randint(*m["bpm"])
    beat = 60 / bpm
    key = 45 + rng.choice([0, 2, 3, 5, 7])  # A2 .. E3
    prog = PROG_MINOR if m["minor"] else PROG_MAJOR
    rot = rng.randrange(4)
    prog = prog[rot:] + prog[:rot]
    n = int((seconds + 2) * RATE)
    music = np.zeros(n)
    drums = np.zeros(n)
    bar = 4 * beat
    k = kick()
    t, i = 0.0, 0
    while t < seconds + 1:
        chord = prog[i % 4]
        _add(music, t, pad([key + 12 + c for c in chord], bar + 0.6, m["bright"]), 0.5)
        _add(music, t, bass(key + chord[0], bar * 0.95), 0.45)
        notes = list(chord) + [chord[0] + 12]
        steps = int(4 * m["arp"])
        for s in range(steps):
            if mood == "calm" and s % 2:
                continue
            note = key + 24 + notes[(s * 2 + (s // 4)) % len(notes)]
            _add(music, t + s * beat / m["arp"], pluck(note, 0.8, m["bright"]), 0.2)
        if m["kick"]:
            for b in range(4):
                if mood == "steady" and b % 2:
                    continue
                _add(drums, t + b * beat, k, 0.55)
        if m["hat"]:
            for b in range(8):
                if b % 2:
                    _add(drums, t + b * beat / 2, hat(rng), 0.18)
        t += bar
        i += 1
    music = _lp_fast(music, 1800 + 4000 * m["bright"])
    if track is not None:  # a licensed track replaces the composed music and beat; the timed effects stay
        music = np.zeros(n)
        music[:int(seconds * RATE)] = _load_track(track, seconds) * 2.2
        drums = np.zeros(n)
        LAST_TRACK["name"] = track.name
    # the first second builds up, so the hook does not start with a wall of sound
    music *= np.clip(np.arange(n) / (1.2 * RATE), 0, 1)
    drums *= np.clip((np.arange(n) / RATE - 1.0) / 0.5, 0, 1)

    fx = np.zeros(n)
    soft = 0.6 if mood == "calm" else 1.0
    row = 0
    for at, kind in events:
        if kind == "whoosh":
            _add(fx, at, whoosh(rng), 0.55 * soft)
        elif kind == "tick":
            _add(fx, at, tick(key + 36 + [0, 2, 4, 5, 7, 9, 11, 12, 14, 16][min(row, 9)]), 0.35 * soft)
            row += 1
        elif kind == "impact":
            _add(fx, at, impact(rng), 0.9 * soft)
        elif kind.startswith("riser"):
            _add(fx, at, riser(float(kind.split(":")[1])), 0.6 * soft)
        elif kind == "chime":
            _add(fx, at, chime(key + 36), 0.4 * soft)
        elif kind == "maptick":
            _add(fx, at, tick(key + 31 + 3 * row), 0.3 * soft)
            row += 1
        elif kind == "pop":
            _add(fx, at, tick(key + 43), 0.25 * soft)

    # keep the music under the effects: duck it briefly around each impact
    duck = np.ones(n)
    for at, kind in events:
        if kind == "impact":
            a, b = int(at * RATE), int((at + 0.9) * RATE)
            duck[a:b] = np.minimum(duck[a:b], np.linspace(0.45, 1.0, max(b - a, 1))[:len(duck[a:b])])
    mix = 0.75 * music * duck + 0.6 * drums + fx
    mix = mix[:int(seconds * RATE)]
    fade = int(1.2 * RATE)
    mix[-fade:] *= np.linspace(1, 0, fade)
    # Same loudness for every mood (calm tracks are not louder for lacking drums), never above -1.5 dB peak
    rms = float(np.sqrt(np.mean(mix ** 2))) or 1
    target = 0.10 if mood == "calm" else 0.14
    mix = mix * min(0.84 / (np.max(np.abs(mix)) or 1), target / rms)
    pcm = (mix * 32767).astype(np.int16)
    with wave.open(str(path), "wb") as w:
        w.setnchannels(2)
        w.setsampwidth(2)
        w.setframerate(RATE)
        w.writeframes(np.repeat(pcm[:, None], 2, axis=1).tobytes())
    return path


def check(path):
    """Guardrail: the soundtrack is there, not silent, not clipping."""
    with wave.open(str(path)) as w:
        data = np.frombuffer(w.readframes(w.getnframes()), dtype=np.int16).astype(float) / 32768
        secs = w.getnframes() / w.getframerate()
    peak = float(np.max(np.abs(data))) if len(data) else 0.0
    rms = float(np.sqrt(np.mean(data ** 2))) if len(data) else 0.0
    problems = []
    if rms < 0.02:
        problems.append(f"soundtrack too quiet (rms {rms:.3f})")
    if rms > 0.25:
        problems.append(f"soundtrack too loud (rms {rms:.3f})")
    if peak > 0.98:
        problems.append(f"soundtrack clips (peak {peak:.2f})")
    return problems, {"audio_seconds": round(secs, 1), "peak": round(peak, 2), "rms": round(rms, 3)}
