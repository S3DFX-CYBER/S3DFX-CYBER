#!/usr/bin/env python3
"""Render the S3DFX-CYBER profile cards as self-contained animated SVGs.

THEME ROTATION — two layers, one crossfade
Each card contains the whole design twice: a dark layer and a light layer,
stacked. Only their opacity animates, on a 60s loop — 24s dark, 6s crossfade,
24s light, 6s crossfade back.

Why layers instead of animating the palette per element: an element-by-element
colour animation can drift out of phase in a browser, and a card that is half
switched is unreadable (dark text on a dark surface). Two complete layers cannot
do that — any single frame is a blend of two readable cards. It also makes the
transition genuinely smooth rather than a 60ms cut.

Every element appears once per layer with identical geometry; only colour values
differ, which build_cards asserts before writing.

Motion (rise / fade / pop / spin / caret / breathe) is CSS keyframes, so it plays
on GitHub without JavaScript. Everything stops under prefers-reduced-motion, and
the static attributes are the dark layer, so a frozen card is still correct.

Run from the repo root:  pip install fonttools pillow  &&  python scripts/build_cards.py
Refresh the graph first with:  python scripts/fetch_contributions.py
"""
import base64, json, os, re, sys, tempfile
from fontTools.ttLib import TTFont
from PIL import ImageFont

BASE = os.path.dirname(os.path.abspath(__file__))
OUT = os.environ.get("CARDS_OUT") or os.path.join(BASE, "..", "cards")
FONT_DIR = os.environ.get("FONTS_DIR") or os.path.join(BASE, "..", "fonts")
ASSETS = os.environ.get("ASSETS_DIR") or os.path.join(BASE, "..", "assets")
DATA = os.environ.get("DATA_DIR") or os.path.join(BASE, "..", "data")
os.makedirs(OUT, exist_ok=True)

CYCLE = 60          # seconds for a full dark -> light -> dark rotation
HOLD = 48.5         # % the dark layer holds before it starts to fade
MID = 51            # % the light layer is fully in  (fade = 1.5s, was 6s)
BACK = 97.5         # % the light layer starts to fade back
EASE = "cubic-bezier(.62,0,.38,1)"   # shared easing keeps the two layers summing to 1

# ---------------------------------------------------------------- palettes
PAL = {
    "dark": {
        "canvas": "#0B0710", "surface": "#130E19", "chip": "#1A1322",
        "border": "#2A2035", "ink": "#F9F6FA", "muted": "#A99FB4",
        "accent": "#FF2D78", "accent2": "#A855F7", "alt": "#FFFFFF",
        "faint": "#3F3450", "link": "#7E7290", "ring": "#5E4F70",
        "heat": ["#2A1220", "#7A1540", "#D81B60", "#FF2D78", "#A855F7"],
        "glow": "#FF2D78", "glow_op": 0.20, "glow_op2": 0.04,
    },
    "light": {
        "canvas": "#FDF9FC", "surface": "#FFFFFF", "chip": "#FAF2F7",
        "border": "#EADCE6", "ink": "#150F1A", "muted": "#6B6076",
        "accent": "#D1005A", "accent2": "#6D28D9", "alt": "#150F1A",
        "faint": "#D5C8DD", "link": "#8B7F96", "ring": "#D8C9E0",
        "heat": ["#F8E9F0", "#FBC3DA", "#F98AB4", "#EE2E7C", "#7C3AED"],
        "glow": "#FF2D78", "glow_op": 0.13, "glow_op2": 0.03,
    },
}

def _lum(hexs):
    c = [int(hexs[i:i+2], 16) / 255 for i in (1, 3, 5)]
    c = [x / 12.92 if x <= 0.03928 else ((x + 0.055) / 1.055) ** 2.4 for x in c]
    return 0.2126 * c[0] + 0.7152 * c[1] + 0.0722 * c[2]

def contrast(a, b):
    la, lb = _lum(a), _lum(b)
    return (max(la, lb) + 0.05) / (min(la, lb) + 0.05)

# ---------------------------------------------------------------- the CVEs
# One list, so the hero chips, the DISCLOSED card and the alt text never drift.
CVES = ["CVE-2026-40316", "CVE-2026-159082"]
CVE_LINE = " · ".join(CVES)

MOTION = f"""
@keyframes d-swap{{0%,{HOLD}%{{opacity:1;animation-timing-function:{EASE}}}{MID}%,{BACK}%{{opacity:0;animation-timing-function:{EASE}}}100%{{opacity:1}}}}
@keyframes l-swap{{0%,{HOLD}%{{opacity:0;animation-timing-function:{EASE}}}{MID}%,{BACK}%{{opacity:1;animation-timing-function:{EASE}}}100%{{opacity:0}}}}
.lay-d{{animation:d-swap {CYCLE}s linear infinite}}
.lay-l{{animation:l-swap {CYCLE}s linear infinite}}
@keyframes rise{{from{{opacity:0;transform:translateY(9px)}}to{{opacity:1;transform:translateY(0)}}}}
@keyframes fade{{from{{opacity:0}}to{{opacity:1}}}}
@keyframes pop{{0%{{opacity:0;transform:scale(.35)}}70%{{transform:scale(1.06)}}100%{{opacity:1;transform:scale(1)}}}}
@keyframes spin{{to{{transform:rotate(360deg)}}}}
@keyframes blink{{0%,45%{{opacity:1}}55%,100%{{opacity:0}}}}
@keyframes breathe{{0%,100%{{opacity:.45}}50%{{opacity:.95}}}}
.r{{animation:rise .75s cubic-bezier(.22,.7,.3,1) both}}
.f{{animation:fade .9s ease-out both}}
.p{{animation:pop .5s cubic-bezier(.22,.7,.3,1) both}}
.spin{{animation:spin 44s linear infinite;transform-origin:730px 168px}}
.caret{{animation:blink 1.15s steps(1,end) infinite}}
.breathe{{animation:breathe 5.5s ease-in-out infinite}}
@media (prefers-reduced-motion:reduce){{*{{animation:none!important}}}}
"""

# ---------------------------------------------------------------- fonts
WOFFS = {"geist400": "geist-400.woff", "geist600": "geist-600.woff",
         "mono400": "geistmono-400.woff", "serif400": "serif-400.woff",
         "serifit": "serif-italic.woff"}
FONTS = {}
for k, fn in WOFFS.items():
    ttf = os.path.join(tempfile.gettempdir(), f"cardfont-{k}.ttf")   # scratch, not a source file
    f = TTFont(os.path.join(FONT_DIR, fn))
    fam, sub = f["name"].getDebugName(1), f["name"].getDebugName(2)
    f.flavor = None
    f.save(ttf)
    b64 = base64.b64encode(open(os.path.join(FONT_DIR, fn), "rb").read()).decode()
    FONTS[k] = (ttf, fam, sub, b64)

_mc = {}
def measure(key, size, text, tracking=0.0):
    ck = (key, size, text)
    if ck not in _mc:
        _mc[ck] = ImageFont.truetype(FONTS[key][0], size).getlength(text)
    return _mc[ck] + tracking * max(0, len(text) - 1)

ISSUES = []
def fit(text, key, size, maxw, tracking=0.0, where=""):
    w = measure(key, size, text, tracking)
    if w > maxw + 0.5:
        ISSUES.append(f"OVERFLOW {where}: '{text}' {w:.1f} > {maxw:.1f}")
    return w

def esc(s):
    return (s.replace("&", "&amp;").replace("<", "&lt;").replace(">", "&gt;")
             .replace('"', "&quot;"))

def wrap(text, key, size, maxw):
    words, lines, cur = text.split(), [], ""
    for wd in words:
        t = (cur + " " + wd).strip()
        if measure(key, size, t) <= maxw or not cur:
            cur = t
        else:
            lines.append(cur); cur = wd
    if cur: lines.append(cur)
    return lines

def font_face(key):
    _, fam, sub, b64 = FONTS[key]
    style = "italic" if "italic" in sub.lower() else "normal"
    weight = "600" if "600" in sub else "400"
    return (f"@font-face{{font-family:'{fam}';font-style:{style};font-weight:{weight};"
            f"src:url(data:font/woff;base64,{b64}) format('woff');}}")

def svg_open(w, h, keys, title):
    faces = "".join(font_face(k) for k in dict.fromkeys(keys))
    return (f'<svg xmlns="http://www.w3.org/2000/svg" '
            f'xmlns:xlink="http://www.w3.org/1999/xlink" '
            f'width="{w:g}" height="{h:g}" viewBox="0 0 {w:g} {h:g}" '
            f'role="img" aria-label="{esc(title)}">'
            f"<title>{esc(title)}</title><style>{faces}{MOTION}</style>")

def wrap_motion(inner, motion=None, delay=None, extra=""):
    if not motion:
        return inner
    d = f"animation-delay:{delay}s;" if delay is not None else ""
    return f'<g class="{motion}" style="{d}{extra}">{inner}</g>'

def txt(x, y, s, key, size, fill, tracking=0.0, weight=None, anchor=None,
        motion=None, delay=None, opacity=None):
    _, fam, sub, _ = FONTS[key]
    w = weight or ("600" if "600" in sub else "400")
    st = "italic" if "italic" in sub.lower() else "normal"
    a = f' text-anchor="{anchor}"' if anchor else ""
    ls = f' letter-spacing="{tracking}"' if tracking else ""
    op = f' opacity="{opacity}"' if opacity is not None else ""
    el = (f'<text x="{x:g}" y="{y:g}" font-family="{fam}" font-size="{size:g}" '
          f'font-weight="{w}" font-style="{st}" fill="{fill}"{ls}{a}{op}>{esc(s)}</text>')
    return wrap_motion(el, motion, delay)

def rect(x, y, w, h, fill, rx=None, fill_opacity=None, stroke=None, stroke_width=None,
         motion=None, delay=None, extra_style=""):
    r = f' rx="{rx:g}"' if rx is not None else ""
    fo = f' fill-opacity="{fill_opacity}"' if fill_opacity is not None else ""
    st = f' stroke="{stroke}" stroke-width="{stroke_width:g}"' if stroke else ""
    el = (f'<rect x="{x:g}" y="{y:g}" width="{w:g}" height="{h:g}"{r} '
          f'fill="{fill}"{fo}{st}/>')
    return wrap_motion(el, motion, delay, extra_style)

def dot(x, y, r, fill, opacity=None, motion=None, delay=None):
    op = f' opacity="{opacity}"' if opacity is not None else ""
    return wrap_motion(f'<circle cx="{x:g}" cy="{y:g}" r="{r:g}" fill="{fill}"{op}/>',
                       motion, delay)

def star(cx, cy, r, fill):
    import math
    pts = []
    for i in range(10):
        ang = math.radians(-90 + i * 36)
        rad = r if i % 2 == 0 else r * 0.42
        pts.append(f"{cx + rad*math.cos(ang):.1f},{cy + rad*math.sin(ang):.1f}")
    return f'<polygon points="{" ".join(pts)}" fill="{fill}"/>'

def arc(cx, cy, r, a1, a2, stroke, width, op=1.0):
    import math
    x1, y1 = cx + r*math.cos(math.radians(a1)), cy + r*math.sin(math.radians(a1))
    x2, y2 = cx + r*math.cos(math.radians(a2)), cy + r*math.sin(math.radians(a2))
    return (f'<path d="M {x1:.2f} {y1:.2f} A {r:g} {r:g} 0 0 1 {x2:.2f} {y2:.2f}" '
            f'fill="none" stroke="{stroke}" stroke-width="{width:g}" '
            f'stroke-opacity="{op}" stroke-linecap="round"/>')

def card_bg(w, h, p, r=16, surface=False):
    return (f'<rect x="0.5" y="0.5" width="{w-1:g}" height="{h-1:g}" rx="{r}" '
            f'fill="{p["surface"] if surface else p["canvas"]}" '
            f'stroke="{p["border"]}" stroke-width="1"/>')

COLOUR_ATTRS = re.compile(r'(?:fill|stroke|stop-color|stop-opacity|fill-opacity)="[^"]*"')
def strip_colour(s):
    s = COLOUR_ATTRS.sub("", s)
    s = re.sub(r'url\(#[^)]*\)', "url()", s)
    return s

def write(name, dark_body, light_body, w, h, body):
    """The two layers must differ in colour only — anything else is a bug."""
    if strip_colour(dark_body) != strip_colour(light_body):
        ISSUES.append(f"{name}: dark and light layers differ by more than colour")
    if 'fill="none"' in dark_body and "stroke=" not in dark_body:
        ISSUES.append(f"{name}: unfilled element with no stroke")
    open(os.path.join(OUT, name), "w").write(body + "</svg>\n")
    return os.path.getsize(os.path.join(OUT, name))

PORTRAIT = os.path.join(ASSETS, "portrait.jpg")
P64 = base64.b64encode(open(PORTRAIT, "rb").read()).decode() if os.path.exists(PORTRAIT) else None
if not P64:
    ISSUES.append(f"missing portrait at {PORTRAIT}")

try:
    DATAJ = json.load(open(os.path.join(DATA, "contributions.json")))
except FileNotFoundError:
    DATAJ = None
    ISSUES.append("missing data/contributions.json — run scripts/fetch_contributions.py")

try:
    ORGS = json.load(open(os.path.join(DATA, "orgs.json")))["orgs"]
except FileNotFoundError:
    ORGS = []
    ISSUES.append("missing data/orgs.json — run scripts/fetch_orgs.py")

ORG_B64 = []
for o in ORGS:
    f = os.path.join(ASSETS, o["file"])
    if os.path.exists(f):
        ORG_B64.append((o["login"], o["prs"],
                        base64.b64encode(open(f, "rb").read()).decode()))
    else:
        ISSUES.append(f"missing logo {f}")
ORG_SHARED = ("<defs>" + "".join(
    f'<image id="org-{i}" width="30" height="30" '
    f'xlink:href="data:image/png;base64,{b}"/>'
    for i, (_, _, b) in enumerate(ORG_B64)) + "</defs>") if ORG_B64 else ""
ORG_PRS = sum(p_ for _, p_, _ in ORG_B64)

sizes = {}

# ================================================================ HERO
HERO_W, HERO_H = 880, 336
def hero_content(p):
    W, H, P = HERO_W, HERO_H, 46
    s = [f'<defs><radialGradient id="glow" cx="0.12" cy="0.02" r="0.9">'
         f'<stop offset="0" stop-color="{p["glow"]}" stop-opacity="{p["glow_op"]}"/>'
         f'<stop offset="0.5" stop-color="{p["glow"]}" stop-opacity="{p["glow_op2"]}"/>'
         f'<stop offset="1" stop-color="{p["glow"]}" stop-opacity="0"/>'
         f'</radialGradient></defs>']
    s.append(card_bg(W, H, p))
    s.append(wrap_motion(
        f'<rect x="0.5" y="0.5" width="{W-1}" height="{H-1}" rx="16" fill="url(#glow)"/>',
        "breathe"))

    kick = "SECURITY ENGINEERING / AI SAFETY"
    s.append(txt(P, 60, kick, "mono400", 11.5, p["accent"], 2.4, motion="r", delay=0.05))
    fit(kick, "mono400", 11.5, 380, 2.4, "hero kicker")
    s.append(rect(P + measure("mono400", 11.5, kick, 2.4) + 9, 49, 7, 13, p["accent"],
                  rx=1, motion="caret"))
    s.append(txt(610, 60, "MUMBAI, IN", "mono400", 11.5, p["muted"], 2.4, anchor="end",
                 motion="f", delay=0.5))

    # display type: Instrument Serif, surname italic — the reference's move
    ns = 82
    while ns > 56 and (measure("serif400", ns, "Savio", -1.0) > 470 or
                       measure("serifit", ns, "Dsouza", -1.0) > 470):
        ns -= 2
    s.append(txt(P - 4, 146, "Savio", "serif400", ns, p["ink"], -1.0,
                 motion="r", delay=0.15))
    fit("Savio", "serif400", ns, 480, -1.0, "hero first name")
    s.append(txt(P - 4, 220, "Dsouza", "serifit", ns, p["accent"], -1.0,
                 motion="r", delay=0.25))
    fit("Dsouza", "serifit", ns, 480, -1.0, "hero surname")

    sub = "AppSec engineer and AI security researcher."
    s.append(txt(P, 252, sub, "geist400", 19, p["muted"], motion="r", delay=0.35))
    fit(sub, "geist400", 19, 500, 0, "hero sub")

    s.append(wrap_motion(
        rect(P, 268, 120, 3, p["accent"], rx=1.5, fill_opacity=0.95) +
        rect(P + 74, 268, 46, 3, p["accent2"], rx=1.5, fill_opacity=0.95), "r", 0.45))

    # four chips now (two CVEs), so the row runs a touch tighter to clear the portrait
    CH_FS, CH_TR, CH_PAD, CH_GAP = 10.5, 0.8, 28, 8
    chips = [(c, p["accent"]) for c in CVES] + [
        ("OWASP LLM09 CO-LEAD", p["accent2"]), ("OWASP BLT", p["accent"])]
    cx = P
    for i, (label, col) in enumerate(chips):
        tw = fit(label, "mono400", CH_FS, 260, CH_TR, "hero chip")
        cw = tw + CH_PAD
        inner = (rect(cx, 284, cw, 30, p["chip"], rx=6, stroke=p["border"], stroke_width=1) +
                 dot(cx + 12, 299, 3, col) +
                 txt(cx + 20, 303.5, label, "mono400", CH_FS, p["ink"], CH_TR))
        s.append(wrap_motion(inner, "r", round(0.55 + i*0.08, 2)))
        cx += cw + CH_GAP
    cx -= CH_GAP
    if cx > 600:
        ISSUES.append(f"hero chips overflow: {cx:.0f} > 600")

    PCX, PCY, PR = 730, 168, 104
    s.append(f'<circle cx="{PCX}" cy="{PCY}" r="{PR+9}" fill="none" '
             f'stroke="{p["border"]}"/>')
    s.append(wrap_motion('<use xlink:href="#pic" href="#pic"/>', "f", 0.2))
    s.append(wrap_motion(
        f'<path d="M {PCX} {PCY-PR-9} A {PR+9} {PR+9} 0 0 1 {PCX+PR+9} {PCY}" '
        f'fill="none" stroke="{p["accent"]}" stroke-width="2.5" '
        f'stroke-linecap="round"/>', "spin"))
    s.append(arc(PCX, PCY, PR + 9, 90, 270, p["alt"], 2.5, 0.55))
    return "".join(s)

HERO_SHARED = (f'<defs><clipPath id="pf"><circle cx="730" cy="168" r="104"/></clipPath>'
               f'<image id="pic" x="626" y="64" width="208" height="208" clip-path="url(#pf)" '
               f'preserveAspectRatio="xMidYMid slice" '
               f'xlink:href="data:image/jpeg;base64,{P64}"/></defs>') if P64 else ""

# ================================================================ CONTRIBUTIONS
CON_W, CON_H = 880, 330
MONTHS = ["Jan", "Feb", "Mar", "Apr", "May", "Jun",
          "Jul", "Aug", "Sep", "Oct", "Nov", "Dec"]

def _heat_cells(p, d, gx, gy, cell, gap):
    """The grid, column by column, so it can wipe in left to right."""
    order = {}
    for i, day in enumerate(d["days"]):
        r_, c_ = divmod(i, d["cols"])
        order[(r_, c_)] = day
    out = []
    for c_ in range(d["cols"]):
        delay = round(0.25 + c_ * 0.012, 3)
        for r_ in range(d["rows"]):
            day = order.get((r_, c_))
            if not day:
                continue
            x = gx + c_ * (cell + gap)
            y = gy + r_ * (cell + gap)
            out.append(rect(x, y, cell, cell, p["heat"][min(day["l"], 4)], rx=2.5,
                            motion="p", delay=delay,
                            extra_style=f"transform-origin:{x+cell/2:.1f}px {y+cell/2:.1f}px;"))
    return out

def _month_labels(p, d, gx, gy, cell, gap, legend_left):
    """One label per month, dropped where it would crowd the previous one or
    run into the legend block on the right."""
    out = []
    seen, last_col = set(), -9
    for i, day in enumerate(d["days"]):
        _, c_ = divmod(i, d["cols"])
        key = day["d"][:7]
        if key in seen:
            continue
        seen.add(key)
        if c_ - last_col < 3:
            continue
        name = MONTHS[int(key[5:7]) - 1]
        x = gx + c_ * (cell + gap)
        if x + measure("mono400", 9, name, 0.6) > legend_left:
            continue
        out.append(txt(x, gy + d["rows"] * (cell + gap) + 16, name, "mono400", 9,
                       p["muted"], 0.6, motion="f", delay=0.6))
        last_col = c_
    return out

def _legend(p, lx, ly, cell, gap):
    out = [txt(lx - 8, ly + 9, "LESS", "mono400", 9, p["muted"], 1.2, anchor="end")]
    out += [rect(lx + i * (cell + gap), ly, cell, cell, p["heat"][i], rx=2.5,
                 stroke=p["border"], stroke_width=0.5) for i in range(5)]
    out.append(txt(lx + 5 * (cell + gap) + 4, ly + 9, "MORE", "mono400", 9, p["muted"], 1.2))
    return out

def _streak_row(p, d):
    def days_(n):
        return f"{n} DAY" if n == 1 else f"{n} DAYS"
    _bd = d["busiest"]["date"]
    _pretty = f"{int(_bd[8:10])} {MONTHS[int(_bd[5:7]) - 1].upper()} {_bd[:4]}"
    row = [("CURRENT STREAK", days_(d["current_streak"])),
           ("LONGEST STREAK", days_(d["longest_streak"])),
           ("BUSIEST DAY", f"{d['busiest']['count']} ON {_pretty}")]
    out, bx = [], 30
    for i, (lab, val) in enumerate(row):
        out.append(txt(bx, 222, lab, "mono400", 9, p["muted"], 1.6, motion="f",
                       delay=round(0.5 + i*0.1, 2)))
        out.append(txt(bx, 240, val, "geist600", 14, p["ink"], -0.1, motion="f",
                       delay=round(0.55 + i*0.1, 2)))
        fit(val, "geist600", 14, 240, -0.1, f"contrib stat {lab}")
        bx += 250
    return out

def _org_row(p, kw):
    """Organisations contributed to, under a hairline.

    Fixed 40px pitch while it fits; past that the pitch tightens to 34px and
    any remainder becomes a "+N" — the count of organisations only ever grows,
    and the row used to fail the build once it did."""
    note = f"{ORG_PRS} PULL REQUESTS"
    note_w = measure("mono400", 9, note, 1.4)
    right = kw - 30 - note_w - 16
    n = len(ORG_B64)
    pitch = 40.0 if n < 2 else min(40.0, (right - 150 - 30) / (n - 1))
    show = n
    if pitch < 34:
        pitch = 34.0
        show = max(1, int((right - 150 - 30) // pitch) + 1)
    out = [f'<line x1="30" y1="262" x2="{kw-30}" y2="262" stroke="{p["border"]}"/>',
           txt(30, 294, "CONTRIBUTED TO", "mono400", 9.5, p["accent"], 1.6,
               motion="f", delay=0.7)]
    ox = 150.0
    for i in range(show):
        out.append(wrap_motion(
            f'<circle cx="{ox+15:.1f}" cy="293" r="15" fill="none" stroke="{p["ring"]}"/>'
            f'<use xlink:href="#org-{i}" href="#org-{i}" x="{ox:.1f}" y="278"/>',
            "f", round(0.7 + i*0.04, 2)))
        ox += pitch
    if show < n:
        out.append(txt(ox - pitch + 34, 296, f"+{n - show}", "mono400", 10,
                       p["muted"], 0.6, motion="f", delay=0.9))
    if ox - pitch + 30 > right + 0.5:
        ISSUES.append(f"org logo row collides with the count: {ox - pitch + 30:.0f} "
                      f"vs {right:.0f}")
    out.append(txt(kw - 30, 294, note, "mono400", 9, p["muted"],
                   1.4, anchor="end", motion="f", delay=0.9))
    return out

def contributions_content(p):
    d = DATAJ
    KW, KH = CON_W, CON_H
    cell, gap = 11.0, 3.0
    gx = (KW - (d["cols"] * (cell + gap) - gap)) / 2
    gy = 76.0
    legend_w = 5 * (cell + gap) - gap + 46
    legend_left = KW - 30 - legend_w - 8 - measure("mono400", 9, "LESS", 1.2) - 12
    lx = KW - 30 - legend_w
    ly = gy + d["rows"] * (cell + gap) + 5

    s = [card_bg(KW, KH, p, r=14, surface=True)]

    # serif heading, the reference's "Every day, in blue" move
    head_a, head_b = "Every day,", "in pink."
    ha = measure("serif400", 27, head_a, -0.2)
    s.append(txt(30, 54, head_a, "serif400", 27, p["ink"], -0.2,
                 motion="r", delay=0.05))
    s.append(txt(30 + ha + 9, 54, head_b, "serifit", 27, p["accent"], -0.2,
                 motion="r", delay=0.12))
    fit(head_a + head_b, "serif400", 27, 420, -0.2, "graph heading")
    s.append(txt(KW - 30, 54, f"{d['total']:,} CONTRIBUTIONS · REFRESHED DAILY", "mono400",
                 10.5, p["muted"], 1.8, anchor="end", motion="f", delay=0.2))

    s.extend(_heat_cells(p, d, gx, gy, cell, gap))
    s.extend(_month_labels(p, d, gx, gy, cell, gap, legend_left))
    s.extend(_legend(p, lx, ly, cell, gap))
    s.extend(_streak_row(p, d))
    s.extend(_org_row(p, KW))
    return "".join(s)

# ================================================================ STATS
STAT_W, STAT_H = 293.333, 214
def stat_content(p, i, label, value, l1, l2):
    SW, SH = STAT_W, STAT_H
    s = [card_bg(SW, SH, p, r=14, surface=True)]
    s.append(rect(26, 24, 46, 3, p["accent"], rx=1.5, fill_opacity=0.9, motion="f", delay=0.1))
    s.append(txt(26, 56, label, "mono400", 10.5, p["muted"], 2.4, motion="f", delay=0.15))
    fit(label, "mono400", 10.5, SW - 52, 2.4, f"stat{i} label")
    s.append(txt(24, 116, value, "geist600", 44, p["ink"], -1.0, motion="r", delay=0.25))
    fit(value, "geist600", 44, SW - 48, -1.0, f"stat{i} value")
    if i == 3:
        s.append(star(24 + measure("geist600", 44, value, -1.0) + 22, 102, 15, p["accent"]))
    s.extend([f'<line x1="26" y1="136" x2="{SW-26:.0f}" y2="136" stroke="{p["border"]}"/>',
              txt(26, 162, l1, "geist400", 13.5, p["ink"], motion="f", delay=0.35)])
    fit(l1, "geist400", 13.5, SW - 52, 0, f"stat{i} l1")
    s.append(txt(26, 181, l2, "geist400", 12.5, p["muted"], motion="f", delay=0.42))
    fit(l2, "geist400", 12.5, SW - 52, 0, f"stat{i} l2")
    return "".join(s)

# ================================================================ TITLE
TIT_W, TIT_H = 880, 74
def title_content(p):
    TW, TH = TIT_W, TIT_H
    # every card carries its own background: the title used to rely on the page
    # behind it, so in the light phase its dark ink vanished on a dark theme
    s = [card_bg(TW, TH, p, r=14)]
    s.append(txt(24, 44, "What I'm building", "geist600", 25, p["ink"], -0.4,
                 motion="r", delay=0.05))
    tw = 24 + measure("geist600", 25, "What I'm building", -0.4)
    s.append(wrap_motion(
        f'<line x1="{tw+18:.1f}" y1="36" x2="{TW-24}" y2="36" stroke="{p["border"]}"/>', "f", 0.3))
    s.append(txt(TW - 24, 44, "03 PROJECTS", "mono400", 10.5, p["accent"], 2.4, anchor="end",
                 motion="f", delay=0.45))
    return "".join(s)

# ================================================================ REPOS
REPO_W, REPO_H = 293.333, 200
def repo_content(p, idx, name, desc, foot, link, lang=None):
    RW, RH = REPO_W, REPO_H
    s = [card_bg(RW, RH, p, r=14, surface=True)]
    s.append(txt(24, 40, idx, "mono400", 10.5, p["accent"], 2.0, motion="f", delay=0.1))
    tag = (lang or "REPO").upper()
    s.append(txt(RW - 24, 40, tag, "mono400", 10.5, p["faint"], 2.0, anchor="end"))
    fit(tag, "mono400", 10.5, RW - 90, 2.0, f"repo {name} tag")
    ns = 19 if measure("geist600", 19, name) <= RW - 48 else 16
    s.append(txt(24, 74, name, "geist600", ns, p["ink"], -0.3, motion="r", delay=0.2))
    fit(name, "geist600", ns, RW - 44, -0.3, f"repo {name} title")
    y = 100
    for ln in wrap(desc, "geist400", 13, RW - 48)[:3]:
        s.append(txt(24, y, ln, "geist400", 13, p["muted"], motion="f", delay=0.3))
        fit(ln, "geist400", 13, RW - 44, 0, f"repo {name} desc")
        y += 19
    s.extend([f'<line x1="24" y1="{RH-40}" x2="{RW-24:.0f}" y2="{RH-40}" stroke="{p["border"]}"/>',
              txt(24, RH - 17, foot, "mono400", 10, p["accent"], 0.8),
              txt(RW - 24, RH - 17, link, "mono400", 9.5, p["link"], 0.4, anchor="end")])
    # the two footer strings share one line: measure the link, then fit the foot
    # into what is left of it — a long language name used to run into the URL
    link_w = measure("mono400", 9.5, link, 0.4)
    fit(foot, "mono400", 10, RW - 48 - link_w - 12, 0.8, f"repo {name} foot")
    fit(link, "mono400", 9.5, 140, 0.4, f"repo {name} link")
    return "".join(s)

# ================================================================ STACK
STK_W, STK_H = 880, 214
def stack_content(p):
    KW, KH = STK_W, STK_H
    s = [card_bg(KW, KH, p, r=14, surface=True)]
    s.append(txt(30, 40, "STACK", "mono400", 10.5, p["muted"], 2.4, motion="f", delay=0.05))
    rows_ = [("AI ENGINEERING",
              ["PyTorch", "Transformers", "LangChain", "LlamaIndex", "ChromaDB",
               "pgvector", "FastAPI"], 62),
             ("AI SECURITY",
              ["OWASP LLM Top 10", "Garak", "PyRIT", "NeMo Guardrails", "Semgrep",
               "SARIF", "Presidio"], 112),
             ("PLATFORM",
              ["Python", "Docker", "Cloudflare Workers", "Redis", "GitHub Actions",
               "Vercel"], 162)]
    for ri, (label, items, top) in enumerate(rows_):
        s.append(txt(30, top + 18, label, "mono400", 9.5, p["accent"], 1.6, motion="f",
                     delay=round(0.1 + ri*0.1, 2)))
        x = 150
        for ci, it in enumerate(items):
            tw = measure("mono400", 11, it, 0.6)
            w_ = tw + 26
            if x + w_ > KW - 30:
                ISSUES.append(f"stack row '{label}' overflow at '{it}' ({x+w_:.0f})")
            inner = (rect(x, top, w_, 28, p["chip"], rx=6, stroke=p["border"], stroke_width=1) +
                     txt(x + 13, top + 18.5, it, "mono400", 11, p["ink"], 0.6))
            s.append(wrap_motion(inner, "f", round(0.16 + ri*0.1 + ci*0.03, 2)))
            x += w_ + 8
    return "".join(s)

# ================================================================ QUOTE
QUO_W, QUO_H = 880, 112
def quote_content(p):
    QW, QH = QUO_W, QUO_H
    s = [card_bg(QW, QH, p, r=14)]
    s.append(txt(QW/2, 66, "Engineer by choice.", "serifit", 27, p["ink"], 0,
                 anchor="middle", motion="r", delay=0.1))
    s.append(txt(QW/2, 84, "OPEN TO SECURITY & AI ENGINEERING ROLES", "mono400", 10,
                 p["muted"], 2.6, anchor="middle", motion="f", delay=0.4))
    s.append(rect((QW-48)/2, 26, 48, 3, p["accent"], rx=1.5, fill_opacity=0.9,
                  motion="f", delay=0.55))
    return "".join(s)

# ================================================================ emit
try:
    _ST = json.load(open(os.path.join(DATA, "stats.json")))["repos"]
except FileNotFoundError:
    _ST = []
    ISSUES.append("missing data/stats.json — run scripts/fetch_stats.py")

def repo_stat(name):
    for r in _ST:
        if r["repo"].lower() == name.lower():
            return r
    return {"stars": "?", "language": None}

_FM = repo_stat("FindMyGSoC")
_TN = repo_stat("TENET-AI")
_CS = repo_stat("Claude-Skills-Security")

STATS = [(1, "DISCLOSED", f"{len(CVES)}", CVE_LINE, "public vulnerability credits"),
         (2, "STANDARD", "LLM09", "OWASP Top 10 for LLMs", "co-lead, 2026 edition"),
         (3, "SHIPPED", f"{_FM['stars']}", "FindMyGSoC", "stars, most-starred repo")]
# the language sits in the card's top-right tag; the footer keeps only what moves
REPOS = [("01", "FindMyGSoC",
          "Filter all 184 selected GSoC orgs by stack, language and domain. No install.",
          f"{_FM['stars']} STARS", "findmygsoc.vercel.app", _FM["language"] or "HTML"),
         ("02", "TENET-AI",
          "LLM firewall: blocks prompt injection, jailbreaks and data extraction under 10ms.",
          f"{_TN['stars']} STARS", "tenet-aiorg.vercel.app", _TN["language"] or "Python"),
         ("03", "Claude-Skills-Security",
          "A production-grade security skill for AI agents.",
          f"{_CS['stars']} STARS", "github", _CS["language"] or "SKILL")]

def build(name, keys, title, fn, w, h, shared=""):
    d, l = fn(PAL["dark"]), fn(PAL["light"])
    body = (svg_open(w, h, keys, title) + shared +
            f'<g class="lay-d">{d}</g><g class="lay-l">{l}</g>')
    # every family the card asks for must be embedded in it: an unembedded
    # family silently falls back to a system font with different widths
    have = {FONTS[k][1] for k in keys}
    for fam in set(re.findall(r'font-family="([^"]+)"', body)):
        if fam not in have:
            ISSUES.append(f"{name}: '{fam}' used but not embedded — add its key to build()")
    sizes[name] = write(name, d, l, w, h, body)

build("hero.svg", ["geist600", "geist400", "mono400", "serif400", "serifit"],
      "Savio Dsouza — AppSec engineer and AI security researcher in Mumbai. "
      f"{CVE_LINE}. Co-lead of OWASP Top 10 for LLM Applications, LLM09:2026.",
      hero_content, HERO_W, HERO_H, HERO_SHARED)

if DATAJ:
    _orgs = ", ".join(l for l, _, _ in ORG_B64)
    build("contributions-graph.svg", ["geist600", "geist400", "mono400", "serif400", "serifit"],
          f"Contribution graph: {DATAJ['total']} contributions in the last 12 months, "
          f"current streak {DATAJ['current_streak']} "
          f"day{'s' if DATAJ['current_streak'] != 1 else ''}, longest streak "
          f"{DATAJ['longest_streak']} days. Contributed to {len(ORG_B64)} "
          f"organisations: {_orgs}.",
          contributions_content, CON_W, CON_H, ORG_SHARED)

for i, l, v, a, b in STATS:
    build(f"stat-{i}.svg", ["geist600", "geist400", "mono400"],
          f"{l}: {v}. {a}, {b}.",
          (lambda i=i, l=l, v=v, a=a, b=b: lambda p: stat_content(p, i, l, v, a, b))(),
          STAT_W, STAT_H)

build("title.svg", ["geist600", "mono400"], "What I'm building",
      title_content, TIT_W, TIT_H)

for idx, n, d_, f_, lk, lg in REPOS:
    build(f"repo-{idx}.svg", ["geist600", "geist400", "mono400"], f"{n}: {d_} {f_}",
          (lambda idx=idx, n=n, d_=d_, f_=f_, lk=lk, lg=lg: lambda p: repo_content(p, idx, n, d_, f_, lk, lg))(),
          REPO_W, REPO_H)

build("stack.svg", ["geist400", "mono400"],
      "Stack. AI engineering: PyTorch, Transformers, LangChain, LlamaIndex, ChromaDB, "
      "pgvector, FastAPI. AI security: OWASP LLM Top 10, Garak, PyRIT, NeMo Guardrails, "
      "Semgrep, SARIF, Presidio. Platform: Python, Docker, Cloudflare Workers, Redis, "
      "GitHub Actions, Vercel.", stack_content, STK_W, STK_H)

build("quote.svg", ["serifit", "mono400"], "Engineer by choice.",
      quote_content, QUO_W, QUO_H)

# ---------------------------------------------------------------- report
print(json.dumps(sizes, indent=1))
print(f"\ntotal {sum(sizes.values())/1024:.0f} KB across {len(sizes)} cards, "
      f"{CYCLE}s loop: {HOLD}% dark, {MID-HOLD}% fade, {BACK-MID}% light, {100-BACK}% fade")
for theme, p in PAL.items():
    print(f"\ncontrast on {theme} surface")
    for nm, key, need in (("ink", "ink", 7.0), ("muted", "muted", 4.5),
                          ("accent", "accent", 4.5), ("accent2", "accent2", 4.5),
                          ("alt", "alt", 4.5)):
        r = contrast(p[key], p["surface"])
        ok = "ok" if r >= need else "LOW"
        print(f"  {nm:7s} {r:5.2f}:1  need {need}  {ok}")
        if r < need:
            ISSUES.append(f"{theme} contrast {nm} {r:.2f} < {need}")
    for i, need in ((4, 4.5), (3, 3.0)):
        r = contrast(p["heat"][i], p["surface"])
        ok = "ok" if r >= need else "LOW"
        print(f"  heat-{i}  {r:5.2f}:1  need {need}  {ok}")
        if r < need:
            ISSUES.append(f"{theme} contrast heat-{i} {r:.2f} < {need}")
if ISSUES:
    print("\n!! ISSUES")
    for i in ISSUES: print("  ", i)
    sys.exit(1)
print("\nno overflow, contrast or layer-parity issues")
