"""Two posts a day, 12 hours apart (SLOTS).

  py -m datafied.pipeline due                    prints the slot that should run now, e.g. "2026-12-01 am", or "none"
  py -m datafied.pipeline prepare <date> <slot>  build, check and review that post; writes output/<date>-<slot>/
  py -m datafied.pipeline publish <date> <slot>  publish it to Instagram
  py -m datafied.pipeline audit                  data guardrails on every topic, no AI calls

prepare exits non-zero when no topic passes every guardrail, so nothing is posted for that slot.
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

from . import agents, checks, slides
from .flags import flag_file
from .publish import publish_carousel
from .render import html_to_png
from .sources import owid, worldbank
from .topics import BY_ID, TOPICS, fmt

ROOT = Path(__file__).resolve().parent.parent
OUTPUT = ROOT / "output"
HISTORY = ROOT / "data" / "history.json"
SLOTS = {"am": 9, "pm": 21}   # local hour of each daily post
CATCH_UP_HOURS = 4            # after a restart, a missed slot still posts if it is at most this late
REPEAT_DAYS = 30
MAX_CANDIDATES = 8
MAX_PER_THEME = 2
MAX_ATTEMPTS = 3
RECENT_WINDOW = 2  # a country's value counts only if it is at most this many years older than the newest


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
            if scheduled <= now <= scheduled + timedelta(hours=CATCH_UP_HOURS):
                return None if published(history, day, slot) else (day, slot)
    return None


# ---------- data ----------

_population = None


def population():
    global _population
    if _population is None:
        y = date.today().year
        _, s = worldbank.series("SP.POP.TOTL", y - 6, y)
        _population = {code: years[max(years)] for code, years in s.items()}
    return _population


def build_dataset(topic):
    y = date.today().year
    name, s = worldbank.series(topic.indicator, y - 12, y)
    names, iso2 = worldbank.countries(), worldbank.iso2()
    pop = population()
    rows = []
    for code, years in s.items():
        if pop.get(code, 0) < topic.min_population:
            continue
        latest = max(years)
        earlier = [yr for yr in years if latest - 3 <= yr < latest]
        prev_year = max(earlier) if earlier else None
        rows.append({"code": code, "iso2": iso2[code], "country": names[code], "value": years[latest], "year": latest,
                     "prev": years[prev_year] if prev_year else None, "prev_year": prev_year})
    if not rows:
        raise RuntimeError(f"No rows for {topic.id}")
    newest = max(r["year"] for r in rows)
    rows = [r for r in rows if r["year"] >= newest - RECENT_WINDOW]
    rows.sort(key=lambda r: r["value"], reverse=True)
    for i, r in enumerate(rows, 1):
        # Countries whose printed values are equal share a rank (1, 1, 1, 4, ...).
        tied = i > 1 and fmt(topic.unit, r["value"]) == fmt(topic.unit, rows[i - 2]["value"])
        r["rank"] = rows[i - 2]["rank"] if tied else i
    world, world_year = worldbank.world(topic.indicator, y - 6, y)
    return {"indicator": topic.indicator, "indicator_name": name, "rows": rows, "total": len(rows),
            "latest_year": newest, "top": rows[:10], "bottom": rows[-5:],
            "world": world, "world_year": world_year}


def years_label(ds):
    years = sorted({r["year"] for r in ds["top"] + ds["bottom"]})
    return str(years[0]) if len(years) == 1 else f"{years[0]}-{years[-1]}"


def fact_sheet(topic, ds):
    f = lambda v: fmt(topic.unit, v)
    return {
        "question": re.sub(r"<[^>]+>", "", topic.title_html),
        "measure": topic.subtitle,
        "unit": topic.unit_text or topic.subtitle,
        "source": f"{worldbank.SOURCE_NAME}, {ds['indicator_name']} ({years_label(ds)})",
        "countries_ranked": ds["total"],
        "included": f"Countries with at least {topic.min_population / 1e6:g} million people and data from {ds['latest_year'] - RECENT_WINDOW} or later",
        "highest_10": [{"rank": r["rank"], "country": r["country"], "value": f(r["value"]), "year": r["year"]} for r in ds["top"]],
        "lowest_5": [{"rank": r["rank"], "country": r["country"], "value": f(r["value"]), "year": r["year"]} for r in ds["bottom"]],
        "world_figure": None if ds["world"] is None else
            {"label": topic.world_label, "value": f(ds["world"]), "year": ds["world_year"]},
    }


# ---------- content ----------

def build_slides(topic, ds, out):
    f = lambda v: fmt(topic.unit, v)
    source = f"{worldbank.SOURCE_NAME} ({years_label(ds)})"
    rows = lambda rs: [{"rank": r["rank"], "label": r["country"], "value": r["value"],
                        "flag": flag_file(r["iso2"])} for r in rs]
    scale = max(r["value"] for r in ds["top"])
    top = ds["top"][0]
    hero = {"country": top["country"], "flag": flag_file(top["iso2"]), "value": f(top["value"]),
            "unit": "" if topic.unit in ("pct", "count", "area") else topic.unit_text}
    count = f"Out of {ds['total']} countries with at least {topic.min_population / 1e6:g} million people"
    world = None
    if ds["world"] is not None:
        world = (f"<b>{topic.world_label}</b>{ds['world_year']}", f(ds["world"]))
    pages = [
        slides.cover(topic.theme, topic.title_html, topic.subtitle, hero, source, 1, 4),
        slides.ranking(topic.theme, topic.top_heading, count, rows(ds["top"]), f, source, 2, 4, scale_max=scale),
        slides.ranking(topic.theme, topic.bottom_heading, count, rows(ds["bottom"]), f, source, 3, 4,
                       scale_max=scale, highlight_first=False, world=world),
        slides.outro(topic.theme, "Where does <span class='hl'>your country</span> rank?", source, 4, 4),
    ]
    paths = []
    for i, html in enumerate(pages, 1):
        png = html_to_png(html, out / f"slide-{i}.png")
        Image.open(png).convert("RGB").save(png.with_suffix(".jpg"), quality=92)
        paths.append(png)
    return paths


def template_caption(facts):
    top, low = facts["highest_10"][0], facts["lowest_5"][-1]
    lines = [facts["question"], ""]
    body = f"{top['country']} ranks first at {top['value']}."
    if facts["world_figure"]:
        body += f" The {facts['world_figure']['label'].lower()} is {facts['world_figure']['value']}."
    body += f" {low['country']} ranks last of the {facts['countries_ranked']} countries compared, at {low['value']}."
    lines += [body, "", "Where does your country rank?"]
    return "\n".join(lines), []


def assemble_caption(text, hashtags, topic, facts):
    tags = list(dict.fromkeys(hashtags + ["datafied", "data", "dataviz"] + list(topic.tags)))[:6]
    return f"{text}\n\nSource: {facts['source']}\n\n" + " ".join(f"#{t}" for t in tags)


def write_caption(topic, ds, facts):
    """Writer agent with up to two corrections; falls back to a fixed template. Returns (caption, checks, origin)."""
    feedback = None
    for _ in range(3):
        try:
            text, tags = agents.write_caption(facts, feedback)
        except Exception as e:
            log(f"  writer failed: {e}")
            break
        caption = assemble_caption(text, tags, topic, facts)
        results = checks.caption_checks(caption, ds, topic)
        failed = [c.detail for c in results if not c.passed]
        if not failed:
            return caption, results, "writer"
        log(f"  caption rejected: {failed}")
        feedback = failed
    text, tags = template_caption(facts)
    caption = assemble_caption(text, tags, topic, facts)
    return caption, checks.caption_checks(caption, ds, topic), "template"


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


def run_data_checks(topic):
    try:
        ds = build_dataset(topic)
        other = owid.series(topic.owid) if topic.owid else None
        return ds, checks.data_checks(ds, topic, other)
    except Exception as e:
        return None, [checks.Check("source", False, f"fetch failed: {e}")]


def slot_dir(day, slot):
    return OUTPUT / f"{day.isoformat()}-{slot}"


def prepare(day, slot):
    history = load_history()
    if published(history, day, slot):
        log(f"{day} {slot} already published; nothing to do.")
        return 0
    out_root = slot_dir(day, slot)
    if (out_root / "post.json").exists():  # a retry after a failed publish reuses the approved post
        log(f"{day} {slot} already prepared and approved; reusing it.")
        return 0
    report = {"date": day.isoformat(), "slot": slot, "candidates": {}, "attempts": []}
    pool, days, previous_theme = candidates(day, slot, history)
    log(f"{day} {slot}. Previous theme: {previous_theme}. Candidates: {[t.id for t in pool]}")

    # Layers 1-3 for every candidate, so the editor only sees topics with sound data.
    passing = {}
    for topic in pool:
        ds, results = run_data_checks(topic)
        ok = all(c.passed for c in results)
        report["candidates"][topic.id] = {"passed": ok, "checks": [asdict(c) for c in results]}
        log(f"  {topic.id}: {'PASS' if ok else 'FAIL'}" + ("" if ok else " - " + "; ".join(c.detail for c in results if not c.passed)))
        if ok:
            passing[topic.id] = ds
    if not passing:
        return finish(out_root, report, None, "no topic passed the data checks")

    order = list(passing)
    try:
        menu = [{"id": tid, "title": fact_sheet(BY_ID[tid], passing[tid])["question"], "theme": BY_ID[tid].theme,
                 "days_since_posted": days(BY_ID[tid]),
                 "preview": [f"{r['country']} {fmt(BY_ID[tid].unit, r['value'])}" for r in passing[tid]["top"][:3]]}
                for tid in order]
        chosen, reason = agents.choose_topic(menu, previous_theme)
        report["editor"] = {"chosen": chosen, "reason": reason}
        order.remove(chosen)
        order.insert(0, chosen)
        log(f"Editor chose {chosen}: {reason}")
    except Exception as e:
        report["editor"] = {"error": str(e)}
        log(f"Editor unavailable ({e}); using candidate order")

    for tid in order[:MAX_ATTEMPTS]:
        topic, ds = BY_ID[tid], passing[tid]
        out = out_root / tid
        out.mkdir(parents=True, exist_ok=True)
        attempt = {"topic": tid}
        try:
            facts = fact_sheet(topic, ds)
            paths = build_slides(topic, ds, out)
            caption, cap_checks, origin = write_caption(topic, ds, facts)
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
        log(f"  {tid}: {attempt['result']}")
        if attempt["result"] == "approved":
            return finish(out_root, report, {"topic": tid, "dir": out.relative_to(ROOT).as_posix(),
                                             "caption": caption, "slides": len(paths)}, None)
    return finish(out_root, report, None, "no candidate passed caption checks and review")


def finish(out_root, report, post, failure):
    out_root.mkdir(parents=True, exist_ok=True)
    report["post"] = post
    report["failure"] = failure
    (out_root / "report.json").write_text(json.dumps(report, indent=1), encoding="utf-8")
    if post:
        (out_root / "post.json").write_text(json.dumps(post, indent=1), encoding="utf-8")
        log(f"APPROVED: {post['topic']}")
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
    media_id = publish_carousel(user_id, token, urls, post["caption"])
    history.append({"date": day.isoformat(), "slot": slot, "topic": post["topic"], "status": "published",
                    "media_id": media_id, "published_at": datetime.now().isoformat(timespec="seconds")})
    save_history(history)
    log(f"Published {post['topic']} as media {media_id}")
    return 0


def audit():
    """Runs guardrail layers 1-3 on every topic in the catalog. No AI calls, nothing published."""
    failed = 0
    for topic in TOPICS:
        ds, results = run_data_checks(topic)
        ok = all(c.passed for c in results)
        failed += not ok
        head = f"{'PASS' if ok else 'FAIL'}  {topic.id}"
        if ds:
            head += f"  (#1 {ds['top'][0]['country']} {fmt(topic.unit, ds['top'][0]['value'])}, {ds['total']} countries)"
        log(head)
        for c in results:
            if not c.passed:
                log(f"        {c.layer}: {c.detail}")
    log(f"\n{len(TOPICS) - failed}/{len(TOPICS)} topics pass the data guardrails")
    return 0


if __name__ == "__main__":
    cmd, args = (sys.argv[1], sys.argv[2:]) if len(sys.argv) > 1 else ("due", [])
    if cmd == "due":
        d = due()
        print(f"{d[0]} {d[1]}" if d else "none")
        sys.exit(0)
    if cmd == "audit":
        sys.exit(audit())
    if cmd in ("prepare", "publish") and len(args) == 2 and args[1] in SLOTS:
        sys.exit({"prepare": prepare, "publish": publish}[cmd](date.fromisoformat(args[0]), args[1]))
    sys.exit(__doc__)


