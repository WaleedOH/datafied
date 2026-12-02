"""Shared download helper with retries."""

import json
import subprocess
import time
import urllib.request

AGENT = "datafied-checks/1.0"


def get(url, timeout=90):
    for attempt in range(3):
        try:
            req = urllib.request.Request(url, headers={"User-Agent": AGENT})
            with urllib.request.urlopen(req, timeout=timeout) as resp:
                return resp.read()
        except OSError:
            if attempt == 2:
                raise
            time.sleep(5 * (attempt + 1))


def get_json(url, timeout=90):
    return json.loads(get(url, timeout).decode("utf-8"))


def get_json_curl(url, timeout=90):
    """Some APIs (the IMF's) refuse Python's HTTP client but serve the system curl (built into Windows 10+)."""
    for attempt in range(3):
        out = subprocess.run(["curl", "-s", "-f", "-L", "-m", str(timeout), url], capture_output=True)
        if out.returncode == 0:
            return json.loads(out.stdout.decode("utf-8"))
        if attempt == 2:
            raise RuntimeError(f"curl failed ({out.returncode}) for {url}")
        time.sleep(5 * (attempt + 1))
