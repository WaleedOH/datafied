"""Our World in Data (https://ourworldindata.org), used as an independent second source."""

import csv
import io
import urllib.request

URL = "https://ourworldindata.org/grapher/{slug}.csv?v=1&csvType=full&useColumnShortNames=true"


def series(slug):
    """Returns {iso3: {year: value}} from an OWID chart with a single value column."""
    req = urllib.request.Request(URL.format(slug=slug), headers={"User-Agent": "datafied-checks/1.0"})
    with urllib.request.urlopen(req, timeout=60) as resp:
        text = resp.read().decode("utf-8")
    reader = csv.reader(io.StringIO(text))
    header = next(reader)
    if header[:3] != ["entity", "code", "year"] or len(header) < 4:
        raise RuntimeError(f"Unexpected OWID columns for {slug}: {header}")
    out = {}
    for row in reader:
        code, year, value = row[1], row[2], row[3]
        if len(code) == 3 and value:  # skips regions like "OWID_WRL" and empty cells
            out.setdefault(code, {})[int(year)] = float(value)
    if not out:
        raise RuntimeError(f"No rows in OWID chart {slug}")
    return out
