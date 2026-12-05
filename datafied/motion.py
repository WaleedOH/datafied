"""Animated Reels: a 9:16 motion version of a post, built from the same checked dataset and fact sheet.

Scenes (about 19 seconds):
  1. hook      the question appears word by word, the headline number counts up on the highlight card
  2. main      depends on the format: bars grow one by one with counting values (rankings, leaders, peers,
               groups, changes, distributions), a line draws itself across the years (trends), or the map
               zooms in while the top 5 slide in (maps)
  3. behind    what the number measures and why it varies
  4. outro     follow call with the logo

The page is plain HTML with one JavaScript function, render(t), that places every element for time t.
Frames are captured one by one from headless Edge over the DevTools protocol, so the video is exact and
does not depend on the speed of the PC. Values printed on screen are the fact sheet's formatted strings;
while counting up they show the same number of decimals.
"""

import base64
import io
import json
import re
import shutil
import socket
import subprocess
import tempfile
import time
import urllib.request
from html import escape
from pathlib import Path

import imageio_ffmpeg
import websocket
from PIL import Image

from . import slides, soundtrack
from .formats import _bin, _bins, _flag_for, _ranked, _giants, _groups, _hist, _movers, _peers
from .render import _browser
from .sources import worldbank
from .topics import fmt

W, H, FPS = 1080, 1920, 30
BRAND = Path(__file__).resolve().parent.parent / "brand"
NAVY, SURFACE, INK, MINT, MUTED, TRACK = slides.NAVY, slides.SURFACE, slides.INK, slides.MINT, slides.MUTED, slides.TRACK

# Scene timing, seconds. Scenes are joined by a mint wipe that covers the cut.
HOOK = (0.0, 3.3)
MAIN = (3.3, 13.6)
BEHIND = (13.6, 18.2)
OUTRO = (18.2, 21.2)
TOTAL = OUTRO[1]
WIPE = 0.55
# Stills for the reviewer, in the order it reads them: the finished data scene first (its highlighted #1 row
# or end badge stands in for the cover card), then the hook, the context and the outro.
KEYFRAMES = (13.0, 2.9, 17.8, 21.0)
REVIEW_NOTE = ("These are stills from a short video (a Reel), not carousel slides. Still 1 is the finished data "
               "scene: its highlighted #1 row (or the mint badge at the end of the line or chart) is the highlight card. "
               "Still 2 is the opening question, still 3 the context, still 4 the closing call to follow.")


# ---------- what to show (from the dataset and fact sheet) ----------

def _hero(topic, ds, facts):
    cover = facts["cover"]
    flag = None
    if ds.get("story"):
        if ds["kind"] == "leaders" and ds["items"][0].get("iso2"):
            from .flags import flag_file
            flag = flag_file(ds["items"][0]["iso2"])
    else:
        row = next((r for r in ds["rows"] if r["country"] == cover["country"]), None)
        flag = _flag_for(row) if row else None
    unit = "" if topic.unit in ("pct", "count", "area") and not getattr(topic, "unit_label", None) else topic.unit_text
    return {"name": cover["country"], "value": cover["value"], "flag": flag, "unit": unit}


def _bar_rows(topic, ds, rows, label="country"):
    f = lambda v: fmt(topic.unit, v)
    return [{"label": r[label], "flag": _flag_for(r), "value": r["value"], "text": f(r["value"]), "rank": r.get("rank")}
            for r in rows]


CHART_KINDS = ("race", "records", "heatmap", "scatter", "donut")


def _chart_main(kind, topic, ds, facts):
    """Main scene for the AI capability charts: the same drawing as the carousel slide, animated."""
    from . import charts
    f = lambda v: fmt(topic.unit, v)
    dur = 5.2
    note = None
    if kind == "race":
        draw = lambda t0: charts.race(ds["series"], 908, 760, f, t0=t0, dur=dur)
        heading = f"{int(ds['series'][0]['points'][0][0])} to now"
    elif kind == "records":
        draw = lambda t0: charts.records(ds["points"], ds["records"], 908, 760, f, t0=t0, dur=dur,
                                         log=ds.get("log", False))
        heading = "Every new record"
        note = "Grey dots: every model. Mint line: the best so far."
    elif kind == "heatmap":
        from .formats import Heatmap
        texts = Heatmap.texts(topic, ds)
        shade = [[None if v is None else v / 100 for v in row] for row in ds["cells"]]
        draw = lambda t0: charts.heatmap(ds["rows"], ds["cols"], shade, texts, 908, t0=t0)[0]
        heading = "Six skills, six labs"
        note = "Brighter = higher score. Ringed: best in each column. n/a: no score available."
    elif kind == "scatter":
        draw = lambda t0: (charts.scatter(ds["points"], ds["groups"], 908, 700, f, t0=t0, dur=dur, labels=ds["labels"])
                           + charts.legend(list(ds["groups"].items()), t0=t0))
        heading = "Every model"
    else:  # donut
        cols = charts.PALETTE
        slices = [(l, v, cols[i % len(cols)]) for i, (l, v) in enumerate(ds["slices"])]
        draw = lambda t0: ("<div style='display:flex;justify-content:center'>"
                           + charts.donut(slices, 640, ds["center"], ds["center_small"], t0=t0, dur=2.6) + "</div>"
                           + charts.legend([(f"{x['name']}: {x['count']} ({x['share']})", c)
                                            for x, (_, _, c) in zip(facts["slices"], slices)], t0=t0 + 2.8))
        heading = "Who built them"
    return {"type": "chart", "heading": heading, "count": ds["count_line"], "draw": draw, "note": note}


def spec(fmt_name, topic, ds, facts, slide_paths):
    """Everything the animation shows. Numbers come from ds (bar lengths) and facts (printed text)."""
    f = lambda v: fmt(topic.unit, v)
    main = {"type": "bars", "highlight": None}
    if fmt_name in CHART_KINDS:
        main = _chart_main(fmt_name, topic, ds, facts)
    elif fmt_name == "leaders":
        main.update(heading=f"Top {len(ds['items'])}", count=ds["count_line"],
                    rows=[{"label": it["label"], "sub": it.get("sub"), "value": it["value"], "text": f(it["value"]),
                           "rank": it["rank"],  # tied values share a rank, as in the fact sheet
                           "flag": ("flags/" + it["iso2"] + ".svg") if it.get("iso2") else None}
                          for it in _ranked(topic, ds["items"])])
    elif fmt_name == "trend":
        pts = ds["points"]
        main = {"type": "line", "heading": f"{pts[0][0]} to {pts[-1][0]}", "count": ds["count_line"],
                "points": pts, "texts": [f(v) for _, v in pts], "log": topic.log}
    elif fmt_name == "map":
        cuts, labels = _bins(topic, [r["value"] for r in ds["rows"]])
        scale = slides.MAP_SCALE[-len(labels):]
        main = {"type": "map", "heading": topic.subtitle, "count": f"Out of {ds['total']} {ds['filter_note']}",
                "us": topic.scope == "us", "legend": list(zip(labels, scale)),
                "bins": {r["code"]: _bin(r["value"], cuts) for r in ds["rows"]}, "colors": scale,
                "rows": _bar_rows(topic, ds, ds["top"][:3]), "highlight": None}
    elif fmt_name == "giants":
        rows = sorted(_giants(ds), key=lambda r: -r["value"])
        main.update(heading=f"The {len(rows)} most populous {ds['noun']}", count=topic.subtitle,
                    rows=_bar_rows(topic, ds, rows))
    elif fmt_name == "us_peers":
        rows = sorted(_peers(ds), key=lambda r: -r["value"])
        main.update(heading="The US and its peers", count=topic.subtitle, rows=_bar_rows(topic, ds, rows),
                    highlight="United States")
    elif fmt_name in ("regions", "income"):
        codes = worldbank.REGIONS if fmt_name == "regions" else worldbank.INCOME_GROUPS
        gs = sorted(_groups(ds, codes), key=lambda g: -g["value"])
        main.update(heading="By world region" if fmt_name == "regions" else "By income group", count=topic.subtitle,
                    rows=[{"label": g["name"], "flag": None, "value": g["value"], "text": f(g["value"])} for g in gs])
    elif fmt_name == "change":
        _, movers, rising = _movers(topic, ds)
        moves = facts["biggest_moves"]
        main.update(heading=f"Biggest {'rises' if rising else 'falls'} since {moves[0]['from_year']}",
                    count=topic.subtitle,
                    rows=[{"label": r["country"], "flag": _flag_for(r), "value": abs(r["value"] - r["start"]),
                           "text": m["change"], "sub": f"{m['from']} → {m['to']}"} for r, m in zip(movers, moves)])
    elif fmt_name == "distribution":
        bins = _hist(ds)
        main.update(heading=f"How {ds['total']} {ds['noun']} spread out", count=topic.subtitle,
                    rows=[{"label": f"{f(a)} to {f(b)}", "flag": None, "value": c, "text": str(c)} for a, b, c in bins])
    else:  # ranking
        main.update(heading=topic.top_heading, count=f"Out of {ds['total']} {ds['filter_note']}",
                    rows=_bar_rows(topic, ds, ds["top"]))
    if main["type"] in ("bars", "map") and main.get("rows") and not main.get("highlight"):
        main["highlight"] = main["rows"][0]["label"]
    main["countdown"] = fmt_name != "distribution"  # reveal from the bottom of the list up to #1
    # The same years the fact sheet's source line gives (e.g. "2024-2025" when some states are a year older)
    m = re.search(r"\(([^()]*)\)\s*$", facts["source"])
    period = m.group(1) if m else str(ds["latest_year"])
    return {"kicker": topic.theme, "title_html": topic.title_html, "subtitle": topic.subtitle,
            "hero": _hero(topic, ds, facts), "main": main, "measure": topic.subtitle,
            "measures": facts["what_it_measures"], "why": facts["why_it_varies"],
            "source": f"{ds['source_name']} ({period})",
            "mood": soundtrack.mood_for(topic.id, topic.theme), "seed": f"{topic.id}|{facts['source']}"}


# ---------- the animated page ----------

CSS = f"""
@font-face {{ font-family: Inter; src: url('fonts/Inter.ttf'); font-weight: 100 900; }}
* {{ box-sizing: border-box; margin: 0; }}
html, body {{ width: {W}px; height: {H}px; overflow: hidden; }}
body {{ background: {NAVY}; color: {INK}; font-family: Inter, sans-serif; position: relative; }}
.bg {{ position: absolute; inset: 0; overflow: hidden; z-index: 0; }}
.blob {{ position: absolute; width: 900px; height: 900px; border-radius: 50%; filter: blur(60px); }}
.blob.a {{ background: radial-gradient(circle, rgba(46,230,166,.22), transparent 65%); }}
.blob.b {{ background: radial-gradient(circle, rgba(29,105,118,.35), transparent 65%); }}
.grid {{ position: absolute; inset: -80px; background-image:
         linear-gradient(rgba(234,242,248,.035) 2px, transparent 2px),
         linear-gradient(90deg, rgba(234,242,248,.035) 2px, transparent 2px); background-size: 80px 80px; }}
.progress {{ position: absolute; top: 0; left: 0; height: 8px; background: {MINT}; z-index: 9; }}
.wipe {{ position: absolute; top: 0; bottom: 0; width: {W}px; background: {MINT}; z-index: 8; }}
.wipe.b2 {{ background: {SURFACE}; }}
.top {{ position: absolute; top: 120px; left: 72px; right: 72px; display: flex; justify-content: space-between;
        align-items: center; z-index: 4; }}
.pill {{ color: {MINT}; font-size: 26px; font-weight: 700; letter-spacing: 3px; text-transform: uppercase;
         border: 2px solid rgba(46,230,166,.35); border-radius: 999px; padding: 10px 24px; background: rgba(11,27,43,.6); }}
.scene {{ position: absolute; left: 72px; right: 100px; top: 240px; bottom: 360px; display: flex;
          flex-direction: column; justify-content: center; z-index: 2; }}
.scene > * {{ flex-shrink: 0; }}
h1 {{ font-size: 112px; line-height: 1.02; font-weight: 850; letter-spacing: -3.5px; text-wrap: balance; }}
h1 .w {{ display: inline-block; transform-origin: 50% 80%; }}
.hl {{ color: {MINT}; position: relative; }}
.uline {{ display: block; height: 12px; background: {MINT}; border-radius: 6px; margin-top: 4px; width: 0; }}
.sub {{ color: {MUTED}; font-size: 38px; margin-top: 34px; line-height: 1.3; text-wrap: balance; }}
h2 {{ font-size: 64px; line-height: 1.08; font-weight: 800; letter-spacing: -2px; text-wrap: balance; }}
.count {{ color: {MUTED}; font-size: 29px; margin: 14px 0 30px; line-height: 1.3; }}
.row {{ display: grid; grid-template-columns: 74px 64px 1fr 220px; align-items: center; gap: 16px; padding: 10px 16px;
        margin: 0 -16px 6px; border-radius: 20px; position: relative; }}
.row.noflag {{ grid-template-columns: 74px 1fr 220px; }}
.rk {{ font-size: 40px; font-weight: 850; color: {MUTED}; text-align: center; font-variant-numeric: tabular-nums; }}
.row img, .row .abbr {{ width: 64px; height: 48px; border-radius: 8px; object-fit: cover; }}
.abbr {{ display: flex; align-items: center; justify-content: center; background: {MINT}; color: {NAVY};
         font-weight: 800; font-size: 22px; }}
.row .nm {{ font-size: 32px; font-weight: 650; margin-bottom: 9px; white-space: nowrap; overflow: hidden; text-overflow: ellipsis; }}
.row .nm small {{ color: {MUTED}; font-size: 22px; font-weight: 400; margin-left: 10px; }}
.track {{ height: 14px; border-radius: 7px; background: {TRACK}; overflow: hidden; }}
.bar {{ height: 14px; border-radius: 7px; background: {INK}; opacity: .85; width: 0; }}
.row .v {{ font-size: 40px; font-weight: 850; text-align: right; font-variant-numeric: tabular-nums; white-space: nowrap; }}
.row.hit {{ background: rgba(46,230,166,.13); }}
.row.hit .bar {{ background: {MINT}; opacity: 1; }}
.row.hit .v, .row.hit .rk {{ color: {MINT}; }}
.ring {{ position: absolute; inset: 0; border-radius: 20px; border: 4px solid {MINT}; opacity: 0; pointer-events: none; }}
.compact .row {{ padding: 7px 16px; margin-bottom: 3px; }}
.compact .row .nm {{ font-size: 29px; margin-bottom: 7px; }}
.compact .row .v {{ font-size: 36px; }}
.compact .rk {{ font-size: 34px; }}
.drum {{ font-size: 44px; font-weight: 800; color: {MINT}; margin: 10px 0 8px; height: 56px; }}
.big {{ display: flex; align-items: baseline; gap: 24px; margin-bottom: 18px; }}
.big span {{ color: {MUTED}; font-size: 40px; font-weight: 700; font-variant-numeric: tabular-nums; }}
.big b {{ font-size: 110px; font-weight: 850; letter-spacing: -3px; color: {MINT}; font-variant-numeric: tabular-nums;
          line-height: 1; white-space: nowrap; }}
.cam {{ width: 908px; height: 640px; overflow: hidden; position: relative; border-radius: 24px; }}
.cam svg {{ position: absolute; left: 0; top: 0; transform-origin: 0 0; }}
.badge {{ position: absolute; background: {MINT}; color: {NAVY}; border-radius: 18px; padding: 14px 22px;
          font-weight: 800; font-size: 30px; white-space: nowrap; box-shadow: 0 10px 40px rgba(46,230,166,.35); }}
.mapwrap {{ position: relative; }}
.legend {{ display: flex; flex-wrap: wrap; gap: 10px 26px; margin: 18px 0 26px; font-size: 25px; color: {INK}; }}
.legend span {{ display: inline-flex; align-items: center; gap: 10px; }}
.legend i {{ width: 30px; height: 18px; border-radius: 5px; display: inline-block; }}
svg [data-anim] {{ transform-box: fill-box; transform-origin: center; }}
svg [data-anim='left'] {{ transform-origin: left center; }}
.badge2 {{ align-self: flex-start; margin-top: 22px; background: {MINT}; color: {NAVY}; border-radius: 18px;
           padding: 14px 24px; font-weight: 700; font-size: 32px; box-shadow: 0 10px 40px rgba(46,230,166,.35); }}
.legend .sw {{ display: inline-flex; align-items: center; gap: 10px; }}
.ctx {{ background: rgba(18,40,61,.92); border-radius: 28px; padding: 34px 38px; margin-top: 24px;
        border-left: 8px solid {MINT}; }}
.ctx span {{ color: {MINT}; font-size: 24px; font-weight: 700; letter-spacing: 2px; text-transform: uppercase; }}
.ctx b {{ display: block; font-size: 34px; margin-top: 12px; line-height: 1.3; }}
.ctx p {{ font-size: 31px; line-height: 1.42; margin-top: 12px; color: {INK}; }}
.follow {{ display: flex; align-items: center; gap: 34px; margin-top: 60px; font-size: 46px; font-weight: 750; line-height: 1.3; }}
.logo-arc path {{ stroke-dasharray: 230; }}
.source {{ position: absolute; left: 72px; right: 100px; bottom: 290px; color: {MUTED}; font-size: 24px; z-index: 4; }}
"""

JS = r"""
const E = x => 1 - Math.pow(1 - x, 3);
const B = x => { const c1 = 1.70158, c3 = c1 + 1; return 1 + c3 * Math.pow(x - 1, 3) + c1 * Math.pow(x - 1, 2); };  // overshoot
const P = (t, a, d) => Math.min(1, Math.max(0, (t - a) / d));
const NUM = /\d[\d,]*(?:\.\d+)?/;
function countText(final, p) {
  if (p >= 1) return final;
  const m = final.match(NUM); if (!m) return final;
  const s = m[0], dec = (s.split('.')[1] || '').length, n = parseFloat(s.replace(/,/g, '')) * p;
  let out = n.toFixed(dec); if (s.includes(',')) { const [a, b] = out.split('.'); out = Number(a).toLocaleString('en-US') + (b ? '.' + b : ''); }
  return final.replace(s, out);
}
function render(t) {
  // living background
  const A = document.querySelector('.blob.a'), Bb = document.querySelector('.blob.b');
  A.style.transform = `translate(${420 + 260 * Math.cos(t * 0.35)}px, ${-180 + 220 * Math.sin(t * 0.3)}px)`;
  Bb.style.transform = `translate(${-300 + 240 * Math.sin(t * 0.27)}px, ${1100 + 260 * Math.cos(t * 0.33)}px)`;
  document.querySelector('.grid').style.transform = `translateY(${-(t * 24) % 80}px)`;
  document.querySelector('.progress').style.width = (100 * t / TOTAL) + '%';
  // wipes between scenes: a mint panel then a dark one sweep across, covering the cut
  document.querySelectorAll('.wipe').forEach(w => {
    const c = +w.dataset.at, lag = w.classList.contains('b2') ? 0.08 : 0, p = P(t, c - WIPE / 2 + lag, WIPE);
    w.style.transform = `translateX(${(-1 + 2 * (p * p * (3 - 2 * p))) * 100}%)`;
    w.style.visibility = p > 0 && p < 1 ? 'visible' : 'hidden';
  });
  document.querySelectorAll('[data-from]').forEach(s => {
    const on = t >= +s.dataset.from && t < +s.dataset.to;
    s.style.visibility = on ? 'visible' : 'hidden';
  });
  document.querySelectorAll('[data-in]').forEach(el => {
    const raw = P(t, +el.dataset.in, +(el.dataset.dur || 0.55)), p = E(raw), k = el.dataset.anim || 'up';
    if (k === 'up') { el.style.opacity = p; el.style.transform = `translateY(${(1 - p) * 60}px)`; }
    else if (k === 'slam') { const q = B(raw); el.style.opacity = Math.min(1, raw * 3); el.style.transform = `scale(${1.8 - 0.8 * q})`; }
    else if (k === 'left') { el.style.opacity = p; el.style.transform = `translateX(${(1 - p) * -120}px)`; }
    else if (k === 'drop') { const q = B(raw); el.style.opacity = Math.min(1, raw * 2.5); el.style.transform = `translateX(${(1 - q) * 260}px)`; }
    else if (k === 'pop') { const q = B(raw); el.style.opacity = Math.min(1, raw * 3); el.style.transform = `scale(${0.4 + 0.6 * q})`; }
    else if (k === 'punch') { const q = B(raw); el.style.opacity = Math.min(1, raw * 3); el.style.transform = `scale(${1.25 - 0.25 * q})`; }
    else if (k === 'grow') { el.style.width = (p * +el.dataset.w) + '%'; }
    else if (k === 'count') { el.textContent = countText(el.dataset.final, p); }
    else if (k === 'uline') { el.style.width = (p * 100) + '%'; }
    else if (k === 'ring') { el.style.opacity = raw > 0 && raw < 1 ? 1 - raw : 0; el.style.transform = `scale(${1 + raw * 0.12})`; }
    else if (k === 'draw') { el.style.strokeDashoffset = 230 * (1 - p); }
    else if (k === 'drawpath') { const L = el.getTotalLength(); el.style.strokeDasharray = L; el.style.strokeDashoffset = L * (1 - P(t, +el.dataset.in, +el.dataset.dur)); }
    else if (k === 'sweep') {
      if (!el.dataset.da) el.dataset.da = el.getAttribute('stroke-dasharray');
      const [len, gap] = el.dataset.da.split(' ').map(Number);
      el.style.strokeDasharray = `${len * P(t, +el.dataset.in, +el.dataset.dur)} ${gap}`;
    }
  });
  if (typeof LINE !== 'undefined' && LINE) renderLine(t);
  if (typeof MAP !== 'undefined' && MAP) renderMap(t);
}
function renderLine(t) {
  const path = document.getElementById('line'), L = path.getTotalLength();
  const p = P(t, LINE.start, LINE.dur), q = p * p * (3 - 2 * p);
  path.style.strokeDasharray = L; path.style.strokeDashoffset = L * (1 - q);
  const pt = path.getPointAtLength(L * q), dot = document.getElementById('dot');
  dot.setAttribute('cx', pt.x); dot.setAttribute('cy', pt.y); dot.style.opacity = t >= LINE.start ? 1 : 0;
  document.getElementById('area').style.clipPath = `inset(0 ${100 - q * 100}% 0 0)`;
  const i = Math.min(LINE.years.length - 1, Math.round(q * (LINE.years.length - 1)));
  document.getElementById('ly').textContent = LINE.years[i];
  document.getElementById('lv').textContent = LINE.texts[i];
  // camera: zoomed in and following the dot while the line draws, then pulling back to show it all
  const out = E(P(t, LINE.start + LINE.dur, 0.9)), z = 1.75 - 0.75 * out;
  const cw = 908, ch = 640;
  let tx = cw * 0.62 - pt.x * z, ty = ch * 0.5 - pt.y * z;
  tx = Math.min(0, Math.max(cw - LINE.w * z, tx)); ty = Math.min(0, Math.max(ch - LINE.h * z, ty));
  tx *= (1 - out); ty *= (1 - out);
  document.getElementById('plot').style.transform = `translate(${tx}px, ${ty}px) scale(${z})`;
  const badge = document.getElementById('endbadge'), bp = B(P(t, LINE.start + LINE.dur + 0.7, 0.5));
  badge.style.opacity = Math.min(1, P(t, LINE.start + LINE.dur + 0.7, 0.2));
  badge.style.transform = `scale(${0.6 + 0.4 * bp})`;
}
function renderMap(t) {
  // colour bands light up one after another, lowest first, with their legend entry
  document.querySelectorAll('#map [data-bin]').forEach(el => {
    const b = +el.dataset.bin, p = E(P(t, MAP.start + b * MAP.step, 0.6));
    el.style.fillOpacity = p; el.style.strokeOpacity = 0.25 + 0.75 * p;
  });
  document.querySelectorAll('.legend span').forEach((el, b) => {
    el.style.opacity = 0.25 + 0.75 * E(P(t, MAP.start + b * MAP.step, 0.4));
  });
}
"""


def _flag_html(path):
    if path and path.startswith("abbr:"):
        return f"<div class='abbr'>{escape(path[5:])}</div>"
    return f"<img src='{escape(path)}'>" if path else ""


def _title_words(title_html, start):
    """The cover question, one word at a time ("slam" in); punctuation stays with the word before it."""
    parts = [p for p in re.split(r"(<span class='hl'>.*?</span>)", title_html) if p]
    chunks = []
    for part in parts:
        if part.startswith("<span"):
            chunks.append(("hl", re.sub(r"</?span[^>]*>", "", part)))
            continue
        words = part.split()
        if words and not part[0].isspace() and chunks:
            kind, text = chunks[-1]
            chunks[-1] = (kind, text + words.pop(0))
        chunks += [("", w) for w in words]
    out, t, hl_at = [], start, None
    for kind, text in chunks:
        if kind == "hl":
            hl_at = t
            out.append(f"<span class='w hl' data-in='{t:.2f}' data-dur='0.42' data-anim='slam'>{escape(text)}"
                       f"<span class='uline' data-in='{t + 0.35:.2f}' data-dur='0.45' data-anim='uline'></span></span>")
        else:
            out.append(f"<span class='w' data-in='{t:.2f}' data-dur='0.42' data-anim='slam'>{escape(text)}</span>")
        t += 0.13
    return " ".join(out), t


def _bars(main, t0, span):
    """Rows of a ranked list. With countdown, rows appear from the bottom up and #1 arrives last, after a beat."""
    rows = main["rows"]
    n = len(rows)
    top = max(r["value"] for r in rows) or 1
    step = min(0.62, (span - 1.6) / max(n, 1))
    out = []
    for i, r in enumerate(rows):
        if main.get("countdown", True):
            order = n - 1 - i
            start = t0 + order * step + (0.55 if i == 0 else 0)  # the pause before #1
        else:
            start = t0 + i * step
        first = i == 0 and main.get("countdown", True)
        hit = " hit" if r["label"] == main.get("highlight") else ""
        flag = _flag_html(r.get("flag"))
        sub = f"<small>{escape(r['sub'])}</small>" if r.get("sub") else ""
        width = max(0.0, 100 * r["value"] / top)
        anim = "punch" if first else "drop"
        ring = f"<div class='ring' data-in='{start + 0.25:.2f}' data-dur='0.7' data-anim='ring'></div>" if first else ""
        rank = r.get("rank") or i + 1
        out.append(f"<div class='row{hit}{'' if flag else ' noflag'}' data-in='{start:.2f}' data-dur='0.5' "
                   f"data-anim='{anim}'>{ring}<div class='rk'>{'#' + str(rank) if main.get('countdown', True) else ''}</div>{flag}"
                   f"<div><div class='nm'>{escape(r['label'])}{sub}</div><div class='track'>"
                   f"<div class='bar' data-in='{start + 0.1:.2f}' data-dur='0.7' data-anim='grow' data-w='{width:.1f}'></div>"
                   f"</div></div><div class='v' data-in='{start + 0.1:.2f}' data-dur='0.7' data-anim='count' "
                   f"data-final='{escape(r['text'])}'>{escape(r['text'])}</div></div>")
    cls = "compact" if n > 7 else ""
    return f"<div class='{cls}'>{''.join(out)}</div>"


def _line(main, t0, hero):
    import math
    pts = main["points"]
    tf = (lambda v: math.log10(v)) if main["log"] else (lambda v: v)
    vals = [tf(v) for _, v in pts]
    lo, hi = min(vals), max(vals)
    pad = (hi - lo) * 0.14 or 1
    lo, hi = lo - pad, hi + pad
    w, h = 908, 640
    y0, y1 = pts[0][0], pts[-1][0]
    left = 96 if main["log"] else 14
    X = lambda yr: left + (w - left - 30) * (yr - y0) / max(y1 - y0, 1)
    Y = lambda v: h - 50 - (h - 90) * (tf(v) - lo) / (hi - lo)
    d = " ".join(f"{'M' if i == 0 else 'L'}{X(yr):.1f},{Y(v):.1f}" for i, (yr, v) in enumerate(pts))
    area = d + f" L{X(y1):.1f},{h - 50} L{X(y0):.1f},{h - 50} Z"
    grid = ""
    if main["log"]:
        for pw in range(math.ceil(lo), math.floor(hi) + 1, max(1, math.ceil((hi - lo) / 5))):
            gy = h - 50 - (h - 90) * (pw - lo) / (hi - lo)
            grid += (f"<line x1='{left}' x2='{w}' y1='{gy:.1f}' y2='{gy:.1f}' stroke='{TRACK}' stroke-width='2'/>"
                     f"<text x='0' y='{gy + 9:.1f}' fill='{MUTED}' font-size='26'>10{str(pw).translate(slides.SUP)}</text>")
    svg = (f"<svg id='plot' width='{w}' height='{h}' viewBox='0 0 {w} {h}'>"
           f"<defs><linearGradient id='g' x1='0' y1='0' x2='0' y2='1'><stop offset='0' stop-color='{MINT}' stop-opacity='.45'/>"
           f"<stop offset='1' stop-color='{MINT}' stop-opacity='0'/></linearGradient></defs>{grid}"
           f"<line x1='{left}' x2='{w}' y1='{h - 50}' y2='{h - 50}' stroke='{TRACK}' stroke-width='2'/>"
           f"<path id='area' d='{area}' fill='url(#g)'/>"
           f"<path id='line' d='{d}' fill='none' stroke='{MINT}' stroke-width='7' stroke-linejoin='round' stroke-linecap='round'/>"
           f"<circle id='dot' r='13' fill='{MINT}' stroke='{NAVY}' stroke-width='5'/>"
           f"<text x='{left}' y='{h - 12}' fill='{MUTED}' font-size='26'>{y0}</text>"
           f"<text x='{w - 30}' y='{h - 12}' fill='{MUTED}' font-size='26' text-anchor='end'>{y1}</text></svg>")
    bx, by = min(X(y1) - 20, w - 40), max(Y(pts[-1][1]) - 110, 10)
    badge = (f"<div class='badge' id='endbadge' style='right:{w - X(y1) + 4:.0f}px;top:{by:.0f}px;transform-origin:100% 100%'>"
             f"{escape(hero['name'])} · {escape(hero['value'])}</div>")
    nums = f"<div class='big'><span id='ly'>{y0}</span><b id='lv'>{escape(main['texts'][0])}</b></div>"
    js = json.dumps({"start": t0, "dur": 5.6, "years": [y for y, _ in pts], "texts": main["texts"], "w": w, "h": h})
    return nums + f"<div class='cam'>{svg}{badge}</div>", js


def _map(main, t0):
    legend = "".join(f"<span><i style='background:{c}'></i>{escape(l)}</span>" for l, c in main["legend"])
    w, h = (908, 570) if main["us"] else (908, 470)
    if main["us"]:
        draw = f"""<script src="vendor/d3.min.js"></script><script src="vendor/topojson-client.min.js"></script>
<script src="vendor/us.js"></script><script>
const BINS = {json.dumps(main["bins"])}, COL = {json.dumps(main["colors"])};
const feats = topojson.feature(US, US.objects.states).features;
const svg = d3.select("#map").attr("viewBox", "0 0 {w} {h}");
const path = d3.geoPath(d3.geoIdentity().fitSize([{w}, {h}], {{type: "FeatureCollection", features: feats}}));
svg.selectAll("path").data(feats).join("path").attr("d", path).attr("data-bin", d => d.id in BINS ? BINS[d.id] : null)
   .attr("fill", d => d.id in BINS ? COL[BINS[d.id]] : "{slides.NODATA}").attr("stroke", "{NAVY}").attr("stroke-width", 1.2);
for (const f of feats) if (f.id in BINS && path.area(f) < 120) {{ const [x, y] = path.centroid(f);
  svg.append("circle").attr("cx", x).attr("cy", y).attr("r", 7).attr("data-bin", BINS[f.id]).attr("fill", COL[BINS[f.id]])
     .attr("stroke", "{INK}").attr("stroke-width", 1.5); }}
</script>"""
    else:
        draw = f"""<script src="vendor/d3.min.js"></script><script src="vendor/world.js"></script><script>
const BINS = {json.dumps(main["bins"])}, COL = {json.dumps(main["colors"])}, ALIAS = {{"KOS": "XKX"}};
const feats = WORLD.features.map(f => ({{...f, id: ALIAS[f.id] || f.id}}));
const fix = poly => d3.geoArea({{type: "Polygon", coordinates: poly}}) > 2 * Math.PI ? poly.map(r => r.slice().reverse()) : poly;
for (const f of feats) {{ const g = f.geometry; g.coordinates = g.type === "Polygon" ? fix(g.coordinates) : g.coordinates.map(fix); }}
const svg = d3.select("#map").attr("viewBox", "0 0 {w} {h}");
const proj = d3.geoEqualEarth().fitSize([{w}, {h}], {{type: "FeatureCollection", features: feats}});
const path = d3.geoPath(proj);
svg.append("path").attr("d", path({{type: "Sphere"}})).attr("fill", "{SURFACE}");
svg.selectAll(".c").data(feats).join("path").attr("d", path).attr("data-bin", d => d.id in BINS ? BINS[d.id] : null)
   .attr("fill", d => d.id in BINS ? COL[BINS[d.id]] : "{slides.NODATA}").attr("stroke", "{NAVY}").attr("stroke-width", 0.5);
for (const f of feats) if (f.id in BINS && path.area(f) < 25) {{ const [x, y] = path.centroid(f);
  svg.append("circle").attr("cx", x).attr("cy", y).attr("r", 6).attr("data-bin", BINS[f.id]).attr("fill", COL[BINS[f.id]])
     .attr("stroke", "{INK}").attr("stroke-width", 1.5); }}
</script>"""
    js = json.dumps({"start": t0, "step": 0.75})
    rows_start = t0 + 0.75 * len(main["legend"]) + 0.4
    body = (f"<div class='mapwrap' data-in='{t0 - 0.2:.2f}'><svg id='map' width='{w}' height='{h}'></svg></div>"
            f"<div class='legend'>{legend}</div>" + _bars(main, rows_start, MAIN[1] - rows_start - 0.4) + draw)
    return body, js


def page(s):
    words, t = _title_words(s["title_html"], 0.3)
    hook = (f"<div class='scene' data-from='{HOOK[0]}' data-to='{HOOK[1]}'><h1>{words}</h1>"
            f"<p class='sub' data-in='{t + 0.25:.2f}' data-dur='0.6'>{escape(s['subtitle']).replace(' %', '&nbsp;%')}</p></div>")
    m = s["main"]
    a = MAIN[0] + 0.3
    line_js = map_js = "null"
    head = (f"<h2 data-in='{a:.2f}'>{escape(m['heading'])}</h2>"
            f"<p class='count' data-in='{a + 0.15:.2f}'>{escape(m['count'])}</p>")
    if m["type"] == "line":
        body, line_js = _line(m, a + 0.7, s["hero"])
        body = f"<div data-in='{a + 0.35:.2f}'>{body}</div>"
    elif m["type"] == "map":
        body, map_js = _map(m, a + 0.5)
    elif m["type"] == "chart":
        hero = s["hero"]
        note = (f"<p class='count' style='margin:16px 0 0' data-in='{a + 0.8:.2f}'>{escape(m['note'])}</p>"
                if m.get("note") else "")
        body = (m["draw"](a + 0.6) + note
                + f"<div class='badge2' data-in='{MAIN[1] - 2.2:.2f}' data-dur='0.5' data-anim='punch' data-sfx='chime'>"
                f"{escape(hero['name'])} · <b>{escape(hero['value'])}</b></div>")
    else:
        body = _bars(m, a + 0.6, MAIN[1] - a - 1.0)
    main = f"<div class='scene' data-from='{MAIN[0]}' data-to='{MAIN[1]}'>{head}{body}</div>"
    b = BEHIND[0] + 0.3
    behind = (f"<div class='scene' data-from='{BEHIND[0]}' data-to='{BEHIND[1]}'>"
              f"<h2 data-in='{b:.2f}' data-anim='slam' data-dur='0.45'>Behind the numbers</h2>"
              f"<div class='ctx' data-in='{b + 0.35:.2f}' data-anim='left'><span>What it measures</span>"
              f"<b>{escape(s['measure'])}</b><p>{escape(s['measures'])}</p></div>"
              f"<div class='ctx' data-in='{b + 0.9:.2f}' data-anim='left'><span>Why it varies</span>"
              f"<p>{escape(s['why'])}</p></div></div>")
    o = OUTRO[0] + 0.3
    ask = ("What do you <span class='hl'>expect</span> next?" if m["type"] == "line" or s["kicker"] == "AI"
           else "Where does <span class='hl'>yours</span> rank?")
    logo = slides._logo(130).replace("<path ", f"<path data-in='{o + 0.5:.2f}' data-dur='0.8' data-anim='draw' "
                                     "style='stroke-dasharray:230' ", 1)
    outro = (f"<div class='scene' data-from='{OUTRO[0]}' data-to='{TOTAL + 1}'>"
             f"<h1 data-in='{o:.2f}' data-anim='slam' data-dur='0.5'>{ask}</h1>"
             f"<p class='sub' data-in='{o + 0.3:.2f}'>Tell us in the comments.</p>"
             f"<div class='follow' data-in='{o + 0.5:.2f}' data-anim='punch'>{logo}<div>Follow "
             f"<span class='hl'>{slides.HANDLE}</span><br><span style='color:{MUTED};font-weight:500'>New data, every day.</span>"
             f"</div></div></div>")
    wipes = "".join(f"<div class='wipe' data-at='{c}'></div><div class='wipe b2' data-at='{c}'></div>"
                    for c in (HOOK[1], MAIN[1], BEHIND[1]))
    bg = "<div class='bg'><div class='grid'></div><div class='blob a'></div><div class='blob b'></div></div>"
    return (f"<!doctype html><html><head><meta charset='utf-8'><style>{CSS}</style></head><body>{bg}"
            f"<div class='progress'></div>{wipes}<div class='top'><span class='pill'>{escape(s['kicker'])}</span>{slides._logo(70)}</div>"
            f"{hook}{main}{behind}{outro}<div class='source'>Source: {escape(s['source'])}</div>"
            f"<script>const TOTAL = {TOTAL}, WIPE = {WIPE}; const LINE = {line_js}; const MAP = {map_js};{JS}</script>"
            f"<script>window.addEventListener('load', () => render(0));</script></body></html>")


# ---------- capture ----------

LAST_AUDIO = {}


def add_sound(s, html, silent, out):
    """Composes the post's soundtrack (soundtrack.py), checks it and muxes it into `out`. If the soundtrack fails
    its checks, the Reel goes out without an audio track rather than with a bad one."""
    LAST_AUDIO.clear()
    wav = out.with_suffix(".wav")
    try:
        soundtrack.compose(TOTAL, s["mood"], s["seed"], soundtrack.events_from_page(html), wav)
        problems, info = soundtrack.check(wav)
    except Exception as e:
        problems, info = [f"soundtrack failed: {e}"], {}
    LAST_AUDIO.update(info, mood=s["mood"], problems=problems, track=soundtrack.LAST_TRACK.get("name", "composed"))
    ffmpeg = imageio_ffmpeg.get_ffmpeg_exe()
    if problems:
        cmd = [ffmpeg, "-y", "-loglevel", "error", "-i", str(silent), "-c", "copy", str(out)]
    else:
        cmd = [ffmpeg, "-y", "-loglevel", "error", "-i", str(silent), "-i", str(wav), "-map", "0:v", "-map", "1:a",
               "-c:v", "copy", "-c:a", "aac", "-b:a", "160k", "-ar", "48000", "-shortest", "-movflags", "+faststart",
               str(out)]
    subprocess.run(cmd, check=True, capture_output=True)
    silent.unlink(missing_ok=True)
    wav.unlink(missing_ok=True)


class _Edge:
    """Headless Edge driven over the DevTools protocol."""

    def __init__(self):
        with socket.socket() as sock:
            sock.bind(("127.0.0.1", 0))
            self.port = sock.getsockname()[1]
        self.profile = tempfile.mkdtemp(prefix="datafied-edge-")
        self.proc = subprocess.Popen([_browser(), "--headless=new", "--disable-gpu", "--hide-scrollbars", "--mute-audio",
                                      "--allow-file-access-from-files", f"--remote-debugging-port={self.port}",
                                      f"--user-data-dir={self.profile}", f"--window-size={W},{H}", "about:blank"],
                                     stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
        for _ in range(100):
            try:
                with urllib.request.urlopen(f"http://127.0.0.1:{self.port}/json/list", timeout=2) as r:
                    pages = [p for p in json.load(r) if p["type"] == "page"]
                if pages:
                    break
            except OSError:
                pass
            time.sleep(0.2)
        else:
            self.close()
            raise RuntimeError("Edge DevTools did not start")
        self.ws = websocket.create_connection(pages[0]["webSocketDebuggerUrl"], timeout=20,
                                              suppress_origin=True)
        self.n = 0

    def call(self, method, **params):
        self.n += 1
        self.ws.send(json.dumps({"id": self.n, "method": method, "params": params}))
        while True:
            msg = json.loads(self.ws.recv())
            if msg.get("id") == self.n:
                if "error" in msg:
                    raise RuntimeError(f"{method}: {msg['error']}")
                return msg.get("result", {})

    def eval(self, expr, wait=False):
        r = self.call("Runtime.evaluate", expression=expr, awaitPromise=wait, returnByValue=True)
        if "exceptionDetails" in r:
            raise RuntimeError(f"page error: {r['exceptionDetails'].get('exception', {}).get('description', r)}")
        return r.get("result", {}).get("value")

    def close(self):
        try:
            self.ws.close()
        except Exception:
            pass
        self.proc.kill()
        self.proc.wait()
        shutil.rmtree(self.profile, ignore_errors=True)


def make(s, out, keyframe_dir=None):
    """Renders the animated Reel for spec `s` to `out` (.mp4, no audio track). Also saves the keyframes
    (one still per scene) to keyframe_dir for the reviewer. Returns (video path, [keyframe paths])."""
    out = Path(out)
    html_file = BRAND / f"_reel-{out.parent.name}.html"
    html = page(s)
    html_file.write_text(html, encoding="utf-8")
    silent = out.with_name(out.stem + "-video.mp4")
    ffmpeg = imageio_ffmpeg.get_ffmpeg_exe()
    cmd = [ffmpeg, "-y", "-loglevel", "error", "-f", "image2pipe", "-c:v", "mjpeg", "-r", str(FPS), "-i", "-",
           "-an", "-vf", "scale=in_range=pc:out_range=tv,format=yuv420p", "-color_range", "tv",
           "-c:v", "libx264", "-preset", "medium", "-crf", "19", "-pix_fmt", "yuv420p", "-profile:v", "high",
           "-movflags", "+faststart", str(silent)]
    def open_page():
        e = _Edge()
        e.call("Emulation.setDeviceMetricsOverride", width=W, height=H, deviceScaleFactor=1, mobile=False)
        e.call("Page.enable")
        e.call("Page.navigate", url=html_file.as_uri())
        for _ in range(100):
            if e.eval("document.readyState") == "complete":
                break
            time.sleep(0.1)
        e.eval("document.fonts.ready.then(() => Promise.all([...document.images].map(i => i.decode().catch(() => 0))))",
               wait=True)
        return e

    edge, proc, keys, restarts = None, None, [], 0
    try:
        edge = open_page()
        proc = subprocess.Popen(cmd, stdin=subprocess.PIPE, stderr=subprocess.PIPE)
        key_frames = {round(k * FPS): n for n, k in enumerate(KEYFRAMES)}  # frame -> position in KEYFRAMES
        i = 0
        while i < round(TOTAL * FPS):
            try:
                edge.eval(f"render({i / FPS:.4f})")
                shot = base64.b64decode(edge.call("Page.captureScreenshot", format="jpeg", quality=94)["data"])
            except (websocket.WebSocketException, OSError):
                # Headless Edge occasionally stops answering. Every frame depends only on its time, so
                # restart the browser and carry on from the same frame.
                restarts += 1
                if restarts > 3:
                    raise RuntimeError(f"Edge stopped responding {restarts} times")
                edge.close()
                edge = open_page()
                continue
            proc.stdin.write(shot)
            if keyframe_dir and i in key_frames:  # named in KEYFRAMES order, which is the order the reviewer reads
                kp = Path(keyframe_dir) / f"reel-key-{key_frames[i] + 1}.png"
                Image.open(io.BytesIO(shot)).save(kp)
                keys.append(kp)
            i += 1
        proc.stdin.close()
        err = proc.stderr.read().decode(errors="replace")
        if proc.wait() != 0:
            raise RuntimeError(f"ffmpeg failed: {err[:400]}")
    finally:
        if edge:
            edge.close()
        if proc and proc.poll() is None:
            proc.kill()
        html_file.unlink(missing_ok=True)
    add_sound(s, html, silent, out)
    return out, sorted(keys, key=lambda k: k.name)
