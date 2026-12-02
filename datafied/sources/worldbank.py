"""World Bank Open Data (https://data.worldbank.org). Free, no API key."""

import json
import time
import urllib.request
from functools import cache

API = "https://api.worldbank.org/v2"
SOURCE_NAME = "World Bank"


def _get(path):
    url = f"{API}/{path}"
    for attempt in range(3):
        try:
            with urllib.request.urlopen(url, timeout=60) as resp:
                payload = json.load(resp)
            break
        except (OSError, ValueError):
            if attempt == 2:
                raise
            time.sleep(5 * (attempt + 1))
    if not isinstance(payload, list) or len(payload) < 2:
        raise RuntimeError(f"Unexpected World Bank response for {path}: {str(payload)[:200]}")
    meta, rows = payload
    if meta.get("pages", 1) > 1:
        raise RuntimeError(f"World Bank response for {path} was paginated; raise per_page")
    return rows or []


# World Bank official names -> the names readers know.
DISPLAY_NAMES = {
    "Bahamas, The": "Bahamas", "Brunei Darussalam": "Brunei", "Congo, Dem. Rep.": "DR Congo",
    "Congo, Rep.": "Congo", "Cote d'Ivoire": "Côte d'Ivoire", "Egypt, Arab Rep.": "Egypt",
    "Gambia, The": "Gambia", "Hong Kong SAR, China": "Hong Kong", "Iran, Islamic Rep.": "Iran",
    "Korea, Dem. People's Rep.": "North Korea", "Korea, Rep.": "South Korea", "Kyrgyz Republic": "Kyrgyzstan",
    "Lao PDR": "Laos", "Macao SAR, China": "Macao", "Micronesia, Fed. Sts.": "Micronesia",
    "Russian Federation": "Russia", "Slovak Republic": "Slovakia", "Somalia, Fed. Rep.": "Somalia",
    "Syrian Arab Republic": "Syria", "Turkiye": "Türkiye", "Venezuela, RB": "Venezuela",
    "Viet Nam": "Vietnam", "Yemen, Rep.": "Yemen",
}


@cache
def _country_rows():
    return [r for r in _get("country?format=json&per_page=400") if r["region"]["value"] != "Aggregates"]


def countries():
    """ISO3 code -> display name, real countries only (regions and income groups are dropped)."""
    return {r["id"]: DISPLAY_NAMES.get(r["name"], r["name"]) for r in _country_rows()}


def iso2():
    """ISO3 code -> lowercase ISO2 code, used for flags."""
    return {r["id"]: r["iso2Code"].lower() for r in _country_rows()}


def regions():
    """ISO3 code -> World Bank region code (EAS, ECS, LCN, MEA, NAC, SAS, SSF)."""
    return {r["id"]: r["region"]["id"] for r in _country_rows()}


REGIONS = ["EAS", "ECS", "LCN", "MEA", "NAC", "SAS", "SSF"]
INCOME_GROUPS = ["HIC", "UMC", "LMC", "LIC"]
# Short names for slides; the World Bank's full names are kept in the fact sheet.
SHORT_NAMES = {
    "EAS": "East Asia & Pacific", "ECS": "Europe & Central Asia", "LCN": "Latin America & Caribbean",
    "MEA": "Middle East & North Africa", "NAC": "North America", "SAS": "South Asia", "SSF": "Sub-Saharan Africa",
    "HIC": "High income", "UMC": "Upper middle income", "LMC": "Lower middle income", "LIC": "Low income",
}


def aggregates(indicator, codes, start, end):
    """World Bank's own figures for regions or income groups: {code: (official name, {year: value})}."""
    rows = _get(f"country/{';'.join(codes)}/indicator/{indicator}?format=json&date={start}:{end}&per_page=2000")
    # Income groups come back without an ISO3 code, only their 2-letter World Bank ids.
    two_letter = {"XD": "HIC", "XT": "UMC", "XN": "LMC", "XM": "LIC"}
    out = {}
    for r in rows:
        code = r["countryiso3code"] or two_letter.get(r["country"]["id"], r["country"]["id"])
        name, years = out.setdefault(code, (r["country"]["value"], {}))
        if r["value"] is not None:
            years[int(r["date"])] = float(r["value"])
    return out


def series(indicator, start, end):
    """Returns (indicator name, {iso3: {year: value}}) for real countries, empty values dropped."""
    names = countries()
    rows = _get(f"country/all/indicator/{indicator}?format=json&date={start}:{end}&per_page=20000")
    out = {}
    for r in rows:
        code = r["countryiso3code"]
        if r["value"] is not None and code in names:
            out.setdefault(code, {})[int(r["date"])] = float(r["value"])
    if not rows:
        raise RuntimeError(f"No data returned for {indicator}")
    return rows[0]["indicator"]["value"], out


def world(indicator, start, end):
    """World-level values as {year: value} (empty if the World Bank has no world figure)."""
    rows = _get(f"country/WLD/indicator/{indicator}?format=json&date={start}:{end}&per_page=200")
    return {int(r["date"]): float(r["value"]) for r in rows if r["value"] is not None}
