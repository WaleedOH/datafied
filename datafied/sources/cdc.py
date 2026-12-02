"""US Centers for Disease Control and Prevention, Behavioral Risk Factor Surveillance System (BRFSS) prevalence
data for the 50 states and DC (https://data.cdc.gov/d/dttw-5yxu). Free, no API key.

A topic's indicator is "<question id>|<response>", e.g. "_RFSMOK3|Yes". Values are crude prevalence, % of adults.
The national figure is the BRFSS median across the states and DC."""

from functools import cache
from urllib.parse import quote

from .census import STATES
from .http import get_json

SOURCE_NAME = "CDC BRFSS"
API = "https://data.cdc.gov/resource/dttw-5yxu.json?$limit=50000&$where={where}"


@cache
def series(spec):
    """({fips: {"abbr", "name", "years": {year: value}}}, {year: national median})"""
    qid, response = spec.split("|", 1)
    where = (f"questionid='{qid}' AND response='{response}' AND break_out='Overall' "
             f"AND data_value_type='Crude Prevalence' AND year>='2011'")
    rows = get_json(API.format(where=quote(where)))
    by_abbr = {v: k for k, v in STATES.items()}
    states, nation = {}, {}
    for r in rows:
        if r.get("data_value") in (None, ""):
            continue
        year, value = int(r["year"]), float(r["data_value"])
        if r["locationabbr"] == "US":
            nation[year] = value
        elif r["locationabbr"] in by_abbr:
            st = states.setdefault(by_abbr[r["locationabbr"]], {"abbr": r["locationabbr"],
                                                                "name": r["locationdesc"], "years": {}})
            st["years"][year] = value
    if not states:
        raise RuntimeError(f"No BRFSS rows for {spec}")
    return states, nation
