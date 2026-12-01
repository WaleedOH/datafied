"""Deterministic guardrails. Every check returns a Check; a post goes out only if all of them pass.

Layer 1  source integrity   enough countries, recent data, values inside the topic's plausible range
Layer 2  history            no implausible year-over-year jump for any country shown
Layer 3  second source      shown values agree with Our World in Data where it covers the topic
Layer 4  caption numbers    every number in the caption exists in the dataset
Layer 5  style              banned phrases, emoji, hashtags, length
(Layer 6, the independent reviewer agent, lives in agents.py.)
"""

import re
from dataclasses import dataclass
from datetime import date

from .topics import fmt

MIN_COUNTRIES = 80
MAX_DATA_AGE = 4  # years

# Absolute differences small enough to ignore regardless of relative size, per unit.
ABS_FLOOR = {"pct": 1.0, "years": 0.5, "per1000": 1.0, "per100": 3.0, "children": 0.1, "usd": 100.0,
             "usd_big": 1e8, "count": 1000.0, "area": 10.0, "density": 1.0, "per100k": 2.0, "tonnes": 0.2,
             "liters": 0.2, "ratio": 1.0, "kg_ha": 50.0}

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
MAX_CAPTION = 1100


@dataclass
class Check:
    layer: str
    passed: bool
    detail: str


def source_integrity(ds, topic):
    out = []
    n = len(ds["rows"])
    out.append(Check("source", n >= MIN_COUNTRIES, f"{n} countries with recent data (minimum {MIN_COUNTRIES})"))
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


def history(ds, topic):
    if topic.max_jump is None:
        return [Check("history", True, "skipped: indicator is volatile by nature")]
    flagged = []
    for r in ds["top"] + ds["bottom"]:
        if r["prev"] is None:
            continue
        diff = abs(r["value"] - r["prev"])
        change = diff / max(abs(r["prev"]), 1e-9)
        if change > topic.max_jump and diff > ABS_FLOOR[topic.unit]:  # tiny values (3 -> 1 patents) are not jumps
            flagged.append(f"{r['country']} {r['prev_year']}->{r['year']}: {r['prev']:.2f}->{r['value']:.2f} ({change:.0%})")
    return [Check("history", not flagged,
                  f"no year-over-year change above {topic.max_jump:.0%}" if not flagged else
                  "implausible jumps: " + "; ".join(flagged))]


def second_source(ds, topic, other):
    """other: {iso3: {year: value}} from the independent source, or None."""
    if other is None:
        return [Check("second-source", True, "skipped: no independent source for this indicator")]
    floor = ABS_FLOOR[topic.unit]
    mismatches, missing = [], []
    shown = ds["top"] + ds["bottom"]
    for r in shown:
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
                 f"{len(shown) - len(missing)} shown values agree within {topic.tolerance:.0%}" if not mismatches else
                 "disagreement: " + "; ".join(mismatches))]
    out.append(Check("second-source", len(missing) <= len(shown) * 0.4,
                     f"{len(missing)} of {len(shown)} shown values not covered by OWID" +
                     (f" ({', '.join(missing)})" if missing else "")))
    return out


NUMBER = re.compile(r"\d[\d,]*(?:\.\d+)?")


def allowed_numbers(ds, topic):
    nums = {10.0, 5.0, 100.0, 1000.0, float(ds["total"]), float(ds["latest_year"]), topic.min_population / 1e6}
    for r in ds["rows"]:
        nums.update({float(r["rank"]), float(r["year"])})
    for r in ds["top"] + ds["bottom"]:
        nums.add(float(NUMBER.search(fmt(topic.unit, r["value"]).replace("$", "")).group().replace(",", "")))
    if ds["world"] is not None:
        nums.update({float(NUMBER.search(fmt(topic.unit, ds["world"])).group().replace(",", "")), float(ds["world_year"])})
    return nums


def caption_numbers(caption, ds, topic):
    body = re.sub(r"#\w+", "", caption)
    allowed = allowed_numbers(ds, topic)
    unknown = []
    for m in NUMBER.finditer(body):
        n = float(m.group().replace(",", ""))
        if not any(abs(n - a) < 1e-6 for a in allowed):
            unknown.append(m.group())
    return [Check("caption-numbers", not unknown,
                  "every number in the caption matches the dataset" if not unknown else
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
    return source_integrity(ds, topic) + history(ds, topic) + second_source(ds, topic, other)


def caption_checks(caption, ds, topic):
    return caption_numbers(caption, ds, topic) + style(caption)
