"""AI capability stories from Epoch AI's Benchmarking Hub (https://epoch.ai/benchmarks, CC BY): which models are
best at each skill, which are most capable overall (the Epoch Capabilities Index, ECI), and how the race moves
over time between labs, countries, and open and closed models.

The hub publishes one clean table of results (model x benchmark), model metadata (lab, country, open or closed
weights) and the ECI, a single score per model fitted across all benchmarks. Scores are Epoch's own runs or
results it collected and checked.
"""

import csv
import io
import re
from datetime import date
from functools import cache

from .charts import PALETTE
from .slides import MINT
from .stories import Story, _epoch_zip, iso2_of, leaders

ZIP = "benchmark_data.zip"


def _rows(name):
    z = _epoch_zip(ZIP)
    full = next(n for n in z.namelist() if n.endswith(name))
    return list(csv.DictReader(io.StringIO(z.read(full).decode("utf-8-sig"))))


def _d(text):
    return date.fromisoformat(text[:10])


def _year(d):
    """A date as a decimal year, for time axes."""
    return d.year + (d.timetuple().tm_yday - 1) / 365.25


def _month(d):
    return d.strftime("%b %Y")


def _country(name):
    return (name or "").split(",")[0].strip().replace(" of America", "")


def _lab(name):
    first = (name or "").split(",")[0].strip()
    return "Google" if first.startswith("Google") else first


@cache
def eci():
    """Every model with an ECI score: name, score, date, lab, country, open or closed, model versions."""
    out = []
    for r in _rows("eci_scores.csv"):
        if not (r.get("eci") and r.get("date")):
            continue
        out.append({"name": r["Display name"] or r["Model"], "eci": float(r["eci"]), "date": _d(r["date"]),
                    "lab": _lab(r["Organization"]), "country": _country(r["Country (of organization)"]),
                    "open": r["Accessibility group"], "versions": {v.strip() for v in r.get("model_versions", "").split(",")}})
    if len(out) < 100:
        raise RuntimeError(f"ECI: only {len(out)} models")
    return out


@cache
def results():
    """Raw benchmark results, as published in each benchmark's own file (benchmark_metadata.csv names the file,
    the score column and the scale that turns it into a 0-1 fraction):
    {benchmark: [{"model" (readable name), "version", "score" (0-1), "date"}]}.
    The hub's processed table is not used for scores: it rescales them between chance and a ceiling."""
    z = _epoch_zip(ZIP)
    names = {r["model_version"]: r["display_name"] for r in _rows("model_metadata.csv") if r["model_version"]}
    out = {}
    # Benchmarks whose metadata row has no file (Epoch's own older runs): file and score column given here.
    fallback = {"SWE-Bench verified": ("swe_bench_verified.csv", "Best score (across scorers)")}
    for meta in _rows("benchmark_metadata.csv"):
        f, col = meta["source_file"], meta["score_column"]
        if not (f and col) and meta["benchmark"] in fallback:
            f, col = fallback[meta["benchmark"]]
        if not (f and col and f in z.namelist()):
            continue
        scale = float(meta["scale"] or 1)
        for r in csv.DictReader(io.StringIO(z.read(f).decode("utf-8-sig"))):
            v, ver, d = r.get(col), r.get("Model version", ""), r.get("Release date", "")
            if not (v and ver and d[:4].isdigit()):
                continue
            out.setdefault(meta["benchmark"], []).append(
                {"model": names.get(ver) or ver, "version": ver, "score": float(v) * scale, "date": _d(d)})
    return out


@cache
def models():
    """model_version -> {"lab", "country", "open"} from the hub's model metadata."""
    return {r["model_version"]: {"lab": _lab(r["organization"]), "country": _country(r["country"]),
                                 "open": r["accessibility"]} for r in _rows("model_metadata.csv") if r["model_version"]}


def _flag(country):
    from .stories import flag
    return flag(country)


# ---------- leaderboards ----------

EFFORT = re.compile(r"\s*\((?:max|xhigh|high|medium|low|minimal|none|unknown|unknown thinking|thinking|"
                    r"no thinking|default|\d+k?)\)$", re.I)


def base_name(name):
    """One model at its best setting: "GPT-6.2 Astra (max)" and "GPT-6.2 Astra (xhigh)" are the same model."""
    return EFFORT.sub("", name).strip()


def benchmark_leaders(name):
    def build():
        rows = results().get(name, [])
        best = {}
        for r in rows:
            key = base_name(r["model"])
            if key not in best or r["score"] > best[key]["score"]:
                best[key] = {**r, "model": key}
        ranked = sorted(best.values(), key=lambda r: (-r["score"], r["model"]))[:10]
        meta = models()
        items = []
        for r in ranked:
            m = meta.get(r["version"], {})
            items.append({"label": r["model"], "value": 100 * r["score"], **_flag(m.get("country")),
                          "sub": f"{m.get('lab') or 'unknown lab'}, {_month(r['date'])}"})
        newest = max(r["date"] for r in rows)
        return leaders(items, newest, f"Best result of each of {len(best)} models tested", f"up to {_month(newest)}")
    return build


def smartest():
    rows = sorted(eci(), key=lambda r: -r["eci"])[:10]
    items = [{"label": r["name"], "value": r["eci"], **_flag(r["country"]), "sub": f"{r['lab']}, {_month(r['date'])}"}
             for r in rows]
    newest = max(r["date"] for r in eci())
    return leaders(items, newest, f"Out of {len(eci())} models scored by Epoch AI", f"up to {_month(newest)}")


# ---------- the race over time ----------

def _best_to_date(rows, start):
    """Monthly points: the highest score released by the end of each month, from `start`."""
    pts = []
    y, m = start.year, start.month
    last = max(r["date"] for r in rows)
    while (y, m) <= (last.year, last.month):
        end = date(y + (m == 12), m % 12 + 1, 1)
        have = [r["eci"] for r in rows if r["date"] < end]
        if have:
            pts.append((y + (m - 0.5) / 12, max(have)))
        y, m = (y + 1, 1) if m == 12 else (y, m + 1)
    return pts


def race_by(key, groups, start=date(2023, 1, 1), names=None):
    def build():
        rows = eci()
        series = []
        for i, g in enumerate(groups):
            sel = [r for r in rows if r[key] == g]
            if sel:
                series.append({"name": (names or {}).get(g, g), "points": _best_to_date(sel, start),
                               "color": PALETTE[i]})
        newest = max(r["date"] for r in rows)
        return {"kind": "race", "series": series, "as_of": newest,
                "count_line": "Best Epoch Capabilities Index score released so far, each month"}
    return build


def lab_race():
    rows = eci()
    best = {}
    for r in rows:
        best[r["lab"]] = max(best.get(r["lab"], 0), r["eci"])
    labs = [l for l, _ in sorted(best.items(), key=lambda kv: -kv[1]) if l][:5]
    data = race_by("lab", labs, start=date(2024, 1, 1))()
    data["count_line"] = "Each lab's best Epoch Capabilities Index score so far, each month"
    return data


def frontier_records():
    rows = sorted(eci(), key=lambda r: r["date"])
    rows = [r for r in rows if r["date"] >= date(2023, 1, 1)]
    recs, best = [], -1
    for r in rows:
        if r["eci"] > best:
            best = r["eci"]
            recs.append((_year(r["date"]), r["eci"], r["name"]))
    return {"kind": "records", "points": [(_year(r["date"]), r["eci"]) for r in rows], "records": recs,
            "as_of": rows[-1]["date"], "log": False,
            "count_line": f"{len(rows)} models since 2023; the line steps up at each new record"}


def metr_records():
    rows = _rows("metr_time_horizons_external.csv")
    names = {r["model_version"]: r["display_name"] for r in _rows("model_metadata.csv") if r["model_version"]}
    pts = []
    for r in rows:
        if r.get("Time horizon") and r.get("Release date"):
            name = base_name(names.get(r["Model version"]) or r["Model version"])
            pts.append((_year(_d(r["Release date"])), float(r["Time horizon"]) / 60, name))
    pts.sort()
    recs, best = [], 0
    for x, y, name in pts:
        if y > best:
            best = y
            recs.append((x, y, name))
    newest = max(_d(r["Release date"]) for r in rows if r.get("Release date"))
    return {"kind": "records", "points": [(x, y) for x, y, _ in pts], "records": recs, "as_of": newest, "log": True,
            "count_line": "Each dot is a model measured by METR; the line steps up at each new record"}


def capability_scatter():
    rows = [r for r in eci() if r["date"] >= date(2024, 1, 1)]
    groups = {"United States": MINT, "China": PALETTE[2], "Elsewhere": PALETTE[1]}
    pts = [(_year(r["date"]), r["eci"], r["country"] if r["country"] in ("United States", "China") else "Elsewhere")
           for r in rows]
    top = max(rows, key=lambda r: r["eci"])
    china = [r for r in rows if r["country"] == "China"]
    labels = [(_year(top["date"]), top["eci"], top["name"])]
    if china:
        c = max(china, key=lambda r: r["eci"])
        labels.append((_year(c["date"]), c["eci"], c["name"]))
    return {"kind": "scatter", "points": pts, "groups": groups, "labels": labels,
            "as_of": max(r["date"] for r in rows),
            "count_line": f"{len(rows)} models released since January 2024, by the developer's country"}


def lab_share():
    top = sorted(eci(), key=lambda r: -r["eci"])[:50]
    counts = {}
    for r in top:
        counts[r["lab"] or "Unknown"] = counts.get(r["lab"] or "Unknown", 0) + 1
    ranked = sorted(counts.items(), key=lambda kv: -kv[1])
    slices = ranked[:5]
    rest = sum(v for _, v in ranked[5:])
    if rest:
        slices.append(("Other labs", rest))
    return {"kind": "donut", "slices": slices, "center": "50", "center_small": "most capable models",
            "as_of": max(r["date"] for r in top),
            "count_line": "Who built the 50 models with the highest Epoch Capabilities Index scores"}


HEAT_COLS = [("GPQA diamond", "Science"), ("FrontierMath-Tiers-1-3-v2-Private", "Hard math"),
             ("ARC-AGI-2", "Puzzles"), ("SimpleBench", "Trick questions"),
             ("SimpleQA Verified", "Facts"), ("Chess Puzzles", "Chess")]


def capability_heatmap():
    """The best model of each of the six leading labs (by ECI) across six skills."""
    res = results()
    best_lab = {}
    for r in sorted(eci(), key=lambda r: -r["eci"]):
        if r["lab"] and r["lab"] not in best_lab:
            best_lab[r["lab"]] = r
    chosen, cells = [], []
    for m in best_lab.values():  # labs in order of their best model; skip models missing from most tests
        row = []
        for bench, _ in HEAT_COLS:
            scores = [x["score"] for x in res.get(bench, []) if base_name(x["model"]) == m["name"]]
            row.append(100 * max(scores) if scores else None)
        if sum(v is not None for v in row) >= len(HEAT_COLS) - 1:
            chosen.append(m)
            cells.append(row)
        if len(chosen) == 6:
            break
    return {"kind": "heatmap", "rows": [m["name"] for m in chosen], "labs": [m["lab"] for m in chosen],
            "cols": [c for _, c in HEAT_COLS], "benchmarks": [b for b, _ in HEAT_COLS], "cells": cells,
            "as_of": max(m["date"] for m in chosen),
            "count_line": "Each lab's most capable model, share of each test passed"}


# ---------- the catalog ----------

def _bench(sid, bench, title, subtitle, tags, group="benchmarks", max_age=240):
    return Story(sid, "AI", "leaders", title, subtitle, "pct", "Epoch AI", benchmark_leaders(bench), (0, 100), tags,
                 max_age_days=max_age, group=group)


STORIES_AI = [
    Story("ai-smartest", "AI", "leaders", "Which AI models are the most <span class='hl'>capable</span> overall?",
          "Epoch Capabilities Index: one score per model, combining its results across dozens of benchmarks",
          "eci", "Epoch AI", smartest, (0, 400), ("ai", "llm", "aimodels"), max_age_days=60, group="capabilities"),
    _bench("ai-frontiermath-t4", "FrontierMath-Tier-4-v2-Private", "Can AI solve <span class='hl'>research-level</span> math?",
           "FrontierMath Tier 4: share of research-level math problems solved, %", ("ai", "math", "research")),
    _bench("ai-arc-agi", "ARC-AGI-2", "Which AI models solve puzzles <span class='hl'>humans</span> find easy?",
           "ARC-AGI-2: share of visual pattern puzzles solved, %", ("ai", "reasoning", "llm")),
    _bench("ai-simplebench", "SimpleBench", "Which AI models see through <span class='hl'>trick questions</span>?",
           "SimpleBench: share of common-sense trick questions answered correctly, %", ("ai", "reasoning", "llm")),
    _bench("ai-agents-work", "APEX-Agents", "Which AI agents handle <span class='hl'>professional work</span> best?",
           "APEX-Agents: score on long, multi-step tasks from professional jobs, %", ("ai", "agents", "work")),
    _bench("ai-freelance", "Remote Labor Index", "How much real <span class='hl'>freelance work</span> can AI do?",
           "Remote Labor Index: share of real freelance projects completed to a standard a client would accept, %",
           ("ai", "work", "jobs")),
    _bench("ai-geoguess", "GeoBench", "Can AI tell <span class='hl'>where</span> a photo was taken?",
           "GeoBench: share of photos placed in the right country, %", ("ai", "vision", "geography")),
    Story("ai-frontier-records", "AI", "records", "How fast is the <span class='hl'>best</span> AI getting better?",
          "Epoch Capabilities Index of every model, with the record line", "eci", "Epoch AI", frontier_records,
          (0, 400), ("ai", "progress", "llm"), min_items=5, max_age_days=60, group="race", hero_label="Record holder"),
    Story("ai-us-china", "AI", "race", "Is <span class='hl'>China</span> catching up in AI?",
          "Best Epoch Capabilities Index score released so far: US vs China", "eci", "Epoch AI",
          race_by("country", ["United States", "China"]), (0, 400), ("ai", "china", "usa"), min_items=2,
          max_age_days=60, group="race"),
    Story("ai-open-closed", "AI", "race", "Are <span class='hl'>open</span> AI models catching up?",
          "Best Epoch Capabilities Index score so far: closed models vs models anyone can download", "eci", "Epoch AI",
          race_by("open", ["Closed weights", "Open weights"], names={"Closed weights": "Closed models",
                                                                     "Open weights": "Open-weight models"}),
          (0, 400), ("ai", "opensource", "llm"), min_items=2, max_age_days=60, group="race"),
    Story("ai-lab-race", "AI", "race", "Which <span class='hl'>AI lab</span> is in the lead?",
          "Each lab's best Epoch Capabilities Index score so far", "eci", "Epoch AI", lab_race, (0, 400),
          ("ai", "openai", "llm"), min_items=3, max_age_days=60, group="race"),
    Story("ai-metr-records", "AI", "records", "How long can AI agents <span class='hl'>work</span> on their own?",
          "METR time horizon: hours of skilled human work in tasks a model completes half the time (log scale)",
          "hours", "METR via Epoch AI", metr_records, (0.0001, 1000), ("ai", "agents", "progress"), min_items=5,
          max_age_days=300, group="race", hero_label="Record holder"),
    Story("ai-capability-scatter", "AI", "scatter", "Where does every new AI model <span class='hl'>land</span>?",
          "Epoch Capabilities Index of each model by release date, by the developer's country", "eci", "Epoch AI",
          capability_scatter, (0, 400), ("ai", "llm", "aimodels"), min_items=30, max_age_days=60, group="race"),
    Story("ai-lab-share", "AI", "donut", "Who builds the most capable <span class='hl'>AI models</span>?",
          "Labs behind the 50 models with the highest Epoch Capabilities Index scores", "count", "Epoch AI",
          lab_share, (0, 50), ("ai", "labs", "llm"), min_items=3, max_age_days=60, group="capabilities"),
    Story("ai-skills-map", "AI", "heatmap", "Which AI is best at <span class='hl'>what</span>?",
          "Share of each test passed by each lab's most capable model, %", "pct", "Epoch AI", capability_heatmap,
          (0, 100), ("ai", "llm", "benchmarks"), min_items=4, max_age_days=60, group="capabilities"),
]


# The older benchmark stories now read the same clean table (readable model names, one row per model).
from dataclasses import replace as _replace  # noqa: E402

from .stories import STORIES as _BASE  # noqa: E402

_SWAP = {"ai-gpqa": "GPQA diamond", "ai-frontiermath": "FrontierMath-Tiers-1-3-v2-Private",
         "ai-simpleqa": "SimpleQA Verified", "ai-chess-puzzles": "Chess Puzzles", "ai-swe-bench": "SWE-Bench verified"}
ALL_STORIES = [(_replace(s, build=benchmark_leaders(_SWAP[s.id]), group="benchmarks") if s.id in _SWAP else s)
               for s in _BASE] + STORIES_AI
ALL_STORIES = [(_replace(s, subtitle="FrontierMath (tiers 1-3): share of unpublished, expert-written math problems "
                                     "solved, %") if s.id == "ai-frontiermath" else s) for s in ALL_STORIES]
BY_ID = {s.id: s for s in ALL_STORIES}
assert len(BY_ID) == len(ALL_STORIES), "Duplicate story id"
