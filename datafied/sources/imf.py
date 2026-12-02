"""International Monetary Fund, World Economic Outlook via the DataMapper API
(https://www.imf.org/external/datamapper). Free, no API key. Values for the current and later years are
IMF estimates and projections, so every IMF topic says so in its subtitle."""

from functools import cache

from .http import get_json_curl

SOURCE_NAME = "IMF World Economic Outlook"
API = "https://www.imf.org/external/datamapper/api/v1/{code}"


@cache
def _download(code):
    values = get_json_curl(API.format(code=code))["values"][code]
    countries = {k: {int(y): float(v) for y, v in ys.items() if v is not None}
                 for k, ys in values.items() if len(k) == 3}
    world = {int(y): float(v) for y, v in values.get("WEOWORLD", {}).items() if v is not None}
    if len(countries) < 50:
        raise RuntimeError(f"IMF {code}: only {len(countries)} countries")
    return countries, world


def series(code, last_year):
    """{iso3: {year: value}} up to last_year (the WEO also holds projections several years ahead)."""
    return {k: {y: v for y, v in ys.items() if y <= last_year} for k, ys in _download(code)[0].items()}


def world(code, last_year):
    return {y: v for y, v in _download(code)[1].items() if y <= last_year}
