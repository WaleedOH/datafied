"""Chart drawings shared by carousel slides and animated Reels: race lines, record steps, heatmaps, scatter
plots and donuts. Each returns an SVG string. With t0=None the chart is static (carousel). With a start time it
carries data-in / data-anim / data-sfx attributes that motion.py's render(t) animates and soundtrack.py times
its effects to. Values are drawn from numbers; every printed label is a string formatted by the caller.
"""

import math
from html import escape

from .slides import INK, MINT, MUTED, NAVY, SURFACE, TRACK

# Distinct series colours on the navy background, mint first (the highlighted series)
PALETTE = [MINT, "#5AA9FF", "#FFB454", "#FF6B8B", "#B48CFF", "#8A9BB0"]
GRID = "rgba(234,242,248,.10)"


def _a(t, anim="up", dur=0.5, sfx=None):
    """Animation attributes, or nothing for a static chart."""
    if t is None:
        return ""
    out = f" data-in='{t:.2f}' data-dur='{dur:.2f}' data-anim='{anim}'"
    return out + (f" data-sfx='{sfx}'" if sfx else "")


def _ticks(lo, hi, n=4):
    span = hi - lo or 1
    step = 10 ** math.floor(math.log10(span / n))
    for m in (1, 2, 2.5, 5, 10):
        if span / (step * m) <= n:
            step *= m
            break
    start = math.ceil(lo / step) * step
    out, v = [], start
    while v <= hi + 1e-9:
        out.append(round(v, 10))
        v += step
    return out


def _year_label(x):
    return str(int(x))


def _year_ticks(x0, x1):
    """Year labels: the start of the axis (labelled with its year), then whole years, at most five labels."""
    years = [y for y in range(math.ceil(x0), int(x1) + 1) if y - x0 >= 0.45]
    step = max(1, math.ceil(len(years) / 4))
    return [x0] + years[::step]


def race(series, w, h, fmt, t0=None, dur=4.5, x_fmt=_year_label):
    """series: [{"name", "points": [(x, y)], "color"}], first series highlighted. Lines draw together left to
    right; each ends in a dot with its name and last value."""
    xs = [x for s in series for x, _ in s["points"]]
    ys = [y for s in series for _, y in s["points"]]
    x0, x1 = min(xs), max(xs)
    lo, hi = min(ys), max(ys)
    pad = (hi - lo) * 0.08 or 1
    lo, hi = lo - pad, hi + pad
    L, R, T, B = 70, 210, 20, 50  # room on the right for end labels
    X = lambda x: L + (w - L - R) * (x - x0) / ((x1 - x0) or 1)
    Y = lambda y: T + (h - T - B) * (1 - (y - lo) / (hi - lo))
    out = [f"<svg width='{w}' height='{h}' viewBox='0 0 {w} {h}'>"]
    for v in _ticks(lo, hi):
        out.append(f"<line x1='{L}' x2='{w - R + 10}' y1='{Y(v):.1f}' y2='{Y(v):.1f}' stroke='{GRID}' stroke-width='2'/>"
                   f"<text x='{L - 12}' y='{Y(v) + 8:.1f}' fill='{MUTED}' font-size='24' text-anchor='end'>{v:g}</text>")
    for x in _year_ticks(x0, x1):
        out.append(f"<text x='{X(x):.1f}' y='{h - 12}' fill='{MUTED}' font-size='24' text-anchor='middle'>{escape(x_fmt(x))}</text>")
    ends = []
    for i, s in enumerate(series):
        col = s.get("color") or PALETTE[i % len(PALETTE)]
        pts = s["points"]
        d = " ".join(f"{'M' if j == 0 else 'L'}{X(x):.1f},{Y(y):.1f}" for j, (x, y) in enumerate(pts))
        width = 7 if i == 0 else 5
        anim = _a(t0, "drawpath", dur, "riser:%.1f" % dur if i == 0 else None)
        out.append(f"<path d='{d}' fill='none' stroke='{col}' stroke-width='{width}' stroke-linejoin='round' "
                   f"stroke-linecap='round'{anim}/>")
        ex, ey = X(pts[-1][0]), Y(pts[-1][1])
        ends.append([ey, ex, col, s["name"], fmt(pts[-1][1]), i])
    # end labels, nudged apart so they never overlap
    ends.sort()
    for k in range(1, len(ends)):
        if ends[k][0] - ends[k - 1][0] < 58:
            ends[k][0] = ends[k - 1][0] + 58
    for ey_label, ex, col, name, val, i in ends:
        ey = Y(series[i]["points"][-1][1])
        at = None if t0 is None else t0 + dur
        out.append(f"<g{_a(at, 'pop', 0.4, 'tick' if i else 'chime')}><circle cx='{ex:.1f}' cy='{ey:.1f}' r='10' fill='{col}' "
                   f"stroke='{NAVY}' stroke-width='4'/>"
                   f"<text x='{ex + 18:.1f}' y='{ey_label - 4:.1f}' fill='{col}' font-size='26' font-weight='800'>{escape(val)}</text>"
                   f"<text x='{ex + 18:.1f}' y='{ey_label + 24:.1f}' fill='{INK}' font-size='22'>{escape(name)}</text></g>")
    out.append("</svg>")
    return "".join(out)


def records(points, records_, w, h, fmt, t0=None, dur=5.0, log=False, x_fmt=_year_label):
    """points: [(x, y)] every model (grey dots). records_: [(x, y, label)] each new best, drawn as a rising step
    line with the latest few labelled."""
    tf = (lambda v: math.log10(v)) if log else (lambda v: v)
    xs = [x for x, _ in points] + [x for x, _, _ in records_]
    ys = [tf(y) for _, y in points] + [tf(y) for _, y, _ in records_]
    x0, x1 = min(xs), max(xs)
    lo, hi = min(ys), max(ys)
    pad = (hi - lo) * 0.08 or 1
    lo, hi = lo - pad, hi + pad * 2
    L, R, T, B = 70, 40, 20, 50
    X = lambda x: L + (w - L - R) * (x - x0) / ((x1 - x0) or 1)
    Y = lambda y: T + (h - T - B) * (1 - (tf(y) - lo) / (hi - lo))
    out = [f"<svg width='{w}' height='{h}' viewBox='0 0 {w} {h}'>"]
    ticks = list(range(math.ceil(lo), math.floor(hi) + 1)) if log else _ticks(lo, hi)
    for v in ticks:
        yy = T + (h - T - B) * (1 - (v - lo) / (hi - lo))
        label = fmt(10 ** v) if log else f"{v:g}"
        out.append(f"<line x1='{L}' x2='{w - R}' y1='{yy:.1f}' y2='{yy:.1f}' stroke='{GRID}' stroke-width='2'/>"
                   f"<text x='{L - 12}' y='{yy + 8:.1f}' fill='{MUTED}' font-size='24' text-anchor='end'>{label}</text>")
    for x in _year_ticks(x0, x1):
        out.append(f"<text x='{X(x):.1f}' y='{h - 12}' fill='{MUTED}' font-size='24' text-anchor='middle'>{escape(x_fmt(x))}</text>")
    for i, (x, y) in enumerate(sorted(points)):
        at = None if t0 is None else t0 + dur * (x - x0) / ((x1 - x0) or 1)
        out.append(f"<circle cx='{X(x):.1f}' cy='{Y(y):.1f}' r='6' fill='{INK}' fill-opacity='.28'{_a(at, 'pop', 0.3)}/>")
    rs = sorted(records_)
    d = f"M{X(rs[0][0]):.1f},{Y(rs[0][1]):.1f}"
    for (xa, ya, _), (xb, yb, _) in zip(rs, rs[1:]):
        d += f" L{X(xb):.1f},{Y(ya):.1f} L{X(xb):.1f},{Y(yb):.1f}"
    d += f" L{X(x1):.1f},{Y(rs[-1][1]):.1f}"
    out.append(f"<path d='{d}' fill='none' stroke='{MINT}' stroke-width='6' stroke-linejoin='round'{_a(t0, 'drawpath', dur, 'riser:%.1f' % dur)}/>")
    labelled = [rs[0], rs[-1]] if len(rs) > 1 else rs
    for j, (x, y, label) in enumerate(rs):
        at = None if t0 is None else t0 + dur * (x - x0) / ((x1 - x0) or 1)
        last = (x, y, label) == rs[-1]
        out.append(f"<circle cx='{X(x):.1f}' cy='{Y(y):.1f}' r='{12 if last else 8}' fill='{MINT}' stroke='{NAVY}' "
                   f"stroke-width='4'{_a(at, 'pop', 0.35, 'impact' if last else 'tick')}/>")
        if (x, y, label) in labelled:
            anchor = "end" if X(x) > w * 0.6 else "start"
            dx = -16 if anchor == "end" else 16
            out.append(f"<text x='{X(x) + dx:.1f}' y='{Y(y) - 18:.1f}' fill='{INK if not last else MINT}' font-size='24' "
                       f"font-weight='700' text-anchor='{anchor}'{_a(at, 'up', 0.4)}>{escape(label)}</text>")
    out.append("</svg>")
    return "".join(out)


def heatmap(rows, cols, cells, texts, w, t0=None):
    """rows: model names; cols: short benchmark names; cells[r][c]: 0..1 shade (or None); texts[r][c]: label.
    The best value in each column gets a ring. Cells appear column by column."""
    name_w, right = 330, 50
    cw = (w - name_w - right) / len(cols)
    ch = 92
    head = 120
    h = head + ch * len(rows) + 10
    out = [f"<svg width='{w}' height='{h}' viewBox='0 0 {w} {h}'>"]
    for c, name in enumerate(cols):
        cx = name_w + c * cw + cw / 2
        # the rotation sits on a group, so the animation (which sets a CSS transform) cannot override it
        out.append(f"<g transform='translate({cx:.1f},{head - 16}) rotate(-35)'><text fill='{MUTED}' font-size='24' "
                   f"font-weight='600'{_a(None if t0 is None else t0, 'up', 0.4)}>{escape(name)}</text></g>")
    for r, name in enumerate(rows):
        y = head + r * ch
        out.append(f"<text x='0' y='{y + ch / 2 + 9:.1f}' fill='{INK}' font-size='{24 if len(name) > 18 else 28}' font-weight='650'"
                   f"{_a(None if t0 is None else t0 + 0.1 * r, 'left', 0.4)}>{escape(name)}</text>")
    for c in range(len(cols)):
        col_vals = [cells[r][c] for r in range(len(rows)) if cells[r][c] is not None]
        best = max(col_vals) if col_vals else None
        for r in range(len(rows)):
            x, y = name_w + c * cw + 4, head + r * ch + 4
            v = cells[r][c]
            at = None if t0 is None else t0 + 0.6 + 0.45 * c + 0.05 * r
            if v is None:
                out.append(f"<rect x='{x:.1f}' y='{y:.1f}' width='{cw - 8:.1f}' height='{ch - 8}' rx='12' fill='{SURFACE}'"
                           f"{_a(at, 'pop', 0.35)}/>"
                           f"<text x='{x + (cw - 8) / 2:.1f}' y='{y + ch / 2 + 4:.1f}' fill='{MUTED}' font-size='24' "
                           f"text-anchor='middle'{_a(at, 'up', 0.35)}>n/a</text>")
                continue
            op = 0.18 + 0.82 * v
            hit = best is not None and v == best
            out.append(f"<rect x='{x:.1f}' y='{y:.1f}' width='{cw - 8:.1f}' height='{ch - 8}' rx='12' fill='{MINT}' "
                       f"fill-opacity='{op:.2f}'" + (f" stroke='{INK}' stroke-width='4'" if hit else "")
                       + f"{_a(at, 'pop', 0.35, 'tick' if r == 0 else None)}/>"
                       f"<text x='{x + (cw - 8) / 2:.1f}' y='{y + ch / 2 + 9:.1f}' fill='{NAVY if op > 0.55 else INK}' "
                       f"font-size='27' font-weight='800' text-anchor='middle'{_a(at, 'up', 0.35)}>{escape(texts[r][c])}</text>")
    out.append("</svg>")
    return "".join(out), h


def scatter(points, groups, w, h, fmt_y, t0=None, dur=4.0, x_fmt=_year_label, labels=()):
    """points: [(x, y, group)] appearing in x order; groups: {name: colour} (legend drawn by the caller);
    labels: [(x, y, text)] called out at the end."""
    xs = [p[0] for p in points]
    ys = [p[1] for p in points]
    x0, x1 = min(xs), max(xs)
    lo, hi = min(ys), max(ys)
    pad = (hi - lo) * 0.06 or 1
    lo, hi = lo - pad, hi + pad
    L, R, T, B = 70, 30, 20, 50
    X = lambda x: L + (w - L - R) * (x - x0) / ((x1 - x0) or 1)
    Y = lambda y: T + (h - T - B) * (1 - (y - lo) / (hi - lo))
    out = [f"<svg width='{w}' height='{h}' viewBox='0 0 {w} {h}'>"]
    for v in _ticks(lo, hi):
        out.append(f"<line x1='{L}' x2='{w - R}' y1='{Y(v):.1f}' y2='{Y(v):.1f}' stroke='{GRID}' stroke-width='2'/>"
                   f"<text x='{L - 12}' y='{Y(v) + 8:.1f}' fill='{MUTED}' font-size='24' text-anchor='end'>{v:g}</text>")
    for x in _year_ticks(x0, x1):
        out.append(f"<text x='{X(x):.1f}' y='{h - 12}' fill='{MUTED}' font-size='24' text-anchor='middle'>{escape(x_fmt(x))}</text>")
    for x, y, g in sorted(points):
        at = None if t0 is None else t0 + dur * (x - x0) / ((x1 - x0) or 1)
        out.append(f"<circle cx='{X(x):.1f}' cy='{Y(y):.1f}' r='9' fill='{groups[g]}' fill-opacity='.85' stroke='{NAVY}' "
                   f"stroke-width='2'{_a(at, 'pop', 0.3)}/>")
    for k, (x, y, text) in enumerate(labels):
        at = None if t0 is None else t0 + dur + 0.3 + 0.3 * k
        anchor = "end" if X(x) > w * 0.6 else "start"
        dx = -18 if anchor == "end" else 18
        out.append(f"<g{_a(at, 'pop', 0.4, 'chime' if k == 0 else 'tick')}><circle cx='{X(x):.1f}' cy='{Y(y):.1f}' r='15' fill='none' "
                   f"stroke='{INK}' stroke-width='4'/><text x='{X(x) + dx:.1f}' y='{Y(y) + (-24 if k == 0 else 44):.1f}' fill='{INK}' "
                   f"font-size='25' font-weight='750' text-anchor='{anchor}'>{escape(text)}</text></g>")
    out.append("</svg>")
    return "".join(out)


def donut(slices, size, center_big, center_small, t0=None, dur=2.4):
    """slices: [(label, value, colour)], largest first. The ring sweeps round; each slice is labelled in the
    legend drawn by the caller."""
    total = sum(v for _, v, _ in slices) or 1
    r, sw = size * 0.36, size * 0.16
    c = size / 2
    circ = 2 * math.pi * r
    out = [f"<svg width='{size}' height='{size}' viewBox='0 0 {size} {size}'>",
           f"<circle cx='{c}' cy='{c}' r='{r:.1f}' fill='none' stroke='{TRACK}' stroke-width='{sw:.1f}'/>"]
    out.append(f"<g transform='rotate(-90 {c} {c})'>")  # rings start at 12 o'clock (the group itself is not animated)
    start = 0.0
    for i, (label, v, col) in enumerate(slices):
        frac = v / total
        at = None if t0 is None else t0 + dur * start
        out.append(f"<circle cx='{c}' cy='{c}' r='{r:.1f}' fill='none' stroke='{col}' stroke-width='{sw:.1f}' "
                   f"stroke-dasharray='{circ * frac - 4:.1f} {circ:.1f}' stroke-dashoffset='{-circ * start:.1f}'"
                   f"{_a(at, 'sweep', max(0.25, dur * frac), 'tick')}/>")
        start += frac
    out.append("</g>")
    at = None if t0 is None else t0 + dur * 0.4
    out.append(f"<text x='{c}' y='{c + 10:.1f}' fill='{MINT}' font-size='{size * 0.15:.0f}' font-weight='850' "
               f"text-anchor='middle'{_a(at, 'pop', 0.5, 'impact')}>{escape(center_big)}</text>"
               f"<text x='{c}' y='{c + size * 0.11:.1f}' fill='{MUTED}' font-size='{size * 0.05:.0f}' "
               f"text-anchor='middle'{_a(at, 'up', 0.5)}>{escape(center_small)}</text></svg>")
    return "".join(out)


def legend(items, t0=None):
    """items: [(label, colour)] as an HTML row."""
    return "<div class='legend'>" + "".join(
        f"<span class='sw'{_a(None if t0 is None else t0 + 0.1 * i, 'up', 0.35)}><i style='background:{col}'></i>{escape(l)}</span>"
        for i, (l, col) in enumerate(items)) + "</div>"
