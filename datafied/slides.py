"""Carousel slide templates in the Datafied brand. Each function returns a full HTML page.
Pages are rendered from brand/, so asset paths (fonts/, flags/) are relative to it."""

from html import escape

NAVY, SURFACE, INK, MINT, MUTED, TRACK = "#0B1B2B", "#12283D", "#EAF2F8", "#2EE6A6", "#8A9BB0", "rgba(234,242,248,.08)"
HANDLE = "@thedatafied"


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
.follow {{ margin-top: 56px; display: flex; align-items: center; gap: 28px; background: {SURFACE};
           border-radius: 28px; padding: 32px 36px; font-size: 30px; line-height: 1.35; }}
"""


def _flag(path, cls="flag"):
    return f"<img class='{cls}' src='{escape(path)}'>" if path else "<div class='noflag'></div>"


def _page(kicker, body, source, page_no, total, arc=False):
    dots = "".join(f"<span class='{'on' if i == page_no else ''}'></span>" for i in range(1, total + 1))
    return (f"<!doctype html><html><head><meta charset='utf-8'><style>{CSS}</style></head><body>"
            + (ARC if arc else "")
            + f"<div class='top'><span class='pill'>{escape(kicker)}</span>{_logo(66)}</div>"
            f"<div class='main'>{body}</div>"
            f"<div class='foot'><span>Source: {escape(source)}</span><span class='dots'>{dots}</span></div>"
            "</body></html>")


def cover(kicker, title_html, subtitle, hero, source, page_no, total):
    """hero: {"country", "flag", "value", "unit"}: the #1 entry, shown as a highlight card."""
    card = (f"<div class='hero'>{_flag(hero['flag'])}"
            f"<div class='who'><span class='badge'>#1</span><div class='country'>{escape(hero['country'])}</div></div>"
            f"<div><div class='value'>{escape(hero['value'])}</div><div class='unit'>{escape(hero['unit'])}</div></div></div>")
    body = (f"<h1>{title_html}</h1><p class='sub'>{escape(subtitle)}</p>{card}"
            f"<p class='swipe'>Swipe for the full ranking →</p>")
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


def outro(kicker, line_html, source, page_no, total):
    body = (f"<h1 style='font-size:88px'>{line_html}</h1>"
            "<p class='sub'>Tell us in the comments.</p>"
            f"<div class='follow'>{_logo(96)}<div>Follow <span class='hl'>{HANDLE}</span><br>"
            "<span style='color:#8A9BB0'>A new ranking every morning and evening.</span></div></div>")
    return _page(kicker, body, source, page_no, total, arc=True)
