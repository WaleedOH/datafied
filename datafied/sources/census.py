"""US Census Bureau, American Community Survey 1-year estimates, for the 50 states and DC.
Needs a free API key (https://api.census.gov/data/key_signup.html) in CENSUS_API_KEY or secrets.json.

A topic's indicator is either one ACS variable ("B19013_001E", or a subject-table variable like "S1501_C02_015E")
or a percentage share written "part/whole" ("B25003_002E/B25003_001E")."""

import json
import os
import time
import urllib.error
import urllib.request
from functools import cache
from pathlib import Path

SOURCE_NAME = "US Census Bureau ACS"
API = "https://api.census.gov/data/{year}/acs/acs1{table}?get=NAME,{vars}&for={geo}&key={key}"
STATES = {  # FIPS -> postal code, 50 states and DC
    "01": "AL", "02": "AK", "04": "AZ", "05": "AR", "06": "CA", "08": "CO", "09": "CT", "10": "DE", "11": "DC",
    "12": "FL", "13": "GA", "15": "HI", "16": "ID", "17": "IL", "18": "IN", "19": "IA", "20": "KS", "21": "KY",
    "22": "LA", "23": "ME", "24": "MD", "25": "MA", "26": "MI", "27": "MN", "28": "MS", "29": "MO", "30": "MT",
    "31": "NE", "32": "NV", "33": "NH", "34": "NJ", "35": "NM", "36": "NY", "37": "NC", "38": "ND", "39": "OH",
    "40": "OK", "41": "OR", "42": "PA", "44": "RI", "45": "SC", "46": "SD", "47": "TN", "48": "TX", "49": "UT",
    "50": "VT", "51": "VA", "53": "WA", "54": "WV", "55": "WI", "56": "WY",
}


def _key():
    if os.environ.get("CENSUS_API_KEY"):
        return os.environ["CENSUS_API_KEY"]
    secrets = Path.home() / ".datafied" / "secrets.json"
    if secrets.exists():
        key = json.loads(secrets.read_text(encoding="utf-8-sig")).get("CENSUS_API_KEY")
        if key:
            return key
    raise RuntimeError("No Census API key: add CENSUS_API_KEY to ~/.datafied/secrets.json")


def has_key():
    try:
        return bool(_key())
    except RuntimeError:
        return False


def _fetch(year, variables, geo):
    table = "/subject" if any(v.startswith("S") for v in variables) else ""
    url = API.format(year=year, table=table, vars=",".join(variables), geo=geo, key=_key())
    for attempt in range(3):
        try:
            with urllib.request.urlopen(url, timeout=60) as resp:
                if "missing_key" in resp.url or "invalid_key" in resp.url:
                    raise RuntimeError("Census API key rejected")
                return json.load(resp)
        except urllib.error.HTTPError as e:
            if e.code == 204 or e.code == 404:
                return None  # that year is not published
            if attempt == 2:
                raise
        except (OSError, ValueError):
            if attempt == 2:
                raise
        time.sleep(5 * (attempt + 1))


def _parse(spec):
    parts = spec.split("/")
    return parts, (len(parts) == 2)


def _values(table, parts, share):
    head, rows = table[0], table[1:]
    idx = [head.index(p) for p in parts]
    out = {}
    for row in rows:
        try:
            nums = [float(row[i]) for i in idx]
        except (TypeError, ValueError):
            continue
        if any(n < 0 for n in nums):  # the Census uses large negative numbers for "not available"
            continue
        value = 100 * nums[0] / nums[1] if share else nums[0]
        out[row[head.index("state") if "state" in head else -1]] = (row[0], value)
    return out


@cache
def series(spec, newest_first=4):
    """Returns ({fips: {"name", "abbr", years: {year: value}}}, {year: national value}) for the latest
    published years (2020 has no standard 1-year release)."""
    parts, share = _parse(spec)
    this_year = time.localtime().tm_year
    states, nation = {}, {}
    years = [y for y in range(this_year - 1, this_year - 1 - newest_first - 1, -1) if y != 2020]
    for year in years:
        t = _fetch(year, parts, "state:*")
        if not t:
            continue
        for fips, (name, value) in _values(t, parts, share).items():
            if fips in STATES:
                states.setdefault(fips, {"name": name, "abbr": STATES[fips], "years": {}})["years"][year] = value
        us = _fetch(year, parts, "us:1")
        if us:
            nation.update({year: v for _, (_, v) in _values(us, parts, share).items()})
    if not states:
        raise RuntimeError(f"No Census data for {spec}")
    return states, nation


def population():
    """Latest state populations (B01003_001E), {fips: people}."""
    states, _ = series("B01003_001E")
    return {f: s["years"][max(s["years"])] for f, s in states.items()}
