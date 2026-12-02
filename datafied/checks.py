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
             "index": 0.01, "minutes": 0.5, "persons": 0.05}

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


def second_source(points, topic, other, what="shown values"):
    """points: [{"code", "country", "value", "year"}] to verify. other: {iso3: {year: value}} or None."""
    if other is None:
        return [Check("second-source", True, "skipped: no independent source for this indicator")]
    floor = ABS_FLOOR[topic.unit]
    mismatches, missing = [], []
    for r in points:
        years = other.get(r["code"], {})
        year = next((y for y in (r["year"], r["year"] - 1, r["year"] - 2) if y in years), None)
        if year is None:
            missing.append(r["country"])
            continue
        theirs = years[year] * topic.owid_scale
        diff = abs(r["value"] - theirs)
        if diff > floor and diff / max(abs(theirs), 1e-9) > topic.tolerance:
            mismatches.append(f"{r['country']}: World Bank {r['value']:.2f} ({r['year']}) vs OWID {theirs:.2f} ({year})")
    out = [Check("second-source", not mismatches,
                 f"{len(points) - len(missing)} {what} agree within {topic.tolerance:.0%}" if not mismatches else
                 "disagreement: " + "; ".join(mismatches))]
    out.append(Check("second-source", len(missing) <= len(points) * 0.4,
                     f"{len(missing)} of {len(points)} {what} not covered by OWID" +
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


def data_checks(ds, topic, other):
    """Layers 1-3 on the ranked lists every format draws from (top 10 and bottom 5)."""
    shown = ds["top"] + ds["bottom"]
    return source_integrity(ds, topic) + history(shown, topic) + second_source(shown, topic, other)


def caption_checks(caption, facts):
    return caption_numbers(caption, facts) + style(caption)


