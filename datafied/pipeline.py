"""Three posts a day (SLOTS), each on the topic and format the editor judges best.

  py -m datafied.pipeline due                    prints the slot that should run now, e.g. "2026-12-02 midday", or "none"
  py -m datafied.pipeline prepare <date> <slot>  build, check and review that post; writes output/<date>-<slot>/
  py -m datafied.pipeline publish <date> <slot>  publish it to Instagram
  py -m datafied.pipeline audit                  data guardrails on every topic and format, no AI calls
  py -m datafied.pipeline preview <topic> <format>  render one post to output/preview/, no AI calls

prepare exits non-zero when nothing passes every guardrail, so nothing is posted for that slot.
"""

import json
import os
import random
import sys
import traceback
from dataclasses import asdict
from datetime import date, datetime, timedelta
from pathlib import Path

from PIL import Image

from . import agents, checks
from .formats import FORMATS
from .publish import publish_carousel
from .render import html_to_png
from .sources import owid, worldbank
from .topics import BY_ID, TOPICS, fmt

ROOT = Path(__file__).resolve().parent.parent
OUTPUT = ROOT / "output"
HISTORY = ROOT / "data" / "history.json"
# Local post times. 9 am, 12 pm and 6 pm are the strongest slots in Buffer's 2026 study of 9.6M posts.
SLOTS = {"morning": 9, "midday": 12, "evening": 18}
CATCH_UP_HOURS = 2            # after a restart, a missed slot still posts if it is at most this late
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


def due(now=None):
    """The (date, slot) that should run now, or None. Covers yesterday's evening slot just after midnight."""
    now = now or datetime.now()
    history = load_history()
    for day in (now.date(), now.date() - timedelta(days=1)):
        for slot, hour in sorted(SLOTS.items(), key=lambda s: -s[1]):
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


def build_dataset(topic):
    y = date.today().year
    name, s = worldbank.series(topic.indicator, HISTORY_FROM, y)
    names, iso2, region = worldbank.countries(), worldbank.iso2(), worldbank.regions()
    pop = population()
    rows = []
    for code, years in s.items():
        if pop.get(code, 0) < topic.min_population:
            continue
        latest = max(years)
        earlier = [yr for yr in years if latest - 3 <= yr < latest]
        prev_year = max(earlier) if earlier else None
        start_year = next((yr for yr in (2000, 2001, 2002) if yr in years), None)
        rows.append({"code": code, "iso2": iso2[code], "country": names[code], "region": region[code],
                     "population": pop[code], "value": years[latest], "year": latest,
                     "prev": years[prev_year] if prev_year else None, "prev_year": prev_year,
                     "start": years[start_year] if start_year else None, "start_year": start_year})
    if not rows:
        raise RuntimeError(f"No rows for {topic.id}")
    newest = max(r["year"] for r in rows)
    rows = [r for r in rows if r["year"] >= newest - RECENT_WINDOW]
    rows.sort(key=lambda r: r["value"], reverse=True)
    for i, r in enumerate(rows, 1):
        # Countries whose printed values are equal share a rank (1, 1, 1, 4, ...).
        tied = i > 1 and fmt(topic.unit, r["value"]) == fmt(topic.unit, rows[i - 2]["value"])
        r["rank"] = rows[i - 2]["rank"] if tied else i
    world_series = worldbank.world(topic.indicator, HISTORY_FROM, y)
    world_year = max(world_series) if world_series else None
    groups = {}
    for code, (official, years) in worldbank.aggregates(
            topic.indicator, worldbank.REGIONS + worldbank.INCOME_GROUPS, y - 6, y).items():
        value, year = _latest(years, newest)
        if value is not None:
            groups[code] = {"code": code, "name": worldbank.SHORT_NAMES.get(code, official), "official": official,
                            "value": value, "year": year}
    return {"indicator": topic.indicator, "indicator_name": name, "rows": rows, "total": len(rows),
            "latest_year": newest, "top": rows[:10], "bottom": rows[-5:],
            "world": world_series.get(world_year), "world_year": world_year, "world_series": world_series,
            "groups": groups}


def run_data_checks(topic):
    """Layers 1-3 for a topic, then each format's own checks. Returns (dataset, base checks, {format: checks})."""
    try:
        ds = build_dataset(topic)
        other = owid.series(topic.owid) if topic.owid else None
    except Exception as e:
        return None, [checks.Check("source", False, f"fetch failed: {e}")], {}
    base = checks.data_checks(ds, topic, other)
    per_format = {}
    for name in topic.formats:
        try:
            per_format[name] = FORMATS[name].checks(topic, ds, other)
        except Exception as e:
            per_format[name] = [checks.Check(name, False, f"check failed: {e}")]
    return ds, base, per_format


# ---------- content ----------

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

def candidates(day, slot, history):
    """Up to MAX_CANDIDATES topics: not posted in REPEAT_DAYS, least recently used first, mixed themes,
    avoiding the theme of the previous post."""
    posts = [h for h in history if h.get("status") == "published"]
    last = {}
    for h in posts:
        last[h["topic"]] = max(last.get(h["topic"], ""), h["date"])
    days = lambda t: (day - date.fromisoformat(last[t.id])).days if t.id in last else None
    fresh = [t for t in TOPICS if days(t) is None or days(t) >= REPEAT_DAYS]
    if len(fresh) < MAX_CANDIDATES:  # catalog nearly exhausted: fall back to least recently used
        fresh = sorted(TOPICS, key=lambda t: last.get(t.id, ""))
    previous_theme = BY_ID[posts[-1]["topic"]].theme if posts and posts[-1]["topic"] in BY_ID else None
    rng = random.Random(f"{day}-{slot}")
    rng.shuffle(fresh)
    fresh.sort(key=lambda t: (t.theme == previous_theme, last.get(t.id, "")))  # stable: keeps the shuffle within ties
    pool, per_theme = [], {}
    for t in fresh:
        if per_theme.get(t.theme, 0) < MAX_PER_THEME:
            pool.append(t)
            per_theme[t.theme] = per_theme.get(t.theme, 0) + 1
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
        menu.append({"id": tid, "question": FORMATS["ranking"].facts(topic, ds)["question"], "theme": topic.theme,
                     "measure": topic.subtitle, "days_since_posted": days(topic),
                     "highest": [f"{r['country']} {f(r['value'])}" for r in ds["top"][:3]],
                     "lowest": [f"{r['country']} {f(r['value'])}" for r in ds["bottom"][-3:]],
                     "formats": options})
    return menu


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
    report = {"date": day.isoformat(), "slot": slot, "candidates": {}, "attempts": []}
    pool = [BY_ID[force[0]]] if force else None
    pool, days, previous_theme = (pool, lambda t: None, None) if force else candidates(day, slot, history)
    log(f"{day} {slot}. Previous theme: {previous_theme}. Candidates: {[t.id for t in pool]}")

    # Guardrail layers 1-3 for every candidate, plus each format's checks, so the editor only sees sound options.
    passing = {}
    for topic in pool:
        ds, base, per_format = run_data_checks(topic)
        ok_formats = [n for n, cs in per_format.items() if all(c.passed for c in cs)]
        ok = all(c.passed for c in base) and ok_formats
        report["candidates"][topic.id] = {"passed": bool(ok), "checks": [asdict(c) for c in base],
                                          "formats": {n: [asdict(c) for c in cs] for n, cs in per_format.items()}}
        failed = [c.detail for c in base if not c.passed]
        log(f"  {topic.id}: {'PASS ' + ', '.join(ok_formats) if ok else 'FAIL - ' + '; '.join(failed or ['no format passed'])}")
        if ok:
            passing[topic.id] = (ds, ok_formats)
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
            facts = fmt_cls.facts(topic, ds)
            paths = render(fmt_cls.pages(topic, ds, facts), out)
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
            (out / "data.json").write_text(json.dumps(ds, indent=1), encoding="utf-8")
        except Exception as e:
            attempt["result"] = f"error: {e}"
            attempt["trace"] = traceback.format_exc()
        report["attempts"].append(attempt)
        log(f"  {tid} ({name}): {attempt['result']}")
        if attempt["result"] == "approved":
            return finish(out_root, report, {"topic": tid, "format": name, "dir": out.relative_to(ROOT).as_posix(),
                                             "caption": caption, "slides": len(paths)}, None)
    return finish(out_root, report, None, "no candidate passed caption checks and review")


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
    if slot in SLOTS:
        wait_for_slot(day, slot)
    media_id = publish_carousel(user_id, token, urls, post["caption"])
    history.append({"date": day.isoformat(), "slot": slot, "topic": post["topic"], "format": post.get("format"),
                    "status": "published", "media_id": media_id,
                    "published_at": datetime.now().isoformat(timespec="seconds")})
    save_history(history)
    log(f"Published {post['topic']} as media {media_id}")
    return 0


def audit():
    """Guardrail layers 1-3 on every topic, and each format's checks. No AI calls, nothing published."""
    failed = 0
    for topic in TOPICS:
        ds, base, per_format = run_data_checks(topic)
        ok_formats = [n for n, cs in per_format.items() if all(c.passed for c in cs)]
        ok = all(c.passed for c in base) and ok_formats
        failed += not ok
        head = f"{'PASS' if ok else 'FAIL'}  {topic.id}"
        if ds:
            head += f"  (#1 {ds['top'][0]['country']} {fmt(topic.unit, ds['top'][0]['value'])}) formats: {', '.join(ok_formats) or '-'}"
        log(head)
        for c in base + [c for cs in per_format.values() for c in cs]:
            if not c.passed:
                log(f"        {c.layer}: {c.detail}")
    log(f"\n{len(TOPICS) - failed}/{len(TOPICS)} topics pass the data guardrails")
    return 0


def preview(topic_id, name):
    """Renders one post without AI calls, to look at a format."""
    topic = BY_ID[topic_id]
    ds, base, per_format = run_data_checks(topic)
    for c in base + per_format.get(name, []):
        if not c.passed:
            log(f"  check failed - {c.layer}: {c.detail}")
    facts = FORMATS[name].facts(topic, ds)
    out = OUTPUT / "preview" / f"{topic_id}-{name}"
    for p in render(FORMATS[name].pages(topic, ds, facts), out):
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
