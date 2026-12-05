"""Deterministic guardrails. Every check returns a Check; a post goes out only if all of them pass.

Layer 1  source integrity   enough countries, recent data, values inside the topic's plausible range
Layer 2  history            no implausible year-over-year jump for any country shown
Layer 3  second source      shown values agree with Our World in Data where it covers the topic
Layer 4  caption numbers    every number in the caption exists in the dataset
Layer 5  style              banned phrases, emoji, hashtags, length
(Layer 6, the independent reviewer agent, lives in agents.py.)
"""

import json
import re
from dataclasses import dataclass
from datetime import date

MIN_COUNTRIES = 80
MIN_STATES = 50  # of 51 (50 states and DC)
MAX_DATA_AGE = 4  # years

# Absolute differences small enough to ignore regardless of relative size, per unit.
ABS_FLOOR = {"pct": 1.0, "years": 0.5, "per1000": 1.0, "per100": 3.0, "children": 0.1, "usd": 100.0,
             "usd_big": 1e8, "count": 1000.0, "area": 10.0, "density": 1.0, "per100k": 2.0, "tonnes": 0.2,
             "liters": 0.2, "ratio": 1.0, "kg_ha": 50.0, "score": 0.15, "kcal": 50.0, "kg": 1.0,
             "index": 0.01, "minutes": 0.5, "persons": 0.05, "ug": 1.0, "per100k1": 1.0, "index100": 2.0,
             "flop": 0.0, "hours": 0.0, "tonnes_big": 1e7, "eci": 0.5}

BANNED = [
    "delve", "fascinating", "intriguing", "captivating", "unveil", "unlock", "journey", "landscape",
    "tapestry", "testament", "realm", "embark", "navigate", "game-changer", "game changer", "dive in",
    "deep dive", "let's explore", "in today's world", "ever-evolving", "it's worth noting",
    "it is worth noting", "interestingly", "remarkably", "shocking", "mind-blowing", "you won't believe",
    "jaw-dropping", "stunning", "eye-opening", "crucial", "pivotal", "boasts", "showcases", "nestled",
    "vibrant", "bustling", "a reminder that", "the numbers don't lie", "here's the thing",
]
EMOJI = re.compile("[\U0001F300-\U0001FAFF☀-➿⬀-⯿]")
MAX_EMOJI = 1
HASHTAGS = (3, 6)
MAX_CAPTION = 1600  # room for the "what it measures" and "why it varies" sentences


@dataclass
class Check:
    layer: str
    passed: bool
    detail: str


def source_integrity(ds, topic):
    out = []
    n = len(ds["rows"])
    minimum = MIN_STATES if topic.scope == "us" else MIN_COUNTRIES
    out.append(Check("source", n >= minimum, f"{n} {ds['noun']} with recent data (minimum {minimum})"))
    age = date.today().year - ds["latest_year"]
    out.append(Check("source", age <= MAX_DATA_AGE, f"latest data year {ds['latest_year']} ({age} years old, maximum {MAX_DATA_AGE})"))
    lo, hi = topic.value_range
    bad = [r for r in ds["rows"] if not lo <= r["value"] <= hi]
    out.append(Check("source", not bad,
                     "all values inside plausible range" if not bad else
                     f"out of range {topic.value_range}: " + ", ".join(f"{r['country']}={r['value']}" for r in bad[:5])))
    shown = ds["top"] + ds["bottom"]
    dupes = len({r["country"] for r in shown}) != len(shown)
    out.append(Check("source", not dupes, "top and bottom lists do not overlap" if not dupes else "a country appears in both lists"))
    return out


def history(rows, topic):
    """rows: the countries a post shows, each with value/year and prev/prev_year."""
    if topic.max_jump is None:
        return [Check("history", True, "skipped: indicator is volatile by nature")]
    flagged = []
    for r in rows:
        if r["prev"] is None:
            continue
        diff = abs(r["value"] - r["prev"])
        change = diff / max(abs(r["prev"]), 1e-9)
        if change > topic.max_jump and diff > ABS_FLOOR[topic.unit]:  # tiny values (3 -> 1 patents) are not jumps
            flagged.append(f"{r['country']} {r['prev_year']}->{r['year']}: {r['prev']:.2f}->{r['value']:.2f} ({change:.0%})")
    return [Check("history", not flagged,
                  f"no year-over-year change above {topic.max_jump:.0%}" if not flagged else
                  "implausible jumps: " + "; ".join(flagged))]


def second_source(points, topic, other, what="shown values", names=("World Bank", "OWID"), same_year=False):
    """points: [{"code", "country", "value", "year"}] to verify. other: {iso3: {year: value}} or None.
    names: (this source, the other source) for the messages. same_year: compare only the exact year."""
    if other is None:
        return [Check("second-source", True, "skipped: no independent source for this indicator")]
    floor = ABS_FLOOR[topic.unit]
    mismatches, missing = [], []
    for r in points:
        years = other.get(r["code"], {})
        tries = (r["year"],) if same_year else (r["year"], r["year"] - 1, r["year"] - 2)
        year = next((y for y in tries if y in years), None)
        if year is None:
            missing.append(r["country"])
            continue
        theirs = years[year] * topic.owid_scale
        diff = abs(r["value"] - theirs)
        if diff > floor and diff / max(abs(theirs), 1e-9) > topic.tolerance:
            mismatches.append(f"{r['country']}: {names[0]} {r['value']:.2f} ({r['year']}) vs {names[1]} {theirs:.2f} ({year})")
    out = [Check("second-source", not mismatches,
                 f"{len(points) - len(missing)} {what} agree within {topic.tolerance:.0%}" if not mismatches else
                 "disagreement: " + "; ".join(mismatches))]
    out.append(Check("second-source", len(missing) <= len(points) * 0.4,
                     f"{len(missing)} of {len(points)} {what} not covered by {names[1]}" +
                     (f" ({', '.join(missing)})" if missing else "")))
    return out


NUMBER = re.compile(r"\d[\d,]*(?:\.\d+)?")


def caption_numbers(caption, facts):
    """Every number in the caption must appear in the fact sheet the writer was given."""
    body = re.sub(r"#\w+", "", caption)
    allowed = {float(m.group().replace(",", "")) for m in NUMBER.finditer(json.dumps(facts, ensure_ascii=False))}
    allowed |= {5.0, 10.0}
    unknown = [m.group() for m in NUMBER.finditer(body)
               if not any(abs(float(m.group().replace(",", "")) - a) < 1e-6 for a in allowed)]
    return [Check("caption-numbers", not unknown,
                  "every number in the caption matches the fact sheet" if not unknown else
                  "numbers not found in the data: " + ", ".join(unknown))]


def style(caption):
    low = caption.lower()
    hits = [w for w in BANNED if w in low]
    emoji = EMOJI.findall(caption)
    tags = re.findall(r"#\w+", caption)
    out = [
        Check("style", not hits, "no banned phrases" if not hits else "banned phrases: " + ", ".join(hits)),
        Check("style", len(emoji) <= MAX_EMOJI, f"{len(emoji)} emoji (maximum {MAX_EMOJI})"),
        Check("style", HASHTAGS[0] <= len(tags) <= HASHTAGS[1], f"{len(tags)} hashtags (allowed {HASHTAGS[0]}-{HASHTAGS[1]})"),
        Check("style", len(caption) <= MAX_CAPTION, f"{len(caption)} characters (maximum {MAX_CAPTION})"),
        Check("style", "!" not in caption and "—" not in caption, "no exclamation marks or em dashes"),
        Check("style", "Source:" in caption, "source line present"),
    ]
    return out


US_PEERS = ("USA", "CAN", "GBR", "FRA", "DEU", "ITA", "JPN", "KOR", "AUS")


def overlap_points(ds, other, rows):
    """For IMF topics: each country's IMF value in the latest year the World Bank also publishes, so the two
    sources are compared on the same year (the IMF's current-year figures are estimates)."""
    pts = []
    series = ds["_series"]
    for r in rows:
        common = sorted(set(series.get(r["code"], {})) & set(other.get(r["code"], {})))
        if common:
            pts.append({"code": r["code"], "country": r["country"], "value": series[r["code"]][common[-1]],
                        "year": common[-1]})
    return pts


def shown_rows(ds):
    """Every country a post can show: top 10, bottom 5, the 10 most populous, the US and its peers."""
    codes = {r["code"] for r in ds["top"] + ds["bottom"]} | set(ds["pop_order"][:12]) | set(US_PEERS)
    return [r for r in ds["rows"] if r["code"] in codes]


def data_checks(ds, topic, other):
    """Layers 1-3 on the ranked lists every format draws from (top 10 and bottom 5)."""
    shown = ds["top"] + ds["bottom"]
    if topic.cross_wb and other is not None:
        names = ("IMF", "World Bank")
        pts = overlap_points(ds, other, shown_rows(ds))
        cross = second_source(pts, topic, other, "shown countries (same year)", names, same_year=True)
        # Disputed countries were left out when the dataset was built; if many disagree, the series itself
        # (or how it is read) is suspect, so the whole topic fails.
        c = ds["_cross"]
        share = 1 - len(c["disputed"]) / max(c["compared"], 1)
        cross.append(Check("second-source", share >= 0.85 and c["compared"] >= MIN_COUNTRIES,
                           f"{share:.0%} of {c['compared']} countries agree with the World Bank on a shared year "
                           f"(minimum 85%); {len(c['disputed'])} left out"))
    else:
        cross = second_source(shown, topic, other, names=(ds["source_name"], "OWID"))
    return source_integrity(ds, topic) + history(shown, topic) + cross


def story_checks(story, ds, cross=None):
    """Layers 1-3 for a story (stories.py). cross: {year: value} from the World Bank, or None."""
    out = []
    kind = ds["kind"]
    if kind == "leaders":
        values, n, what = [it["value"] for it in ds["items"]], len(ds["items"]), "items"
    elif kind == "race":
        values = [v for s in ds["series"] for _, v in s["points"]]
        n, what = len(ds["series"]), "series"
    elif kind == "records":
        values, n, what = [v for _, v in ds["points"]], len(ds["records"]), "records"
    elif kind == "scatter":
        values, n, what = [p[1] for p in ds["points"]], len(ds["points"]), "points"
    elif kind == "donut":
        values, n, what = [v for _, v in ds["slices"]], len(ds["slices"]), "slices"
    elif kind == "heatmap":
        values = [v for row in ds["cells"] for v in row if v is not None]
        n, what = len(ds["rows"]), "rows"
    else:
        values, n, what = [v for _, v in ds["points"]], len(ds["points"]), "years"
    out.append(Check("source", n >= story.min_items, f"{n} {what} (minimum {story.min_items})"))
    age = (date.today() - date.fromisoformat(ds["as_of"])).days
    out.append(Check("source", age <= story.max_age_days,
                     f"newest data from {ds['as_of']} ({age} days old, maximum {story.max_age_days})"))
    lo, hi = story.value_range
    bad = [v for v in values if not lo <= v <= hi]
    out.append(Check("source", not bad, "all values inside plausible range" if not bad else
                     f"out of range {story.value_range}: {bad[:5]}"))
    if kind == "leaders":
        labels = [it["label"] for it in ds["items"]]
        out.append(Check("source", len(set(labels)) == len(labels) and all(labels), "names are unique and present"))
        out.append(Check("source", values == sorted(values, reverse=True), "items are in descending order"))
        tied = sum(v == values[0] for v in values)
        out.append(Check("source", tied <= 3, f"{tied} entries tied at the top (maximum 3: otherwise the test no "
                                               "longer separates them)"))
    elif kind == "race":
        short = [s["name"] for s in ds["series"] if len(s["points"]) < 6]
        names = [s["name"] for s in ds["series"]]
        out.append(Check("source", not short and len(set(names)) == len(names),
                         "every series has at least 6 points and a unique name" if not short else
                         f"series with too few points: {short}"))
    elif kind == "heatmap":
        cells = [v for row in ds["cells"] for v in row]
        filled = sum(v is not None for v in cells) / max(len(cells), 1)
        out.append(Check("source", filled >= 0.8, f"{filled:.0%} of cells have a result (minimum 80%)"))
        out.append(Check("source", len(set(ds["rows"])) == len(ds["rows"]), "model names are unique"))
    elif kind == "donut":
        out.append(Check("source", sum(values) > 0 and all(v > 0 for v in values), "every slice is positive"))
    elif kind in ("records", "scatter"):
        recs = ds.get("records") or []
        rising = all(b[1] > a[1] for a, b in zip(recs, recs[1:]))
        out.append(Check("source", rising, "each record is higher than the one before" if rising else
                         "records are not increasing"))
    else:
        years = [y for y, _ in ds["points"]]
        out.append(Check("source", years == sorted(set(years)), "years are unique and in order"))
        if story.max_step is None:
            out.append(Check("history", True, "skipped: steep growth is expected for this measure"))
        else:
            jumps = [f"{a[0]}->{b[0]}: {a[1]:.3g}->{b[1]:.3g}" for a, b in zip(ds["points"], ds["points"][1:])
                     if abs(b[1] - a[1]) / max(abs(a[1]), 1e-9) > story.max_step]
            out.append(Check("history", not jumps, f"no step above {story.max_step:.0%}" if not jumps else
                             "implausible steps: " + "; ".join(jumps[:5])))
    if story.cross and cross is not None:
        _, scale, tol = story.cross
        # The most recent 25 shared years: older estimates get revised (e.g. the UN's 2024 revision of the 1960s),
        # and the point is to confirm the series and its units, not to referee old revisions.
        shared = [(y, v, cross[y] * scale) for y, v in ds["points"] if y in cross][-25:]
        bad = [f"{y}: {v:.3g} vs World Bank {w:.3g}" for y, v, w in shared if abs(v - w) / max(abs(w), 1e-9) > tol]
        out.append(Check("second-source", len(shared) >= 5 and len(bad) <= len(shared) * 0.1 and
                         (not shared or abs(shared[-1][1] - shared[-1][2]) / max(abs(shared[-1][2]), 1e-9) <= tol),
                         f"{len(shared) - len(bad)} of {len(shared)} shared years agree with the World Bank within "
                         f"{tol:.0%}" + (f"; differ: {'; '.join(bad[:4])}" if bad else "")))
    else:
        out.append(Check("second-source", True, f"skipped: no second source is checked for this measure ({story.source_name} only)"))
    return out


def caption_checks(caption, facts):
    return caption_numbers(caption, facts) + style(caption)


