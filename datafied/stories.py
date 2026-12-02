"""Posts that are not country rankings: AI (models, benchmarks, compute, investment) and the long-run history
of the world. Each story builds its numbers in code from one public source and uses one of two formats
(see formats.py):

  leaders  a top-10 bar chart of named items: AI models, labs, supercomputers, countries or regions
  trend    a line chart over time, on a log scale when values grow by orders of magnitude

The guardrails are the same idea as for country topics: minimum coverage, freshness, plausible ranges,
no duplicates, believable steps between years, a second source where one exists, then the reviewer agent.
Epoch AI figures marked "Speculative" by Epoch are never used.
"""

import csv
import io
import re
import zipfile
from dataclasses import dataclass, field
from datetime import date, timedelta
from functools import cache

from .sources import owid, worldbank
from .sources.http import get
from .topics import UNIT_LABEL

EPOCH = "https://epoch.ai/data/{}"
TRUSTED = {"Confident", "Likely"}  # Epoch's confidence labels we accept for estimated figures
WINDOW_DAYS = 365


@dataclass(frozen=True)
class Story:
    id: str
    theme: str               # "AI" posts fill the AI slots; others ("History") fill the general ones
    kind: str                # "leaders" or "trend"
    title_html: str
    subtitle: str            # what is measured, plainly
    unit: str
    source_name: str
    build: object            # () -> data dict, see leaders() and trend() below
    value_range: tuple
    tags: tuple = ()
    min_items: int = 8
    max_age_days: int = 400  # newest data point must be at most this old
    log: bool = False
    max_step: float | None = None  # trend: largest believable relative change between consecutive points
    hero_label: str = "World"      # trend: name on the cover card
    cross: tuple | None = None     # trend: (World Bank indicator, scale, tolerance) checked year by year
    source: str = "story"
    unit_label: str | None = None
    group: str = "general"         # AI posts rotate between groups: models, benchmarks, compute, money, history
    trim_to_cross: bool = False    # end the line at the second source's last year (drops projections)

    @property
    def scope(self):
        return "world"

    @property
    def formats(self):
        return (self.kind,)

    @property
    def unit_text(self):
        return self.unit_label or UNIT_LABEL.get(self.unit, "")

    @property
    def world_label(self):
        return "World"


def leaders(items, as_of, count_line, period):
    """items: [{"label", "value", "iso2" (or None), "sub"}], best first. as_of: date of the newest data."""
    return {"kind": "leaders", "items": items, "as_of": as_of, "count_line": count_line, "period": period}


def trend(points, as_of, count_line, labels=None):
    """points: [(year, value)] ascending. labels: optional {year: text}, e.g. the model behind each point."""
    return {"kind": "trend", "points": points, "as_of": as_of, "count_line": count_line, "labels": labels or {}}


# ---------- helpers ----------

COUNTRY_ALIASES = {
    "United States of America": "us", "United States": "us", "United Kingdom": "gb", "South Korea": "kr",
    "Korea (Republic of)": "kr", "Hong Kong": "hk", "Taiwan": "tw", "Russia": "ru", "Iran (Islamic Republic of)": "ir",
    "Czechia": "cz", "China": "cn", "Viet Nam": "vn", "Türkiye": "tr", "Turkey": "tr",
}


@cache
def _name_to_iso2():
    out = {name: worldbank.iso2()[code] for code, name in worldbank.countries().items()}
    out.update(COUNTRY_ALIASES)
    return out


def iso2_of(country):
    """ISO2 code for a country name, or None (e.g. "Multinational")."""
    first = (country or "").split(",")[0].strip()
    return _name_to_iso2().get(first)


def flag(country):
    """{"iso2", "country"} for an item's flag: the code, and the readable name the fact sheet states."""
    code = iso2_of(country)
    name = (country or "").split(",")[0].strip().replace(" of America", "")
    return {"iso2": code, "country": name} if code else {"iso2": None}


def _d(text):
    return date.fromisoformat(text[:10])


def _month(d):
    return d.strftime("%b %Y")


@cache
def _epoch_csv(name):
    return list(csv.DictReader(io.StringIO(get(EPOCH.format(name), timeout=180).decode("utf-8-sig"))))


@cache
def _epoch_zip(name):
    return zipfile.ZipFile(io.BytesIO(get(EPOCH.format(name), timeout=300)))


def _models():
    rows = [r for r in _epoch_csv("notable_ai_models.csv") if re.fullmatch(r"\d{4}-\d{2}-\d{2}", r["Publication date"])]
    if len(rows) < 500:
        raise RuntimeError(f"Epoch notable models: only {len(rows)} rows")
    return rows


def _recent(rows, key="Publication date"):
    newest = max(_d(r[key]) for r in rows)
    start = date.today() - timedelta(days=WINDOW_DAYS)
    return [r for r in rows if _d(r[key]) > start], newest, start


def _split(text):
    return [t.strip() for t in text.split(",") if t.strip()]


def _counts(values):
    out = {}
    for v in values:
        out[v] = out.get(v, 0) + 1
    return sorted(out.items(), key=lambda kv: (-kv[1], kv[0]))


# ---------- Epoch AI: notable models ----------

def ai_labs():
    recent, newest, start = _recent(_models())
    orgs = {}
    for r in recent:
        for o in _split(r["Organization"]):
            orgs.setdefault(o, []).append(r)
    ranked = sorted(orgs.items(), key=lambda kv: (-len(kv[1]), kv[0]))[:10]
    items = [{"label": o, "value": len(rs), **flag(rs[0]["Country (of organization)"]),
              "sub": rs[0]["Country (of organization)"].split(",")[0].replace(" of America", "")} for o, rs in ranked]
    return leaders(items, newest, f"Out of {len(recent)} notable models released since {_month(start)}",
                   f"{_month(start)} to {_month(newest)}")


def ai_countries():
    recent, newest, start = _recent(_models())
    ranked = _counts(c for r in recent for c in set(_split(r["Country (of organization)"])) if c != "Multinational")
    items = [{"label": c.replace(" of America", ""), "value": n, **flag(c), "sub": None}
             for c, n in ranked[:10]]
    return leaders(items, newest, f"Out of {len(recent)} notable models released since {_month(start)}; "
                                  "a model built by labs in two countries counts for both",
                   f"{_month(start)} to {_month(newest)}")


def _with_compute():
    return [r for r in _models() if r["Training compute (FLOP)"] and r["Confidence"] in TRUSTED]


def ai_compute_trend():
    by_year = {}
    for r in _with_compute():
        y = _d(r["Publication date"]).year
        if y >= 2012 and (y not in by_year or float(r["Training compute (FLOP)"]) > float(by_year[y]["Training compute (FLOP)"])):
            by_year[y] = r
    years = sorted(by_year)
    points = [(y, float(by_year[y]["Training compute (FLOP)"])) for y in years]
    labels = {y: f"{by_year[y]['Model']} ({_split(by_year[y]['Organization'])[0]})" for y in years}
    newest = max(_d(r["Publication date"]) for r in _models())
    return trend(points, newest, "The most compute-intensive notable model released each year", labels)


def ai_biggest_models():
    rows = sorted(_with_compute(), key=lambda r: -float(r["Training compute (FLOP)"]))[:10]
    items = [{"label": r["Model"], "value": float(r["Training compute (FLOP)"]),
              **flag(r["Country (of organization)"]),
              "sub": f"{_split(r['Organization'])[0]}, {_month(_d(r['Publication date']))}"} for r in rows]
    newest = max(_d(r["Publication date"]) for r in _models())
    n = len(_with_compute())
    return leaders(items, newest, f"Out of {n} notable models with a confident or likely compute estimate",
                   f"up to {_month(newest)}")


def ai_training_cost():
    key = "Training compute cost (2023 USD)"
    rows = [r for r in _models() if r[key] and r["Confidence"] in TRUSTED]
    top = sorted(rows, key=lambda r: -float(r[key]))[:10]
    items = [{"label": r["Model"], "value": float(r[key]), **flag(r["Country (of organization)"]),
              "sub": f"{_split(r['Organization'])[0]}, {_month(_d(r['Publication date']))}"} for r in top]
    newest = max(_d(r["Publication date"]) for r in _models())
    return leaders(items, newest, f"Out of {len(rows)} notable models with a cost estimate, in 2023 dollars",
                   f"up to {_month(newest)}")


def ai_open_share():
    last_full = date.today().year - 1
    by_year = {}
    for r in _models():
        acc = r["Model accessibility"]
        y = _d(r["Publication date"]).year
        if acc and 2015 <= y <= last_full:
            by_year.setdefault(y, []).append(acc.startswith("Open weights"))
    points = [(y, 100 * sum(v) / len(v)) for y, v in sorted(by_year.items()) if len(v) >= 20]
    return trend(points, date(last_full, 12, 31),
                 "Share of each year's notable models whose weights anyone can download")


def ai_models_per_year():
    last_full = date.today().year - 1
    years = [_d(r["Publication date"]).year for r in _models()]
    points = [(y, float(years.count(y))) for y in range(2010, last_full + 1)]
    return trend(points, date(last_full, 12, 31), "Notable AI models released each year, worldwide")


# ---------- Epoch AI: benchmarks ----------

EFFORT = re.compile(r"_(minimal|low|medium|high|xhigh|max|none|thinking|nothinking|unknown|\d+k)$")


def _benchmark(file, score="Best score (across scorers)", scale=100.0):
    """Best result per model on one Epoch benchmark. Settings of one model (e.g. "_high", "_max" reasoning effort)
    count as one model, at its best setting."""
    rows = list(csv.DictReader(io.StringIO(_epoch_zip("benchmark_data.zip").read(file).decode("utf-8-sig"))))
    best = {}
    for r in rows:
        if not r.get(score) or not r.get("Release date"):
            continue
        name = EFFORT.sub("", r["Model version"].strip())
        value = float(r[score]) * scale
        if name not in best or value > best[name][0]:
            best[name] = (value, r)
    ranked = sorted(best.items(), key=lambda kv: -kv[1][0])
    items = [{"label": name, "value": v, **flag(r["Country"]),
              "sub": f"{_split(r['Organization'])[0]}, {_month(_d(r['Release date']))}"} for name, (v, r) in ranked[:10]]
    newest = max(_d(r["Release date"]) for _, (_, r) in best.items())
    return leaders(items, newest, f"Best result of each of {len(best)} models tested by Epoch AI", f"up to {_month(newest)}")


def ai_metr():
    def build():
        data = _benchmark("metr_time_horizons_external.csv", score="Time horizon", scale=1 / 60)  # minutes -> hours
        data["count_line"] = data["count_line"].replace("tested by Epoch AI", "measured by METR")
        return data
    return build


# ---------- Epoch AI: supercomputers ----------

def _clusters():
    rows = [r for r in _epoch_csv("gpu_clusters.csv")
            if r["H100 equivalents"] and r["Status"] == "Existing" and not r.get("Superseded by")
            and r.get("Exclude", "") in ("", "False") and r.get("Certainty") in ("Confirmed", "Likely")]
    if len(rows) < 50:
        raise RuntimeError(f"Epoch GPU clusters: only {len(rows)} usable rows")
    return rows


def ai_supercomputers():
    rows = _clusters()
    top = sorted(rows, key=lambda r: -float(r["H100 equivalents"]))[:10]
    items = [{"label": r["Name"], "value": float(r["H100 equivalents"]), **flag(r["Country"]),
              "sub": f"{_split(r['Owner'])[0]}, since {_month(_d(r['First Operational Date']))}"
              if re.match(r"\d{4}-\d{2}-\d{2}", r["First Operational Date"] or "") else _split(r["Owner"])[0]}
             for r in top]
    newest = max(_d(r["First Operational Date"]) for r in rows if re.match(r"\d{4}-\d{2}-\d{2}", r["First Operational Date"] or ""))
    return leaders(items, newest, f"Out of {len(rows)} operating AI supercomputers tracked by Epoch AI",
                   f"up to {_month(newest)}")


def ai_compute_countries():
    rows = _clusters()
    total = sum(float(r["H100 equivalents"]) for r in rows)
    share = {}
    for r in rows:
        c = r["Country"].split(",")[0].strip()
        share[c] = share.get(c, 0) + float(r["H100 equivalents"])
    ranked = [kv for kv in sorted(share.items(), key=lambda kv: -kv[1]) if kv[0] not in ("", "Multinational")][:10]
    items = [{"label": c.replace(" of America", ""), "value": 100 * v / total, **flag(c), "sub": None}
             for c, v in ranked]
    newest = max(_d(r["First Operational Date"]) for r in rows if re.match(r"\d{4}-\d{2}-\d{2}", r["First Operational Date"] or ""))
    return leaders(items, newest, f"Share of the computing power of {len(rows)} AI supercomputers tracked by Epoch AI",
                   f"up to {_month(newest)}")


# ---------- Our World in Data (AI Index, IEA, McKinsey) ----------

def _owid_latest(slug, scale=1.0, strip=" (IEA)", skip=()):
    t = owid.table(slug)
    latest = max(y for _, _, y, _ in t)
    rows = [(e, c, v * scale) for e, c, y, v in t if y == latest and e not in skip]
    rows.sort(key=lambda r: -r[2])
    items = [{"label": e.replace(strip, ""), "value": v,
              "iso2": worldbank.iso2().get(c) if c and len(c) == 3 else None, "sub": None} for e, c, v in rows[:10]]
    return items, latest, len(rows)


def ai_job_postings():
    items, year, n = _owid_latest("share-artificial-intelligence-job-postings")
    return leaders(items, date(year, 12, 31), f"Out of {n} countries with job-posting data", str(year))


def ai_data_centers():
    items, year, n = _owid_latest("data-centers-share-electricity-demand", skip=("World",))
    return leaders(items, date(year, 12, 31), "IEA regions, plus the US and China", str(year))


def ai_companies():
    items, year, n = _owid_latest("share-companies-using-artificial-intelligence", strip="",
                                  skip=("All geographies",))
    return leaders(items, date(year, 12, 31), "Survey of companies by McKinsey, by where they are based", str(year))


def owid_world_trend(slug, start=None, entity="World", count_line="Worldwide, each year with data"):
    def build():
        t = owid.table(slug)
        points = sorted((y, v) for e, _, y, v in t if e == entity and (start is None or y >= start))
        return trend(points, date(points[-1][0], 12, 31), count_line)
    return build


# ---------- the catalog ----------

STORIES = [
    # AI: Epoch AI
    Story("ai-labs", "AI", "leaders", "Which AI labs release the most <span class='hl'>notable</span> models?",
          "Notable AI models released in the past 12 months, by developer", "count", "Epoch AI", ai_labs,
          (1, 200), ("ai", "artificialintelligence", "tech"), max_age_days=60, group="models"),
    Story("ai-countries", "AI", "leaders", "Where are the most notable <span class='hl'>AI models</span> built?",
          "Notable AI models released in the past 12 months, by the developer's country", "count", "Epoch AI",
          ai_countries, (1, 500), ("ai", "artificialintelligence", "tech"), min_items=5, max_age_days=60, group="models"),
    Story("ai-compute-trend", "AI", "trend", "How fast is the computing power behind AI <span class='hl'>growing</span>?",
          "Training compute of the largest notable AI model each year, in FLOP (log scale)", "flop", "Epoch AI",
          ai_compute_trend, (1e15, 1e30), ("ai", "compute", "tech"), min_items=10, max_age_days=60, log=True,
          hero_label="Largest model", group="compute"),
    Story("ai-biggest-models", "AI", "leaders", "Which AI models took the most computing power to <span class='hl'>train</span>?",
          "Total training compute, in FLOP (floating-point operations)", "flop", "Epoch AI", ai_biggest_models,
          (1e20, 1e30), ("ai", "compute", "llm"), max_age_days=60, group="compute"),
    Story("ai-training-cost", "AI", "leaders", "Which AI models cost the most to <span class='hl'>train</span>?",
          "Estimated cost of the compute used for the final training run, in 2023 US$", "usd_big", "Epoch AI",
          ai_training_cost, (1e4, 1e11), ("ai", "llm", "tech"), max_age_days=60, group="money"),
    Story("ai-open-share", "AI", "trend", "How many new AI models can anyone <span class='hl'>download</span>?",
          "Share of notable AI models released with open weights, %", "pct", "Epoch AI", ai_open_share,
          (0, 100), ("ai", "opensource", "tech"), min_items=8, max_age_days=400, hero_label="Open weights", group="models"),
    Story("ai-models-per-year", "AI", "trend", "How many notable <span class='hl'>AI models</span> come out each year?",
          "Notable AI models released per year, worldwide", "count", "Epoch AI", ai_models_per_year,
          (1, 1000), ("ai", "artificialintelligence", "tech"), min_items=10, max_age_days=400,
          hero_label="Notable models", group="models"),
    Story("ai-gpqa", "AI", "leaders", "Which AI models answer <span class='hl'>PhD-level</span> science questions best?",
          "GPQA Diamond: share of 198 graduate-level biology, chemistry and physics questions answered correctly, %",
          "pct", "Epoch AI", lambda: _benchmark("gpqa_diamond.csv"), (0, 100), ("ai", "llm", "science"),
          max_age_days=120, group="benchmarks"),
    Story("ai-swe-bench", "AI", "leaders", "Which AI models fix the most real <span class='hl'>software bugs</span>?",
          "SWE-bench Verified: share of 500 real GitHub issues resolved, %", "pct", "Epoch AI",
          lambda: _benchmark("swe_bench_verified.csv"), (0, 100), ("ai", "coding", "software"), max_age_days=240, group="benchmarks"),
    Story("ai-frontiermath", "AI", "leaders", "Which AI models solve the hardest <span class='hl'>math</span> problems?",
          "FrontierMath: share of research-level math problems solved, %", "pct", "Epoch AI",
          lambda: _benchmark("frontiermath.csv"), (0, 100), ("ai", "math", "llm"), max_age_days=240, group="benchmarks"),
    Story("ai-simpleqa", "AI", "leaders", "Which AI models get the most <span class='hl'>facts</span> right?",
          "SimpleQA Verified: share of short factual questions answered correctly, %", "pct", "Epoch AI",
          lambda: _benchmark("simpleqa_verified.csv"), (0, 100), ("ai", "llm", "facts"), max_age_days=240, group="benchmarks"),
    Story("ai-chess-puzzles", "AI", "leaders", "Which AI models solve the most <span class='hl'>chess</span> puzzles?",
          "Share of chess puzzles solved, %", "pct", "Epoch AI",
          lambda: _benchmark("chess_puzzles.csv"), (0, 100), ("ai", "chess", "llm"), max_age_days=240, group="benchmarks"),
    Story("ai-metr", "AI", "leaders", "How long a task can an AI agent <span class='hl'>finish</span> on its own?",
          "METR time horizon: length of software tasks, in hours of skilled human work, that the model completes "
          "half the time", "hours", "METR via Epoch AI", ai_metr(), (0.001, 1000), ("ai", "agents", "software"),
          max_age_days=240, group="benchmarks"),
    Story("ai-supercomputers", "AI", "leaders", "Where are the world's biggest <span class='hl'>AI supercomputers</span>?",
          "Computing power of AI supercomputers, in H100-equivalent chips", "count", "Epoch AI", ai_supercomputers,
          (1000, 10_000_000), ("ai", "datacenters", "compute"), max_age_days=400, unit_label="H100 equivalents", group="compute"),
    Story("ai-compute-countries", "AI", "leaders", "Which countries hold the most <span class='hl'>AI computing power</span>?",
          "Share of the computing power of known AI supercomputers, by country, %", "pct", "Epoch AI",
          ai_compute_countries, (0, 100), ("ai", "compute", "datacenters"), min_items=6, max_age_days=400, group="compute"),
    # AI: Our World in Data
    Story("ai-job-postings", "AI", "leaders", "Where do the most job ads ask for <span class='hl'>AI skills</span>?",
          "Share of all job postings that require AI skills, %", "pct", "Our World in Data (Lightcast, AI Index)",
          ai_job_postings, (0, 20), ("ai", "jobs", "careers"), min_items=10, max_age_days=800, group="money"),
    Story("ai-genai-investment", "AI", "trend", "How much money is pouring into <span class='hl'>generative AI</span>?",
          "Private investment in generative AI companies worldwide, US$", "usd_big",
          "Our World in Data (Quid, AI Index)", owid_world_trend("global-investment-in-generative-ai"),
          (1e7, 1e13), ("ai", "investment", "generativeai"), min_items=5, max_age_days=800, group="money"),
    Story("ai-data-centers", "AI", "leaders", "Where do data centers use the most <span class='hl'>electricity</span>?",
          "Data centers' share of all electricity demand, %", "pct", "Our World in Data (IEA)", ai_data_centers,
          (0, 30), ("ai", "energy", "datacenters"), min_items=6, max_age_days=800, group="compute"),
    Story("ai-companies", "AI", "leaders", "Where do the most companies use <span class='hl'>AI</span>?",
          "Share of surveyed companies using AI in at least one business function, %", "pct",
          "Our World in Data (McKinsey)", ai_companies, (0, 100), ("ai", "business", "tech"), min_items=5,
          max_age_days=800, group="money"),

    # History: the long run, checked against the World Bank where both publish
    Story("history-life-expectancy", "History", "trend", "How much <span class='hl'>longer</span> do people live than in 1900?",
          "Life expectancy at birth, world, in years", "years", "Our World in Data (UN, Riley, Zijdeman)",
          owid_world_trend("life-expectancy", start=1900), (20, 90), ("history", "lifeexpectancy", "health"),
          min_items=15, max_age_days=1500, cross=("SP.DYN.LE00.IN", 1.0, 0.03)),
    Story("history-child-mortality", "History", "trend", "How many children die before age 5, <span class='hl'>then and now</span>?",
          "Share of children who die before their fifth birthday, world, %", "pct", "Our World in Data (UN IGME, Gapminder)",
          owid_world_trend("child-mortality", start=1900), (0, 60), ("history", "health", "children"),
          min_items=15, max_age_days=1500, cross=("SH.DYN.MORT", 0.1, 0.08)),
    Story("history-population", "History", "trend", "How fast did the world's population <span class='hl'>grow</span>?",
          "World population", "count", "Our World in Data (HYDE, UN)", owid_world_trend("population", start=1800),
          (5e8, 1.2e10), ("history", "population", "demographics"), min_items=15, max_age_days=1500,
          cross=("SP.POP.TOTL", 1.0, 0.03)),
    Story("history-co2", "History", "trend", "How much <span class='hl'>CO2</span> does the world emit compared with 1900?",
          "Carbon dioxide emitted from fossil fuels and industry each year, world, tonnes", "tonnes_big",
          "Our World in Data (Global Carbon Project)", owid_world_trend("annual-co2-emissions-per-country", start=1900),
          (1e8, 1e11), ("history", "climate", "co2"), min_items=15, max_age_days=1500),
    Story("history-literacy", "History", "trend", "How many people can <span class='hl'>read</span>, then and now?",
          "Share of adults who can read and write, world, %", "pct", "Our World in Data (UNESCO, van Zanden)",
          owid_world_trend("cross-country-literacy-rates"), (5, 100), ("history", "education", "literacy"),
          min_items=10, max_age_days=1500),
    Story("history-internet", "History", "trend", "How fast did the world get <span class='hl'>online</span>?",
          "Share of the world's population using the internet, %", "pct", "Our World in Data (ITU)",
          owid_world_trend("share-of-individuals-using-the-internet"), (0, 100), ("history", "internet", "tech"),
          min_items=10, max_age_days=1500, cross=("IT.NET.USER.ZS", 1.0, 0.08)),
    Story("history-extreme-poverty", "History", "trend", "How has <span class='hl'>extreme poverty</span> changed since 1990?",
          "Share of the world living on less than $3 a day (2021 prices), %", "pct", "Our World in Data (World Bank PIP)",
          owid_world_trend("share-of-population-in-extreme-poverty", start=1990), (0, 70),
          ("history", "poverty", "economy"), min_items=10, max_age_days=1500, cross=("SI.POV.DDAY", 1.0, 0.10),
          trim_to_cross=True),
]

BY_ID = {s.id: s for s in STORIES}
assert len(BY_ID) == len(STORIES), "Duplicate story id"
