"""Posts at the times in data/schedule.json, about 7 in 10 on AI and half of them Reels, each on the topic and
format the editor judges best. Publishing stops for 48 hours if Instagram blocks the account (data/paused.json).

  py -m datafied.pipeline due                    prints the slot that should run now, e.g. "2026-12-02 lunch", or "none"
  py -m datafied.pipeline prepare <date> <slot>  build, check and review that post; writes output/<date>-<slot>/
  py -m datafied.pipeline publish <date> <slot>  publish it to Instagram
  py -m datafied.pipeline audit                  data guardrails on every topic and format, no AI calls
  py -m datafied.pipeline preview <topic> <format>  render one post to output/preview/, no AI calls

prepare exits non-zero when nothing passes every guardrail, so nothing is posted for that slot.
"""

import json
import os
import random
import re
import sys
import traceback
from dataclasses import asdict
from datetime import date, datetime, timedelta
from pathlib import Path

from PIL import Image

from . import agents, checks, motion, reel, slides
from .context import CONTEXT
from .formats import FORMATS, post_scope
from .publish import PublishError, publish_carousel, publish_reel
from .render import html_to_png
from .sources import cdc, census, imf, owid, who, worldbank
from .stories import Story
from .stories_ai import ALL_STORIES as STORIES
from .stories_ai import BY_ID as STORY_BY_ID
from .topics import BY_ID as TOPIC_BY_ID
from .topics import TOPICS, fmt

ROOT = Path(__file__).resolve().parent.parent
OUTPUT = ROOT / "output"
HISTORY = ROOT / "data" / "history.json"
ITEMS = TOPICS + STORIES                 # everything the editor can choose from
BY_ID = {**TOPIC_BY_ID, **STORY_BY_ID}
# Every possible post time (local). Which of them are used is set in data/schedule.json ("slots"), so the
# number of posts a day can be raised gradually: Instagram blocks new accounts that post a lot through the API.
SLOTS = {"early": 7, "morning": 9, "late-morning": 11, "lunch": 13, "afternoon": 15, "late-afternoon": 17,
         "evening": 19, "night": 21}
SCHEDULE = ROOT / "data" / "schedule.json"
PAUSE = ROOT / "data" / "paused.json"
DEFAULT_ACTIVE = ["morning", "lunch", "evening"]
BLOCK_PAUSE_HOURS = 48   # after Instagram blocks an action, no posting attempts for this long
# The mix, measured over the last SHARE_WINDOW published posts: each post becomes whatever is furthest below its
# target. About 7 in 10 posts are about AI; of the others, about 1 in 4 is about the US. Half are Reels.
AI_SHARE = 0.7
US_SHARE = 0.25
REEL_SHARE = 0.5
SHARE_WINDOW = 10
CATCH_UP_HOURS = 1            # a missed slot still posts if at most this late (slots are 2 hours apart)
LEAD_MINUTES = 45             # building and reviewing a post takes ~40 min, so runs start this early
REPEAT_DAYS = 30
MAX_CANDIDATES = 8
MAX_PER_THEME = 2
MAX_ATTEMPTS = 3
RECENT_WINDOW = 2  # a country's value counts only if it is at most this many years older than the newest
HISTORY_FROM = 1998


def log(msg):
    print(msg, flush=True)


def load_history():
    return json.loads(HISTORY.read_text(encoding="utf-8")) if HISTORY.exists() else []


def save_history(history):
    HISTORY.parent.mkdir(parents=True, exist_ok=True)
    HISTORY.write_text(json.dumps(history, indent=1), encoding="utf-8")


def published(history, day, slot):
    return any(h["date"] == day.isoformat() and h.get("slot") == slot and h["status"] == "published" for h in history)


def active_slots():
    """The post times in use (data/schedule.json), in time order."""
    try:
        names = json.loads(SCHEDULE.read_text(encoding="utf-8"))["slots"]
    except (OSError, ValueError, KeyError):
        names = DEFAULT_ACTIVE
    return sorted((n for n in names if n in SLOTS), key=SLOTS.get)


def paused(now=None):
    """The pause notice if posting is paused (e.g. after Instagram blocked an action), else None."""
    try:
        p = json.loads(PAUSE.read_text(encoding="utf-8"))
    except (OSError, ValueError):
        return None
    if datetime.fromisoformat(p["until"]) <= (now or datetime.now()):
        return None
    return p


def pause(reason, hours=BLOCK_PAUSE_HOURS):
    until = datetime.now() + timedelta(hours=hours)
    PAUSE.parent.mkdir(parents=True, exist_ok=True)
    PAUSE.write_text(json.dumps({"until": until.isoformat(timespec="minutes"), "reason": reason}, indent=1),
                     encoding="utf-8")
    log(f"POSTING PAUSED until {until:%Y-%m-%d %H:%M}: {reason}")


def due(now=None):
    """The (date, slot) that should run now, or None. Covers yesterday's evening slot just after midnight.
    Nothing is due while posting is paused, or once today's number of posts has been reached."""
    now = now or datetime.now()
    if paused(now):
        return None
    history = load_history()
    active = active_slots()
    today = sum(h["date"] == now.date().isoformat() and h["status"] == "published" for h in history)
    for day in (now.date(), now.date() - timedelta(days=1)):
        for slot, hour in sorted(((s, SLOTS[s]) for s in active), key=lambda s: -s[1]):
            if day == now.date() and today >= len(active):
                return None
            scheduled = datetime(day.year, day.month, day.day, hour)
            if scheduled - timedelta(minutes=LEAD_MINUTES) <= now <= scheduled + timedelta(hours=CATCH_UP_HOURS):
                return None if published(history, day, slot) else (day, slot)
    return None


def wait_for_slot(day, slot):
    """Posts go out at the slot time, not when preparation happens to finish."""
    import time
    scheduled = datetime(day.year, day.month, day.day, SLOTS[slot])
    wait = (scheduled - datetime.now()).total_seconds()
    if 0 < wait <= LEAD_MINUTES * 60:
        log(f"Ready early; waiting {wait / 60:.0f} min until {scheduled:%H:%M}")
        time.sleep(wait)


# ---------- data ----------

_population = None


def population():
    global _population
    if _population is None:
        y = date.today().year
        _, s = worldbank.series("SP.POP.TOTL", y - 6, y)
        _population = {code: years[max(years)] for code, years in s.items()}
    return _population


def _latest(years, newest):
    recent = [y for y in years if y >= newest - RECENT_WINDOW]
    return (years[max(recent)], max(recent)) if recent else (None, None)


def _row(code, years, **extra):
    latest = max(years)
    earlier = [yr for yr in years if latest - 3 <= yr < latest]
    prev_year = max(earlier) if earlier else None
    start_year = next((yr for yr in (2000, 2001, 2002) if yr in years), None)
    return {"code": code, "value": years[latest], "year": latest,
            "prev": years[prev_year] if prev_year else None, "prev_year": prev_year,
            "start": years[start_year] if start_year else None, "start_year": start_year, **extra}


def _finish(topic, rows, world_series, **ds):
    """Keeps recent rows, ranks them (equal printed values share a rank), and adds the world/national figure."""
    if not rows:
        raise RuntimeError(f"No rows for {topic.id}")
    newest = max(r["year"] for r in rows)
    rows = [r for r in rows if r["year"] >= newest - RECENT_WINDOW]
    rows.sort(key=lambda r: r["value"], reverse=True)
    for i, r in enumerate(rows, 1):
        tied = i > 1 and fmt(topic.unit, r["value"]) == fmt(topic.unit, rows[i - 2]["value"])
        r["rank"] = rows[i - 2]["rank"] if tied else i
    world_year = max(world_series) if world_series else None
    return {"indicator": topic.indicator, "rows": rows, "total": len(rows), "latest_year": newest,
            "top": rows[:10], "bottom": rows[-5:], "world": world_series.get(world_year), "world_year": world_year,
            "world_series": world_series, **ds}


def build_story_dataset(story):
    """A story's data (stories.py) in the shape the formats and checks expect."""
    data = story.build()
    cross = None
    if story.cross:
        cross = worldbank.world(story.cross[0], 1960, date.today().year)
        if story.trim_to_cross and cross:
            data["points"] = [(y, v) for y, v in data["points"] if y <= max(cross)]
            data["as_of"] = date(data["points"][-1][0], 12, 31)
    last = data["as_of"]
    ds = {"story": True, "kind": data["kind"], "as_of": last.isoformat(), "latest_year": last.year,
          "source_name": story.source_name, "indicator_name": story.subtitle, "count_line": data["count_line"],
          "noun": "entries", "unit_noun": "entry", "_cross": cross}
    if data["kind"] == "leaders":
        ds.update(items=data["items"], period=data["period"], total=len(data["items"]))
    elif data["kind"] == "trend":
        ds.update(points=data["points"], labels=data["labels"], total=len(data["points"]))
    else:  # race, records, heatmap, scatter, donut: their own fields, plus the period they cover
        ds.update({k: v for k, v in data.items() if k not in ("kind", "as_of", "count_line")})
        ds["period"] = f"up to {last:%b %Y}"
        ds["total"] = len(data.get("points") or data.get("series") or data.get("rows") or data.get("slices") or [])
    return ds


def build_dataset(topic):
    if topic.source in ("census", "cdc"):
        return build_us_dataset(topic)
    y = date.today().year
    if topic.source == "owid":
        s, world_series = owid.series(topic.indicator), owid.world(topic.indicator)
        name, source_name = topic.subtitle, topic.source_name or "Our World in Data"
    elif topic.source == "who":
        s, world_series = who.series(topic.indicator), who.world(topic.indicator)
        name, source_name = topic.subtitle, topic.source_name or who.SOURCE_NAME
    elif topic.source == "imf":
        # Only up to the year the topic is about: the WEO also holds projections several years ahead.
        target = y + topic.year_offset
        s = {c: ys for c, ys in imf.series(topic.indicator, target).items() if target in ys}
        world_series = imf.world(topic.indicator, target)
        name, source_name = topic.subtitle, imf.SOURCE_NAME
        if topic.cross_wb:
            s, cross = _drop_disputed(topic, s)
    else:
        name, s = worldbank.series(topic.indicator, HISTORY_FROM, y)
        world_series, source_name = worldbank.world(topic.indicator, HISTORY_FROM, y), worldbank.SOURCE_NAME
    names, iso2, region = worldbank.countries(), worldbank.iso2(), worldbank.regions()
    pop = population()
    rows = [_row(code, years, iso2=iso2[code], country=names[code], region=region[code], population=pop[code])
            for code, years in s.items()
            if years and code in names and pop.get(code, 0) >= topic.min_population]
    note = f"countries with at least {topic.min_population / 1e6:g} million people"
    extra = {}
    if topic.source == "imf" and topic.cross_wb:
        extra["_cross"] = cross
        dropped = [c for c in cross["disputed"] if pop.get(c, 0) >= topic.min_population]
        if dropped:
            note += f" ({len(dropped)} left out where IMF and World Bank figures disagree)"
    ds = _finish(topic, rows, world_series, indicator_name=name, source_name=source_name,
                 noun="countries", unit_noun="country", filter_note=note,
                 pop_order=sorted(pop, key=lambda c: -pop[c]), groups={}, _series=s, **extra)
    if topic.source == "worldbank":
        for code, (official, years) in worldbank.aggregates(
                topic.indicator, worldbank.REGIONS + worldbank.INCOME_GROUPS, y - 6, y).items():
            value, year = _latest(years, ds["latest_year"])
            if value is not None:
                ds["groups"][code] = {"code": code, "name": worldbank.SHORT_NAMES.get(code, official),
                                      "official": official, "value": value, "year": year}
    return ds


def _drop_disputed(topic, s):
    """IMF topics: compares each country with the World Bank on the latest year both publish, and leaves out
    countries where they disagree, so every number shown is backed by two sources."""
    other = worldbank.series(topic.cross_wb, HISTORY_FROM, date.today().year)[1]
    floor = checks.ABS_FLOOR[topic.unit]
    kept, disputed, compared = {}, [], 0
    for code, years in s.items():
        common = sorted(set(years) & set(other.get(code, {})))
        if not common:
            kept[code] = years  # no shared year: nothing to compare (most such countries are tiny)
            continue
        compared += 1
        ours, theirs = years[common[-1]], other[code][common[-1]]
        diff = abs(ours - theirs)
        if diff <= floor or diff / max(abs(theirs), 1e-9) <= topic.tolerance:
            kept[code] = years
        else:
            disputed.append(code)
    return kept, {"compared": compared, "disputed": disputed, "other": other}


def build_us_dataset(topic):
    """50 states and DC from the Census ACS or CDC BRFSS. The national figure stands in for the 'world' figure."""
    if topic.source == "cdc":
        states, nation = cdc.series(topic.indicator)
        pop, source_name = (census.population() if census.has_key() else {}), cdc.SOURCE_NAME
    else:
        states, nation = census.series(topic.indicator)
        pop, source_name = census.population(), census.SOURCE_NAME
    rows = [_row(fips, st["years"], iso2=None, abbr=st["abbr"], country=st["name"], region=None,
                 population=pop.get(fips, 0)) for fips, st in states.items() if st["years"]]
    return _finish(topic, rows, nation, indicator_name=topic.subtitle, source_name=source_name,
                   noun="states", unit_noun="state", filter_note="states (counting DC as one)",
                   pop_order=sorted(pop, key=lambda c: -pop[c]), groups={})


def run_data_checks(topic):
    """Layers 1-3 for a topic, then each format's own checks. Returns (dataset, base checks, {format: checks})."""
    if isinstance(topic, Story):
        try:
            ds = build_story_dataset(topic)
        except Exception as e:
            return None, [checks.Check("source", False, f"fetch failed: {e}")], {}
        return ds, checks.story_checks(topic, ds, ds["_cross"]), {topic.kind: []}
    try:
        ds = build_dataset(topic)
        if topic.cross_wb:
            other = ds["_cross"]["other"]
        else:
            other = owid.series(topic.owid) if topic.owid else None
    except Exception as e:
        return None, [checks.Check("source", False, f"fetch failed: {e}")], {}
    base = checks.data_checks(ds, topic, other)
    # IMF topics were cross-checked above on a shared year for every country a format can show; the formats'
    # own checks would compare an IMF estimate with an older World Bank year, so they skip the second source.
    format_other = None if topic.cross_wb else other
    per_format = {}
    for name in topic.formats:
        try:
            per_format[name] = FORMATS[name].checks(topic, ds, format_other)
        except Exception as e:
            per_format[name] = [checks.Check(name, False, f"check failed: {e}")]
    return ds, base, per_format


# ---------- content ----------

def post_facts(fmt_cls, topic, ds):
    """The format's fact sheet plus the topic's hand-written context."""
    facts = fmt_cls.facts(topic, ds)
    measures, why = CONTEXT[topic.id]
    facts["what_it_measures"] = measures
    facts["why_it_varies"] = why
    return facts


def post_pages(fmt_cls, topic, ds, facts):
    """The format's slides with a "Behind the numbers" slide before the closing one."""
    pages = fmt_cls.pages(topic, ds, facts)
    # The same period as the fact sheet's source line, e.g. "2024-2025" when some places are a year older
    m = re.search(r"\(([^()]*)\)\s*$", facts["source"])
    period = m.group(1) if m else ds["latest_year"]
    behind = slides.behind(topic.theme, topic.subtitle, facts["what_it_measures"], facts["why_it_varies"],
                           f"{ds['source_name']} ({period})", 0, 0)
    return slides.renumber(pages[:-1] + [behind, pages[-1]])


def public(ds):
    """The dataset without working fields (keys starting with "_")."""
    return {k: v for k, v in ds.items() if not k.startswith("_")}  # (working fields can hold whole series)


def render(pages, out):
    paths = []
    for i, html in enumerate(pages, 1):
        png = html_to_png(html, out / f"slide-{i}.png")
        Image.open(png).convert("RGB").save(png.with_suffix(".jpg"), quality=92)
        paths.append(png)
    return paths


def assemble_caption(text, hashtags, topic, facts):
    tags = list(dict.fromkeys(hashtags + ["datafied", "data", "dataviz"] + list(topic.tags)))[:6]
    return f"{text}\n\nSource: {facts['source']}\n\n" + " ".join(f"#{t}" for t in tags)


def write_caption(topic, fmt_cls, facts):
    """Writer agent with up to two corrections; falls back to the format's template. Returns (caption, checks, origin)."""
    feedback = None
    for _ in range(3):
        try:
            text, tags = agents.write_caption(facts, feedback)
        except Exception as e:
            log(f"  writer failed: {e}")
            break
        caption = assemble_caption(text, tags, topic, facts)
        results = checks.caption_checks(caption, facts)
        failed = [c.detail for c in results if not c.passed]
        if not failed:
            return caption, results, "writer"
        log(f"  caption rejected: {failed}")
        feedback = failed
    caption = assemble_caption(fmt_cls.template(facts), [], topic, facts)
    return caption, checks.caption_checks(caption, facts), "template"


# ---------- daily run ----------

def is_ai(entry):
    t = BY_ID.get(entry["topic"])
    return bool(t) and t.theme == "AI"


def _recent(history):
    return [h for h in history if h.get("status") == "published"][-SHARE_WINDOW:]


def wanted_ai(history):
    """True if AI posts are under AI_SHARE of the last SHARE_WINDOW posts."""
    recent = _recent(history)
    return sum(is_ai(h) for h in recent) < AI_SHARE * (len(recent) + 1)


def wanted_reel(history):
    """True if Reels are under REEL_SHARE of the last SHARE_WINDOW posts."""
    recent = _recent(history)
    return sum(h.get("media_type") == "reel" for h in recent) < REEL_SHARE * (len(recent) + 1)


def wanted_scope(history):
    """'us' if US posts are under US_SHARE of the last SHARE_WINDOW non-AI posts, else 'world'."""
    recent = [h for h in history if h.get("status") == "published" and not is_ai(h)][-SHARE_WINDOW:]
    us = sum(h.get("scope") == "us" for h in recent)
    return "us" if us < US_SHARE * (len(recent) + 1) else "world"


def _serves(topic, scope):
    return scope is None or any(post_scope(topic, f) == scope for f in topic.formats)


def _group(t):
    """What "variety" means: themes for general posts; for AI posts, the kind of AI story."""
    return t.group if isinstance(t, Story) and t.theme == "AI" else ("AI research" if t.theme == "AI" else t.theme)


def candidates(day, slot, history, scope, ai):
    """Up to MAX_CANDIDATES items (AI items for an AI post, the rest otherwise) that can make a `scope` post
    (None = any): not posted in REPEAT_DAYS, least recently used first, mixed groups, avoiding the group of the
    previous post of the same kind."""
    posts = [h for h in history if h.get("status") == "published"]
    last = {}
    for h in posts:
        last[h["topic"]] = max(last.get(h["topic"], ""), h["date"])
    days = lambda t: (day - date.fromisoformat(last[t.id])).days if t.id in last else None
    topics = [t for t in ITEMS if (t.theme == "AI") == ai and _serves(t, scope)
              and (t.source != "census" or census.has_key())]
    if scope == "us":  # state topics first, so US posts are not all "US vs peers"
        topics.sort(key=lambda t: t.scope != "us")
    fresh = [t for t in topics if days(t) is None or days(t) >= REPEAT_DAYS]
    if len(fresh) < MAX_CANDIDATES:  # catalog nearly exhausted: fall back to least recently used
        fresh = sorted(topics, key=lambda t: last.get(t.id, ""))
    same_kind = [h for h in posts if is_ai(h) == ai and h["topic"] in BY_ID]
    previous_theme = _group(BY_ID[same_kind[-1]["topic"]]) if same_kind else None
    rng = random.Random(f"{day}-{slot}")
    rng.shuffle(fresh)
    # Stable sort keeps the shuffle within ties. For US posts, up to half the pool is state topics.
    fresh.sort(key=lambda t: (scope == "us" and t.scope != "us", _group(t) == previous_theme, last.get(t.id, "")))
    pool, per_group, states = [], {}, 0
    for t in fresh:
        if t.scope == "us" and states >= MAX_CANDIDATES // 2:
            continue
        if per_group.get(_group(t), 0) < MAX_PER_THEME:
            pool.append(t)
            per_group[_group(t)] = per_group.get(_group(t), 0) + 1
            states += t.scope == "us"
        if len(pool) == MAX_CANDIDATES:
            break
    return pool, days, previous_theme


def slot_dir(day, slot):
    return OUTPUT / f"{day.isoformat()}-{slot}"


def editor_menu(passing, days):
    """What the editor sees: each topic's question, a data preview, and the formats its data supports
    with a one-line summary of what each would show."""
    menu = []
    for tid, (ds, formats) in passing.items():
        topic = BY_ID[tid]
        f = lambda v: fmt(topic.unit, v)
        options = {}
        for name in formats:
            hint = FORMATS[name].hint(topic, ds)
            options[name] = f"{FORMATS[name].description}. {hint}"
        if isinstance(topic, Story):
            facts = FORMATS[topic.kind].facts(topic, ds)
            if topic.kind == "leaders":
                preview = [f"{t['name']} {t['value']}" for t in facts["top"][:3]]
            elif topic.kind == "trend":
                preview = [f"{facts['first']['year']}: {facts['first']['value']}",
                           f"{facts['latest']['year']}: {facts['latest']['value']}"]
            else:
                preview = facts.get("preview", [])
            menu.append({"id": tid, "question": facts["question"], "theme": topic.theme, "group": _group(topic),
                         "measure": topic.subtitle, "days_since_posted": days(topic), "data_as_of": ds["as_of"],
                         "preview": preview, "formats": options})
            continue
        menu.append({"id": tid, "question": FORMATS["ranking"].facts(topic, ds)["question"], "theme": topic.theme,
                     "group": _group(topic),
                     "measure": topic.subtitle, "days_since_posted": days(topic),
                     "highest": [f"{r['country']} {f(r['value'])}" for r in ds["top"][:3]],
                     "lowest": [f"{r['country']} {f(r['value'])}" for r in ds["bottom"][-3:]],
                     "formats": options})
    return menu


def check_pool(pool, scope, report):
    """Guardrail layers 1-3 for every candidate plus each format's checks, keeping only formats that serve
    `scope` (None = any). The editor only ever sees options that passed. Returns {topic id: (ds, formats)}."""
    passing = {}
    for topic in pool:
        ds, base, per_format = run_data_checks(topic)
        ok_formats = [n for n, cs in per_format.items() if all(c.passed for c in cs)
                      and (scope is None or post_scope(topic, n) == scope)]
        ok = all(c.passed for c in base) and ok_formats
        report["candidates"][topic.id] = {"passed": bool(ok), "checks": [asdict(c) for c in base],
                                          "formats": {n: [asdict(c) for c in cs] for n, cs in per_format.items()}}
        failed = [c.detail for c in base if not c.passed]
        log(f"  {topic.id}: {'PASS ' + ', '.join(ok_formats) if ok else 'FAIL - ' + '; '.join(failed or ['no format passed'])}")
        if ok:
            passing[topic.id] = (ds, ok_formats)
    return passing


def prepare(day, slot, force=None):
    """force: optional (topic_id, format) to skip the editor, for testing."""
    history = load_history()
    if published(history, day, slot):
        log(f"{day} {slot} already published; nothing to do.")
        return 0
    out_root = slot_dir(day, slot)
    if (out_root / "post.json").exists():  # a retry after a failed publish reuses the approved post
        log(f"{day} {slot} already prepared and approved; reusing it.")
        return 0
    ai, as_reel = wanted_ai(history), wanted_reel(history)
    scope = None if ai else wanted_scope(history)  # AI posts: any scope
    report = {"date": day.isoformat(), "slot": slot, "kind": "ai" if ai else "general", "reel": as_reel,
              "scope": scope, "candidates": {}, "attempts": []}
    if force:
        passing, days, previous_theme = check_pool([BY_ID[force[0]]], None, report), (lambda t: None), None
    else:
        pool, days, previous_theme = candidates(day, slot, history, scope, ai)
        log(f"{day} {slot}: {'an AI' if ai else 'a ' + scope.upper()} post. Previous: {previous_theme}. "
            f"Candidates: {[t.id for t in pool]}")
        passing = check_pool(pool, scope, report)
        if not passing and not ai:  # e.g. no US option passed: post about the world rather than skip the slot
            scope = "world" if scope == "us" else "us"
            report["scope"] = scope
            pool, days, previous_theme = candidates(day, slot, history, scope, ai)
            log(f"Nothing passed; trying a {scope.upper()} post instead: {[t.id for t in pool]}")
            passing = check_pool(pool, scope, report)
    if not passing:
        return finish(out_root, report, None, "no topic passed the data checks")

    if force:
        choices = [force]
    else:
        choices = [(tid, formats[0]) for tid, (ds, formats) in passing.items()]
        try:
            tid, name, reason = agents.choose_post(editor_menu(passing, days), previous_theme)
            report["editor"] = {"topic": tid, "format": name, "reason": reason}
            choices = [(tid, name)] + [c for c in choices if c[0] != tid]
            log(f"Editor chose {tid} as {name}: {reason}")
        except Exception as e:
            report["editor"] = {"error": str(e)}
            log(f"Editor unavailable ({e}); using candidate order")

    for tid, name in choices[:MAX_ATTEMPTS]:
        topic, (ds, _) = BY_ID[tid], passing[tid]
        fmt_cls = FORMATS[name]
        out = out_root / tid
        out.mkdir(parents=True, exist_ok=True)
        attempt = {"topic": tid, "format": name}
        try:
            facts = post_facts(fmt_cls, topic, ds)
            paths = render(post_pages(fmt_cls, topic, ds, facts), out)
            caption, cap_checks, origin = write_caption(topic, fmt_cls, facts)
            attempt["caption_origin"] = origin
            attempt["caption_checks"] = [asdict(c) for c in cap_checks]
            if not all(c.passed for c in cap_checks):
                attempt["result"] = "caption failed checks"
            else:
                approved, issues = agents.review(paths, facts, caption)
                attempt["review"] = {"approved": approved, "issues": issues}
                attempt["result"] = "approved" if approved else "rejected by reviewer"
            (out / "caption.txt").write_text(caption, encoding="utf-8")
            (out / "facts.json").write_text(json.dumps(facts, indent=1), encoding="utf-8")
            (out / "data.json").write_text(json.dumps(public(ds), indent=1), encoding="utf-8")
        except Exception as e:
            attempt["result"] = f"error: {e}"
            attempt["trace"] = traceback.format_exc()
        report["attempts"].append(attempt)
        log(f"  {tid} ({name}): {attempt['result']}")
        if attempt["result"] == "approved":
            post = {"topic": tid, "format": name, "scope": post_scope(topic, name),
                    "dir": out.relative_to(ROOT).as_posix(), "caption": caption, "slides": len(paths)}
            if as_reel:
                post["reel"] = make_reel(paths, out, f"{day}-{slot}", report,
                                         (name, topic, ds, facts, caption))
            return finish(out_root, report, post, None)
    return finish(out_root, report, None, "no candidate passed caption checks and review")


def make_reel(paths, out, seed, report, post=None):
    """The Reel for an approved post. First choice: the animated version (motion.py), which the reviewer agent
    checks again from one still per scene. If it fails or is rejected: the approved slides as a slideshow.
    Returns the video path, or None (then the slot posts the carousel)."""
    if post:
        name, topic, ds, facts, caption = post
        try:
            video, keys = motion.make(motion.spec(name, topic, ds, facts, paths), out / "reel.mp4", out)
            problems, info = reel.check(video, 0, expected=motion.TOTAL)
            if not problems:
                approved, issues = agents.review(keys, facts, caption, note=motion.REVIEW_NOTE)
                if not approved:
                    problems = ["reviewer: " + "; ".join(issues)]
        except Exception as e:
            problems, info = [f"animated render failed: {e}"], {}
        report["reel_animated"] = {"problems": problems, **info, "sound": dict(motion.LAST_AUDIO)}
        if not problems:
            snd = motion.LAST_AUDIO
            log(f"  Animated Reel approved: {info['seconds']}s, {info['mb']} MB, sound: "
                + (f"{snd.get('mood')} soundtrack" if not snd.get("problems") else f"none ({snd['problems']})"))
            return (out / "reel.mp4").relative_to(ROOT).as_posix()
        log(f"  Animated Reel not used ({'; '.join(problems)[:300]}); trying the slideshow version")
    behind = len(paths) - 2  # "Behind the numbers" sits before the closing slide
    try:
        video = reel.make(paths, out / "reel.mp4", seed, behind_index=behind)
        problems, info = reel.check(video, len(paths), behind)
    except Exception as e:
        problems, info, video = [f"render failed: {e}"], {}, None
    report["reel"] = {"problems": problems, **info}
    if problems:
        log(f"  Reel not usable ({'; '.join(problems)}); this slot will post the carousel")
        return None
    log(f"  Reel ready: {info['seconds']}s, {info['mb']} MB")
    return video.relative_to(ROOT).as_posix()


def finish(out_root, report, post, failure):
    out_root.mkdir(parents=True, exist_ok=True)
    report["post"] = post
    report["failure"] = failure
    (out_root / "report.json").write_text(json.dumps(report, indent=1), encoding="utf-8")
    if post:
        (out_root / "post.json").write_text(json.dumps(post, indent=1), encoding="utf-8")
        log(f"APPROVED: {post['topic']} ({post['format']})")
        return 0
    log(f"NOT POSTING THIS SLOT: {failure}")
    return 1


def publish(day, slot):
    history = load_history()
    if published(history, day, slot):
        log(f"{day} {slot} already published.")
        return 0
    post_file = slot_dir(day, slot) / "post.json"
    if not post_file.exists():
        log("No approved post for this slot.")
        return 1
    post = json.loads(post_file.read_text(encoding="utf-8"))
    token, user_id, base = (os.environ.get(k) for k in ("IG_ACCESS_TOKEN", "IG_USER_ID", "PUBLIC_BASE_URL"))
    if not (token and user_id and base):
        log("Instagram credentials not configured; post prepared but not published.")
        return 1
    urls = [f"{base.rstrip('/')}/{post['dir']}/slide-{i}.jpg" for i in range(1, post["slides"] + 1)]
    if paused():
        log(f"Posting is paused ({paused()['reason']}); not publishing.")
        return 1
    if slot in SLOTS:
        wait_for_slot(day, slot)
    media_type = "carousel"
    try:
        if post.get("reel") and (ROOT / post["reel"]).exists():
            try:
                media_id = publish_reel(user_id, token, ROOT / post["reel"], post["caption"], cover_url=urls[0])
                media_type = "reel"
            except PublishError as e:
                if is_block(e):
                    raise
                log(f"Reel failed ({e}); publishing the carousel instead")
        if media_type == "carousel":
            media_id = publish_carousel(user_id, token, urls, post["caption"])
    except PublishError as e:
        if is_block(e):  # retrying while blocked makes a block longer: stop all attempts for a while
            pause(f"Instagram blocked publishing: {str(e)[:200]}")
        raise
    history.append({"date": day.isoformat(), "slot": slot, "topic": post["topic"], "format": post.get("format"),
                    "scope": post.get("scope", "world"), "media_type": media_type,
                    "status": "published", "media_id": media_id,
                    "published_at": datetime.now().isoformat(timespec="seconds")})
    save_history(history)
    log(f"Published {post['topic']} as {media_type} {media_id}")
    return 0


def is_block(err):
    """Instagram's anti-spam block ("action is blocked", subcode 2207051), as opposed to a technical error."""
    text = str(err)
    return "2207051" in text or "action is blocked" in text.lower() or "restrict certain activity" in text


def audit():
    """Guardrail layers 1-3 on every topic, and each format's checks. No AI calls, nothing published."""
    failed = 0
    for topic in ITEMS:
        ds, base, per_format = run_data_checks(topic)
        ok_formats = [n for n, cs in per_format.items() if all(c.passed for c in cs)]
        ok = all(c.passed for c in base) and ok_formats
        failed += not ok
        head = f"{'PASS' if ok else 'FAIL'}  {topic.id}"
        if ds and ds.get("story"):
            head += f"  ({FORMATS[topic.kind].hint(topic, ds)}, as of {ds['as_of']})"
        elif ds:
            head += f"  (#1 {ds['top'][0]['country']} {fmt(topic.unit, ds['top'][0]['value'])}) formats: {', '.join(ok_formats) or '-'}"
        log(head)
        for c in base + [c for cs in per_format.values() for c in cs]:
            if not c.passed:
                log(f"        {c.layer}: {c.detail}")
    log(f"\n{len(ITEMS) - failed}/{len(ITEMS)} topics and stories pass the data guardrails")
    return 0


def preview(topic_id, name):
    """Renders one post without AI calls, to look at a format."""
    topic = BY_ID[topic_id]
    ds, base, per_format = run_data_checks(topic)
    for c in base + per_format.get(name, []):
        if not c.passed:
            log(f"  check failed - {c.layer}: {c.detail}")
    facts = post_facts(FORMATS[name], topic, ds)
    out = OUTPUT / "preview" / f"{topic_id}-{name}"
    for p in render(post_pages(FORMATS[name], topic, ds, facts), out):
        log(str(p))
    (out / "facts.json").write_text(json.dumps(facts, indent=1), encoding="utf-8")
    return 0


if __name__ == "__main__":
    cmd, args = (sys.argv[1], sys.argv[2:]) if len(sys.argv) > 1 else ("due", [])
    if cmd == "due":
        d = due()
        print(f"{d[0]} {d[1]}" if d else "none")
        sys.exit(0)
    if cmd == "audit":
        sys.exit(audit())
    if cmd == "preview" and len(args) == 2:
        sys.exit(preview(*args))
    if cmd in ("prepare", "publish") and len(args) == 2:
        sys.exit({"prepare": prepare, "publish": publish}[cmd](date.fromisoformat(args[0]), args[1]))
    sys.exit(__doc__)
