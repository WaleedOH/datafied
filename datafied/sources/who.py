"""World Health Organization, Global Health Observatory (https://www.who.int/data/gho). Free, no API key.

A topic's indicator is a GHO code, optionally with dimension filters: "MH_12" or "NCD_PAC|SEX_BTSX|AGEGROUP_YEARS18-PLUS".
Rows for both sexes are used when the indicator is split by sex."""

from functools import cache
from urllib.parse import quote

from .http import get_json

SOURCE_NAME = "World Health Organization"
API = "https://ghoapi.azureedge.net/api/{code}"


@cache
def _download(spec):
    code, *dims = spec.split("|")
    rows = get_json(API.format(code=quote(code)))["value"]
    if not rows:
        raise RuntimeError(f"No WHO rows for {code}")
    has_sex = any((r.get("Dim1") or "").startswith("SEX_") for r in rows)
    want = set(dims) | ({"SEX_BTSX"} if has_sex and not any(d.startswith("SEX_") for d in dims) else set())
    countries, world = {}, {}
    for r in rows:
        if r["NumericValue"] is None:
            continue
        rdims = {r.get("Dim1"), r.get("Dim2"), r.get("Dim3")} - {None}
        if not want <= rdims:
            continue
        if r["SpatialDimType"] == "COUNTRY":
            countries.setdefault(r["SpatialDim"], {})[int(r["TimeDim"])] = float(r["NumericValue"])
        elif r["SpatialDimType"] == "GLOBAL":
            world[int(r["TimeDim"])] = float(r["NumericValue"])
    if not countries:
        raise RuntimeError(f"No WHO country rows for {spec}")
    return countries, world


def series(spec):
    """{iso3: {year: value}}"""
    return _download(spec)[0]


def world(spec):
    """{year: value} for the world, or {}"""
    return _download(spec)[1]
