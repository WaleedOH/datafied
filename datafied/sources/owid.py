"""Our World in Data (https://ourworldindata.org), used as an independent second source."""

import csv
import io
import urllib.request
from functools import cache

URL = "https://ourworldindata.org/grapher/{slug}.csv?v=1&csvType=full&useColumnShortNames=true"


@cache
def _download(slug):
    req = urllib.request.Request(URL.format(slug=slug), headers={"User-Agent": "datafied-checks/1.0"})
    with urllib.request.urlopen(req, timeout=60) as resp:
        text = resp.read().decode("utf-8")
    reader = csv.reader(io.StringIO(text))
    header = next(reader)
    if header[:3] != ["entity", "code", "year"] or len(header) < 4:
        raise RuntimeError(f"Unexpected OWID columns for {slug}: {header}")
    countries, world = {}, {}
    for row in reader:
        code, year, value = row[1], row[2], row[3]  # the 4th column is the value; later ones are metadata
        if not value:
            continue
        if len(code) == 3:
            countries.setdefault(code, {})[int(year)] = float(value)
        elif code == "OWID_WRL":
            world[int(year)] = float(value)
    if not countries:
        raise RuntimeError(f"No rows in OWID chart {slug}")
    return countries, world


def series(slug):
    """Returns {iso3: {year: value}} from an OWID chart. Regions and the world are left out."""
    return _download(slug)[0]


def world(slug):
    """Returns {year: value} for the world, or {} when the chart has no world figure."""
    return _download(slug)[1]
