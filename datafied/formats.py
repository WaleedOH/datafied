"""Post formats. Each format turns a checked dataset into a fact sheet (the only numbers the writer may use),
extra guardrail checks, the slide pages, a fallback caption, and a one-line hint the editor uses to pick
the format that fits the data best.

ranking       cover, top 10, bottom 5 with the world figure, outro
map           cover, world map coloured in five bins, highest and lowest 5, outro
change        cover, the 10 biggest moves since 2000 (dumbbell chart), the world trend line, outro
regions       cover, the 7 World Bank regions, the top country in each region, outro
income        cover, the 4 income groups, highest and lowest 5, outro
distribution  cover, histogram of all countries with the world average marked, highest and lowest 5, outro
giants        cover, the 10 most populous countries, outro
us_peers      cover, the US next to the G7, South Korea and Australia, outro
leaders       (stories) cover, top 10 named items such as AI models or labs, outro
trend         (stories) cover, a line over time, milestones (linear scales only), outro
"""

import re
from pathlib import Path

from . import charts, checks, slides
from .flags import flag_file
from .sources import worldbank
from .topics import CHANGE_NOUNS, fmt, fmt_change

START_YEARS = (2000, 2001, 2002)   # the "change" baseline: first available of these
MIN_START_COUNTRIES = 80
MAP_IDS = set(re.findall(r'"id":"([A-Z0-9-]+)"',
                         (Path(__file__).resolve().parent.parent / "brand" / "vendor" / "world.js").read_text(encoding="utf-8")))
MAP_IDS.add("XKX")  # Kosovo is "KOS" in Natural Earth, aliased in the map script
# us-atlas state ids are 2-digit FIPS codes, the same codes the Census API uses (50 states and DC).
US_MAP_IDS = {f"{n:02d}" for n in (1, 2, 4, 5, 6, 8, 9, 10, 11, 12, 13, 15, 16, 17, 18, 19, 20, 21, 22, 23, 24, 25, 26,
                                   27, 28, 29, 30, 31, 32, 33, 34, 35, 36, 37, 38, 39, 40, 41, 42, 44, 45, 46, 47, 48,
                                   49, 50, 51, 53, 54, 55, 56)}


def years_label(rows):
    years = sorted({r["year"] for r in rows})
    return str(years[0]) if len(years) == 1 else f"{years[0]}-{years[-1]}"


def _common(topic, ds, rows):
    f = lambda v: fmt(topic.unit, v)
    return {
        "question": re.sub(r"<[^>]+>", "", topic.title_html),
        "measure": topic.subtitle,
        "unit": topic.unit_text or topic.subtitle,
        "source": f"{ds['source_name']}, {ds['indicator_name']} ({years_label(rows)})",
        "countries_compared": ds["total"],
        "entities": ds["noun"], "entity": ds["unit_noun"],
        "included": ds["filter_note"].capitalize() + ", with recent data",
        "world_figure": None if ds["world"] is None else
            {"label": topic.world_label, "value": f(ds["world"]), "year": ds["world_year"]},
    }


def _entry(topic, r):
    return {"rank": r["rank"], "country": r["country"], "value": fmt(topic.unit, r["value"]), "year": r["year"]}


def _hero(topic, r, value=None, unit=None, badge="#1"):
    return {"country": r["country"], "flag": _flag_for(r), "badge": badge,
            "value": value or fmt(topic.unit, r["value"]),
            "unit": unit if unit is not None else ("" if topic.unit in ("pct", "count", "area") else topic.unit_text)}


def _rows(rs):
    return [{"rank": r["rank"], "label": r["country"], "value": r["value"], "flag": _flag_for(r)} for r in rs]


def _count(topic, ds):
    return f"Out of {ds['total']} {ds['filter_note']}"


def _outro(ds):
    return f"Where does <span class='hl'>your {ds['unit_noun']}</span> rank?"


def _flag_for(r):
    """A country's flag, or a state's postal code badge."""
    if r.get("iso2"):
        return flag_file(r["iso2"])
    return f"abbr:{r['abbr']}" if r.get("abbr") else None


# ---------- ranking ----------

class Ranking:
    name = "ranking"
    description = "Top 10 and bottom 5 list with bars"

    @staticmethod
    def checks(topic, ds, other):
        return []

    @staticmethod
    def facts(topic, ds):
        facts = _common(topic, ds, ds["top"] + ds["bottom"])
        facts.update(format="ranking", highest_10=[_entry(topic, r) for r in ds["top"]],
                     lowest_5=[_entry(topic, r) for r in ds["bottom"]])
        facts["cover"] = {"country": ds["top"][0]["country"], "value": facts["highest_10"][0]["value"]}
        return facts

    @staticmethod
    def pages(topic, ds, facts):
        f = lambda v: fmt(topic.unit, v)
        source = f"{ds['source_name']} ({years_label(ds['top'] + ds['bottom'])})"
        scale = max(r["value"] for r in ds["top"])
        world = None if ds["world"] is None else (f"<b>{topic.world_label}</b>{ds['world_year']}", f(ds["world"]))
        return [
            slides.cover(topic.theme, topic.title_html, topic.subtitle, _hero(topic, ds["top"][0]), source, 1, 4),
            slides.ranking(topic.theme, topic.top_heading, _count(topic, ds), _rows(ds["top"]), f, source, 2, 4, scale),
            slides.ranking(topic.theme, topic.bottom_heading, _count(topic, ds), _rows(ds["bottom"]), f, source, 3, 4,
                           scale, highlight_first=False, world=world),
            slides.outro(topic.theme, _outro(ds), source, 4, 4),
        ]

    @staticmethod
    def template(facts):
        top, low = facts["highest_10"][0], facts["lowest_5"][-1]
        body = f"{top['country']} ranks first at {top['value']}."
        if facts["world_figure"]:
            body += f" The {facts['world_figure']['label'].lower()} is {facts['world_figure']['value']}."
        body += f" {low['country']} ranks last of the {facts['countries_compared']} {facts['entities']} compared, at {low['value']}."
        return f"{facts['question']}\n\n{body}\n\nWhere does your {facts['entity']} rank?"


# ---------- map ----------

def _bins(topic, values):
    """Five quantile bins. Returns thresholds and legend labels printed with the topic's format."""
    vs = sorted(values)
    cuts = [vs[int(len(vs) * q / 5)] for q in range(1, 5)]
    cuts = sorted(set(cuts))
    f = lambda v: fmt(topic.unit, v)
    labels = [f"Under {f(cuts[0])}"] + [f"{f(a)} to {f(b)}" for a, b in zip(cuts, cuts[1:])] + [f"{f(cuts[-1])} and up"]
    return cuts, labels


def _bin(v, cuts):
    return sum(v >= c for c in cuts)


class Map:
    name = "map"
    description = "Map (world, or US states) coloured by value, then highest and lowest 5"

    @staticmethod
    def checks(topic, ds, other):
        ids = US_MAP_IDS if topic.scope == "us" else MAP_IDS
        missing = [r["country"] for r in ds["rows"] if r["code"] not in ids]
        ok = len(missing) <= len(ds["rows"]) * 0.03
        return [checks.Check("map", ok, f"{len(ds['rows']) - len(missing)} of {len(ds['rows'])} {ds['noun']} on the map"
                             + (f" (missing: {', '.join(missing[:8])})" if missing else ""))]

    @staticmethod
    def facts(topic, ds):
        facts = _common(topic, ds, ds["rows"])
        cuts, labels = _bins(topic, [r["value"] for r in ds["rows"]])
        facts.update(format="map", map_legend=labels, highest_5=[_entry(topic, r) for r in ds["top"][:5]],
                     lowest_5=[_entry(topic, r) for r in ds["bottom"]])
        facts["cover"] = {"country": ds["top"][0]["country"], "value": facts["highest_5"][0]["value"]}
        return facts

    @staticmethod
    def pages(topic, ds, facts):
        f = lambda v: fmt(topic.unit, v)
        source = f"{ds['source_name']} ({years_label(ds['rows'])})"
        cuts, labels = _bins(topic, [r["value"] for r in ds["rows"]])
        scale_colors = slides.MAP_SCALE[-len(labels):]
        colors = {r["code"]: scale_colors[_bin(r["value"], cuts)] for r in ds["rows"]}
        note = (f"Grey: no recent data, or under {topic.min_population / 1e6:g} million people. "
                "Small countries are shown as dots.")
        if topic.scope == "us":
            note = "All 50 states and DC. Small states are shown as dots."
        draw = slides.us_map if topic.scope == "us" else slides.world_map
        scale = max(r["value"] for r in ds["top"])
        return [
            slides.cover(topic.theme, topic.title_html, topic.subtitle, _hero(topic, ds["top"][0]), source, 1, 4,
                         swipe="Swipe for the map →"),
            draw(topic.theme, topic.subtitle, _count(topic, ds), colors,
                             list(zip(labels, scale_colors)), source, 2, 4, note),
            slides.two_lists(topic.theme, [("Highest", _rows(ds["top"][:5]), True), ("Lowest", _rows(ds["bottom"]), False)],
                             _count(topic, ds), f, source, 3, 4, scale),
            slides.outro(topic.theme, _outro(ds), source, 4, 4),
        ]

    @staticmethod
    def template(facts):
        top, low = facts["highest_5"][0], facts["lowest_5"][-1]
        body = f"{top['country']} has the highest value on the map, at {top['value']}."
        if facts["world_figure"]:
            body += f" The {facts['world_figure']['label'].lower()} is {facts['world_figure']['value']}."
        body += f" {low['country']} has the lowest, at {low['value']}."
        return f"{facts['question']}\n\n{body}\n\nWhere does your {facts['entity']} fall on the map?"


# ---------- change since 2000 ----------

def _movers(topic, ds):
    """Countries with a baseline value, the direction the world moved, and the 10 biggest moves that way."""
    have = [r for r in ds["rows"] if r["start"] is not None]
    ws = ds["world_series"]
    w0 = next((ws[y] for y in START_YEARS if y in ws), None)
    if w0 is not None and ds["world"] is not None and ds["world"] != w0:
        rising = ds["world"] > w0
    else:
        diffs = sorted(r["value"] - r["start"] for r in have)
        rising = bool(diffs) and diffs[len(diffs) // 2] > 0
    have.sort(key=lambda r: r["value"] - r["start"], reverse=rising)
    movers = [r for r in have if (r["value"] - r["start"] > 0) == rising][:10]
    return have, movers, rising


def _start_year(ds):
    years = [r["start_year"] for r in ds["rows"] if r["start_year"]]
    return min(years) if years else START_YEARS[0]


class Change:
    name = "change"
    description = "Biggest changes since 2000 (dumbbell chart) and the world trend line"

    @staticmethod
    def checks(topic, ds, other):
        have, movers, _ = _movers(topic, ds)
        out = [checks.Check("change", len(have) >= MIN_START_COUNTRIES,
                            f"{len(have)} countries have a {START_YEARS[0]}-{START_YEARS[-1]} baseline (minimum {MIN_START_COUNTRIES})"),
               checks.Check("change", len(movers) == 10, f"{len(movers)} countries moved in the world's direction")]
        out += checks.history(movers, topic)
        baseline = [{"code": r["code"], "country": r["country"], "value": r["start"], "year": r["start_year"]} for r in movers]
        out += checks.second_source(movers, topic, other, "latest values of the movers")
        out += checks.second_source(baseline, topic, other, "baseline values of the movers")
        return out

    @staticmethod
    def facts(topic, ds):
        have, movers, rising = _movers(topic, ds)
        y0 = _start_year(ds)
        facts = _common(topic, ds, movers)
        facts["question"] = Change.title(topic, ds, rising, plain=True)
        facts["source"] = f"{ds['source_name']}, {ds['indicator_name']} ({y0}-{ds['latest_year']})"
        ws = ds["world_series"]
        # The world line starts at the first world figure from the baseline year on (some begin later than 2000).
        w0 = next(((y, ws[y]) for y in sorted(ws) if y >= y0), None)
        facts.update(
            format="change", direction="rise" if rising else "fall", period=f"{y0} to {ds['latest_year']}",
            countries_compared=len(have),
            biggest_moves=[{"country": r["country"], "from": fmt(topic.unit, r["start"]), "from_year": r["start_year"],
                            "to": fmt(topic.unit, r["value"]), "to_year": r["year"],
                            "change": fmt_change(topic.unit, r["value"] - r["start"])} for r in movers],
            world_trend=None if not (w0 and ds["world"] is not None) else
                {"from": fmt(topic.unit, w0[1]), "from_year": w0[0], "to": fmt(topic.unit, ds["world"]),
                 "to_year": ds["world_year"], "change": fmt_change(topic.unit, ds["world"] - w0[1])},
        )
        facts["cover"] = {"country": movers[0]["country"], "value": facts["biggest_moves"][0]["change"]}
        return facts

    @staticmethod
    def title(topic, ds, rising, plain=False):
        noun = CHANGE_NOUNS[topic.id]
        verb = "risen" if rising else "fallen"
        y0 = _start_year(ds)
        html = f"Where has {noun} <span class='hl'>{verb}</span> the most since {y0}?"
        return re.sub(r"<[^>]+>", "", html) if plain else html

    @staticmethod
    def pages(topic, ds, facts):
        have, movers, rising = _movers(topic, ds)
        y0, y1 = _start_year(ds), ds["latest_year"]
        source = f"{ds['source_name']} ({y0}-{y1})"
        top = movers[0]
        hero = _hero(topic, top, value=facts["biggest_moves"][0]["change"],
                     unit=f"{facts['biggest_moves'][0]['from']} → {facts['biggest_moves'][0]['to']}",
                     badge="Biggest rise" if rising else "Biggest fall")
        vals = [v for r in movers for v in (r["start"], r["value"])]
        lo, hi = min(vals), max(vals)
        pad = (hi - lo) * 0.05 or 1
        rows = [{"label": r["country"], "flag": _flag_for(r), "start": r["start"], "end": r["value"],
                 "change_text": m["change"]} for r, m in zip(movers, facts["biggest_moves"])]
        heading = f"Biggest {'rises' if rising else 'falls'}"
        count = f"Out of {len(have)} countries with data for both years"
        pages = [
            slides.cover(topic.theme, Change.title(topic, ds, rising), topic.subtitle, hero, source, 1, 4,
                         swipe="Swipe for the biggest changes →"),
            slides.dumbbell(topic.theme, heading, count, rows, lo - pad, hi + pad, y0, y1, source, 2, 4),
        ]
        points = sorted((y, v) for y, v in ds["world_series"].items() if y >= y0)
        if facts["world_trend"] and len(points) >= 5:
            pages.append(slides.world_line(topic.theme, "And the world as a whole", points,
                                           lambda v: fmt(topic.unit, v), source, 3, 4, topic.subtitle))
        else:
            pages.append(slides.ranking(topic.theme, topic.top_heading + f" in {y1}", _count(topic, ds),
                                        _rows(ds["top"]), lambda v: fmt(topic.unit, v), source, 3, 4,
                                        max(r["value"] for r in ds["top"])))
        pages.append(slides.outro(topic.theme, _outro(ds), source, 4, 4))
        return pages

    @staticmethod
    def template(facts):
        m = facts["biggest_moves"][0]
        body = (f"{m['country']} moved the most, from {m['from']} in {m['from_year']} to {m['to']} in {m['to_year']} "
                f"({m['change']}).")
        if facts["world_trend"]:
            w = facts["world_trend"]
            body += f" Worldwide, the figure went from {w['from']} to {w['to']}."
        return f"{facts['question']}\n\n{body}\n\nHow has your country changed?"


# ---------- regions and income groups (World Bank's own aggregates) ----------

def _groups(ds, codes):
    return [ds["groups"][c] for c in codes if c in ds["groups"]]


def _group_checks(topic, ds, codes, label):
    found = _groups(ds, codes)
    lo, hi = topic.value_range
    bad = [g["name"] for g in found if not lo <= g["value"] <= hi]
    stale = [g["name"] for g in found if g["year"] < ds["latest_year"] - RECENT]
    return [checks.Check(label, len(found) == len(codes), f"{len(found)} of {len(codes)} {label} figures available"),
            checks.Check(label, not bad, "group values inside plausible range" if not bad else f"out of range: {bad}"),
            checks.Check(label, not stale, "group figures are recent" if not stale else f"old figures: {stale}")]


RECENT = 2
GROUP_NOTE = "World Bank figures for each group, covering all its countries."


def _group_entry(topic, g):
    return {"group": g["official"], "value": fmt(topic.unit, g["value"]), "year": g["year"]}


def _group_hero(topic, g, badge):
    return {"country": g["name"], "flag": None, "badge": badge, "value": fmt(topic.unit, g["value"]),
            "unit": "" if topic.unit in ("pct", "count", "area") else topic.unit_text}


def _world_card(topic, ds):
    return None if ds["world"] is None else (f"<b>{topic.world_label}</b>{ds['world_year']}", fmt(topic.unit, ds["world"]))


class Regions:
    name = "regions"
    description = "Bar chart of the 7 world regions, then the top country in each region"

    @staticmethod
    def checks(topic, ds, other):
        return _group_checks(topic, ds, worldbank.REGIONS, "regions")

    @staticmethod
    def hint(topic, ds):
        gs = sorted(_groups(ds, worldbank.REGIONS), key=lambda g: g["value"], reverse=True)
        return f"Highest region {gs[0]['name']} {fmt(topic.unit, gs[0]['value'])}, lowest {gs[-1]['name']} {fmt(topic.unit, gs[-1]['value'])}"

    @staticmethod
    def leaders(ds):
        best = {}
        for r in ds["rows"]:  # rows are sorted high to low, so the first per region is its leader
            best.setdefault(r["region"], r)
        return [best[c] for c in worldbank.REGIONS if c in best]

    @staticmethod
    def facts(topic, ds):
        gs = sorted(_groups(ds, worldbank.REGIONS), key=lambda g: g["value"], reverse=True)
        facts = _common(topic, ds, gs)
        facts.update(format="regions", included=GROUP_NOTE, regions=[_group_entry(topic, g) for g in gs],
                     top_country_per_region=[{"region": worldbank.SHORT_NAMES[r["region"]], **_entry(topic, r)}
                                             for r in Regions.leaders(ds)])
        facts["cover"] = {"country": gs[0]["name"], "value": facts["regions"][0]["value"]}
        return facts

    @staticmethod
    def pages(topic, ds, facts):
        f = lambda v: fmt(topic.unit, v)
        gs = sorted(_groups(ds, worldbank.REGIONS), key=lambda g: g["value"], reverse=True)
        source = f"{ds['source_name']} ({years_label(gs)})"
        leaders = sorted(Regions.leaders(ds), key=lambda r: r["value"], reverse=True)
        return [
            slides.cover(topic.theme, topic.title_html, "By world region: " + topic.subtitle,
                         _group_hero(topic, gs[0], "Top region"), source, 1, 4, swipe="Swipe for every region →"),
            slides.bars(topic.theme, "By region", GROUP_NOTE, [{"label": g["name"], "value": g["value"]} for g in gs],
                        f, source, 2, 4, max(g["value"] for g in gs), world=_world_card(topic, ds)),
            slides.bars(topic.theme, "Top country in each region", _count(topic, ds),
                        [{"label": r["country"], "value": r["value"], "flag": _flag_for(r),
                          "sub": worldbank.SHORT_NAMES[r["region"]]} for r in leaders],
                        f, source, 3, 4, max(r["value"] for r in leaders)),
            slides.outro(topic.theme, "How does <span class='hl'>your region</span> compare?", source, 4, 4),
        ]

    @staticmethod
    def template(facts):
        top, low = facts["regions"][0], facts["regions"][-1]
        body = f"{top['group']} has the highest figure, at {top['value']}. {low['group']} has the lowest, at {low['value']}."
        if facts["world_figure"]:
            body += f" The {facts['world_figure']['label'].lower()} is {facts['world_figure']['value']}."
        return f"{facts['question']}\n\n{body}\n\nHow does your region compare?"


class Income:
    name = "income"
    description = "Bar chart comparing high, upper-middle, lower-middle and low income countries"

    @staticmethod
    def checks(topic, ds, other):
        return _group_checks(topic, ds, worldbank.INCOME_GROUPS, "income groups")

    @staticmethod
    def hint(topic, ds):
        g = ds["groups"]
        return f"High income {fmt(topic.unit, g['HIC']['value'])} vs low income {fmt(topic.unit, g['LIC']['value'])}"

    @staticmethod
    def facts(topic, ds):
        gs = _groups(ds, worldbank.INCOME_GROUPS)
        facts = _common(topic, ds, gs)
        facts["question"] = "How do rich and poor countries compare?"
        top = max(gs, key=lambda g: g["value"])
        facts.update(format="income", included=GROUP_NOTE, income_groups=[_group_entry(topic, g) for g in gs],
                     highest_5=[_entry(topic, r) for r in ds["top"][:5]], lowest_5=[_entry(topic, r) for r in ds["bottom"]])
        facts["cover"] = {"country": top["name"], "value": fmt(topic.unit, top["value"])}
        return facts

    @staticmethod
    def pages(topic, ds, facts):
        f = lambda v: fmt(topic.unit, v)
        gs = _groups(ds, worldbank.INCOME_GROUPS)
        top = max(gs, key=lambda g: g["value"])
        source = f"{ds['source_name']} ({years_label(gs)})"
        return [
            slides.cover(topic.theme, "How do <span class='hl'>rich and poor</span> countries compare?", topic.subtitle,
                         _group_hero(topic, top, "Highest group"), source, 1, 4, swipe="Swipe for all four groups →"),
            slides.bars(topic.theme, "By income group", GROUP_NOTE, [{"label": g["name"], "value": g["value"]} for g in gs],
                        f, source, 2, 4, max(g["value"] for g in gs), world=_world_card(topic, ds)),
            slides.two_lists(topic.theme, [("Highest", _rows(ds["top"][:5]), True), ("Lowest", _rows(ds["bottom"]), False)],
                             _count(topic, ds), f, source, 3, 4, max(r["value"] for r in ds["top"])),
            slides.outro(topic.theme, _outro(ds), source, 4, 4),
        ]

    @staticmethod
    def template(facts):
        g = {x["group"]: x for x in facts["income_groups"]}
        hi, lo = facts["income_groups"][0], facts["income_groups"][-1]
        body = f"{hi['group']} countries: {hi['value']}. {lo['group']} countries: {lo['value']}."
        return f"{facts['question']}\n\n{body}\n\nWhere does your country fit?"


# ---------- distribution ----------

def _hist(ds, n=8):
    vals = [r["value"] for r in ds["rows"]]
    lo, hi = min(vals), max(vals)
    w = (hi - lo) / n or 1
    bins = []
    for i in range(n):
        a, b = lo + i * w, lo + (i + 1) * w
        bins.append((a, b, sum(a <= v < b or (i == n - 1 and v == hi) for v in vals)))
    return bins


class Distribution:
    name = "distribution"
    description = "Histogram of how all countries spread out, with the world figure marked"

    @staticmethod
    def checks(topic, ds, other):
        bins = _hist(ds)
        return [checks.Check("distribution", sum(c for *_, c in bins) == ds["total"], "every country falls in a bar")]

    @staticmethod
    def hint(topic, ds):
        a, b, c = max(_hist(ds), key=lambda x: x[2])
        return f"{ds['total']} {ds['noun']}; the largest group, {c} {ds['noun']}, sits between {fmt(topic.unit, a)} and {fmt(topic.unit, b)}"

    @staticmethod
    def facts(topic, ds):
        bins = _hist(ds)
        facts = _common(topic, ds, ds["rows"])
        facts["question"] = f"How do {ds['total']} {ds['noun']} compare?"
        facts.update(format="distribution", bars=[{"from": fmt(topic.unit, a), "to": fmt(topic.unit, b), "count": c}
                                                  for a, b, c in bins],
                     highest_5=[_entry(topic, r) for r in ds["top"][:5]], lowest_5=[_entry(topic, r) for r in ds["bottom"]])
        facts["cover"] = {"country": ds["top"][0]["country"], "value": facts["highest_5"][0]["value"]}
        return facts

    @staticmethod
    def pages(topic, ds, facts):
        f = lambda v: fmt(topic.unit, v)
        source = f"{ds['source_name']} ({years_label(ds['rows'])})"
        marker = None
        if ds["world"] is not None and topic.world_label == "World average":
            marker = (ds["world"], f"world average ({f(ds['world'])})")
        low, high = ds["bottom"][-1], ds["top"][0]
        return [
            slides.cover(topic.theme, f"How do <span class='hl'>{ds['total']} {ds['noun']}</span> compare?", topic.subtitle,
                         _hero(topic, high), source, 1, 4, swipe="Swipe to see the spread →"),
            slides.histogram(topic.theme, f"Number of {ds['noun']}", topic.subtitle, _hist(ds), f, source, 2, 4,
                             marker=marker, ends=((low["country"], f(low["value"])), (high["country"], f(high["value"])))),
            slides.two_lists(topic.theme, [("Highest", _rows(ds["top"][:5]), True), ("Lowest", _rows(ds["bottom"]), False)],
                             _count(topic, ds), f, source, 3, 4, max(r["value"] for r in ds["top"])),
            slides.outro(topic.theme, _outro(ds), source, 4, 4),
        ]

    @staticmethod
    def template(facts):
        top, low = facts["highest_5"][0], facts["lowest_5"][-1]
        biggest = max(facts["bars"], key=lambda b: b["count"])
        body = (f"The largest group, {biggest['count']} {facts['entities']}, sits between {biggest['from']} and {biggest['to']}. "
                f"{top['country']} is highest at {top['value']}; {low['country']} is lowest at {low['value']}.")
        return f"{facts['question']}\n\n{body}\n\nWhere does your {facts['entity']} fall?"


# ---------- the 10 most populous countries ----------

def _giants(ds):
    """The 10 most populous countries (or states) that have data. ds["pop_order"] lists every one by population,
    with or without data, so a missing giant shows up in the check instead of being silently replaced."""
    by_code = {r["code"]: r for r in ds["rows"]}
    return [by_code[c] for c in ds["pop_order"][:10] if c in by_code]


class Giants:
    name = "giants"
    description = "Bar chart of how the 10 most populous countries (or states) compare"

    @staticmethod
    def checks(topic, ds, other):
        gs = _giants(ds)
        return ([checks.Check("giants", len(gs) >= 9, f"{len(gs)} of the 10 most populous {ds['noun']} have data")]
                + checks.history(gs, topic) + checks.second_source(gs, topic, other, "values of the 10 most populous"))

    @staticmethod
    def hint(topic, ds):
        gs = sorted(_giants(ds), key=lambda r: r["value"], reverse=True)
        return f"Highest {gs[0]['country']} {fmt(topic.unit, gs[0]['value'])}, lowest {gs[-1]['country']} {fmt(topic.unit, gs[-1]['value'])}"

    @staticmethod
    def facts(topic, ds):
        gs = sorted(_giants(ds), key=lambda r: r["value"], reverse=True)
        facts = _common(topic, ds, gs)
        facts["question"] = f"How do the 10 most populous {ds['noun']} compare?"
        facts.update(format="giants", included=f"The 10 {ds['noun']} with the largest populations that have data",
                     most_populous=[{"country": r["country"], "value": fmt(topic.unit, r["value"]), "year": r["year"],
                                     "rank_among_all": r["rank"]} for r in gs])
        facts["cover"] = {"country": gs[0]["country"], "value": facts["most_populous"][0]["value"]}
        return facts

    @staticmethod
    def pages(topic, ds, facts):
        f = lambda v: fmt(topic.unit, v)
        gs = sorted(_giants(ds), key=lambda r: r["value"], reverse=True)
        source = f"{ds['source_name']} ({years_label(gs)})"
        rows = [{"label": r["country"], "value": r["value"], "flag": _flag_for(r),
                 "sub": f"#{r['rank']} of {ds['total']}"} for r in gs]
        return [
            slides.cover(topic.theme, f"How do the <span class='hl'>10 most populous</span> {ds['noun']} compare?",
                         topic.subtitle, _hero(topic, gs[0], badge="Top of the 10"), source, 1, 3,
                         swipe="Swipe for all ten →"),
            slides.bars(topic.theme, "The 10 most populous",
                        (f"{topic.world_label}: {f(ds['world'])} ({ds['world_year']}). " if ds["world"] is not None else "")
                        + f"Rank shown is out of {ds['total']} {ds['noun']}",
                        rows, f, source, 2, 3, max(r["value"] for r in gs)),
            slides.outro(topic.theme, _outro(ds), source, 3, 3),
        ]

    @staticmethod
    def template(facts):
        top, low = facts["most_populous"][0], facts["most_populous"][-1]
        body = f"Among the 10 most populous {facts['entities']}, {top['country']} is highest at {top['value']} and {low['country']} is lowest at {low['value']}."
        return f"{facts['question']}\n\n{body}\n\nWhich result surprised you?"


# ---------- the US next to its peers ----------

# Other large, rich democracies the US is usually compared with: the rest of the G7, plus South Korea and Australia.
US_PEERS = ["USA", "CAN", "GBR", "FRA", "DEU", "ITA", "JPN", "KOR", "AUS"]


def _peers(ds):
    by_code = {r["code"]: r for r in ds["rows"]}
    return [by_code[c] for c in US_PEERS if c in by_code]


class UsPeers:
    name = "us_peers"
    description = "Bar chart of the US next to other large rich democracies (G7, South Korea, Australia), with its world rank"
    scope = "us"

    @staticmethod
    def checks(topic, ds, other):
        ps = _peers(ds)
        has_us = any(r["code"] == "USA" for r in ps)
        return ([checks.Check("us_peers", has_us and len(ps) >= 8, f"US {'has' if has_us else 'missing'}; {len(ps)} of {len(US_PEERS)} peers have data")]
                + checks.history(ps, topic) + checks.second_source(ps, topic, other, "values of the US and its peers"))

    @staticmethod
    def hint(topic, ds):
        ps = sorted(_peers(ds), key=lambda r: r["value"], reverse=True)
        us = next(r for r in ps if r["code"] == "USA")
        return (f"US {fmt(topic.unit, us['value'])}, #{ps.index(us) + 1} of {len(ps)} peers and #{us['rank']} of {ds['total']} countries; "
                f"peers range {fmt(topic.unit, ps[-1]['value'])} to {fmt(topic.unit, ps[0]['value'])}")

    @staticmethod
    def facts(topic, ds):
        ps = sorted(_peers(ds), key=lambda r: r["value"], reverse=True)
        us = next(r for r in ps if r["code"] == "USA")
        facts = _common(topic, ds, ps)
        facts["question"] = "How does the US compare with other rich democracies?"
        facts.update(format="us_peers", included="The US, the rest of the G7, South Korea and Australia",
                     united_states={"value": fmt(topic.unit, us["value"]), "year": us["year"],
                                    "rank_among_peers": ps.index(us) + 1, "peers_compared": len(ps),
                                    "rank_among_all_countries": us["rank"]},
                     peers=[_entry(topic, r) for r in ps])
        facts["cover"] = {"country": "United States", "value": facts["united_states"]["value"]}
        return facts

    @staticmethod
    def pages(topic, ds, facts):
        f = lambda v: fmt(topic.unit, v)
        ps = sorted(_peers(ds), key=lambda r: r["value"], reverse=True)
        us = next(r for r in ps if r["code"] == "USA")
        source = f"{ds['source_name']} ({years_label(ps)})"
        rows = [{"label": r["country"], "value": r["value"], "flag": _flag_for(r), "sub": f"#{r['rank']} in the world"}
                for r in ps]
        world = f"{topic.world_label}: {f(ds['world'])} ({ds['world_year']}). " if ds["world"] is not None else ""
        return [
            slides.cover(topic.theme, "How does the <span class='hl'>US</span> compare?", topic.subtitle,
                         _hero(topic, us, badge=f"#{ps.index(us) + 1} of {len(ps)} peers"), source, 1, 3,
                         swipe="Swipe for the comparison →"),
            slides.bars(topic.theme, "The US and its peers", world + f"World rank out of {ds['total']} countries",
                        rows, f, source, 2, 3, max(r["value"] for r in ps), highlight="United States"),
            slides.outro(topic.theme, "Does this <span class='hl'>surprise</span> you?", source, 3, 3),
        ]

    @staticmethod
    def template(facts):
        u = facts["united_states"]
        top = facts["peers"][0]
        body = (f"The US comes in at {u['value']}, number {u['rank_among_peers']} of the {u['peers_compared']} countries "
                f"compared and number {u['rank_among_all_countries']} in the world. {top['country']} is highest at {top['value']}.")
        return f"{facts['question']}\n\n{body}\n\nDoes this surprise you?"


# ---------- stories (stories.py): leaders and trend ----------

def _story_source(story, ds, period):
    return f"{ds['source_name']}, {story.subtitle} ({period})"


def _ranked(story, items):
    """Ranks with ties: equal printed values share a rank."""
    out = []
    for i, it in enumerate(items, 1):
        tied = out and fmt(story.unit, it["value"]) == fmt(story.unit, items[i - 2]["value"])
        out.append({**it, "rank": out[-1]["rank"] if tied else i})
    return out


def _story_unit(story):
    return "" if story.unit in ("pct", "count") and not story.unit_label else story.unit_text


class Leaders:
    name = "leaders"
    description = "Top 10 bar chart of named items (AI models, labs, machines, countries or regions)"

    @staticmethod
    def checks(story, ds, other):
        return []

    @staticmethod
    def hint(story, ds):
        it = ds["items"]
        return f"Leader: {it[0]['label']} {fmt(story.unit, it[0]['value'])}; {len(it)} shown"

    @staticmethod
    def facts(story, ds):
        items = _ranked(story, ds["items"])
        facts = {
            "question": re.sub(r"<[^>]+>", "", story.title_html), "measure": story.subtitle,
            "unit": story.unit_text or story.subtitle, "source": _story_source(story, ds, ds["period"]),
            "format": "leaders", "data_as_of": ds["as_of"], "included": ds["count_line"],
            "entities": "entries", "entity": "entry", "world_figure": None,
            "top": [{"rank": it["rank"], "name": it["label"], "value": fmt(story.unit, it["value"]),
                     **({"detail": it["sub"]} if it.get("sub") else {}),
                     **({"flag_shown": it["country"]} if it.get("country") else {})} for it in items],
            "flags": "Each flag is the country where the developer or owner is based (from the source)"
                     if any(it.get("country") for it in items) else None,
        }
        facts["cover"] = {"country": items[0]["label"], "value": facts["top"][0]["value"]}
        return facts

    @staticmethod
    def pages(story, ds, facts):
        f = lambda v: fmt(story.unit, v)
        items = _ranked(story, ds["items"])
        source = f"{ds['source_name']} ({ds['period']})"
        top = items[0]
        hero = {"country": top["label"], "flag": flag_file(top["iso2"]) if top.get("iso2") else None,
                "badge": "#1", "value": f(top["value"]), "unit": _story_unit(story)}
        rows = [{"label": it["label"], "value": it["value"], "sub": it.get("sub"),
                 **({"flag": flag_file(it["iso2"])} if any(i.get("iso2") for i in items) else {})} for it in items]
        heading = f"Top {len(items)}" if len(items) > 1 else "The leader"
        return [
            slides.cover(story.theme, story.title_html, story.subtitle, hero, source, 1, 3,
                         swipe="Swipe for the top 10 →" if len(items) >= 10 else "Swipe for the list →"),
            slides.bars(story.theme, heading, ds["count_line"], rows, f, source, 2, 3,
                        max(it["value"] for it in items), highlight=top["label"]),
            slides.outro(story.theme, "Which of these <span class='hl'>surprises</span> you?", source, 3, 3),
        ]

    @staticmethod
    def template(facts):
        t = facts["top"]
        body = f"{t[0]['name']} ranks first at {t[0]['value']}."
        if len(t) > 1:
            body += f" {t[1]['name']} follows at {t[1]['value']}."
        return f"{facts['question']}\n\n{body}\n\nWhich of these surprises you?"


def _milestones(points, n=6):
    """Up to n points at round years (every 25, 10, 5 or 1 years, depending on the span), plus the latest.
    Short series (up to 8 years) are shown in full, so no year is silently skipped."""
    if len(points) <= 8:
        return list(points)
    have = dict(points)
    (y0, _), (y1, _) = points[0], points[-1]
    for step in (50, 25, 10, 5, 2, 1):
        rounds = [y for y in range(y0 - y0 % step + (step if y0 % step else 0), y1, step) if y in have]
        if y0 in have and y0 not in rounds and (not rounds or rounds[0] - y0 >= step / 2):
            rounds.insert(0, y0)
        if len(rounds) >= n - 2:
            break
    if len(rounds) > n - 1:
        keep = [round(i * (len(rounds) - 1) / (n - 2)) for i in range(n - 1)]
        rounds = [rounds[i] for i in sorted(set(keep))]
    years = rounds + ([y1] if y1 - rounds[-1] >= 1 else [])
    return [(y, have[y]) for y in years]


class Trend:
    name = "trend"
    description = "Line chart over time with the first and latest values, and milestones along the way"

    @staticmethod
    def checks(story, ds, other):
        return []

    @staticmethod
    def hint(story, ds):
        (y0, v0), (y1, v1) = ds["points"][0], ds["points"][-1]
        return f"{y0}: {fmt(story.unit, v0)} → {y1}: {fmt(story.unit, v1)}"

    @staticmethod
    def facts(story, ds):
        f = lambda v: fmt(story.unit, v)
        pts, labels = ds["points"], ds["labels"]
        (y0, v0), (y1, v1) = pts[0], pts[-1]
        hi, lo = max(pts, key=lambda p: p[1]), min(pts, key=lambda p: p[1])
        entry = lambda y, v: {"year": y, "value": f(v), **({"detail": labels[y]} if y in labels else {})}
        facts = {
            "question": re.sub(r"<[^>]+>", "", story.title_html), "measure": story.subtitle,
            "unit": story.unit_text or story.subtitle, "source": _story_source(story, ds, f"{y0}-{y1}"),
            "format": "trend", "period": f"{y0} to {y1}", "included": ds["count_line"], "world_figure": None,
            "entities": "years", "entity": "year",
            "first": entry(y0, v0), "latest": entry(y1, v1), "highest": entry(*hi), "lowest": entry(*lo),
            "milestones": [entry(y, v) for y, v in _milestones(pts)],
        }
        if story.log and v0 > 0:
            facts["growth"] = f"{v1 / v0:,.0f} times the {y0} level"
        else:
            facts["change"] = fmt_change(story.unit, v1 - v0)
        facts["cover"] = {"country": Trend.hero_name(story, ds), "value": f(v1)}
        return facts

    @staticmethod
    def hero_name(story, ds):
        y1 = ds["points"][-1][0]
        return ds["labels"][y1].split(" (")[0] if y1 in ds["labels"] else story.hero_label

    @staticmethod
    def pages(story, ds, facts):
        f = lambda v: fmt(story.unit, v)
        pts = ds["points"]
        (y0, v0), (y1, v1) = pts[0], pts[-1]
        source = f"{ds['source_name']} ({y0}-{y1})"
        hero = {"country": Trend.hero_name(story, ds), "flag": None, "badge": str(y1), "value": f(v1),
                "unit": _story_unit(story)}
        line = slides.world_line(story.theme, f"{y0} to {y1}", pts, f, source, 2, 4, ds["count_line"], log=story.log)
        pages = [slides.cover(story.theme, story.title_html, story.subtitle, hero, source, 1, 4,
                              swipe="Swipe for the full history →"), line]
        if not story.log:  # bars on a linear scale; on a log scale they would hide the early values
            ms = _milestones(pts)
            rows = [{"label": str(y), "value": v, "sub": ds["labels"].get(y)} for y, v in ms]
            pages.append(slides.bars(story.theme, "Along the way", "Selected years", rows, f, source, 3, 4,
                                     max(v for _, v in ms), highlight=str(y1)))
        pages.append(slides.outro(story.theme, "What do you think comes <span class='hl'>next</span>?", source, 4, 4))
        return pages

    @staticmethod
    def template(facts):
        a, b = facts["first"], facts["latest"]
        return (f"{facts['question']}\n\nIn {a['year']} the figure was {a['value']}. By {b['year']} it was {b['value']}."
                "\n\nWhat do you think comes next?")

# ---------- AI capability stories (stories_ai.py): race, records, heatmap, scatter, donut ----------

def _q(story):
    return re.sub(r"<[^>]+>", "", story.title_html)


def _story_hero(story, name, value, badge, iso2=None):
    return {"country": name, "flag": flag_file(iso2) if iso2 else None, "badge": badge, "value": value,
            "unit": _story_unit(story)}


def _yr(x):
    return int(x)


def _story_pages(story, ds, hero, chart, heading, swipe, note=None, outro="What do you <span class='hl'>expect</span> next?"):
    source = f"{ds['source_name']} ({ds['period']})"
    return [
        slides.cover(story.theme, story.title_html, story.subtitle, hero, source, 1, 3, swipe=swipe),
        slides.chart_page(story.theme, heading, ds["count_line"], chart, source, 2, 3, note),
        slides.outro(story.theme, outro, source, 3, 3),
    ]


def _base_facts(story, ds, fmt_name):
    return {"question": _q(story), "measure": story.subtitle, "unit": story.unit_text or story.subtitle,
            "source": f"{ds['source_name']}, {story.subtitle} ({ds['period']})", "format": fmt_name,
            "data_as_of": ds["as_of"], "included": ds["count_line"], "world_figure": None,
            "entities": "entries", "entity": "entry"}


class Race:
    name = "race"
    description = "Race chart: two to five lines over time (labs, countries, open vs closed), each ending in its value"

    @staticmethod
    def checks(story, ds, other):
        return []

    @staticmethod
    def hint(story, ds):
        return "; ".join(f"{s['name']} {fmt(story.unit, s['points'][-1][1])}" for s in ds["series"])

    @staticmethod
    def facts(story, ds):
        f = lambda v: fmt(story.unit, v)
        facts = _base_facts(story, ds, "race")
        series = sorted(ds["series"], key=lambda s: -s["points"][-1][1])
        month = lambda x: f"{['Jan', 'Feb', 'Mar', 'Apr', 'May', 'Jun', 'Jul', 'Aug', 'Sep', 'Oct', 'Nov', 'Dec'][min(11, int((x % 1) * 12))]} {int(x)}"
        facts["lines"] = [{"name": s["name"], "first_value": f(s["points"][0][1]), "line_starts": month(s["points"][0][0]),
                           "latest": f(s["points"][-1][1])} for s in series]
        facts["note"] = "Each line starts at the first month that group released a scored model; lines may start at different times."
        lead, second = series[0], series[1]
        facts["leader"] = lead["name"]
        facts["gap_to_second"] = fmt_change(story.unit, lead["points"][-1][1] - second["points"][-1][1])
        facts["cover"] = {"country": lead["name"], "value": f(lead["points"][-1][1])}
        facts["preview"] = [f"{s['name']} {f(s['points'][-1][1])}" for s in series]
        return facts

    @staticmethod
    def pages(story, ds, facts):
        f = lambda v: fmt(story.unit, v)
        lead = max(ds["series"], key=lambda s: s["points"][-1][1])
        chart = charts.race(ds["series"], 920, 620, f)
        from .stories import iso2_of
        hero = _story_hero(story, lead["name"], f(lead["points"][-1][1]), "In the lead", iso2_of(lead["name"]))
        return _story_pages(story, ds, hero, chart, f"{_yr(ds['series'][0]['points'][0][0])} to now",
                            "Swipe for the race →")

    @staticmethod
    def template(facts):
        l = facts["lines"]
        return (f"{facts['question']}\n\n{l[0]['name']} leads at {l[0]['latest']}, ahead of {l[1]['name']} at "
                f"{l[1]['latest']}.\n\nWhat do you expect next?")


class Records:
    name = "records"
    description = "Record chart: every model as a dot over time, with a step line rising at each new record"

    @staticmethod
    def checks(story, ds, other):
        return []

    @staticmethod
    def hint(story, ds):
        r = ds["records"]
        return f"{len(r)} records; latest {r[-1][2]} {fmt(story.unit, r[-1][1])}"

    @staticmethod
    def facts(story, ds):
        f = lambda v: fmt(story.unit, v)
        facts = _base_facts(story, ds, "records")
        recs = ds["records"]
        facts["records"] = [{"model": n, "value": f(v), "year": _yr(x)} for x, v, n in recs[-6:]]
        facts["record_count"] = len(recs)
        facts["first_record"] = {"model": recs[0][2], "value": f(recs[0][1]), "year": _yr(recs[0][0])}
        facts["current_record"] = {"model": recs[-1][2], "value": f(recs[-1][1]), "year": _yr(recs[-1][0])}
        if ds.get("log", story.log) and recs[0][1] > 0:
            facts["growth"] = f"{recs[-1][1] / recs[0][1]:,.0f} times the first record"
            facts["scale"] = "logarithmic: each gridline is ten times the one below"
        facts["cover"] = {"country": recs[-1][2], "value": f(recs[-1][1])}
        facts["preview"] = [f"{n} {f(v)}" for _, v, n in recs[-3:]]
        return facts

    @staticmethod
    def pages(story, ds, facts):
        f = lambda v: fmt(story.unit, v)
        rec = ds["records"][-1]
        chart = charts.records(ds["points"], ds["records"], 920, 640, f, log=ds.get("log", story.log))
        hero = _story_hero(story, rec[2], f(rec[1]), "Current record")
        return _story_pages(story, ds, hero, chart, "Every new record", "Swipe for every record →",
                            note="Grey dots: every model. Mint line: the best so far.")

    @staticmethod
    def template(facts):
        c = facts["current_record"]
        return f"{facts['question']}\n\nThe current record is {c['model']} at {c['value']}.\n\nWhat do you expect next?"


class Heatmap:
    name = "heatmap"
    description = "Heatmap: leading models (rows) by skills (columns), darker = higher score, best in each column ringed"

    @staticmethod
    def checks(story, ds, other):
        return []

    @staticmethod
    def hint(story, ds):
        return f"{len(ds['rows'])} models x {len(ds['cols'])} skills"

    @staticmethod
    def texts(story, ds):
        return [["n/a" if v is None else f"{v:.0f}%" for v in row] for row in ds["cells"]]

    @staticmethod
    def facts(story, ds):
        facts = _base_facts(story, ds, "heatmap")
        texts = Heatmap.texts(story, ds)
        facts["models"] = [{"model": m, "lab": lab, "scores": dict(zip(ds["cols"], t))}
                           for m, lab, t in zip(ds["rows"], ds["labs"], texts)]
        facts["skills"] = {c: b for c, b in zip(ds["cols"], ds["benchmarks"])}
        best = {}
        for j, c in enumerate(ds["cols"]):
            vals = [(row[j], ds["rows"][i]) for i, row in enumerate(ds["cells"]) if row[j] is not None]
            if vals:
                top = max(v for v, _ in vals)
                best[c] = {"models": [m for v, m in vals if v == top], "score": f"{top:.0f}%"}
        facts["best_per_skill"] = best
        facts["note"] = ("Brighter cells mean higher scores. Scores are rounded to whole percent; the best in each "
                         "column is ringed (ties are all ringed). n/a means no score is available for that model and test.")
        led = {m: sum(m in b["models"] for b in best.values()) for m in ds["rows"]}
        top = max(ds["rows"], key=lambda m: (led[m], -ds["rows"].index(m)))
        facts["skills_led"] = {m: n for m, n in led.items() if n}
        facts["cover"] = {"country": top, "value": f"{led[top]} of {len(ds['cols'])}"}
        facts["preview"] = [f"{c}: {b['models'][0]} {b['score']}" for c, b in list(best.items())[:3]]
        return facts

    @staticmethod
    def pages(story, ds, facts):
        texts = Heatmap.texts(story, ds)
        shade = [[None if v is None else v / 100 for v in row] for row in ds["cells"]]
        svg, _ = charts.heatmap(ds["rows"], ds["cols"], shade, texts, 920)
        first = facts["cover"]
        hero = _story_hero(story, first["country"], first["value"], "Skills led")
        hero["unit"] = "skills where it scores highest"
        return _story_pages(story, ds, hero, svg, "Six skills, six labs", "Swipe for every skill →",
                            note="Brighter = higher score. Ringed: best in each column. n/a: no score available.")

    @staticmethod
    def template(facts):
        lines = [f"{c}: {b['models'][0]} ({b['score']})" for c, b in facts["best_per_skill"].items()]
        return f"{facts['question']}\n\n" + "\n".join(lines) + "\n\nWhich result surprises you?"


class Scatter:
    name = "scatter"
    description = "Scatter plot: every model by release date and score, coloured by group, the leaders called out"

    @staticmethod
    def checks(story, ds, other):
        return []

    @staticmethod
    def hint(story, ds):
        return f"{len(ds['points'])} models; called out: " + ", ".join(t for _, _, t in ds["labels"])

    @staticmethod
    def facts(story, ds):
        f = lambda v: fmt(story.unit, v)
        facts = _base_facts(story, ds, "scatter")
        facts["models_plotted"] = len(ds["points"])
        facts["groups"] = {g: sum(p[2] == g for p in ds["points"]) for g in ds["groups"]}
        facts["called_out"] = [{"model": t, "value": f(y), "year": _yr(x)} for x, y, t in ds["labels"]]
        facts["cover"] = {"country": ds["labels"][0][2], "value": f(ds["labels"][0][1])}
        facts["preview"] = [f"{t} {f(y)}" for _, y, t in ds["labels"]]
        return facts

    @staticmethod
    def pages(story, ds, facts):
        f = lambda v: fmt(story.unit, v)
        svg = charts.scatter(ds["points"], ds["groups"], 920, 600, f, labels=ds["labels"])
        lab = ds["labels"][0]
        hero = _story_hero(story, lab[2], f(lab[1]), "Highest")
        legend = charts.legend(list(ds["groups"].items()))
        return _story_pages(story, ds, hero, svg + legend, "Every model", "Swipe for every model →")

    @staticmethod
    def template(facts):
        c = facts["called_out"][0]
        return f"{facts['question']}\n\n{c['model']} scores highest at {c['value']}.\n\nWhat do you expect next?"


class Donut:
    name = "donut"
    description = "Donut chart: how a total splits between labs or groups"

    @staticmethod
    def checks(story, ds, other):
        return []

    @staticmethod
    def hint(story, ds):
        return ", ".join(f"{l} {v}" for l, v in ds["slices"][:3])

    @staticmethod
    def facts(story, ds):
        facts = _base_facts(story, ds, "donut")
        total = sum(v for _, v in ds["slices"])
        facts["total"] = total
        facts["slices"] = [{"name": l, "count": v, "share": f"{100 * v / total:.0f}%"} for l, v in ds["slices"]]
        top = ds["slices"][0]
        facts["cover"] = {"country": top[0], "value": str(top[1])}
        facts["preview"] = [f"{l} {v}" for l, v in ds["slices"][:3]]
        return facts

    @staticmethod
    def pages(story, ds, facts):
        cols = charts.PALETTE
        slices = [(l, v, cols[i % len(cols)]) for i, (l, v) in enumerate(ds["slices"])]
        svg = f"<div style='display:flex;justify-content:center'>{charts.donut(slices, 560, ds['center'], ds['center_small'])}</div>"
        legend = charts.legend([(f"{s['name']}: {s['count']} ({s['share']})", c)
                                for s, (_, _, c) in zip(facts["slices"], slices)])
        top = ds["slices"][0]
        hero = _story_hero(story, top[0], str(top[1]), "#1")
        return _story_pages(story, ds, hero, svg + legend, "Who built them", "Swipe for the split →",
                            outro="Does this <span class='hl'>surprise</span> you?")

    @staticmethod
    def template(facts):
        s = facts["slices"]
        return (f"{facts['question']}\n\n{s[0]['name']} built {s[0]['count']} of the {facts['total']}, "
                f"{s[1]['name']} {s[1]['count']}.\n\nDoes this surprise you?")

# Hints for the first three formats, defined here so every format sits in one table.
Ranking.hint = staticmethod(lambda topic, ds: f"From {ds['bottom'][-1]['country']} {fmt(topic.unit, ds['bottom'][-1]['value'])} "
                                              f"to {ds['top'][0]['country']} {fmt(topic.unit, ds['top'][0]['value'])}")
Map.hint = staticmethod(lambda topic, ds: f"Colours all {ds['total']} {ds['noun']} in five bands; shows geographic patterns")
Change.hint = staticmethod(lambda topic, ds: (lambda f: f"Biggest move: {f['biggest_moves'][0]['country']} "
                                                       f"{f['biggest_moves'][0]['change']} since {f['biggest_moves'][0]['from_year']}"
                                                       + (f"; world {f['world_trend']['from']} to {f['world_trend']['to']}"
                                                          if f['world_trend'] else ""))(Change.facts(topic, ds)))

FORMATS = {f.name: f for f in (Ranking, Map, Change, Regions, Income, Distribution, Giants, UsPeers, Leaders, Trend,
                               Race, Records, Heatmap, Scatter, Donut)}


def post_scope(topic, format_name):
    """'us' when the post is about the US (a US state topic, or the US-vs-peers format), else 'world'."""
    return "us" if topic.scope == "us" or format_name == "us_peers" else "world"
