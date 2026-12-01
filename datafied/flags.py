"""Country flags from the flag-icons project (MIT license, https://github.com/lipis/flag-icons).
Downloaded on first use and kept in brand/flags so later renders work offline."""

import re
import urllib.request
from pathlib import Path

FLAGS = Path(__file__).resolve().parent.parent / "brand" / "flags"
URL = "https://cdn.jsdelivr.net/npm/flag-icons@7.2.3/flags/4x3/{code}.svg"


def flag_file(code):
    """Relative path (from brand/) of the flag SVG for an ISO2 code, or None if unavailable."""
    if not code or not re.fullmatch(r"[a-z]{2}", code):
        return None
    path = FLAGS / f"{code}.svg"
    if not path.exists():
        try:
            with urllib.request.urlopen(URL.format(code=code), timeout=20) as resp:
                svg = resp.read()
        except OSError:
            return None
        if not svg.lstrip().startswith(b"<svg"):
            return None
        FLAGS.mkdir(parents=True, exist_ok=True)
        path.write_bytes(svg)
    return f"flags/{code}.svg"
