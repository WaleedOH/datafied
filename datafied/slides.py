"""Carousel slide templates in the Datafied brand. Each function returns a full HTML page."""

from html import escape

NAVY, INK, MINT, MUTED = "#0B1B2B", "#EAF2F8", "#2EE6A6", "#8A9BB0"
HANDLE = "@thedatafied"

LOGO = f"""<svg viewBox="340 250 400 620" width="44" height="68">
  <circle cx="540" cy="630" r="140" fill="none" stroke="{INK}" stroke-width="80"/>
  <path d="M400 630 A140 140 0 0 1 540 490" fill="none" stroke="{MINT}" stroke-width="80"/>
  <rect x="640" y="270" width="80" height="580" rx="40" fill="{INK}"/>
</svg>"""

CSS = f"""
@font-face {{ font-family: Inter; src: url('fonts/Inter.ttf'); font-weight: 100 900; }}
* {{ box-sizing: border-box; margin: 0; }}
html, body {{ width: 1080px; height: 1350px; overflow: hidden; }}
body {{ background: {NAVY}; color: {INK}; font-family: Inter, sans-serif;
        padding: 80px 84px; display: flex; flex-direction: column; }}
.top {{ display: flex; justify-content: space-between; align-items: center; }}
.kicker {{ color: {MINT}; font-size: 30px; font-weight: 700; letter-spacing: 3px; text-transform: uppercase; }}
.main {{ flex: 1; display: flex; flex-direction: column; justify-content: center; }}
.foot {{ display: flex; justify-content: space-between; color: {MUTED}; font-size: 24px; }}
h1 {{ font-size: 104px; line-height: 1.05; font-weight: 800; letter-spacing: -3px; }}
h2 {{ font-size: 56px; line-height: 1.1; font-weight: 800; letter-spacing: -1px; margin-bottom: 48px; }}
.sub {{ color: {MUTED}; font-size: 38px; margin-top: 36px; line-height: 1.3; }}
.hl {{ color: {MINT}; }}
.swipe {{ color: {INK}; font-size: 32px; font-weight: 600; margin-top: 72px; }}
.row {{ display: grid; grid-template-columns: 64px 1fr 220px; align-items: center; gap: 20px; margin: 14px 0; }}
.rank {{ color: {MUTED}; font-size: 34px; font-weight: 700; }}
.name {{ font-size: 34px; font-weight: 600; margin-bottom: 10px; }}
.bar {{ height: 16px; border-radius: 8px; background: {INK}; opacity: .85; }}
.val {{ font-size: 40px; font-weight: 800; text-align: right; }}
.row.first .bar {{ background: {MINT}; opacity: 1; }}
.row.first .val, .row.first .rank {{ color: {MINT}; }}
.note {{ color: {MUTED}; font-size: 28px; margin-top: 36px; }}
"""


def _page(kicker, body, source, page_no, total):
    foot = f'<div class="foot"><span>Source: {escape(source)}</span><span>{page_no}/{total}</span></div>'
    return (f"<!doctype html><html><head><meta charset='utf-8'><style>{CSS}</style></head>"
            f"<body><div class='top'><span class='kicker'>{escape(kicker)}</span>{LOGO}</div>"
            f"<div class='main'>{body}</div>{foot}</body></html>")


def cover(kicker, title_html, subtitle, source, page_no, total):
    body = f"<h1>{title_html}</h1><p class='sub'>{escape(subtitle)}</p><p class='swipe'>Swipe to see the list →</p>"
    return _page(kicker, body, source, page_no, total)


def ranking(kicker, heading, rows, fmt, source, page_no, total, scale_max, note=None, highlight_first=True):
    """rows: [{"rank", "label", "value"}]. Bars always start at zero, so their lengths are honest."""
    items = ""
    for i, r in enumerate(rows):
        cls = "row first" if highlight_first and i == 0 else "row"
        width = max(0.0, 100 * r["value"] / scale_max)
        items += (f"<div class='{cls}'><span class='rank'>{r['rank']}</span>"
                  f"<div><div class='name'>{escape(r['label'])}</div><div class='bar' style='width:{width:.1f}%'></div></div>"
                  f"<span class='val'>{escape(fmt(r['value']))}</span></div>")
    if note:
        items += f"<p class='note'>{escape(note)}</p>"
    return _page(kicker, f"<h2>{escape(heading)}</h2>{items}", source, page_no, total)


def outro(kicker, line_html, source, page_no, total):
    body = (f"<h1 style='font-size:84px'>{line_html}</h1>"
            f"<p class='sub'>New data every day.<br>Follow <span class='hl'>{HANDLE}</span> so you don't miss it.</p>")
    return _page(kicker, body, source, page_no, total)
