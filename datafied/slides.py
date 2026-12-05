"""Carousel slide templates in the Datafied brand. Each function returns a full HTML page.
Pages are rendered from brand/, so asset paths (fonts/, flags/) are relative to it."""

import json
import math
import re
from html import escape

NAVY, SURFACE, INK, MINT, MUTED, TRACK = "#0B1B2B", "#12283D", "#EAF2F8", "#2EE6A6", "#8A9BB0", "rgba(234,242,248,.08)"
HANDLE = "@thedatafied"
SUP = str.maketrans("0123456789-", "⁰¹²³⁴⁵⁶⁷⁸⁹⁻")
NODATA = "#3D4450"  # neutral grey, so "no data" never reads as a low value
# Map colour bins, low to high: from a clear blue to the brand mint.
MAP_SCALE = ["#1A4B70", "#1D6976", "#23897C", "#29AB8E", "#2EE6A6"]


def _logo(size):
    return f"""<svg viewBox="340 250 400 620" width="{size * 400 / 620:.0f}" height="{size}">
  <circle cx="540" cy="630" r="140" fill="none" stroke="{INK}" stroke-width="80"/>
  <path d="M400 630 A140 140 0 0 1 540 490" fill="none" stroke="{MINT}" stroke-width="80"/>
  <rect x="640" y="270" width="80" height="580" rx="40" fill="{INK}"/>
</svg>"""


# A large faint donut arc echoing the logo, used as background decoration.
ARC = f"""<svg class="arc" viewBox="0 0 600 600" width="700" height="700">
  <circle cx="300" cy="300" r="220" fill="none" stroke="{INK}" stroke-opacity=".04" stroke-width="80"/>
  <path d="M80 300 A220 220 0 0 1 300 80" fill="none" stroke="{MINT}" stroke-opacity=".10" stroke-width="80"/>
</svg>"""

CSS = f"""
@font-face {{ font-family: Inter; src: url('fonts/Inter.ttf'); font-weight: 100 900; }}
* {{ box-sizing: border-box; margin: 0; }}
html, body {{ width: 1080px; height: 1350px; overflow: hidden; }}
body {{ background: radial-gradient(circle at 90% 0%, rgba(46,230,166,.10), transparent 40%), {NAVY};
        color: {INK}; font-family: Inter, sans-serif;
        padding: 72px 80px 64px; display: flex; flex-direction: column; position: relative; }}
.arc {{ position: absolute; right: -300px; bottom: -330px; z-index: 0; }}
.top, .main, .foot {{ position: relative; z-index: 1; }}
.top {{ display: flex; justify-content: space-between; align-items: center; }}
.pill {{ color: {MINT}; font-size: 24px; font-weight: 700; letter-spacing: 3px; text-transform: uppercase;
         border: 2px solid rgba(46,230,166,.35); border-radius: 999px; padding: 10px 22px; }}
.main {{ flex: 1; display: flex; flex-direction: column; justify-content: center; }}
.foot {{ display: flex; justify-content: space-between; align-items: center; color: {MUTED}; font-size: 22px; }}
.dots span {{ display: inline-block; width: 12px; height: 12px; border-radius: 50%; background: rgba(234,242,248,.25); margin-left: 10px; }}
.dots span.on {{ background: {MINT}; width: 32px; border-radius: 6px; }}
h1 {{ font-size: 96px; line-height: 1.04; font-weight: 800; letter-spacing: -3px; }}
h2 {{ font-size: 60px; line-height: 1.1; font-weight: 800; letter-spacing: -1.5px; }}
.sub {{ color: {MUTED}; font-size: 34px; margin-top: 28px; line-height: 1.3; }}
.hl {{ color: {MINT}; }}
.hero {{ margin-top: 64px; background: {SURFACE}; border-radius: 32px; padding: 40px 44px;
         display: flex; align-items: center; gap: 36px; border: 1px solid rgba(234,242,248,.06); }}
.hero .flag {{ width: 132px; height: 99px; border-radius: 12px; object-fit: cover; box-shadow: 0 6px 24px rgba(0,0,0,.35); }}
.hero .who {{ flex: 1; }}
.hero .badge {{ color: {NAVY}; background: {MINT}; font-weight: 800; font-size: 24px; border-radius: 999px; padding: 6px 16px; display: inline-block; }}
.hero .country {{ font-size: 46px; font-weight: 700; margin-top: 12px; line-height: 1.1; }}
.hero .value {{ font-size: 76px; font-weight: 800; color: {MINT}; letter-spacing: -2px; text-align: right; line-height: 1; }}
.hero .unit {{ color: {MUTED}; font-size: 24px; text-align: right; margin-top: 8px; }}
.swipe {{ color: {INK}; font-size: 30px; font-weight: 600; margin-top: 52px; }}
.head {{ margin-bottom: 36px; }}
.head .count {{ color: {MUTED}; font-size: 28px; margin-top: 12px; }}
.row {{ display: grid; grid-template-columns: 58px 60px 1fr 210px; align-items: center; gap: 18px;
        padding: 12px 18px; margin: 0 -18px 6px; border-radius: 18px; }}
.row.first {{ background: rgba(46,230,166,.09); }}
.rank {{ color: {MUTED}; font-size: 30px; font-weight: 700; text-align: center; }}
.row .flag {{ width: 60px; height: 45px; border-radius: 7px; object-fit: cover; }}
.noflag {{ width: 60px; height: 45px; border-radius: 7px; background: {SURFACE}; }}
.name {{ font-size: 31px; font-weight: 600; margin-bottom: 10px; white-space: nowrap; }}
.track {{ height: 12px; border-radius: 6px; background: {TRACK}; }}
.bar {{ height: 12px; border-radius: 6px; background: {INK}; opacity: .82; }}
.val {{ font-size: 38px; font-weight: 800; text-align: right; font-variant-numeric: tabular-nums; }}
.row.first .bar {{ background: {MINT}; opacity: 1; }}
.row.first .val, .row.first .rank {{ color: {MINT}; }}
.card {{ margin-top: 40px; background: {SURFACE}; border-radius: 24px; padding: 30px 36px;
         display: flex; justify-content: space-between; align-items: center; gap: 24px; }}
.card .label {{ color: {MUTED}; font-size: 26px; line-height: 1.35; }}
.card .label b {{ color: {INK}; font-size: 30px; display: block; margin-bottom: 6px; }}
.card .big {{ font-size: 56px; font-weight: 800; color: {MINT}; white-space: nowrap; }}
.note {{ color: {MUTED}; font-size: 24px; margin-top: 24px; line-height: 1.4; }}
.abbr {{ display: flex; align-items: center; justify-content: center; background: {SURFACE}; color: {INK};
         border: 2px solid rgba(46,230,166,.35); border-radius: 8px; font-weight: 800; font-size: 20px; letter-spacing: 1px; }}
.hero .abbr {{ font-size: 44px; border-radius: 14px; }}
.ctx {{ background: {SURFACE}; border-radius: 28px; padding: 36px 40px; margin-bottom: 28px; }}
.ctx span {{ display: block; color: {MINT}; font-size: 24px; font-weight: 700; letter-spacing: 2px;
             text-transform: uppercase; margin-bottom: 14px; }}
.ctx b {{ display: block; font-size: 34px; line-height: 1.3; margin-bottom: 14px; }}
.ctx p {{ font-size: 32px; line-height: 1.45; color: {INK}; }}
.group {{ color: {MINT}; font-size: 26px; font-weight: 700; letter-spacing: 2px; text-transform: uppercase; margin: 18px 0 8px; }}
#map {{ display: block; margin: 0 auto; }}
.legend {{ display: flex; flex-wrap: wrap; gap: 14px 26px; margin-top: 30px; font-size: 24px; color: {INK}; }}
.sw {{ display: inline-flex; align-items: center; gap: 10px; }}
.sw i {{ width: 34px; height: 20px; border-radius: 5px; display: inline-block; }}
.drow {{ display: grid; grid-template-columns: 54px 290px 1fr 160px; align-items: center; gap: 16px; margin: 0 0 22px; }}
.drow .flag, .drow .noflag {{ width: 54px; height: 40px; }}
.dname {{ font-size: 29px; font-weight: 600; white-space: nowrap; overflow: hidden; }}
.axis {{ position: relative; height: 40px; }}
.axis::before {{ content: ""; position: absolute; left: 0; right: 0; top: 19px; height: 2px; background: {TRACK}; }}
.span {{ position: absolute; top: 15px; height: 10px; border-radius: 5px; background: rgba(46,230,166,.35); }}
.d0, .d1 {{ position: absolute; top: 9px; width: 22px; height: 22px; border-radius: 50%; margin-left: -11px; }}
.d0 {{ background: {NAVY}; border: 4px solid {INK}; }}
.d1 {{ background: {MINT}; }}
.dval {{ font-size: 34px; font-weight: 800; text-align: right; color: {MINT}; font-variant-numeric: tabular-nums; }}
.dkey {{ display: flex; gap: 32px; margin-top: 18px; font-size: 24px; color: {MUTED}; }}
.dkey span {{ display: inline-flex; align-items: center; gap: 10px; }}
.dkey i {{ position: static; margin: 0; display: inline-block; }}
.then-now {{ display: flex; align-items: center; gap: 40px; margin: 10px 0 40px; }}
.then-now span {{ display: block; color: {MUTED}; font-size: 26px; }}
.then-now b {{ font-size: 80px; font-weight: 800; letter-spacing: -2px; }}
.then-now .arrow {{ font-size: 60px; color: {MUTED}; }}
.brow {{ display: grid; grid-template-columns: 60px 1fr 220px; align-items: center; gap: 18px;
         padding: 16px 18px; margin: 0 -18px 10px; border-radius: 18px; }}
.brow.noflagrow {{ grid-template-columns: 1fr 220px; }}
.brow.compact {{ padding: 8px 18px; margin-bottom: 4px; }}
.brow.compact .name {{ font-size: 29px; margin-bottom: 8px; }}
.brow.compact .val {{ font-size: 34px; }}
.brow.first {{ background: rgba(46,230,166,.09); }}
.brow.first .bar {{ background: {MINT}; opacity: 1; }}
.brow.first .val {{ color: {MINT}; }}
.bsub {{ color: {MUTED}; font-size: 22px; font-weight: 400; margin-left: 12px; }}
.track.big, .track.big .bar {{ height: 16px; border-radius: 8px; }}
.ends {{ display: flex; gap: 24px; margin-top: 30px; }}
.ends div {{ flex: 1; background: {SURFACE}; border-radius: 22px; padding: 22px 26px; font-size: 30px; }}
.ends span {{ display: block; color: {MUTED}; font-size: 22px; margin-bottom: 6px; }}
.ends b {{ font-weight: 700; margin-right: 8px; }}
.follow {{ margin-top: 56px; display: flex; align-items: center; gap: 28px; background: {SURFACE};
           border-radius: 28px; padding: 32px 36px; font-size: 30px; line-height: 1.35; }}
"""


def _flag(path, cls="flag"):
    """A flag image, or for US states ("abbr:CA") a postal-code badge in the same slot."""
    if path and path.startswith("abbr:"):
        return f"<div class='abbr {cls}'>{escape(path[5:])}</div>"
    return f"<img class='{cls}' src='{escape(path)}'>" if path else "<div class='noflag'></div>"


def _hero_flag(path):
    """Region and income-group heroes have no flag; show the logo arc instead of an empty box."""
    return _flag(path) if path else f"<div style='width:132px;display:flex;justify-content:center'>{_logo(99)}</div>"


def _page(kicker, body, source, page_no, total, arc=False):
    dots = "".join(f"<span class='{'on' if i == page_no else ''}'></span>" for i in range(1, total + 1))
    return (f"<!doctype html><html><head><meta charset='utf-8'><style>{CSS}</style></head><body>"
            + (ARC if arc else "")
            + f"<div class='top'><span class='pill'>{escape(kicker)}</span>{_logo(66)}</div>"
            f"<div class='main'>{body}</div>"
            f"<div class='foot'><span>Source: {escape(source)}</span><span class='dots'>{dots}</span></div>"
            "</body></html>")


def cover(kicker, title_html, subtitle, hero, source, page_no, total, swipe="Swipe for the full ranking →"):
    """hero: {"country", "flag", "value", "unit", "badge"}: the headline entry, shown as a highlight card."""
    card = (f"<div class='hero'>{_hero_flag(hero['flag'])}"
            f"<div class='who'><span class='badge'>{escape(hero.get('badge', '#1'))}</span>"
            f"<div class='country'>{escape(hero['country'])}</div></div>"
            f"<div><div class='value'>{escape(hero['value'])}</div><div class='unit'>{escape(hero['unit'])}</div></div></div>")
    body = (f"<h1>{title_html}</h1><p class='sub'>{escape(subtitle)}</p>{card}"
            f"<p class='swipe'>{escape(swipe)}</p>")
    return _page(kicker, body, source, page_no, total, arc=True)


def ranking(kicker, heading, count_line, rows, fmt, source, page_no, total, scale_max,
            highlight_first=True, world=None, note=None):
    """rows: [{"rank", "label", "value", "flag"}]. Bars always start at zero, so their lengths are honest.
    world: optional (label_html, value_text) shown in a card below the list."""
    items = ""
    for i, r in enumerate(rows):
        cls = "row first" if highlight_first and i == 0 else "row"
        width = max(0.0, min(100.0, 100 * r["value"] / scale_max))
        items += (f"<div class='{cls}'><span class='rank'>{r['rank']}</span>{_flag(r['flag'])}"
                  f"<div><div class='name'>{escape(r['label'])}</div>"
                  f"<div class='track'><div class='bar' style='width:{width:.1f}%'></div></div></div>"
                  f"<span class='val'>{escape(fmt(r['value']))}</span></div>")
    if world:
        items += f"<div class='card'><div class='label'>{world[0]}</div><div class='big'>{escape(world[1])}</div></div>"
    if note:
        items += f"<p class='note'>{escape(note)}</p>"
    head = f"<div class='head'><h2>{escape(heading)}</h2><p class='count'>{escape(count_line)}</p></div>"
    return _page(kicker, head + items, source, page_no, total)


def two_lists(kicker, groups, count_line, fmt, source, page_no, total, scale_max):
    """groups: [(heading, rows, highlight_first)], rows as in ranking(). Used after a map."""
    html = f"<div class='head'><h2 style='font-size:52px'>Highest and lowest</h2><p class='count'>{escape(count_line)}</p></div>"
    for heading, rows, first in groups:
        html += f"<p class='group'>{escape(heading)}</p>"
        for i, r in enumerate(rows):
            cls = "row first" if first and i == 0 else "row"
            width = max(0.0, min(100.0, 100 * r["value"] / scale_max))
            html += (f"<div class='{cls}'><span class='rank'>{r['rank']}</span>{_flag(r['flag'])}"
                     f"<div><div class='name'>{escape(r['label'])}</div>"
                     f"<div class='track'><div class='bar' style='width:{width:.1f}%'></div></div></div>"
                     f"<span class='val'>{escape(fmt(r['value']))}</span></div>")
    return _page(kicker, html, source, page_no, total)


def world_map(kicker, heading, count_line, colors, legend, source, page_no, total, note):
    """colors: {iso3: hex} for countries with data. legend: [(label, hex)]. Drawn in the browser with d3
    (Equal Earth projection, sizes stay true to area). Countries too small to see get a dot."""
    swatches = "".join(f"<span class='sw'><i style='background:{c}'></i>{escape(l)}</span>" for l, c in legend)
    swatches += f"<span class='sw'><i style='background:{NODATA}'></i>No data</span>"
    script = f"""<script src="vendor/d3.min.js"></script><script src="vendor/world.js"></script><script>
const COLORS = {json.dumps(colors)}, ALIAS = {{"KOS": "XKX"}};
const feats = WORLD.features.map(f => ({{...f, id: ALIAS[f.id] || f.id}}));
// Natural Earth rings are not wound the way d3 expects. A polygon wound backwards covers the rest of the globe,
// so check each polygon on its own and flip any that covers more than half the sphere.
const fix = poly => d3.geoArea({{type: "Polygon", coordinates: poly}}) > 2 * Math.PI ? poly.map(r => r.slice().reverse()) : poly;
for (const f of feats) {{
  const g = f.geometry;
  g.coordinates = g.type === "Polygon" ? fix(g.coordinates) : g.coordinates.map(fix);
}}
const W = 920, H = 470, svg = d3.select("#map").attr("viewBox", `0 0 ${{W}} ${{H}}`);
const proj = d3.geoEqualEarth().fitSize([W, H], {{type: "FeatureCollection", features: feats}});
const path = d3.geoPath(proj);
svg.append("path").attr("d", path({{type: "Sphere"}})).attr("fill", "{SURFACE}");
svg.selectAll(".c").data(feats).join("path").attr("d", path)
   .attr("fill", d => COLORS[d.id] || "{NODATA}").attr("stroke", "{NAVY}").attr("stroke-width", 0.5);
for (const f of feats) if (COLORS[f.id] && path.area(f) < 25) {{
  const [x, y] = path.centroid(f);
  svg.append("circle").attr("cx", x).attr("cy", y).attr("r", 6).attr("fill", COLORS[f.id]).attr("stroke", "{INK}").attr("stroke-width", 1.5);
}}
</script>"""
    body = (f"<div class='head'><h2>{escape(heading)}</h2><p class='count'>{escape(count_line)}</p></div>"
            f"<svg id='map' width='920' height='470'></svg><div class='legend'>{swatches}</div>"
            f"<p class='note'>{escape(note)}</p>{script}")
    return _page(kicker, body, source, page_no, total)


def us_map(kicker, heading, count_line, colors, legend, source, page_no, total, note):
    """colors: {2-digit state FIPS: hex}. US states from us-atlas, already in the Albers USA projection
    (Alaska and Hawaii inset). Small states get a dot so their colour can be seen."""
    swatches = "".join(f"<span class='sw'><i style='background:{c}'></i>{escape(l)}</span>" for l, c in legend)
    script = f"""<script src="vendor/d3.min.js"></script><script src="vendor/topojson-client.min.js"></script>
<script src="vendor/us.js"></script><script>
const COLORS = {json.dumps(colors)};
const states = topojson.feature(US, US.objects.states).features;
const W = 920, H = 580, svg = d3.select("#map").attr("viewBox", `0 0 ${{W}} ${{H}}`);
const path = d3.geoPath(d3.geoIdentity().fitSize([W, H], {{type: "FeatureCollection", features: states}}));
svg.selectAll("path").data(states).join("path").attr("d", path)
   .attr("fill", d => COLORS[d.id] || "{NODATA}").attr("stroke", "{NAVY}").attr("stroke-width", 1.2);
for (const f of states) if (COLORS[f.id] && path.area(f) < 120) {{
  const [x, y] = path.centroid(f);
  svg.append("circle").attr("cx", x).attr("cy", y).attr("r", 7).attr("fill", COLORS[f.id]).attr("stroke", "{INK}").attr("stroke-width", 1.5);
}}
</script>"""
    body = (f"<div class='head'><h2>{escape(heading)}</h2><p class='count'>{escape(count_line)}</p></div>"
            f"<svg id='map' width='920' height='580'></svg><div class='legend'>{swatches}</div>"
            f"<p class='note'>{escape(note)}</p>{script}")
    return _page(kicker, body, source, page_no, total)


def dumbbell(kicker, heading, count_line, rows, lo, hi, start_year, end_year, source, page_no, total):
    """rows: [{"label", "flag", "start", "end", "change_text"}]. Each row shows where a country was in
    start_year (hollow dot) and end_year (mint dot) on a shared axis from lo to hi."""
    pos = lambda v: max(0.0, min(100.0, 100 * (v - lo) / (hi - lo)))
    items = ""
    for r in rows:
        a, b = sorted((pos(r["start"]), pos(r["end"])))
        items += (f"<div class='drow'>{_flag(r['flag'])}<div class='dname'>{escape(r['label'])}</div>"
                  f"<div class='axis'><div class='span' style='left:{a:.1f}%;width:{b - a:.1f}%'></div>"
                  f"<i class='d0' style='left:{pos(r['start']):.1f}%'></i><i class='d1' style='left:{pos(r['end']):.1f}%'></i></div>"
                  f"<span class='dval'>{escape(r['change_text'])}</span></div>")
    key = (f"<div class='dkey'><span><i class='d0'></i>{start_year}</span><span><i class='d1'></i>{end_year}</span></div>")
    head = f"<div class='head'><h2>{escape(heading)}</h2><p class='count'>{escape(count_line)}</p>{key}</div>"
    return _page(kicker, head + items, source, page_no, total)


def world_line(kicker, heading, points, fmt, source, page_no, total, label, log=False):
    """points: [(year, value)] for the world. A line chart with the first and last values called out.
    log: plot on a log scale, with a labelled gridline at each power of ten so the scale is visible."""
    (y0, v0), (y1, v1) = points[0], points[-1]
    tf = (lambda v: math.log10(v)) if log else (lambda v: v)
    vals = [tf(v) for _, v in points]
    lo, hi = min(vals), max(vals)
    pad = (hi - lo) * 0.15 or abs(hi) * 0.1 or 1
    lo, hi = lo - pad, hi + pad
    W, H = 920, 440
    left = 90 if log else 20
    x = lambda yr: left + (W - left - 20) * (yr - y0) / max(y1 - y0, 1)
    y = lambda v: H - 30 - (H - 60) * (tf(v) - lo) / (hi - lo)
    grid = ""
    if log:
        powers = list(range(math.ceil(lo), math.floor(hi) + 1))
        step = max(1, math.ceil(len(powers) / 5))
        for p in powers[::step]:
            gy = H - 30 - (H - 60) * (p - lo) / (hi - lo)
            grid += (f"<line x1='{left}' x2='{W - 20}' y1='{gy:.1f}' y2='{gy:.1f}' stroke='{TRACK}' stroke-width='2'/>"
                     f"<text x='0' y='{gy + 8:.1f}' fill='{MUTED}' font-size='24'>10{str(p).translate(SUP)}</text>")
    line = " ".join(f"{'M' if i == 0 else 'L'}{x(yr):.1f},{y(v):.1f}" for i, (yr, v) in enumerate(points))
    area = line + f" L{x(y1):.1f},{H - 30} L{x(y0):.1f},{H - 30} Z"
    svg = (f"<svg width='{W}' height='{H}' viewBox='0 0 {W} {H}'>"
           f"<defs><linearGradient id='g' x1='0' y1='0' x2='0' y2='1'><stop offset='0' stop-color='{MINT}' stop-opacity='.35'/>"
           f"<stop offset='1' stop-color='{MINT}' stop-opacity='0'/></linearGradient></defs>"
           f"{grid}<line x1='{left}' x2='{W - 20}' y1='{H - 30}' y2='{H - 30}' stroke='{TRACK}' stroke-width='2'/>"
           f"<path d='{area}' fill='url(#g)'/><path d='{line}' fill='none' stroke='{MINT}' stroke-width='6' stroke-linejoin='round'/>"
           f"<circle cx='{x(y0):.1f}' cy='{y(v0):.1f}' r='10' fill='{NAVY}' stroke='{INK}' stroke-width='4'/>"
           f"<circle cx='{x(y1):.1f}' cy='{y(v1):.1f}' r='12' fill='{MINT}'/>"
           f"<text x='{left}' y='{H - 2}' fill='{MUTED}' font-size='24'>{y0}</text>"
           f"<text x='{W - 20}' y='{H - 2}' fill='{MUTED}' font-size='24' text-anchor='end'>{y1}</text></svg>")
    nums = (f"<div class='then-now'><div><span>{y0}</span><b>{escape(fmt(v0))}</b></div>"
            f"<div class='arrow'>→</div><div><span>{y1}</span><b class='hl'>{escape(fmt(v1))}</b></div></div>")
    body = f"<div class='head'><h2>{escape(heading)}</h2><p class='count'>{escape(label)}</p></div>{nums}{svg}"
    return _page(kicker, body, source, page_no, total)


def bars(kicker, heading, count_line, rows, fmt, source, page_no, total, scale_max, world=None, highlight=None):
    """Labelled horizontal bars without ranks: regions, income groups, a chosen set of countries.
    rows: [{"label", "value", "flag" (optional), "sub" (optional small text)}]. The row labelled `highlight`
    is highlighted, or the largest value if none is given."""
    top = max(r["value"] for r in rows)
    items = ""
    for r in rows:
        hit = r["label"] == highlight if highlight else r["value"] == top
        cls = ("brow first" if hit else "brow") + (" compact" if len(rows) > 7 else "")
        width = max(0.0, min(100.0, 100 * r["value"] / scale_max))
        flag = _flag(r["flag"]) if "flag" in r else ""
        sub = f"<span class='bsub'>{escape(r['sub'])}</span>" if r.get("sub") else ""
        items += (f"<div class='{cls}{' noflagrow' if 'flag' not in r else ''}'>{flag}"
                  f"<div><div class='name'>{escape(r['label'])}{sub}</div>"
                  f"<div class='track big'><div class='bar' style='width:{width:.1f}%'></div></div></div>"
                  f"<span class='val'>{escape(fmt(r['value']))}</span></div>")
    if world:
        items += f"<div class='card'><div class='label'>{world[0]}</div><div class='big'>{escape(world[1])}</div></div>"
    head = f"<div class='head'><h2>{escape(heading)}</h2><p class='count'>{escape(count_line)}</p></div>"
    return _page(kicker, head + items, source, page_no, total)


def histogram(kicker, heading, count_line, bins, fmt, source, page_no, total, marker=None, ends=None):
    """bins: [(lo, hi, count)] of equal width. marker: (value, label) drawn as a line, e.g. the world average.
    ends: ((country, value_text), (country, value_text)) for the lowest and highest country."""
    W, H, top_pad, base = 920, 560, 40, 500
    n = len(bins)
    bw = W / n
    peak = max(c for _, _, c in bins) or 1
    lo, hi = bins[0][0], bins[-1][1]
    parts = [f"<line x1='0' x2='{W}' y1='{base}' y2='{base}' stroke='{TRACK}' stroke-width='2'/>"]
    for i, (a, b, c) in enumerate(bins):
        h = (base - top_pad) * c / peak
        hit = marker is not None and a <= marker[0] < b or (marker is not None and i == n - 1 and marker[0] == b)
        parts.append(f"<rect x='{i * bw + 6:.1f}' y='{base - h:.1f}' width='{bw - 12:.1f}' height='{h:.1f}' rx='8' "
                     f"fill='{MINT if hit else INK}' fill-opacity='{1 if hit else .78}'/>")
        if c:
            parts.append(f"<text x='{i * bw + bw / 2:.1f}' y='{base - h - 12:.1f}' fill='{INK}' font-size='24' "
                         f"font-weight='700' text-anchor='middle'>{c}</text>")
    parts.append(f"<text x='0' y='{base + 40}' fill='{MUTED}' font-size='24'>{escape(fmt(lo))}</text>")
    parts.append(f"<text x='{W}' y='{base + 40}' fill='{MUTED}' font-size='24' text-anchor='end'>{escape(fmt(hi))}</text>")
    svg = f"<svg width='{W}' height='{base + 50}' viewBox='0 0 {W} {base + 50}'>{''.join(parts)}</svg>"
    key = ""
    if marker:
        key = f"<p class='note'><span style='color:{MINT}'>■</span> The bar containing the {escape(marker[1])}</p>"
    tail = ""
    if ends:
        (lc, lv), (hc, hv) = ends
        tail = (f"<div class='ends'><div><span>Lowest</span><b>{escape(lc)}</b> {escape(lv)}</div>"
                f"<div><span>Highest</span><b>{escape(hc)}</b> {escape(hv)}</div></div>")
    head = f"<div class='head'><h2>{escape(heading)}</h2><p class='count'>{escape(count_line)}</p></div>"
    return _page(kicker, head + svg + key + tail, source, page_no, total)


def chart_page(kicker, heading, count_line, chart_html, source, page_no, total, note=None):
    """A slide with a heading and any chart from charts.py (already drawn at the right size)."""
    body = (f"<div class='head'><h2>{escape(heading)}</h2><p class='count'>{escape(count_line)}</p></div>{chart_html}"
            + (f"<p class='note'>{escape(note)}</p>" if note else ""))
    return _page(kicker, body, source, page_no, total)


def behind(kicker, measure, measures, why, source, page_no, total):
    """"Behind the numbers": what the figure measures and why it differs between places."""
    body = (f"<div class='head'><h2>Behind the numbers</h2></div>"
            f"<div class='ctx'><span>What it measures</span><b>{escape(measure)}</b><p>{escape(measures)}</p></div>"
            f"<div class='ctx'><span>Why it varies</span><p>{escape(why)}</p></div>")
    return _page(kicker, body, source, page_no, total)


DOTS = re.compile(r"<span class='dots'>.*?</span></div></body>", re.S)


def renumber(pages):
    """Rewrites the page dots after slides are added or removed."""
    n = len(pages)
    out = []
    for i, html in enumerate(pages, 1):
        dots = "".join(f"<span class='{'on' if j == i else ''}'></span>" for j in range(1, n + 1))
        out.append(DOTS.sub(f"<span class='dots'>{dots}</span></div></body>", html))
    return out


def outro(kicker, line_html, source, page_no, total):
    body = (f"<h1 style='font-size:88px'>{line_html}</h1>"
            "<p class='sub'>Tell us in the comments.</p>"
            f"<div class='follow'>{_logo(96)}<div>Follow <span class='hl'>{HANDLE}</span><br>"
            "<span style='color:#8A9BB0'>New data, every day.</span></div></div>")
    return _page(kicker, body, source, page_no, total, arc=True)
