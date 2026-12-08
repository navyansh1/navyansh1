#!/usr/bin/env python3
"""Draws every card in the profile README as an animated SVG.

GitHub shows README images through <img>, which runs an SVG's own <style> block
(CSS keyframes) and SMIL, but never scripts or outside requests. So fonts, photos
and logos are embedded as data URIs, and everything switches off under
prefers-reduced-motion.

    pip install fonttools brotli
    python3 scripts/build_cards.py           # animated cards into cards/
    STATIC=1 python3 scripts/build_cards.py  # final frame only, for screenshots
"""
import base64
import json
import os
from html import escape
from pathlib import Path

from fontTools.ttLib import TTFont
from fontTools.varLib import instancer

ROOT = Path(__file__).resolve().parent.parent
SRC, FONTS, OUT = ROOT / "assets" / "src", ROOT / "assets" / "fonts", ROOT / "cards"
STATIC = os.environ.get("STATIC") == "1"

# ----------------------------------------------------------------- design tokens
# Matched to navygeeks.in: deep navy, gold accent, teal aurora, Space Grotesk.
BG, CARD, CARD2, LINE = "#06121A", "#0A1A22", "#0F232D", "#1E3A45"
GOLD, GOLD_SOFT, TEXT, MUTED, DIM = "#EAB308", "#FDE68A", "#F3F4F6", "#9FB0BD", "#5F7380"
TEAL, GREEN, ROSE = "#2DD4BF", "#4ADE80", "#FB7185"


def b64(path):
    return base64.b64encode(Path(path).read_bytes()).decode()


def data_uri(path):
    mime = {".jpg": "image/jpeg", ".png": "image/png"}[Path(path).suffix]
    return f"data:{mime};base64,{b64(path)}"


FONT_CSS = {
    "sg": (
        f"@font-face{{font-family:'SG';font-weight:300 700;unicode-range:U+0000-20B8,U+20BA-FFFF;"
        f"src:url(data:font/woff2;base64,{b64(FONTS / 'space-grotesk-latin.woff2')}) format('woff2')}}"
        f"@font-face{{font-family:'SG';font-weight:300 700;unicode-range:U+20B9;"
        f"src:url(data:font/woff2;base64,{b64(FONTS / 'space-grotesk-rupee.woff2')}) format('woff2')}}"
    ),
    "jb": (
        f"@font-face{{font-family:'JB';font-weight:500;"
        f"src:url(data:font/woff2;base64,{b64(FONTS / 'jetbrains-mono-500.woff2')}) format('woff2')}}"
    ),
}


class Metrics:
    """Advance widths from the real font, so wrapping and layout match the render."""

    def __init__(self, path, wght):
        font = TTFont(path)
        if "fvar" in font:
            font = instancer.instantiateVariableFont(font, {"wght": wght})
        self.upm = font["head"].unitsPerEm
        self.cmap = font.getBestCmap()
        self.adv = font["hmtx"].metrics

    def width(self, s, size):
        units = 0
        for ch in s:
            g = self.cmap.get(ord(ch))
            units += self.adv[g][0] if g else self.upm * 0.6
        return units * size / self.upm


SG = {w: Metrics(FONTS / "space-grotesk-latin.woff2", w) for w in (400, 500, 700)}


def tw(s, size, weight=400, mono=False):
    if mono:  # uppercase mono labels get 1.5px letter-spacing in text()
        return len(s) * (size * 0.6 + (1.5 if s.isupper() else 0))
    return SG[weight].width(s, size)


def wrap(s, size, maxw, weight=400):
    lines, cur = [], ""
    for word in s.split():
        t = f"{cur} {word}".strip()
        if tw(t, size, weight) <= maxw or not cur:
            cur = t
        else:
            lines.append(cur)
            cur = word
    return lines + [cur]


ICONS = json.loads((SRC / "icons.json").read_text())

# ----------------------------------------------------------------- svg helpers
KEYFRAMES = """
@keyframes up{from{opacity:0;transform:translateY(26px)}to{opacity:1;transform:none}}
@keyframes fade{from{opacity:0}to{opacity:1}}
@keyframes pop{0%{opacity:0;transform:scale(.5)}65%{opacity:1;transform:scale(1.08)}100%{opacity:1;transform:scale(1)}}
@keyframes swing{0%{opacity:0;transform:translateY(46px) rotate(-5deg)}60%{opacity:1;transform:translateY(-5px) rotate(1deg)}100%{opacity:1;transform:none}}
@keyframes slide{from{opacity:0;transform:translateX(-30px)}to{opacity:1;transform:none}}
@keyframes draw{from{stroke-dashoffset:1}to{stroke-dashoffset:0}}
@keyframes grow{from{transform:scaleY(0)}to{transform:scaleY(1)}}
@keyframes shine{0%{transform:translateX(-700px)}35%,100%{transform:translateX(1500px)}}
@keyframes ring{0%{opacity:.9;transform:scale(1)}100%{opacity:0;transform:scale(2.8)}}
@keyframes blink{50%{opacity:0}}
@keyframes float{50%{transform:translateY(-10px)}}
@keyframes d1{to{transform:translate(160px,60px) scale(1.15)}}
@keyframes d2{to{transform:translate(-140px,-50px) scale(.9)}}
@keyframes d3{to{transform:translate(90px,-70px) scale(1.2)}}
@keyframes show{0%,100%{opacity:1}}
@keyframes hide{0%,100%{opacity:0}}
.fb{transform-box:fill-box;transform-origin:center}
.fbb{transform-box:fill-box;transform-origin:center bottom}
.t{font-family:'SG',system-ui,sans-serif}
.m{font-family:'JB',ui-monospace,monospace;font-weight:500}
@media (prefers-reduced-motion:reduce){*{animation:none!important}}
"""


def svg(w, h, body, title, fonts=("sg", "jb"), defs=""):
    css = "".join(FONT_CSS[f] for f in fonts) + KEYFRAMES
    if STATIC:
        css += "*{animation:none!important}"
    return (
        f'<svg xmlns="http://www.w3.org/2000/svg" xmlns:xlink="http://www.w3.org/1999/xlink" '
        f'viewBox="0 0 {w} {h}" width="{w}" height="{h}" role="img" aria-label="{escape(title)}">'
        f"<title>{escape(title)}</title><defs><style>{css}</style>{defs}</defs>{body}</svg>"
    )


def anim(name, dur, delay=0.0, ease="cubic-bezier(.2,.8,.2,1)", extra="both"):
    return f"animation:{name} {dur}s {ease} {delay:.2f}s {extra}"


def text(x, y, s, size, fill=TEXT, weight=400, mono=False, anchor="start", style="", extra=""):
    cls = "m" if mono else "t"
    w = "" if mono else f' font-weight="{weight}"'
    st = f' style="{style}"' if style else ""
    ls = ' letter-spacing="1.5"' if mono and s.isupper() else ""
    return (
        f'<text x="{x:.1f}" y="{y:.1f}" class="{cls}" font-size="{size}"{w} fill="{fill}" '
        f'text-anchor="{anchor}"{ls}{st}{extra}>{escape(s)}</text>'
    )


def si(name, x, y, size, fill=None):
    """A Simple Icons logo (24x24 paths) at x,y."""
    ic = ICONS[name]
    color = fill or f"#{ic['hex']}"
    k = size / 24
    return f'<path transform="translate({x:.1f} {y:.1f}) scale({k:.4f})" d="{ic["path"]}" fill="{color}"/>'


def stroke_icon(kind, x, y, size, color=TEXT, sw=2):
    """Small line icons drawn on a 24px grid."""
    paths = {
        "arrow": "M7 17 17 7M9 7h8v8",
        "globe": "M12 3a9 9 0 1 0 0 18 9 9 0 0 0 0-18zM3 12h18M12 3c2.6 2.6 3.8 5.6 3.8 9s-1.2 6.4-3.8 9c-2.6-2.6-3.8-5.6-3.8-9S9.4 5.6 12 3z",
        "mail": "M4 5h16a1 1 0 0 1 1 1v12a1 1 0 0 1-1 1H4a1 1 0 0 1-1-1V6a1 1 0 0 1 1-1zM3.5 6.5 12 13l8.5-6.5",
        "layers": "M12 3 2.5 8 12 13l9.5-5L12 3zM2.5 12.5 12 17.5l9.5-5M2.5 16.5 12 21.5l9.5-5",
        "chart": "M4 20V10M10 20V4M16 20v-7M21 20H3",
        "doc": "M14 3H7a2 2 0 0 0-2 2v14a2 2 0 0 0 2 2h10a2 2 0 0 0 2-2V8zM14 3v5h5M9 13h6M9 17h6",
        "spark": "M12 3c.6 4.6 2.4 6.4 7 7-4.6.6-6.4 2.4-7 7-.6-4.6-2.4-6.4-7-7 4.6-.6 6.4-2.4 7-7z",
        "cloud": "M7 18h10a4 4 0 0 0 .6-7.95A6 6 0 0 0 6.2 10 4 4 0 0 0 7 18z",
        "box": "M4 7.5 12 3l8 4.5v9L12 21l-8-4.5zM4 7.5l8 4.5 8-4.5M12 12v9",
        "cpu": "M7 7h10v10H7zM10 3v4M14 3v4M10 17v4M14 17v4M3 10h4M3 14h4M17 10h4M17 14h4",
    }
    k = size / 24
    return (
        f'<path transform="translate({x:.1f} {y:.1f}) scale({k:.4f})" d="{paths[kind]}" fill="none" '
        f'stroke="{color}" stroke-width="{sw / k * k:.2f}" stroke-linecap="round" stroke-linejoin="round" '
        f'vector-effect="non-scaling-stroke"/>'
    )


def aws_mark(x, y, size, color=TEXT):
    """'aws' wordmark with the smile, since Simple Icons no longer ships it."""
    k = size / 40
    return (
        f'<g transform="translate({x:.1f} {y:.1f}) scale({k:.3f})">'
        f'<text x="20" y="22" class="t" font-weight="700" font-size="21" fill="{color}" text-anchor="middle">aws</text>'
        f'<path d="M5 28c9 6 21 6 30 0" fill="none" stroke="#FF9900" stroke-width="3" stroke-linecap="round"/>'
        f'<path d="M30 25.5l5.5 2.3-2 5.3" fill="none" stroke="#FF9900" stroke-width="3" stroke-linecap="round" stroke-linejoin="round"/></g>'
    )


def chip(x, y, label, color=MUTED, border=LINE, fill=CARD2, size=15):
    w = tw(label, size, mono=True) + 24
    return (
        f'<rect x="{x:.1f}" y="{y:.1f}" width="{w:.1f}" height="{size + 17}" rx="{(size + 17) / 2:.1f}" fill="{fill}" stroke="{border}"/>'
        + text(x + 12, y + size + 3.5, label, size, color, mono=True)
    ), w


def chips(x, y, labels, maxw, size=15, gap=8, **kw):
    out, cx, cy = [], x, y
    for lab in labels:
        w = tw(lab, size, mono=True) + 24
        if cx + w > x + maxw and cx > x:
            cx, cy = x, cy + size + 17 + gap
        s, w = chip(cx, cy, lab, size=size, **kw)
        out.append(s)
        cx += w + gap
    return "".join(out), cy + size + 17 - y


def tag(x, y, label, dot=GOLD, size=14):
    w = tw(label, size, mono=True) + 44
    return (
        f'<rect x="{x}" y="{y}" width="{w:.1f}" height="32" rx="16" fill="#06121Acc" stroke="{dot}" stroke-opacity=".55"/>'
        f'<circle cx="{x + 18}" cy="{y + 16}" r="4.5" fill="{dot}"/>'
        f'<circle cx="{x + 18}" cy="{y + 16}" r="4.5" fill="none" stroke="{dot}" class="fb" style="{anim("ring", 1.8, 0, "ease-out", "infinite")}"/>'
        + text(x + 32, y + 21, label, size, TEXT, mono=True)
    ), w


def aurora(w, h, idn, strength=1.0):
    """Slowly drifting blurred blobs plus film grain, like the site background."""
    o = strength
    return (
        f'<filter id="blur{idn}" x="-50%" y="-50%" width="200%" height="200%"><feGaussianBlur stdDeviation="{min(w, h) * 0.13:.0f}"/></filter>'
        f'<filter id="grain{idn}"><feTurbulence type="fractalNoise" baseFrequency=".85" numOctaves="2" stitchTiles="stitch"/>'
        f'<feColorMatrix type="saturate" values="0"/></filter>',
        f'<g filter="url(#blur{idn})">'
        f'<ellipse cx="{w * .18:.0f}" cy="{h * .15:.0f}" rx="{w * .32:.0f}" ry="{h * .45:.0f}" fill="#0E4A5A" opacity="{.95 * o:.2f}" style="{anim("d1", 18, 0, "ease-in-out", "infinite alternate")}"/>'
        f'<ellipse cx="{w * .72:.0f}" cy="{h * .95:.0f}" rx="{w * .34:.0f}" ry="{h * .5:.0f}" fill="#3B2C4E" opacity="{.8 * o:.2f}" style="{anim("d2", 22, 0, "ease-in-out", "infinite alternate")}"/>'
        f'<ellipse cx="{w * .92:.0f}" cy="{h * .1:.0f}" rx="{w * .25:.0f}" ry="{h * .4:.0f}" fill="#134E4A" opacity="{.85 * o:.2f}" style="{anim("d3", 20, 0, "ease-in-out", "infinite alternate")}"/>'
        f'<ellipse cx="{w * .45:.0f}" cy="{h * .55:.0f}" rx="{w * .2:.0f}" ry="{h * .3:.0f}" fill="#1D3B5C" opacity="{.6 * o:.2f}" style="{anim("d1", 26, 0, "ease-in-out", "infinite alternate-reverse")}"/>'
        f"</g>"
        f'<rect width="{w}" height="{h}" filter="url(#grain{idn})" opacity=".07"/>',
    )


def card_frame(w, h, cid, inner, rx=24, bg=CARD, border=LINE, glow=False):
    clip = f'<clipPath id="{cid}"><rect width="{w}" height="{h}" rx="{rx}"/></clipPath>'
    edge = f'<rect x=".75" y=".75" width="{w - 1.5}" height="{h - 1.5}" rx="{rx}" fill="none" stroke="{border}" stroke-width="1.5"/>'
    top = ""
    if glow:
        top = (
            f'<linearGradient id="{cid}g" x1="0" x2="1"><stop offset="0" stop-color="{GOLD}" stop-opacity="0"/>'
            f'<stop offset=".5" stop-color="{GOLD}" stop-opacity=".8"/><stop offset="1" stop-color="{GOLD}" stop-opacity="0"/></linearGradient>'
        )
    body = f'<g clip-path="url(#{cid})"><rect width="{w}" height="{h}" fill="{bg}"/>{inner}</g>{edge}'
    if glow:
        body += f'<rect x="{w * .15:.0f}" y="0" width="{w * .7:.0f}" height="1.5" fill="url(#{cid}g)"/>'
    return clip + top, body


def image(x, y, w, h, path, rx=14, cid="img"):
    return (
        f'<clipPath id="{cid}"><rect x="{x}" y="{y}" width="{w}" height="{h}" rx="{rx}"/></clipPath>',
        f'<image x="{x}" y="{y}" width="{w}" height="{h}" href="{data_uri(path)}" preserveAspectRatio="xMidYMid slice" clip-path="url(#{cid})"/>'
        f'<rect x="{x + .5}" y="{y + .5}" width="{w - 1}" height="{h - 1}" rx="{rx}" fill="none" stroke="#ffffff" stroke-opacity=".08"/>',
    )


def shine_band(cid, h, delay=2.0, period=7.0, width=180):
    return (
        f'<linearGradient id="{cid}" x1="0" x2="1"><stop offset="0" stop-color="#fff" stop-opacity="0"/>'
        f'<stop offset=".5" stop-color="#fff" stop-opacity=".16"/><stop offset="1" stop-color="#fff" stop-opacity="0"/></linearGradient>',
        f'<rect x="0" y="-40" width="{width}" height="{h + 80}" fill="url(#{cid})" transform="skewX(-18)" '
        f'style="{anim("shine", period, delay, "ease-in-out", "infinite")}"/>',
    )


def write(name, content):
    OUT.mkdir(exist_ok=True)
    (OUT / name).write_text(content)
    print(f"  {name:28s} {len(content) / 1024:6.1f} KB")




# Every full-width card is 800 units wide and shown at 100% width, so text keeps
# the same proportion on a laptop (~830 px) and on a phone (~350 px). Body text
# is 22+ units, which is about 10 px on a phone.
W = 800
PAD = 36

# ----------------------------------------------------------------- hero
ROLES = [
    "AI/ML Engineer at Ganit Inc",
    "Gen AI: RAG, agents, LLM apps",
    "IEEE-published researcher",
    "iOS & Android app developer",
    "Tech creator at NavyGeeks",
]


def typing(x, y, size, roles, slot=3.4):
    """Types each role, holds it, deletes it, then the next one (SMIL, one step per letter)."""
    total = slot * len(roles)
    defs, body = [], []
    caret_h = size * .95
    for i, role in enumerate(roles):
        widths = [tw(role[: n + 1], size, 500) for n in range(len(role))]
        if STATIC:
            if i == 0:
                body.append(text(x, y, role, size, TEXT, 500))
                body.append(f'<rect x="{x + widths[-1] + 6:.1f}" y="{y - size * .78:.1f}" width="3" height="{caret_h:.1f}" fill="{GOLD}"/>')
            continue
        start, end = i * slot, (i + 1) * slot
        type_t, del_t = min(1.6, 0.055 * len(role)), 0.5
        times, vals = [0.0], [0.0]
        if start > 0:
            times.append(start)
            vals.append(0.0)
        for n, w in enumerate(widths):
            times.append(start + type_t * (n + 1) / len(widths))
            vals.append(w)
        hold_end = end - del_t - 0.15
        for n in range(len(widths) - 1, -1, -1):
            times.append(hold_end + del_t * (len(widths) - n) / len(widths))
            vals.append(widths[n - 1] if n > 0 else 0.0)
        if end < total - 1e-6:
            times.append(end)
            vals.append(0.0)
        times.append(total)
        vals.append(0.0)
        kt = ";".join(f"{t / total:.4f}" for t in times)
        common = f'keyTimes="{kt}" dur="{total}s" calcMode="discrete" repeatCount="indefinite"'
        defs.append(
            f'<clipPath id="role{i}"><rect x="{x - 2}" y="{y - size}" width="0" height="{size * 1.4:.0f}">'
            f'<animate attributeName="width" values="{";".join(f"{v + 2:.1f}" for v in vals)}" {common}/></rect></clipPath>'
        )
        body.append(f'<g clip-path="url(#role{i})">{text(x, y, role, size, TEXT, 500)}</g>')
        vis = ["1" if start <= t < end - 1e-6 else "0" for t in times]
        body.append(
            f'<g style="{anim("blink", 1, 0, "steps(1)", "infinite")}">'
            f'<rect x="{x + 6}" y="{y - size * .78:.1f}" width="3" height="{caret_h:.1f}" fill="{GOLD}" opacity="0">'
            f'<animate attributeName="x" values="{";".join(f"{x + v + 6:.1f}" for v in vals)}" {common}/>'
            f'<animate attributeName="opacity" values="{";".join(vis)}" {common}/></rect></g>'
        )
    return "".join(defs), "".join(body)


def hero():
    H = 430
    adefs, aur = aurora(W, H, "h", 1.0)
    n1, n2 = (50, 170), (50, 250)
    name_defs = (
        '<clipPath id="nameclip">'
        + text(*n1, "Navyansh", 80, GOLD, 700) + text(*n2, "Kothari", 80, GOLD, 700)
        + "</clipPath>"
        '<linearGradient id="nameshine" x1="0" x2="1"><stop offset="0" stop-color="#fff" stop-opacity="0"/>'
        '<stop offset=".5" stop-color="#FFF7D1" stop-opacity=".85"/><stop offset="1" stop-color="#fff" stop-opacity="0"/></linearGradient>'
    )
    name = (
        f'<g style="{anim("up", .9, .25)}">{text(*n1, "Navyansh", 80, GOLD, 700)}</g>'
        f'<g style="{anim("up", .9, .45)}">{text(*n2, "Kothari", 80, GOLD, 700)}</g>'
        f'<g clip-path="url(#nameclip)"><rect x="0" y="80" width="120" height="200" fill="url(#nameshine)" '
        f'transform="skewX(-20)" style="{anim("shine", 6.5, 2.2, "ease-in-out", "infinite")}"/></g>'
    )
    hello = f'<g style="{anim("fade", .8, .05)}">{text(52, 86, "hey, I am", 26, MUTED)}</g>'
    tdefs, roles = typing(52, 312, 27, ROLES)
    label = "BUILDING"
    status = (
        f'<g style="{anim("fade", .8, 1.2)}">'
        f'<circle cx="59" cy="368" r="6" fill="{GREEN}"/>'
        f'<circle cx="59" cy="368" r="6" fill="none" stroke="{GREEN}" stroke-width="2" class="fb" style="{anim("ring", 2, 1.2, "ease-out", "infinite")}"/>'
        + text(76, 374, label, 18, GREEN, mono=True)
        + text(76 + tw(label, 18, mono=True) + 12, 374, "DialSonic, AI phone agents", 18, MUTED, mono=True)
        + "</g>"
    )
    px, py, pw, ph = 548, 44, 214, 282
    pdefs, photo = image(px, py, pw, ph, SRC / "photo.jpg", rx=22, cid="photo")
    glow = f'<radialGradient id="pg"><stop offset="0" stop-color="{GOLD}" stop-opacity=".35"/><stop offset="1" stop-color="{GOLD}" stop-opacity="0"/></radialGradient>'
    photo_g = (
        f'<ellipse cx="{px + pw / 2}" cy="{py + ph / 2}" rx="180" ry="200" fill="url(#pg)" opacity=".5"/>'
        f'<g style="{anim("float", 6, 1.5, "ease-in-out", "infinite")}"><g style="{anim("up", 1, .35)}">'
        f'{photo}<rect x="{px - 5}" y="{py - 5}" width="{pw + 10}" height="{ph + 10}" rx="26" fill="none" stroke="{GOLD}" stroke-opacity=".45" stroke-width="1.5"/>'
        "</g></g>"
    )
    pill_w = tw("navygeeks.in", 18, mono=True) + 60
    pcx = px + pw / 2
    pill = (
        f'<g style="{anim("fade", .8, 1)}"><rect x="{pcx - pill_w / 2:.1f}" y="350" width="{pill_w:.1f}" height="38" rx="19" fill="#06121A99" stroke="{GOLD}" stroke-opacity=".6"/>'
        + text(pcx - 12, 375, "navygeeks.in", 18, GOLD, mono=True, anchor="middle")
        + stroke_icon("arrow", pcx + pill_w / 2 - 34, 359, 20, GOLD)
        + "</g>"
    )
    cdefs, frame = card_frame(W, H, "hc", aur + hello + name + roles + status + photo_g + pill, rx=26, bg=BG)
    return svg(W, H, frame, "Navyansh Kothari: AI/ML Engineer, Gen AI, IEEE researcher, app developer",
               defs=adefs + name_defs + tdefs + pdefs + glow + cdefs)


# ----------------------------------------------------------------- link buttons
BUTTONS = [
    ("website", "Website", lambda x, y: stroke_icon("globe", x, y, 26, GOLD)),
    ("linkedin", "LinkedIn", lambda x, y: f'<rect x="{x}" y="{y}" width="26" height="26" rx="5" fill="#0A66C2"/>'
        f'<text x="{x + 13}" y="{y + 20}" class="t" font-weight="700" font-size="17" fill="#fff" text-anchor="middle">in</text>'),
    ("youtube", "YouTube", lambda x, y: si("youtube", x, y, 26)),
    ("instagram", "Instagram", lambda x, y: si("instagram", x, y, 26, "#F77737")),
    ("scholar", "Scholar", lambda x, y: si("googlescholar", x, y, 26, "#5B9CFF")),
    ("orcid", "ORCID", lambda x, y: si("orcid", x, y, 26)),
    ("email", "Email", lambda x, y: stroke_icon("mail", x, y, 26, GOLD)),
]


def button(i, key, label, icon):
    bw, bh = 54 + tw(label, 20, 500) + 24, 56
    inner = icon(18, 15) + text(54, 35, label, 20, TEXT, 500)
    sdefs, sh = shine_band(f"bs{key}", bh, delay=3 + i * .25, period=9, width=60)
    cdefs, frame = card_frame(bw, bh, f"b{key}", inner + sh, rx=28, bg=CARD, border="#2A4A57")
    return svg(bw, bh, f'<g style="{anim("pop", .6, .15 + i * .07)}" class="fb">{frame}</g>', label,
               fonts=("sg",), defs=sdefs + cdefs)


# ----------------------------------------------------------------- stats strip
STATS = [
    (5, "", "IEEE papers", "doc", 1),
    (19, "", "projects", "layers", 1),
    (10, "", "certifications", "spark", 1),
    (7, "M+", "ad impressions", "chart", 1),
]


def count_up(x, y, target, step, suffix, size, delay, anchor="start"):
    """CSS can't change text, so each value is its own <text>, shown for one frame."""
    vals = list(range(0, target + 1, step))
    n, dur, out = len(vals), 1.1, []
    for k, v in enumerate(vals):
        s = f"{v}{suffix}"
        if k == n - 1:
            out.append(text(x, y, s, size, GOLD, 700, anchor=anchor, style=f"animation:hide 0s linear {delay + dur:.2f}s backwards"))
        else:
            t0 = delay + dur * (1 - (1 - k / n) ** 2)
            t1 = delay + dur * (1 - (1 - (k + 1) / n) ** 2)
            out.append(text(x, y, s, size, GOLD, 700, anchor=anchor, extra=' opacity="0"',
                            style=f"animation:show {max(t1 - t0, .02):.3f}s linear {t0:.3f}s"))
    return "".join(out)


def stats():
    H = 190
    col = (W - 2 * 20) / 4
    body = []
    for k, (target, suffix, label, icon, step) in enumerate(STATS):
        cx = 20 + col * k + col / 2
        delay = .3 + k * .15
        num = text(cx, 118, f"{target}{suffix}", 62, GOLD, 700, anchor="middle") if STATIC else \
            count_up(cx, 118, target, step, suffix, 62, delay + .25, anchor="middle")
        body.append(
            f'<g class="fb" style="{anim("swing", .9, delay)}">'
            + stroke_icon(icon, cx - 14, 30, 28, GOLD)
            + num + text(cx, 156, label, 21, MUTED, anchor="middle")
            + "</g>"
        )
        if k:
            body.append(f'<rect x="{20 + col * k:.1f}" y="40" width="1" height="110" fill="{LINE}"/>')
    sdefs, sh = shine_band("sts", H, delay=3, period=9, width=140)
    cdefs, frame = card_frame(W, H, "st", "".join(body) + sh, rx=24, glow=True)
    return svg(W, H, frame, "5 IEEE papers, 19 projects, 10 certifications, 7M+ ad impressions", defs=sdefs + cdefs)


# ----------------------------------------------------------------- section headers
def header(num, title, mode):
    H = 84
    fg, muted, gold = (TEXT, MUTED, GOLD) if mode == "dark" else ("#0F172A", "#64748B", "#B45309")
    x_title = 4 + tw(num, 20, mono=True) + 34
    line_x = x_title + tw(title, 38, 700) + 24
    body = (
        f'<g style="{anim("slide", .7, .1)}">'
        + text(4, 56, num, 20, gold, mono=True)
        + text(4 + tw(num, 20, mono=True) + 10, 56, "/", 20, muted, mono=True)
        + text(x_title, 58, title, 38, fg, 700)
        + "</g>"
        f'<path d="M{line_x:.0f} 45H{W - 6}" stroke="{gold}" stroke-opacity=".55" stroke-width="2" '
        f'pathLength="1" stroke-dasharray="1" style="{anim("draw", 1.2, .4, "ease-out")}"/>'
        f'<circle cx="{W - 6}" cy="45" r="4" fill="{gold}" style="{anim("fade", .4, 1.5)}"/>'
    )
    return svg(W, H, body, f"{num} {title}", fonts=("sg", "jb"))


# ----------------------------------------------------------------- project cards
def metric_row(x, y, maxw, metrics, delay):
    col = maxw / len(metrics)
    out = []
    for k, (big, small) in enumerate(metrics):
        cx = x + k * col
        out.append(
            f'<g style="{anim("up", .7, delay + k * .12)}">'
            + text(cx, y + 42, big, 44, GOLD, 700) + text(cx, y + 72, small.upper(), 17, MUTED, mono=True) + "</g>"
        )
        if k:
            out.append(f'<rect x="{cx - 20:.1f}" y="{y + 6}" width="1" height="70" fill="{LINE}"/>')
    return "".join(out)


def flagship(p):
    iw = W - 2 * PAD
    ih = round(iw / 2)
    idefs, img = image(PAD, PAD, iw, ih, SRC / "projects" / f"{p['img']}.jpg", rx=18, cid=f"fi{p['key']}")
    tg, _ = tag(PAD + 18, PAD + 18, p["tag"], p["dot"], size=16)
    y = PAD + ih + 66
    title = text(PAD, y, p["title"], 54, TEXT, 700)
    sub_lines = wrap(p["sub"], 28, iw, 500)
    sub = "".join(text(PAD, y + 44 + k * 36, s, 28, GOLD_SOFT, 500) for k, s in enumerate(sub_lines))
    y2 = y + 44 + (len(sub_lines) - 1) * 36 + 44
    desc_lines = wrap(p["desc"], 23, iw)
    desc = "".join(text(PAD, y2 + k * 33, s, 23, MUTED) for k, s in enumerate(desc_lines))
    y3 = y2 + (len(desc_lines) - 1) * 33 + 26
    mets = metric_row(PAD, y3, iw, p["metrics"], .8)
    ch, chh = chips(PAD, y3 + 104, p["chips"], iw, size=18, gap=10)
    H = y3 + 104 + chh + PAD
    glow = (
        f'<radialGradient id="fg{p["key"]}" cx=".5" cy=".3"><stop offset="0" stop-color="{p["dot"]}" stop-opacity=".2"/>'
        f'<stop offset="1" stop-color="{p["dot"]}" stop-opacity="0"/></radialGradient>'
    )
    inner = (
        f'<rect width="{W}" height="{H}" fill="url(#fg{p["key"]})"/>'
        f'<g style="{anim("up", .9, .1)}">{img}</g>'
        f'<g style="{anim("fade", .6, .3)}">{tg}</g>'
        f'<g style="{anim("up", .8, .35)}">{title}{sub}</g>'
        + stroke_icon("arrow", W - PAD - 30, y - 34, 30, DIM)
        + f'<g style="{anim("up", .8, .55)}">{desc}</g>'
        f"{mets}"
        f'<g style="{anim("fade", .8, 1.1)}">{ch}</g>'
    )
    sdefs, sh = shine_band(f"fs{p['key']}", H, delay=3, period=10, width=160)
    cdefs, frame = card_frame(W, H, f"f{p['key']}", inner + sh, rx=26, glow=True)
    return svg(W, H, frame, f"{p['title']}: {p['sub']}", defs=idefs + glow + sdefs + cdefs)


def compact(i, p):
    """Image on the left, the essentials on the right."""
    iw, ih = 330, 186
    tx = PAD - 8 + iw + 30
    tmax = W - tx - PAD + 8
    idefs, img = image(PAD - 8, PAD - 8, iw, ih, SRC / "projects" / f"{p['img']}.jpg", rx=14, cid=f"ci{p['key']}")
    tg, _ = tag(tx, PAD - 8, p["tag"], p["dot"], size=14)
    y = PAD - 8 + 32 + 46
    title = text(tx, y, p["title"], 34, TEXT, 700)
    sub_lines = wrap(p["sub"], 22, tmax, 500)
    sub = "".join(text(tx, y + 34 + k * 28, s, 22, GOLD_SOFT, 500) for k, s in enumerate(sub_lines))
    y2 = y + 34 + (len(sub_lines) - 1) * 28 + 22
    met_lines = wrap(p["metric"], 21, tmax - 16, 700)
    met = (
        f'<rect x="{tx}" y="{y2}" width="4" height="{len(met_lines) * 27 + 4}" rx="2" fill="{GOLD}"/>'
        + "".join(text(tx + 16, y2 + 22 + k * 27, s, 21, GOLD, 700) for k, s in enumerate(met_lines))
    )
    y3 = y2 + len(met_lines) * 27 + 20
    ch, chh = chips(tx, y3, p["chips"], tmax, size=16, gap=8)
    H = max(PAD - 8 + ih + PAD - 8, y3 + chh + PAD - 8)
    delay = .1
    inner = (
        f'<g style="{anim("fade", .8, delay)}">{img}</g>'
        f'<g style="{anim("fade", .6, delay + .15)}">{tg}</g>'
        f'<g style="{anim("up", .8, delay + .2)}">{title}{sub}</g>'
        f'<g style="{anim("up", .8, delay + .35)}">{met}</g>'
        f'<g style="{anim("fade", .8, delay + .55)}">{ch}</g>'
        + stroke_icon("arrow", W - PAD - 18, PAD - 6, 26, DIM)
    )
    sdefs, sh = shine_band(f"cs{p['key']}", H, delay=4 + i * .4, period=11, width=120)
    cdefs, frame = card_frame(W, H, f"c{p['key']}", inner + sh, rx=22)
    return svg(W, H, f'<g style="{anim("up", .8, 0)}">{frame}</g>', f"{p['title']}: {p['sub']}",
               defs=idefs + sdefs + cdefs)


FLAGSHIPS = [
    dict(key="dialsonic", img="dialsonic", tag="NEW · AI AGENTS", dot=TEAL, title="DialSonic",
         sub="Your Android phone becomes an AI calling agent",
         desc="Gemini Live answers and places real SIM calls. Call it and say “find 5 battery shops in "
              "Chennai, get prices and negotiate”. It calls them all, then calls you back with a report.",
         metrics=[("70+", "languages"), ("~₹2", "per minute"), ("0", "servers to rent")],
         chips=["Kotlin", "React Native", "Gemini Live", "MCP", "Firebase"]),
    dict(key="vedicflow", img="vedicflow", tag="LIVE ON APP STORE & GOOGLE PLAY", dot=GREEN, title="VedicFlow",
         sub="Hindu calendar & Panchang app",
         desc="Works out the day's timings on your phone from your location: Panchang, Choghadiya, "
              "Rahu Kaal alerts, festivals, muhurat, Kundli matching and a 108-bead mala.",
         metrics=[("2", "app stores"), ("9", "alert types"), ("1", "codebase")],
         chips=["React Native", "Expo", "TypeScript", "Firebase", "Gemini"]),
]

COMPACT = [
    dict(key="cctv", img="cctv-iq-face-attendance", tag="CASE STUDY", dot=GOLD, title="CCTV IQ",
         sub="Face ID attendance from office cameras", metric="32× faster: 9.86 s to 0.31 s a frame",
         chips=["InsightFace", "OpenVINO", "Bedrock"]),
    dict(key="geoscout", img="geoscout-iq", tag="LIVE DEMO", dot=TEAL, title="GeoScout IQ",
         sub="Where to open the next ATM, branch or store", metric="GO / CAUTION / AVOID in ~30 s",
         chips=["Google Maps", "H3", "Gemini"]),
    dict(key="ocr", img="ocr-engine-benchmark", tag="RESEARCH", dot="#A78BFA", title="OCR Benchmark",
         sub="Open-source OCR vs AWS Textract", metric="Same accuracy at ~3% of the cost",
         chips=["Tesseract", "Lambda", "Qwen3-VL"]),
    dict(key="obd", img="car-obd-dashboard", tag="OPEN SOURCE", dot=GREEN, title="CAR OBD Dashboard",
         sub="Live car data from a ₹500 scanner", metric="Hidden Hyundai data, decoded",
         chips=["Python", "python-OBD", "Bluetooth"]),
    dict(key="masker", img="masker-pii-redaction", tag="LIVE DEMO", dot=TEAL, title="Masker",
         sub="PII redaction for medical documents", metric="Every page, every field, blacked out",
         chips=["Google Vision", "Gemini", "Firebase"]),
    dict(key="billsonic", img="bill-sonic", tag="LIVE", dot=ROSE, title="Bill Sonic",
         sub="Point-of-sale app for small shops", metric="Android, iOS and web from one codebase",
         chips=["React Native", "Expo", "Firebase"]),
]

# ----------------------------------------------------------------- research rows
PAPERS = [
    ("r1", "2026", "On-Demand Multimodal RAG: A Cost-Efficient Approach to Document Analysis with Selective Page Rendering",
     "IEEE IECS · BHOPAL"),
    ("r2", "2026", "Efficient Vector Database Management in Retrieval-Augmented Generation Systems: A Selective Embedding Update Approach",
     "IEEE RAEEUCCI · CHENNAI"),
    ("r3", "2026", "Leveraging Deep Neural Networks for Enhanced Otitis Media Diagnosis", "IEEE ESIC · BHUBANESWAR"),
    ("r4", "2026", "EfficientNet-DR: A Deep Learning Approach for Diabetic Retinopathy Detection and Classification",
     "IEEE ESIC · BHUBANESWAR"),
    ("r5", "2024", "Towards Insider Threat Resilience: A Proposed Mitigation Model", "IEEE ESIC · BHUBANESWAR"),
]


def paper(i, key, year, title, venue):
    tx, tmax, size, lh = 150, W - 150 - 76, 24, 32
    head, _, rest = title.partition(":")
    # the part before the colon is gold; wrap the rest after it
    words = [(w, True) for w in (head + ":").split()] + [(w, False) for w in rest.split()] if rest else [(w, False) for w in title.split()]
    lines, cur = [], []
    for w in words:
        trial = " ".join(x for x, _ in cur + [w])
        if cur and tw(trial, size, 500) > tmax:
            lines.append(cur)
            cur = [w]
        else:
            cur.append(w)
    lines.append(cur)
    out = []
    for k, ln in enumerate(lines):
        x = tx
        for word, gold in ln:
            out.append(text(x, 62 + k * lh, word, size, GOLD_SOFT if gold else TEXT, 700 if gold else 500))
            x += tw(word + " ", size, 700 if gold else 500)
    y_venue = 62 + (len(lines) - 1) * lh + 38
    H = y_venue + 32
    left = (
        f'<rect x="24" y="24" width="102" height="{H - 48}" rx="16" fill="{CARD2}" stroke="{LINE}"/>'
        + text(75, H / 2 + 4, year, 30, GOLD, 700, anchor="middle")
        + text(75, H / 2 + 30, "IEEE", 15, MUTED, mono=True, anchor="middle")
    )
    inner = left + "".join(out) + text(tx, y_venue, venue, 17, MUTED, mono=True) + stroke_icon("arrow", W - 56, 30, 26, DIM)
    sdefs, sh = shine_band(f"ps{key}", H, delay=3 + i * .5, period=12, width=120)
    cdefs, frame = card_frame(W, H, f"p{key}", inner + sh, rx=20)
    return svg(W, H, f'<g style="{anim("slide", .7, .1 + i * .12)}">{frame}</g>', title, defs=sdefs + cdefs)


# ----------------------------------------------------------------- journey
JOBS = [
    ("ganit", "AI/ML Engineer", "Ganit Inc", "SEP 2025 – NOW",
     "Gen AI products end to end: RAG, LLM agents, computer vision, and ML for BFSI and FMCG clients", True),
    ("hitwicket", "Technical Growth Analyst", "Hitwicket", "DEC 2024 – AUG 2025",
     "Cricket playable ads on Unity Ads, AppLovin and Google Ads: 7M+ impressions, 40K+ installs", False),
    ("youtube", "Creator", "NavyGeeks on YouTube", "2021 – NOW",
     "Tech explainers and tutorials in plain language", True),
]
CAMPUS = [
    ("hackclub", "iOS App Developer", "HackClub VIT", "2023–24"),
    ("ethnus", "Full Stack Intern (MERN)", "Ethnus Codemithra", "2023"),
    ("microsoft", "Content Lead & Podcaster", "Microsoft Innovations Club", "2022–24"),
    ("ecell", "Videographer & Editor", "E-Cell VIT", "2022–23"),
]


def logo(name, x, y, size, cid):
    return (
        f'<clipPath id="{cid}"><rect x="{x}" y="{y}" width="{size}" height="{size}" rx="{size * .24:.0f}"/></clipPath>',
        f'<image x="{x}" y="{y}" width="{size}" height="{size}" href="{data_uri(SRC / "logos" / f"{name}.png")}" clip-path="url(#{cid})"/>'
        f'<rect x="{x}" y="{y}" width="{size}" height="{size}" rx="{size * .24:.0f}" fill="none" stroke="#fff" stroke-opacity=".12"/>',
    )


def journey():
    defs, body = [], []
    tx, y = 122, PAD
    spine = []
    for k, (lg, role, org, when, desc, now) in enumerate(JOBS):
        d, im = logo(lg, PAD, y, 66, f"jl{k}")
        defs.append(d)
        spine.append(y + 33)
        now_pill = ""
        if now:
            nx = tx + tw(role, 28, 700) + 16
            now_pill = (
                f'<rect x="{nx:.1f}" y="{y + 4}" width="66" height="28" rx="14" fill="{GREEN}" fill-opacity=".12" stroke="{GREEN}" stroke-opacity=".6"/>'
                f'<circle cx="{nx + 16:.1f}" cy="{y + 18}" r="4" fill="{GREEN}"/>'
                + text(nx + 26, y + 24, "NOW", 14, GREEN, mono=True)
            )
        dl = wrap(desc, 21, W - tx - PAD)
        body.append(
            f'<g style="{anim("slide", .7, .2 + k * .25)}">{im}'
            + text(tx, y + 27, role, 28, TEXT, 700) + now_pill
            + text(tx, y + 60, org, 22, GOLD_SOFT, 500)
            + text(tx + tw(org, 22, 500) + 14, y + 60, when, 16, MUTED, mono=True)
            + "".join(text(tx, y + 92 + j * 29, s, 21, MUTED) for j, s in enumerate(dl))
            + "</g>"
        )
        y += 92 + (len(dl) - 1) * 29 + 40
    body.insert(0, f'<path d="M{PAD + 33} {spine[0]}V{spine[-1]}" stroke="{GOLD}" stroke-opacity=".35" stroke-width="2" stroke-dasharray="4 6"/>')
    # campus
    body.append(f'<rect x="{PAD}" y="{y}" width="{W - 2 * PAD}" height="1" fill="{LINE}"/>')
    body.append(text(PAD, y + 42, "ON CAMPUS", 17, GOLD, mono=True))
    y += 66
    for k, (lg, role, org, when) in enumerate(CAMPUS):
        d, im = logo(lg, PAD, y, 52, f"cl{k}")
        defs.append(d)
        body.append(
            f'<g style="{anim("up", .7, 1.0 + k * .12)}">{im}'
            + text(PAD + 70, y + 23, role, 22, TEXT, 700)
            + text(PAD + 70, y + 48, org, 19, MUTED) + text(PAD + 70 + tw(org, 19) + 12, y + 48, when, 16, DIM, mono=True)
            + "</g>"
        )
        y += 72
    # education
    y += 8
    body.append(f'<rect x="{PAD}" y="{y}" width="{W - 2 * PAD}" height="1" fill="{LINE}"/>')
    body.append(text(PAD, y + 42, "EDUCATION", 17, GOLD, mono=True))
    y += 66
    d, im = logo("vit", PAD, y, 62, "vitl")
    defs.append(d)
    body.append(
        f'<g style="{anim("up", .7, 1.6)}">{im}'
        + text(PAD + 80, y + 26, "B.Tech, Computer Science & Engineering", 24, TEXT, 700)
        + text(PAD + 80, y + 55, "Vellore Institute of Technology", 20, GOLD_SOFT, 500)
        + text(PAD + 80 + tw("Vellore Institute of Technology", 20, 500) + 12, y + 55, "2021–25 · CGPA 8.3", 16, MUTED, mono=True)
        + "</g>"
    )
    H = y + 62 + PAD
    cdefs, frame = card_frame(W, H, "jc", "".join(body), rx=26)
    return svg(W, H, frame, "Experience and education", defs="".join(defs) + cdefs)


# ----------------------------------------------------------------- tech stack
STACK = [
    ("GEN AI", [("langchain", "LangChain"), ("langgraph", "LangGraph"), ("claude", "Claude"), ("googlegemini", "Gemini"),
                ("modelcontextprotocol", "MCP"), ("huggingface", "Hugging Face"), ("aws", "Bedrock")]),
    ("ML & VISION", [("python", "Python"), ("scikitlearn", "scikit-learn"), ("pandas", "pandas"), ("numpy", "NumPy"),
                     ("opencv", "OpenCV"), ("intel", "OpenVINO"), ("databricks", "Databricks"), ("mlflow", "MLflow")]),
    ("BACKEND", [("fastapi", "FastAPI"), ("nodedotjs", "Node.js"), ("postgresql", "PostgreSQL"), ("mongodb", "MongoDB")]),
    ("APPS", [("react", "React Native"), ("expo", "Expo"), ("typescript", "TypeScript"), ("swift", "Swift"),
              ("kotlin", "Kotlin"), ("android", "Android")]),
    ("CLOUD", [("aws", "AWS"), ("googlecloud", "Google Cloud"), ("firebase", "Firebase"), ("vercel", "Vercel")]),
]
def readable(hexc):
    """Brand colours too dark for the navy card become light grey."""
    r, g, b = (int(hexc[i:i + 2], 16) for i in (0, 2, 4))
    return "#E5E7EB" if 0.2126 * r + 0.7152 * g + 0.0722 * b < 70 else f"#{hexc}"


def fit(s, size, maxw, weight=400):
    """Largest size (down to 70%) at which s fits in maxw."""
    while tw(s, size, weight) > maxw and size > 12:
        size -= 0.5
    return size


def stack():
    cols, gap, ph = 4, 12, 58
    pw = (W - 2 * PAD - (cols - 1) * gap) / cols
    y, body, n = PAD - 4, [], 0
    for cat, items in STACK:
        body.append(text(PAD, y + 22, cat, 17, GOLD, mono=True))
        y += 38
        for k, (ic, label) in enumerate(items):
            x = PAD + (k % cols) * (pw + gap)
            yy = y + (k // cols) * (ph + gap)
            if ic == "aws":
                glyph = aws_mark(x + 10, yy + 12, 36)
            else:
                glyph = si(ic, x + 14, yy + 15, 28, readable(ICONS[ic]["hex"]))
            body.append(
                f'<g class="fb" style="{anim("pop", .55, .15 + n * .035)}">'
                f'<rect x="{x:.1f}" y="{yy}" width="{pw:.1f}" height="{ph}" rx="14" fill="{CARD2}" stroke="{LINE}"/>'
                + glyph + text(x + 54, yy + 36, label, fit(label, 19, pw - 64, 500), TEXT, 500) + "</g>"
            )
            n += 1
        y += ((len(items) - 1) // cols + 1) * (ph + gap) + 14
    H = y + PAD - 18
    cdefs, frame = card_frame(W, H, "sc", "".join(body), rx=26)
    return svg(W, H, frame, "Tech stack", defs=cdefs)


# ----------------------------------------------------------------- certifications
CERTS = [
    ("aws", "AWS Certified", "Solutions Architect", "ASSOCIATE", True),
    ("claude", "Claude Certified", "Architect", "ANTHROPIC", True),
    ("aws", "AWS Certified", "AI Practitioner", "AWS", False),
    ("aws", "AWS Certified", "Cloud Practitioner", "AWS", False),
    ("spark", "OpenAI", "Technical Practitioner", "OPENAI", False),
    ("spark", "ChatGPT", "Deployment Practitioner", "OPENAI", False),
]


def certs():
    gap = 14
    cw, ch_ = (W - 2 * PAD - gap) / 2, 116
    body = []
    for k, (ic, l1, l2, issuer, star) in enumerate(CERTS):
        x, y = PAD + (k % 2) * (cw + gap), PAD + (k // 2) * (ch_ + gap)
        if ic == "aws":
            glyph = aws_mark(x + 18, y + 30, 50)
        elif ic == "claude":
            glyph = si("claude", x + 22, y + 34, 44)
        else:
            glyph = stroke_icon("spark", x + 20, y + 34, 46, "#10A37F", sw=2.2)
        body.append(
            f'<g class="fb" style="{anim("swing", .8, .15 + k * .1)}">'
            f'<rect x="{x:.1f}" y="{y}" width="{cw:.1f}" height="{ch_}" rx="18" fill="{CARD2}" stroke="{GOLD if star else LINE}" stroke-opacity="{.7 if star else 1}"/>'
            + glyph
            + text(x + 88, y + 40, l1, 18, MUTED, 500)
            + text(x + 88, y + 70, l2, fit(l2, 23, cw - 88 - 18, 700), TEXT, 700)
            + text(x + 88, y + 96, issuer, 14, DIM, mono=True)
            + (f'<circle cx="{x + cw - 22:.1f}" cy="{y + 22}" r="5" fill="{GOLD}"/>' if star else "")
            + "</g>"
        )
    y = PAD + 3 * (ch_ + gap) + 6
    extras = ["Google Cloud Foundations · IIT Kharagpur · top 5%", "NPTEL · IIT Kanpur · 97 & 100/100", "5-star HackerRank"]
    chp, h = chips(PAD, y, extras, W - 2 * PAD, size=16, gap=10, color=TEXT)
    body.append(f'<g style="{anim("fade", .8, .9)}">{chp}</g>')
    H = y + h + PAD
    cdefs, frame = card_frame(W, H, "cc", "".join(body), rx=26)
    return svg(W, H, frame, "Certifications", defs=cdefs)


# ----------------------------------------------------------------- footer
def footer():
    H = 330
    adefs, aur = aurora(W, H, "f", .9)
    mail = "navygeeks@gmail.com"
    mw = tw(mail, 24, mono=True)
    body = (
        aur
        + f'<g style="{anim("up", .9, .2)}">' + text(W / 2, 128, "Let's build something.", 54, TEXT, 700, anchor="middle") + "</g>"
        + f'<g style="{anim("up", .9, .4)}">' + text(W / 2, 172, "GEN AI · ML · APPS", 18, GOLD, mono=True, anchor="middle") + "</g>"
        + f'<g style="{anim("fade", .9, .7)}">'
        + stroke_icon("mail", W / 2 - mw / 2 - 20, 204, 28, GOLD)
        + text(W / 2 + 20, 227, mail, 24, TEXT, mono=True, anchor="middle")
        + "</g>"
        + f'<g style="{anim("fade", 1.2, 1.1)}">'
        + text(W / 2, 288, "“Life's a movie. You're the director and the protagonist.”", 21, MUTED, anchor="middle")
        + "</g>"
    )
    cdefs, frame = card_frame(W, H, "fc", body, rx=26, bg=BG)
    return svg(W, H, frame, "Let's build something. navygeeks@gmail.com", defs=adefs + cdefs)


# ----------------------------------------------------------------- build
def main():
    if OUT.exists():
        for old in OUT.glob("*.svg"):
            old.unlink()
    print("cards/")
    write("hero.svg", hero())
    for i, (key, label, icon) in enumerate(BUTTONS):
        write(f"btn-{key}.svg", button(i, key, label, icon))
    write("stats.svg", stats())
    for num, slug, title in [("01", "work", "Featured work"), ("02", "research", "Research"),
                             ("03", "journey", "Journey"), ("04", "stack", "Tech stack"),
                             ("05", "certs", "Certifications")]:
        for mode in ("dark", "light"):
            write(f"h-{slug}-{mode}.svg", header(num, title, mode))
    for p in FLAGSHIPS:
        write(f"p-{p['key']}.svg", flagship(p))
    for i, p in enumerate(COMPACT):
        write(f"p-{p['key']}.svg", compact(i, p))
    for i, p in enumerate(PAPERS):
        write(f"paper-{p[0]}.svg", paper(i, *p))
    write("journey.svg", journey())
    write("stack.svg", stack())
    write("certs.svg", certs())
    write("footer.svg", footer())


if __name__ == "__main__":
    main()
