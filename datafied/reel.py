"""Turns a post's finished slides into a vertical Reel (1080x1920, H.264 + AAC) with music from music.py.

The slides themselves are the reviewed images, unchanged: each 1080x1350 slide sits in the middle of a
navy 9:16 frame, holds for a few seconds, and the next one slides in. Nothing on the slides is re-drawn.
"""

import subprocess
from pathlib import Path

import imageio_ffmpeg
from PIL import Image

from . import music

W, H = 1080, 1920
FPS = 30
NAVY = (11, 27, 43)
HOLD = {0: 3.2}       # seconds per slide (the cover is shorter; it is also the Reel's cover image)
DEFAULT_HOLD = 4.0
BEHIND_HOLD = 6.0     # the "Behind the numbers" slide has the most text
SLIDE_IN = 0.45       # seconds for the next slide to slide in
# Reels go out silent: the owner adds a trending sound in the Instagram app after publishing (the API cannot use
# Instagram's music library). A silent audio track is still included so the file has the usual video+audio layout.
# Set to True to use the music composed by music.py instead.
WITH_MUSIC = False


def _ease(x):
    return 1 - (1 - x) ** 3


def duration(n_slides, behind_index=None):
    total = 0.0
    for i in range(n_slides):
        total += HOLD.get(i, BEHIND_HOLD if i == behind_index else DEFAULT_HOLD)
    return total


def make(slide_paths, out, seed, behind_index=None):
    """slide_paths: the post's PNG slides in order. Writes out (an .mp4) and returns its path."""
    out = Path(out)
    slides = [Image.open(p).convert("RGB") for p in slide_paths]
    sw, sh = slides[0].size
    top = (H - sh) // 2
    holds = [HOLD.get(i, BEHIND_HOLD if i == behind_index else DEFAULT_HOLD) for i in range(len(slides))]
    seconds = sum(holds)
    if WITH_MUSIC:
        audio = ["-i", str(music.compose(seconds + 0.5, seed, out.with_suffix(".wav")))]
    else:
        audio = ["-f", "lavfi", "-i", "anullsrc=channel_layout=stereo:sample_rate=48000"]

    ffmpeg = imageio_ffmpeg.get_ffmpeg_exe()
    cmd = [ffmpeg, "-y", "-loglevel", "error",
           "-f", "rawvideo", "-pix_fmt", "rgb24", "-s", f"{W}x{H}", "-r", str(FPS), "-i", "-",
           *audio, "-shortest",
           "-c:v", "libx264", "-preset", "medium", "-crf", "20", "-pix_fmt", "yuv420p", "-profile:v", "high",
           "-c:a", "aac", "-b:a", "128k", "-ar", "48000", "-movflags", "+faststart", str(out)]
    proc = subprocess.Popen(cmd, stdin=subprocess.PIPE, stderr=subprocess.PIPE)
    base = Image.new("RGB", (W, H), NAVY)
    try:
        for i, slide in enumerate(slides):
            frames = round(holds[i] * FPS)
            prev = slides[i - 1] if i else None
            for f in range(frames):
                frame = base.copy()
                t = f / FPS
                if prev is not None and t < SLIDE_IN:  # the new slide pushes the old one out to the left
                    shift = int(sw * _ease(t / SLIDE_IN))
                    frame.paste(prev, (-shift, top))
                    frame.paste(slide, (sw - shift, top))
                else:
                    frame.paste(slide, (0, top))
                proc.stdin.write(frame.tobytes())
        proc.stdin.close()
        err = proc.stderr.read().decode(errors="replace")
        if proc.wait() != 0:
            raise RuntimeError(f"ffmpeg failed: {err[:500]}")
    finally:
        if proc.poll() is None:
            proc.kill()
    out.with_suffix(".wav").unlink(missing_ok=True)
    return out


def check(path, n_slides, behind_index=None, expected=None):
    """Guardrail: the video exists, has the expected length and the frame size Instagram wants."""
    frames, secs = imageio_ffmpeg.count_frames_and_secs(str(path))
    expected = expected if expected is not None else duration(n_slides, behind_index)
    size_mb = Path(path).stat().st_size / 1e6
    problems = []
    if abs(secs - expected) > 1.0:
        problems.append(f"length {secs:.1f}s, expected {expected:.1f}s")
    if not 3 <= secs <= 90:
        problems.append(f"length {secs:.1f}s outside 3-90s")
    if size_mb > 100:
        problems.append(f"{size_mb:.0f} MB, over 100 MB")
    reader = imageio_ffmpeg.read_frames(str(path))
    meta = next(reader)
    reader.close()
    if tuple(meta["size"]) != (W, H):
        problems.append(f"frame size {meta['size']}, expected {W}x{H}")
    return problems, {"seconds": round(secs, 1), "frames": frames, "mb": round(size_mb, 1)}
