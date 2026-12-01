"""Turns slide HTML into PNG images with a headless Chromium browser (Edge or Chrome)."""

import os
import shutil
import subprocess
import tempfile
from pathlib import Path

WIDTH, HEIGHT = 1080, 1350  # Instagram portrait (4:5)

BROWSERS = [
    r"C:\Program Files (x86)\Microsoft\Edge\Application\msedge.exe",
    r"C:\Program Files\Google\Chrome\Application\chrome.exe",
    "google-chrome", "chromium", "chromium-browser",
]


def _browser():
    for b in BROWSERS:
        if os.path.exists(b) or shutil.which(b):
            return b
    raise RuntimeError("No Chromium-based browser found")


def html_to_png(html, out_path):
    out_path = Path(out_path).resolve()
    out_path.parent.mkdir(parents=True, exist_ok=True)
    # Written next to the brand folder so relative font paths resolve.
    brand = Path(__file__).resolve().parent.parent / "brand"
    with tempfile.NamedTemporaryFile("w", suffix=".html", dir=brand, delete=False, encoding="utf-8") as f:
        f.write(html)
        page = Path(f.name)
    try:
        subprocess.run(
            [_browser(), "--headless", "--disable-gpu", "--hide-scrollbars",
             f"--window-size={WIDTH},{HEIGHT}", "--virtual-time-budget=3000",
             f"--screenshot={out_path}", page.as_uri()],
            check=True, capture_output=True, timeout=60,
        )
    finally:
        page.unlink()
    if not out_path.exists():
        raise RuntimeError(f"Browser did not write {out_path}")
    return out_path
