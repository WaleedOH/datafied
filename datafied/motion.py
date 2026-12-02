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

from . import slides
from .formats import START_YEARS, _flag_for, _giants, _groups, _hist, _movers, _peers
from .render import _browser
from .sources import worldbank
from .topics import fmt

W, H, FPS = 1080, 1920, 30
BRAND = Path(__file__).resolve().parent.parent / "brand"
NAVY, SURFACE, INK, MINT, MUTED, TRACK = slides.NAVY, slides.SURFACE, slides.INK, slides.MINT, slides.MUTED, slides.TRACK

# Scene timing, seconds
HOOK = (0.0, 3.9)
MAIN = (3.9, 11.4)
BEHIND = (11.4, 16.4)
OUTRO = (16.4, 19.4)
TOTAL = OUTRO[1]
KEYFRAMES = (3.3, 10.8, 15.8, 19.2)  # one still per scene, for the reviewer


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


def _crop_map(slide_png):
    """The map and its full legend from a map slide: from below the heading down to the last row of content
    above the footer (legends wrap to one or two lines), with a margin so no text is clipped."""
    img = Image.open(slide_png).convert("L")
    w, h = img.size
    px = img.load()
    bottom = 430
    for y in range(430, h - 110):  # the footer (source line) starts about 100 px from the bottom
        if any(px[x, y] > 110 for x in range(60, w - 60, 3)):
            bottom = y
    return Image.open(slide_png).crop((40, 430, w - 40, min(h - 100, bottom + 24)))


def _bar_rows(topic, ds, rows, label="country"):
    f = lambda v: fmt(topic.unit, v)
    return [{"label": r[label], "flag": _flag_for(r), "value": r["value"], "text": f(r["value"])} for r in rows]


def spec(fmt_name, topic, ds, facts, slide_paths):
    """Everything the animation shows. Numbers come from ds (bar lengths) and facts (printed text)."""
    f = lambda v: fmt(topic.unit, v)
    main = {"type": "bars", "highlight": None}
    if fmt_name == "leaders":
        main.update(heading=f"Top {len(ds['items'])}", count=ds["count_line"],
                    rows=[{"label": it["label"], "sub": it.get("sub"), "value": it["value"], "text": f(it["value"]),
                           "flag": ("flags/" + it["iso2"] + ".svg") if it.get("iso2") else None} for it in ds["items"]])
    elif fmt_name == "trend":
        pts = ds["points"]
        main = {"type": "line", "heading": f"{pts[0][0]} to {pts[-1][0]}", "count": ds["count_line"],
                "points": pts, "texts": [f(v) for _, v in pts], "log": topic.log}
    elif fmt_name == "map":
        crop = Path(slide_paths[1]).with_name("map-crop.png")  # the map and its legend, without the slide frame
        _crop_map(slide_paths[1]).save(crop)
        main = {"type": "map", "heading": "Highest 5", "count": f"Out of {ds['total']} {ds['filter_note']}",
                "image": str(crop), "rows": _bar_rows(topic, ds, ds["top"][:5]), "highlight": None}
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
    # The same years the fact sheet's source line gives (e.g. "2024-2025" when some states are a year older)
    m = re.search(r"\(([^()]*)\)\s*$", facts["source"])
    period = m.group(1) if m else str(ds["latest_year"])
    return {"kicker": topic.theme, "title_html": topic.title_html, "subtitle": topic.subtitle,
            "hero": _hero(topic, ds, facts), "main": main, "measure": topic.subtitle,
            "measures": facts["what_it_measures"], "why": facts["why_it_varies"],
            "source": f"{ds['source_name']} ({period})"}


# ---------- the animated page ----------

CSS = f"""
@font-face {{ font-family: Inter; src: url('fonts/Inter.ttf'); font-weight: 100 900; }}
* {{ box-sizing: border-box; margin: 0; }}
html, body {{ width: {W}px; height: {H}px; overflow: hidden; }}
body {{ background: radial-gradient(circle at 85% 8%, rgba(46,230,166,.14), transparent 38%),
        radial-gradient(circle at 0% 100%, rgba(46,230,166,.08), transparent 40%), {NAVY};
        color: {INK}; font-family: Inter, sans-serif; position: relative; }}
.progress {{ position: absolute; top: 0; left: 0; height: 8px; background: {MINT}; z-index: 5; }}
.top {{ position: absolute; top: 120px; left: 72px; right: 72px; display: flex; justify-content: space-between;
        align-items: center; z-index: 4; }}
.pill {{ color: {MINT}; font-size: 26px; font-weight: 700; letter-spacing: 3px; text-transform: uppercase;
         border: 2px solid rgba(46,230,166,.35); border-radius: 999px; padding: 10px 24px; }}
.scene {{ position: absolute; left: 72px; right: 110px; top: 250px; bottom: 380px; display: flex;
          flex-direction: column; justify-content: center; }}
h1 {{ font-size: 104px; line-height: 1.04; font-weight: 800; letter-spacing: -3px; text-wrap: balance; }}
h1 .w {{ display: inline-block; }}
.hl {{ color: {MINT}; }}
.sub {{ color: {MUTED}; font-size: 36px; margin-top: 30px; line-height: 1.3; text-wrap: balance; }}
.hero {{ margin-top: 60px; background: {SURFACE}; border-radius: 34px; padding: 40px 44px; display: flex;
         align-items: center; gap: 34px; border: 1px solid rgba(46,230,166,.25);
         box-shadow: 0 0 60px rgba(46,230,166,.12); }}
.hero img, .hero .abbr {{ width: 130px; height: 98px; border-radius: 12px; object-fit: cover; }}
.abbr {{ display: flex; align-items: center; justify-content: center; background: {MINT}; color: {NAVY};
         font-weight: 800; font-size: 40px; }}
.hero .name {{ flex: 1; font-size: 46px; font-weight: 700; line-height: 1.1; }}
.hero .val {{ font-size: 84px; font-weight: 800; color: {MINT}; letter-spacing: -2px; text-align: right;
              font-variant-numeric: tabular-nums; white-space: nowrap; }}
.hero .unit {{ color: {MUTED}; font-size: 26px; text-align: right; }}
h2 {{ font-size: 72px; line-height: 1.08; font-weight: 800; letter-spacing: -2px; }}
.count {{ color: {MUTED}; font-size: 30px; margin: 14px 0 36px; line-height: 1.3; }}
.row {{ display: grid; grid-template-columns: 64px 1fr 230px; align-items: center; gap: 20px; padding: 12px 18px;
        margin: 0 -18px 8px; border-radius: 20px; }}
.row.noflag {{ grid-template-columns: 1fr 230px; }}
.row img, .row .abbr {{ width: 64px; height: 48px; border-radius: 8px; object-fit: cover; font-size: 22px; }}
.row .nm {{ font-size: 33px; font-weight: 600; margin-bottom: 10px; white-space: nowrap; overflow: hidden;
            text-overflow: ellipsis; }}
.row .nm small {{ color: {MUTED}; font-size: 23px; font-weight: 400; margin-left: 12px; }}
.track {{ height: 14px; border-radius: 7px; background: {TRACK}; overflow: hidden; }}
.bar {{ height: 14px; border-radius: 7px; background: {INK}; opacity: .85; width: 0; }}
.row .v {{ font-size: 40px; font-weight: 800; text-align: right; font-variant-numeric: tabular-nums; white-space: nowrap; }}
.row.hit {{ background: rgba(46,230,166,.11); box-shadow: 0 0 40px rgba(46,230,166,.10); }}
.row.hit .bar {{ background: {MINT}; opacity: 1; }}
.row.hit .v {{ color: {MINT}; }}
.compact .row {{ padding: 8px 18px; margin-bottom: 4px; }}
.compact .row .nm {{ font-size: 30px; margin-bottom: 8px; }}
.compact .row .v {{ font-size: 36px; }}
.then-now {{ display: flex; align-items: baseline; gap: 26px; margin-bottom: 30px; }}
.then-now span {{ color: {MUTED}; font-size: 30px; }}
.then-now b {{ font-size: 92px; font-weight: 800; letter-spacing: -2px; color: {MINT}; font-variant-numeric: tabular-nums; }}
.mapbox {{ border-radius: 26px; overflow: hidden; margin: 0 auto 24px; width: 86%; flex-shrink: 0; }}
.scene > * {{ flex-shrink: 0; }}
.mapbox img {{ width: 100%; display: block; transform-origin: 50% 45%; }}
.ctx {{ background: {SURFACE}; border-radius: 28px; padding: 34px 38px; margin-top: 26px; }}
.ctx span {{ color: {MINT}; font-size: 24px; font-weight: 700; letter-spacing: 2px; text-transform: uppercase; }}
.ctx b {{ display: block; font-size: 34px; margin-top: 12px; line-height: 1.3; }}
.ctx p {{ font-size: 31px; line-height: 1.42; margin-top: 12px; color: {INK}; }}
.follow {{ display: flex; align-items: center; gap: 34px; margin-top: 60px; font-size: 44px; font-weight: 700; line-height: 1.3; }}
.source {{ position: absolute; left: 72px; right: 110px; bottom: 300px; color: {MUTED}; font-size: 24px; z-index: 4; }}
"""

JS = """
const E = x => 1 - Math.pow(1 - x, 3);
const P = (t, a, d) => Math.min(1, Math.max(0, (t - a) / d));
const NUM = /\\d[\\d,]*(?:\\.\\d+)?/;
function countText(final, p) {
  if (p >= 1) return final;
  const m = final.match(NUM); if (!m) return final;
  const s = m[0], dec = (s.split('.')[1] || '').length, n = parseFloat(s.replace(/,/g, '')) * p;
  let out = n.toFixed(dec); if (s.includes(',')) { const [a, b] = out.split('.'); out = Number(a).toLocaleString('en-US') + (b ? '.' + b : ''); }
  return final.replace(s, out);
}
function render(t) {
  document.querySelector('.progress').style.width = (100 * t / TOTAL) + '%';
  document.querySelectorAll('[data-from]').forEach(s => {
    const a = +s.dataset.from, b = +s.dataset.to, last = b >= TOTAL - 0.01;
    let o, dy;
    if (t < a) { o = 0; dy = 60; }
    else if (t < a + 0.4) { o = E((t - a) / 0.4); dy = (1 - o) * 60; }
    else if (last || t < b - 0.35) { o = 1; dy = 0; }
    else if (t < b) { const q = E((t - (b - 0.35)) / 0.35); o = 1 - q; dy = -q * 60; }
    else { o = 0; dy = -60; }
    s.style.opacity = o; s.style.transform = `translateY(${dy}px)`; s.style.visibility = o > 0 ? 'visible' : 'hidden';
  });
  document.querySelectorAll('[data-in]').forEach(el => {
    const p = E(P(t, +el.dataset.in, +(el.dataset.dur || 0.55))), k = el.dataset.anim || 'up';
    if (k === 'up') { el.style.opacity = p; el.style.transform = `translateY(${(1 - p) * 46}px)`; }
    else if (k === 'left') { el.style.opacity = p; el.style.transform = `translateX(${(1 - p) * -90}px)`; }
    else if (k === 'pop') { el.style.opacity = p; el.style.transform = `scale(${0.7 + 0.3 * p})`; }
    else if (k === 'grow') { el.style.width = (p * +el.dataset.w) + '%'; }
    else if (k === 'count') { el.textContent = countText(el.dataset.final, p); }
    else if (k === 'zoom') { el.style.opacity = Math.min(1, p * 2.5); el.style.transform = `scale(${0.9 + 0.10 * p})`; }
  });
  const path = document.getElementById('line');
  if (path) {
    const p = P(t, LINE.start, LINE.dur), q = p * p * (3 - 2 * p), L = path.getTotalLength();
    path.style.strokeDasharray = L; path.style.strokeDashoffset = L * (1 - q);
    const pt = path.getPointAtLength(L * q), dot = document.getElementById('dot');
    dot.setAttribute('cx', pt.x); dot.setAttribute('cy', pt.y); dot.style.opacity = t >= LINE.start ? 1 : 0;
    const area = document.getElementById('area'); area.style.opacity = q;
    area.style.clipPath = `inset(0 ${100 - q * 100}% 0 0)`;
    const i = Math.min(LINE.years.length - 1, Math.round(q * (LINE.years.length - 1)));
    document.getElementById('ly').textContent = LINE.years[i];
    document.getElementById('lv').textContent = LINE.texts[i];
  }
}
"""


def _flag_html(path):
    if path and path.startswith("abbr:"):
        return f"<div class='abbr'>{escape(path[5:])}</div>"
    return f"<img src='{escape(path)}'>" if path else ""


def _title_words(title_html, start):
    """Splits the cover title into words that appear one after another; the highlighted span stays together."""
    parts = [p for p in re.split(r"(<span class='hl'>.*?</span>)", title_html) if p]
    chunks = []
    for part in parts:
        if part.startswith("<span"):
            chunks.append(part)
            continue
        words = part.split()
        if words and not part[0].isspace() and chunks:  # punctuation right after the highlight ("drink?")
            chunks[-1] += escape(words.pop(0))
        chunks += [escape(w) for w in words]
    out, t = [], start
    for c in chunks:
        out.append(f"<span class='w' data-in='{t:.2f}' data-dur='0.45'>{c}</span>")
        t += 0.09
    return " ".join(out), t


def _bars(main, t0):
    rows = main["rows"]
    top = max(r["value"] for r in rows) or 1
    cls = "compact" if len(rows) > 7 else ""
    out = []
    for i, r in enumerate(rows):
        start = t0 + i * 0.2
        hit = " hit" if r["label"] == main.get("highlight") else ""
        flag = _flag_html(r.get("flag"))
        sub = f"<small>{escape(r['sub'])}</small>" if r.get("sub") else ""
        width = max(0.0, 100 * r["value"] / top)
        out.append(f"<div class='row{hit}{'' if flag else ' noflag'}' data-in='{start:.2f}' data-anim='left'>{flag}"
                   f"<div><div class='nm'>{escape(r['label'])}{sub}</div><div class='track'>"
                   f"<div class='bar' data-in='{start + 0.1:.2f}' data-dur='0.9' data-anim='grow' data-w='{width:.1f}'></div>"
                   f"</div></div><div class='v' data-in='{start + 0.1:.2f}' data-dur='0.9' data-anim='count' "
                   f"data-final='{escape(r['text'])}'>{escape(r['text'])}</div></div>")
    return f"<div class='{cls}'>{''.join(out)}</div>"


def _line(main, t0):
    import math
    pts = main["points"]
    tf = (lambda v: math.log10(v)) if main["log"] else (lambda v: v)
    vals = [tf(v) for _, v in pts]
    lo, hi = min(vals), max(vals)
    pad = (hi - lo) * 0.12 or 1
    lo, hi = lo - pad, hi + pad
    w, h = 898, 620
    y0, y1 = pts[0][0], pts[-1][0]
    X = lambda yr: 10 + (w - 20) * (yr - y0) / max(y1 - y0, 1)
    Y = lambda v: h - 40 - (h - 70) * (tf(v) - lo) / (hi - lo)
    d = " ".join(f"{'M' if i == 0 else 'L'}{X(yr):.1f},{Y(v):.1f}" for i, (yr, v) in enumerate(pts))
    area = d + f" L{X(y1):.1f},{h - 40} L{X(y0):.1f},{h - 40} Z"
    grid = ""
    if main["log"]:
        for p in range(math.ceil(lo), math.floor(hi) + 1, max(1, math.ceil((hi - lo) / 5))):
            gy = h - 40 - (h - 70) * (p - lo) / (hi - lo)
            grid += (f"<line x1='90' x2='{w}' y1='{gy:.1f}' y2='{gy:.1f}' stroke='{TRACK}' stroke-width='2'/>"
                     f"<text x='0' y='{gy + 9:.1f}' fill='{MUTED}' font-size='26'>10{str(p).translate(slides.SUP)}</text>")
    svg = (f"<svg width='{w}' height='{h}' viewBox='0 0 {w} {h}'>"
           f"<defs><linearGradient id='g' x1='0' y1='0' x2='0' y2='1'><stop offset='0' stop-color='{MINT}' stop-opacity='.4'/>"
           f"<stop offset='1' stop-color='{MINT}' stop-opacity='0'/></linearGradient></defs>{grid}"
           f"<line x1='0' x2='{w}' y1='{h - 40}' y2='{h - 40}' stroke='{TRACK}' stroke-width='2'/>"
           f"<path id='area' d='{area}' fill='url(#g)'/>"
           f"<path id='line' d='{d}' fill='none' stroke='{MINT}' stroke-width='8' stroke-linejoin='round' stroke-linecap='round'/>"
           f"<circle id='dot' r='14' fill='{MINT}' stroke='{NAVY}' stroke-width='5'/>"
           f"<text x='10' y='{h - 4}' fill='{MUTED}' font-size='26'>{y0}</text>"
           f"<text x='{w - 10}' y='{h - 4}' fill='{MUTED}' font-size='26' text-anchor='end'>{y1}</text></svg>")
    nums = f"<div class='then-now'><span id='ly'>{y0}</span><b id='lv'>{escape(main['texts'][0])}</b></div>"
    line_js = json.dumps({"start": t0, "dur": 5.0, "years": [y for y, _ in pts], "texts": main["texts"]})
    return nums + svg, line_js


def page(s):
    hook_title, t = _title_words(s["title_html"], 0.25)
    hero = s["hero"]
    flag = _flag_html(hero["flag"])
    unit = f"<div class='unit'>{escape(hero['unit'])}</div>" if hero["unit"] else ""
    hook = (f"<div class='scene' data-from='{HOOK[0]}' data-to='{HOOK[1]}'><h1>{hook_title}</h1>"
            f"<p class='sub' data-in='{t + 0.1:.2f}'>{escape(s['subtitle']).replace(' %', '&nbsp;%')}</p>"
            f"<div class='hero' data-in='{t + 0.45:.2f}' data-anim='pop' data-dur='0.5'>{flag}"
            f"<div class='name'>{escape(hero['name'])}</div><div><div class='val' data-in='{t + 0.6:.2f}' "
            f"data-dur='1.1' data-anim='count' data-final='{escape(hero['value'])}'>{escape(hero['value'])}</div>{unit}</div></div></div>")
    m = s["main"]
    a = MAIN[0] + 0.35
    line_js = "null"
    head = (f"<h2 data-in='{a:.2f}'>{escape(m['heading'])}</h2>"
            f"<p class='count' data-in='{a + 0.15:.2f}'>{escape(m['count'])}</p>")
    if m["type"] == "line":
        body, line_js = _line(m, a + 0.6)
        body = f"<div data-in='{a + 0.3:.2f}'>{body}</div>"
    elif m["type"] == "map":
        body = (f"<div class='mapbox'><img src='{Path(m['image']).resolve().as_uri()}' data-in='{a + 0.2:.2f}' data-dur='5.5' "
                f"data-anim='zoom'></div>" + _bars(m, a + 1.6))
    else:
        body = _bars(m, a + 0.5)
    main = f"<div class='scene' data-from='{MAIN[0]}' data-to='{MAIN[1]}'>{head}{body}</div>"
    b = BEHIND[0] + 0.35
    behind = (f"<div class='scene' data-from='{BEHIND[0]}' data-to='{BEHIND[1]}'><h2 data-in='{b:.2f}'>Behind the numbers</h2>"
              f"<div class='ctx' data-in='{b + 0.3:.2f}' data-anim='left'><span>What it measures</span>"
              f"<b>{escape(s['measure'])}</b><p>{escape(s['measures'])}</p></div>"
              f"<div class='ctx' data-in='{b + 0.9:.2f}' data-anim='left'><span>Why it varies</span>"
              f"<p>{escape(s['why'])}</p></div></div>")
    o = OUTRO[0] + 0.3
    outro = (f"<div class='scene' data-from='{OUTRO[0]}' data-to='{TOTAL}'>"
             f"<h1 data-in='{o:.2f}'>Where does <span class='hl'>yours</span> rank?</h1>"
             f"<p class='sub' data-in='{o + 0.3:.2f}'>Tell us in the comments.</p>"
             f"<div class='follow' data-in='{o + 0.6:.2f}' data-anim='pop'>{slides._logo(120)}<div>Follow "
             f"<span class='hl'>{slides.HANDLE}</span><br><span style='color:{MUTED};font-weight:500'>New data, every day.</span>"
             f"</div></div></div>")
    if m["type"] == "line" or s["kicker"] == "AI":
        outro = outro.replace("Where does <span class='hl'>yours</span> rank?", "What do you <span class='hl'>expect</span> next?")
    return (f"<!doctype html><html><head><meta charset='utf-8'><style>{CSS}</style></head><body>"
            f"<div class='progress'></div><div class='top'><span class='pill'>{escape(s['kicker'])}</span>{slides._logo(70)}</div>"
            f"{hook}{main}{behind}{outro}<div class='source'>Source: {escape(s['source'])}</div>"
            f"<script>const TOTAL = {TOTAL}; const LINE = {line_js};{JS} render(0);</script></body></html>")


# ---------- capture ----------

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
    """Renders the animated Reel for spec `s` to `out` (.mp4, silent audio track). Also saves the keyframes
    (one still per scene) to keyframe_dir for the reviewer. Returns (video path, [keyframe paths])."""
    out = Path(out)
    html_file = BRAND / f"_reel-{out.parent.name}.html"
    html_file.write_text(page(s), encoding="utf-8")
    ffmpeg = imageio_ffmpeg.get_ffmpeg_exe()
    cmd = [ffmpeg, "-y", "-loglevel", "error", "-f", "image2pipe", "-c:v", "mjpeg", "-r", str(FPS), "-i", "-",
           "-f", "lavfi", "-i", "anullsrc=channel_layout=stereo:sample_rate=48000", "-shortest",
           "-c:v", "libx264", "-preset", "medium", "-crf", "19", "-pix_fmt", "yuv420p", "-profile:v", "high",
           "-c:a", "aac", "-b:a", "128k", "-movflags", "+faststart", str(out)]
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
        key_frames = {round(k * FPS): k for k in KEYFRAMES}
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
            if keyframe_dir and i in key_frames:
                kp = Path(keyframe_dir) / f"reel-key-{len(keys) + 1}.png"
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
    return out, keys
