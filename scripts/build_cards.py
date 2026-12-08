#!/usr/bin/env python3
"""Draws every card in the profile README as an SVG.

GitHub shows README images through <img>, which runs an SVG's own <style> block
but never scripts or outside requests. So fonts, photos and logos are embedded
as data URIs. Only the hero moves (a short entrance), and not at all under
prefers-reduced-motion.

    pip install fonttools brotli
    python3 scripts/build_cards.py           # cards into cards/
    STATIC=1 python3 scripts/build_cards.py  # hero without its entrance, for screenshots

The look follows navygeeks.in (navy, gold, Space Grotesk) and the anti-slop
rules of impeccable, taste-skill and hallmark: flat grounds, no purple, no
eyebrow labels, no section numbers, no stat tiles, no glow or shine, one
moment of motion.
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
# From navygeeks.in: deep navy ground, one gold accent, Space Grotesk.
BG, CARD, LINE = "#06121A", "#0A1A22", "#1E3A45"
GOLD, GOLD_SOFT = "#EAB308", "#FDE68A"
TEXT, BODY, MUTED = "#F3F4F6", "#C9D3DA", "#9FB0BD"
ICON = "#C9D3DA"  # every logo in one colour, so no brand purple leaks in


def b64(path):
    return base64.b64encode(Path(path).read_bytes()).decode()


def data_uri(path):
    mime = {".jpg": "image/jpeg", ".png": "image/png"}[Path(path).suffix]
    return f"data:{mime};base64,{b64(path)}"


FONT_CSS = (
    f"@font-face{{font-family:'SG';font-weight:300 700;unicode-range:U+0000-20B8,U+20BA-FFFF;"
    f"src:url(data:font/woff2;base64,{b64(FONTS / 'space-grotesk-latin.woff2')}) format('woff2')}}"
    f"@font-face{{font-family:'SG';font-weight:300 700;unicode-range:U+20B9;"
    f"src:url(data:font/woff2;base64,{b64(FONTS / 'space-grotesk-rupee.woff2')}) format('woff2')}}"
)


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


def tw(s, size, weight=400):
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


def fit(s, size, maxw, weight=400):
    """Largest size (down to 12) at which s fits in maxw."""
    while tw(s, size, weight) > maxw and size > 12:
        size -= 0.5
    return size


ICONS = json.loads((SRC / "icons.json").read_text())

# ----------------------------------------------------------------- svg helpers
CSS = """
@keyframes rise{from{opacity:0;transform:translateY(18px)}to{opacity:1;transform:none}}
@keyframes fade{from{opacity:0}to{opacity:1}}
.t{font-family:'SG',system-ui,sans-serif}
@media (prefers-reduced-motion:reduce){*{animation:none!important}}
"""


def svg(w, h, body, title, defs=""):
    css = FONT_CSS + CSS + ("*{animation:none!important}" if STATIC else "")
    return (
        f'<svg xmlns="http://www.w3.org/2000/svg" xmlns:xlink="http://www.w3.org/1999/xlink" '
        f'viewBox="0 0 {w} {h}" width="{w}" height="{h}" role="img" aria-label="{escape(title)}">'
        f"<title>{escape(title)}</title><defs><style>{css}</style>{defs}</defs>{body}</svg>"
    )


def anim(name, dur, delay=0.0):
    # exponential ease-out (expo), the only easing on the page
    return f"animation:{name} {dur}s cubic-bezier(.16,1,.3,1) {delay:.2f}s both"


def text(x, y, s, size, fill=TEXT, weight=400, anchor="start", style=""):
    st = f' style="{style}"' if style else ""
    return (
        f'<text x="{x:.1f}" y="{y:.1f}" class="t" font-size="{size}" font-weight="{weight}" fill="{fill}" '
        f'text-anchor="{anchor}"{st}>{escape(s)}</text>'
    )


def lines(x, y, rows, size, lh, fill, weight=400):
    return "".join(text(x, y + k * lh, s, size, fill, weight) for k, s in enumerate(rows))


def si(name, x, y, size, fill=ICON):
    """A Simple Icons logo (24x24 paths) at x,y."""
    k = size / 24
    return f'<path transform="translate({x:.1f} {y:.1f}) scale({k:.4f})" d="{ICONS[name]["path"]}" fill="{fill}"/>'


def stroke_icon(kind, x, y, size, color=ICON, sw=2):
    """Small line icons drawn on a 24px grid."""
    paths = {
        "globe": "M12 3a9 9 0 1 0 0 18 9 9 0 0 0 0-18zM3 12h18M12 3c2.6 2.6 3.8 5.6 3.8 9s-1.2 6.4-3.8 9c-2.6-2.6-3.8-5.6-3.8-9S9.4 5.6 12 3z",
        "mail": "M4 5h16a1 1 0 0 1 1 1v12a1 1 0 0 1-1 1H4a1 1 0 0 1-1-1V6a1 1 0 0 1 1-1zM3.5 6.5 12 13l8.5-6.5",
        "spark": "M12 3c.6 4.6 2.4 6.4 7 7-4.6.6-6.4 2.4-7 7-.6-4.6-2.4-6.4-7-7 4.6-.6 6.4-2.4 7-7z",
    }
    k = size / 24
    return (
        f'<path transform="translate({x:.1f} {y:.1f}) scale({k:.4f})" d="{paths[kind]}" fill="none" '
        f'stroke="{color}" stroke-width="{sw}" stroke-linecap="round" stroke-linejoin="round" '
        f'vector-effect="non-scaling-stroke"/>'
    )


def aws_mark(x, y, size, color=ICON):
    """'aws' wordmark with the smile, since Simple Icons no longer ships it."""
    k = size / 40
    return (
        f'<g transform="translate({x:.1f} {y:.1f}) scale({k:.3f})" fill="none" stroke="{color}" stroke-width="3" '
        f'stroke-linecap="round" stroke-linejoin="round">'
        f'<text x="20" y="22" class="t" font-weight="700" font-size="21" fill="{color}" stroke="none" text-anchor="middle">aws</text>'
        f'<path d="M5 28c9 6 21 6 30 0M30 25.5l5.5 2.3-2 5.3"/></g>'
    )


def panel(w, h, cid, inner, rx=20, bg=CARD):
    """A flat navy panel with a hairline edge. No glow, no gradient."""
    return (
        f'<clipPath id="{cid}"><rect width="{w}" height="{h}" rx="{rx}"/></clipPath>',
        f'<g clip-path="url(#{cid})"><rect width="{w}" height="{h}" fill="{bg}"/>{inner}</g>'
        f'<rect x=".5" y=".5" width="{w - 1}" height="{h - 1}" rx="{rx}" fill="none" stroke="{LINE}"/>',
    )


def image(x, y, w, h, path, rx=12, cid="img"):
    return (
        f'<clipPath id="{cid}"><rect x="{x}" y="{y}" width="{w}" height="{h}" rx="{rx}"/></clipPath>',
        f'<image x="{x}" y="{y}" width="{w}" height="{h}" href="{data_uri(path)}" preserveAspectRatio="xMidYMid slice" clip-path="url(#{cid})"/>'
        f'<rect x="{x + .5}" y="{y + .5}" width="{w - 1}" height="{h - 1}" rx="{rx}" fill="none" stroke="#ffffff" stroke-opacity=".08"/>',
    )


def write(name, content):
    OUT.mkdir(exist_ok=True)
    (OUT / name).write_text(content)
    print(f"  {name:28s} {len(content) / 1024:6.1f} KB")


# Every full-width card is 800 units wide and shown at 100% width, so text keeps
# the same proportion on a laptop (~830 px) and on a phone (~350 px). Body text
# is 20+ units, which is about 9-10 px on a phone.
W = 800
PAD = 40


# ----------------------------------------------------------------- hero
# The page's one moment of motion: the name rises in, then the rest fades up.
BIO = ("AI/ML engineer at Ganit Inc. I build Gen AI products for banking and FMCG "
       "clients, and I have five papers published with IEEE.")


def hero():
    H = 400
    px, py, pw, ph = 556, 50, 204, 268
    pdefs, photo = image(px, py, pw, ph, SRC / "photo.jpg", rx=16, cid="photo")
    bio = wrap(BIO, 24, px - 50 - 44)
    body = (
        f'<g style="{anim("rise", 1.1, .1)}">{text(48, 118, "Navyansh", 80, GOLD, 700)}</g>'
        f'<g style="{anim("rise", 1.1, .22)}">{text(48, 198, "Kothari", 80, GOLD, 700)}</g>'
        f'<g style="{anim("fade", 1.2, .6)}">{lines(50, 254, bio, 24, 34, BODY)}</g>'
        f'<g style="{anim("fade", 1.4, .35)}">{photo}</g>'
    )
    cdefs, frame = panel(W, H, "hc", body, rx=24, bg=BG)
    return svg(W, H, frame, "Navyansh Kothari. " + BIO, defs=pdefs + cdefs)


# ----------------------------------------------------------------- link buttons
BUTTONS = [
    ("website", "Website", lambda x, y: stroke_icon("globe", x, y, 24, GOLD)),
    ("linkedin", "LinkedIn", lambda x, y: f'<rect x="{x}" y="{y}" width="24" height="24" rx="5" fill="#0A66C2"/>'
        f'<text x="{x + 12}" y="{y + 18.5}" class="t" font-weight="700" font-size="16" fill="#fff" text-anchor="middle">in</text>'),
    ("youtube", "YouTube", lambda x, y: si("youtube", x, y, 24, "#FF0033")),
    ("instagram", "Instagram", lambda x, y: si("instagram", x, y, 24, "#F77737")),
    ("scholar", "Scholar", lambda x, y: si("googlescholar", x, y, 24, "#5B9CFF")),
    ("orcid", "ORCID", lambda x, y: si("orcid", x, y, 24, "#A6CE39")),
    ("email", "Email", lambda x, y: stroke_icon("mail", x, y, 24, GOLD)),
]


def button(key, label, icon):
    bw, bh = 52 + tw(label, 20, 500) + 22, 56
    cdefs, frame = panel(bw, bh, f"b{key}", icon(18, 16) + text(52, 35, label, 20, TEXT, 500), rx=28)
    return svg(bw, bh, frame, label, defs=cdefs)


# ----------------------------------------------------------------- section headers
def header(title, mode):
    H = 76
    fg, rule = (TEXT, LINE) if mode == "dark" else ("#0F172A", "#D0D7DE")
    body = text(2, 50, title, 38, fg, 700) + f'<rect x="2" y="{H - 2}" width="{W - 4}" height="1.5" fill="{rule}"/>'
    return svg(W, H, body, title)


# ----------------------------------------------------------------- project cards
def flagship(p):
    iw = W - 2 * PAD
    ih = round(iw / 2)
    idefs, img = image(PAD, PAD, iw, ih, SRC / "projects" / f"{p['img']}.jpg", rx=14, cid=f"fi{p['key']}")
    y = PAD + ih + 66
    out = [img, text(PAD, y, p["title"], 50, TEXT, 700)]
    sub = wrap(p["sub"], 26, iw, 500)
    out.append(lines(PAD, y + 44, sub, 26, 34, GOLD_SOFT, 500))
    y += 44 + (len(sub) - 1) * 34 + 46
    desc = wrap(p["desc"], 22, iw)
    out.append(lines(PAD, y, desc, 22, 32, BODY))
    y += (len(desc) - 1) * 32 + 44
    stack = wrap(p["stack"], 19, iw)
    out.append(lines(PAD, y, stack, 19, 28, MUTED))
    H = y + (len(stack) - 1) * 28 + PAD
    cdefs, frame = panel(W, H, f"f{p['key']}", "".join(out), rx=24)
    return svg(W, H, frame, f"{p['title']}: {p['sub']}", defs=idefs + cdefs)


def compact(p):
    """Picture on the left, the essentials on the right."""
    iw, ih = 320, 180
    x0 = PAD - 10
    tx = x0 + iw + 30
    tmax = W - tx - PAD + 10
    idefs, img = image(x0, x0, iw, ih, SRC / "projects" / f"{p['img']}.jpg", rx=12, cid=f"ci{p['key']}")
    size = fit(p["title"], 32, tmax, 700)
    y = x0 + 30
    out = [img, text(tx, y, p["title"], size, TEXT, 700)]
    sub = wrap(p["sub"], 21, tmax)
    out.append(lines(tx, y + 36, sub, 21, 29, BODY))
    y += 36 + (len(sub) - 1) * 29 + 38
    res = wrap(p["result"], 21, tmax, 500)
    out.append(lines(tx, y, res, 21, 29, GOLD_SOFT, 500))
    y += (len(res) - 1) * 29 + 34
    out.append(text(tx, y, p["stack"], fit(p["stack"], 18, tmax), MUTED))
    H = max(x0 + ih + x0, y + x0 + 4)
    cdefs, frame = panel(W, H, f"c{p['key']}", "".join(out), rx=20)
    return svg(W, H, frame, f"{p['title']}: {p['sub']}", defs=idefs + cdefs)


FLAGSHIPS = [
    dict(key="dialsonic", img="dialsonic", title="DialSonic",
         sub="An AI calling agent that runs on your Android phone",
         desc="Gemini Live answers and places real calls from your own SIM. Ask it to find five battery "
              "shops in Chennai, get their prices and negotiate. It calls each shop, then calls you back "
              "with what it found. It speaks 70+ languages, costs about ₹2 a minute and needs no server.",
         stack="Kotlin, React Native, Gemini Live, MCP, Firebase"),
    dict(key="vedicflow", img="vedicflow", title="VedicFlow",
         sub="A Hindu calendar and Panchang app, live on the App Store and Google Play",
         desc="Your phone works out the day's Panchang, Choghadiya and Rahu Kaal from where you are, and "
              "alerts you before they start. It also has festivals, muhurat, Kundli matching and a "
              "108-bead mala. One React Native codebase runs on both stores.",
         stack="React Native, Expo, TypeScript, Firebase, Gemini"),
]

COMPACT = [
    dict(key="cctv", img="cctv-iq-face-attendance", title="CCTV IQ",
         sub="Takes attendance by recognising faces on office cameras.",
         result="Cut the time per frame from 9.86 s to 0.31 s.",
         stack="InsightFace, OpenVINO, Bedrock"),
    dict(key="geoscout", img="geoscout-iq", title="GeoScout IQ",
         sub="Rates a spot for a new ATM, bank branch or store.",
         result="Gives a go, caution or avoid call in about 30 s.",
         stack="Google Maps, H3, Gemini"),
    dict(key="ocr", img="ocr-engine-benchmark", title="OCR Benchmark",
         sub="Tests open-source OCR against AWS Textract.",
         result="Matched Textract's accuracy at about 3% of the cost.",
         stack="Tesseract, Lambda, Qwen3-VL"),
    dict(key="obd", img="car-obd-dashboard", title="CAR OBD Dashboard",
         sub="Live car data from a ₹500 Bluetooth scanner.",
         result="Decodes Hyundai data that generic apps can't read.",
         stack="Python, python-OBD, Bluetooth"),
    dict(key="masker", img="masker-pii-redaction", title="Masker",
         sub="A redaction tool for medical documents.",
         result="Finds personal details on every page and blacks them out.",
         stack="Google Vision, Gemini, Firebase"),
    dict(key="billsonic", img="bill-sonic", title="Bill Sonic",
         sub="A point-of-sale app for small shops.",
         result="Runs on Android, iOS and the web from one codebase.",
         stack="React Native, Expo, Firebase"),
]

# ----------------------------------------------------------------- research rows
PAPERS = [
    ("r1", "2026", "On-Demand Multimodal RAG: A Cost-Efficient Approach to Document Analysis with Selective Page Rendering",
     "IEEE IECS, Bhopal"),
    ("r2", "2026", "Efficient Vector Database Management in Retrieval-Augmented Generation Systems: A Selective Embedding Update Approach",
     "IEEE RAEEUCCI, Chennai"),
    ("r3", "2026", "Leveraging Deep Neural Networks for Enhanced Otitis Media Diagnosis", "IEEE ESIC, Bhubaneswar"),
    ("r4", "2026", "EfficientNet-DR: A Deep Learning Approach for Diabetic Retinopathy Detection and Classification",
     "IEEE ESIC, Bhubaneswar"),
    ("r5", "2024", "Towards Insider Threat Resilience: A Proposed Mitigation Model", "IEEE ESIC, Bhubaneswar"),
]


def paper(key, year, title, venue):
    tx = 128
    rows = wrap(title, 23, W - tx - PAD, 500)
    y = 56
    body = (
        text(PAD, y, year, 23, GOLD, 700)
        + lines(tx, y, rows, 23, 32, TEXT, 500)
        + text(tx, y + (len(rows) - 1) * 32 + 34, venue, 19, MUTED)
    )
    H = y + (len(rows) - 1) * 32 + 34 + 30
    cdefs, frame = panel(W, H, f"p{key}", body, rx=16)
    return svg(W, H, frame, f"{title} ({venue}, {year})", defs=cdefs)


# ----------------------------------------------------------------- journey
JOBS = [
    ("ganit", "AI/ML Engineer", "Ganit Inc", "Sep 2025 – now",
     "I build Gen AI products for banking and FMCG clients: RAG systems, LLM agents, computer vision and ML models."),
    ("hitwicket", "Technical Growth Analyst", "Hitwicket", "Dec 2024 – Aug 2025",
     "Made playable cricket ads for Unity Ads, AppLovin and Google Ads. They got 7M+ impressions and 40K+ installs."),
    ("youtube", "Creator", "NavyGeeks on YouTube", "2021 – now",
     "I explain tech and make tutorials on my own channel."),
]
CAMPUS = [
    ("hackclub", "iOS App Developer", "HackClub VIT", "2023–24"),
    ("ethnus", "Full Stack Intern (MERN)", "Ethnus Codemithra", "2023"),
    ("microsoft", "Content Lead and Podcaster", "Microsoft Innovations Club", "2022–24"),
    ("ecell", "Videographer and Editor", "E-Cell VIT", "2022–23"),
]


def logo(name, x, y, size, cid):
    r = size * .22
    return (
        f'<clipPath id="{cid}"><rect x="{x}" y="{y}" width="{size}" height="{size}" rx="{r:.0f}"/></clipPath>',
        f'<image x="{x}" y="{y}" width="{size}" height="{size}" href="{data_uri(SRC / "logos" / f"{name}.png")}" clip-path="url(#{cid})"/>',
    )


def journey():
    defs, body = [], []
    tx, y = PAD + 84, PAD
    for k, (lg, role, org, when, desc) in enumerate(JOBS):
        d, im = logo(lg, PAD, y, 62, f"jl{k}")
        defs.append(d)
        dl = wrap(desc, 21, W - tx - PAD)
        body.append(
            im + text(tx, y + 26, role, 27, TEXT, 700)
            + text(tx, y + 58, org, 21, GOLD_SOFT, 500)
            + text(tx + tw(org, 21, 500) + 14, y + 58, when, 19, MUTED)
            + lines(tx, y + 92, dl, 21, 30, BODY)
        )
        y += 92 + (len(dl) - 1) * 30 + 42

    def subhead(y, label):
        return f'<rect x="{PAD}" y="{y}" width="{W - 2 * PAD}" height="1" fill="{LINE}"/>' + text(PAD, y + 46, label, 24, TEXT, 700)

    body.append(subhead(y, "On campus"))
    y += 72
    for k, (lg, role, org, when) in enumerate(CAMPUS):
        d, im = logo(lg, PAD, y, 50, f"cl{k}")
        defs.append(d)
        body.append(
            im + text(PAD + 68, y + 22, role, 21, TEXT, 700)
            + text(PAD + 68, y + 47, org, 19, BODY) + text(PAD + 68 + tw(org, 19) + 12, y + 47, when, 18, MUTED)
        )
        y += 70
    y += 8
    body.append(subhead(y, "Education"))
    y += 72
    d, im = logo("vit", PAD, y, 60, "vitl")
    defs.append(d)
    uni = "Vellore Institute of Technology"
    body.append(
        im + text(PAD + 80, y + 25, "B.Tech in Computer Science and Engineering", 23, TEXT, 700)
        + text(PAD + 80, y + 54, uni, 20, GOLD_SOFT, 500)
        + text(PAD + 80 + tw(uni, 20, 500) + 12, y + 54, "2021–25, CGPA 8.3", 18, MUTED)
    )
    H = y + 60 + PAD
    cdefs, frame = panel(W, H, "jc", "".join(body), rx=24)
    return svg(W, H, frame, "Experience and education", defs="".join(defs) + cdefs)


# ----------------------------------------------------------------- tech stack
STACK = [
    ("Gen AI", [("langchain", "LangChain"), ("langgraph", "LangGraph"), ("claude", "Claude"), ("googlegemini", "Gemini"),
                ("modelcontextprotocol", "MCP"), ("huggingface", "Hugging Face"), ("aws", "Bedrock")]),
    ("ML and vision", [("python", "Python"), ("scikitlearn", "scikit-learn"), ("pandas", "pandas"), ("numpy", "NumPy"),
                       ("opencv", "OpenCV"), ("intel", "OpenVINO"), ("databricks", "Databricks"), ("mlflow", "MLflow")]),
    ("Backend", [("fastapi", "FastAPI"), ("nodedotjs", "Node.js"), ("postgresql", "PostgreSQL"), ("mongodb", "MongoDB")]),
    ("Apps", [("react", "React Native"), ("expo", "Expo"), ("typescript", "TypeScript"), ("swift", "Swift"),
              ("kotlin", "Kotlin"), ("android", "Android")]),
    ("Cloud", [("aws", "AWS"), ("googlecloud", "Google Cloud"), ("firebase", "Firebase"), ("vercel", "Vercel")]),
]


def stack():
    """One row per area: the area's name, then its tools as plain logo and label pairs."""
    lx, ix = PAD, PAD + 160
    right = W - PAD
    y, body = PAD - 6, []
    for k, (cat, items) in enumerate(STACK):
        if k:
            body.append(f'<rect x="{PAD}" y="{y}" width="{W - 2 * PAD}" height="1" fill="{LINE}"/>')
        y += 22
        body.append(text(lx, y + 26, cat, 21, TEXT, 700))
        x = ix
        for ic, label in items:
            gw = 40 if ic == "aws" else 32
            w = gw + tw(label, 20, 500)
            if x + w > right and x > ix:
                x, y = ix, y + 44
            glyph = aws_mark(x - 4, y + 2, 34) if ic == "aws" else si(ic, x, y + 6, 24)
            body.append(glyph + text(x + gw, y + 26, label, 20, BODY, 500))
            x += w + 24
        y += 44 + 12
    H = y + PAD - 18
    cdefs, frame = panel(W, H, "sc", "".join(body), rx=24)
    return svg(W, H, frame, "Tech stack", defs=cdefs)


# ----------------------------------------------------------------- certifications
CERTS = [
    ("aws", "Solutions Architect Associate", "AWS Certified"),
    ("claude", "Claude Certified Architect", "Anthropic"),
    ("aws", "AI Practitioner", "AWS Certified"),
    ("aws", "Cloud Practitioner", "AWS Certified"),
    ("spark", "Technical Practitioner", "OpenAI"),
    ("spark", "ChatGPT Deployment Practitioner", "OpenAI"),
]
ALSO = ("Also: Google Cloud Foundations from IIT Kharagpur (top 5%), two NPTEL courses from "
        "IIT Kanpur (97 and 100 out of 100) and a 5-star rating on HackerRank.")


def certs():
    colw, rowh = (W - 2 * PAD) / 2, 84
    body = []
    for k, (ic, name, issuer) in enumerate(CERTS):
        x, y = PAD + (k % 2) * colw, PAD + (k // 2) * rowh
        if ic == "aws":
            glyph = aws_mark(x - 2, y + 8, 44)
        elif ic == "claude":
            glyph = si("claude", x + 4, y + 12, 34)
        else:
            glyph = stroke_icon("spark", x + 3, y + 11, 36)
        body.append(
            glyph + text(x + 58, y + 26, name, fit(name, 21, colw - 70, 700), TEXT, 700)
            + text(x + 58, y + 54, issuer, 19, MUTED)
        )
    y = PAD + 3 * rowh + 4
    body.append(f'<rect x="{PAD}" y="{y}" width="{W - 2 * PAD}" height="1" fill="{LINE}"/>')
    also = wrap(ALSO, 20, W - 2 * PAD)
    body.append(lines(PAD, y + 42, also, 20, 30, BODY))
    H = y + 42 + (len(also) - 1) * 30 + PAD - 6
    cdefs, frame = panel(W, H, "cc", "".join(body), rx=24)
    return svg(W, H, frame, "Certifications", defs=cdefs)


# ----------------------------------------------------------------- footer
def footer():
    H = 250
    mail = "navygeeks@gmail.com"
    body = (
        text(48, 76, "Working on something in AI or apps? Write to me.", 24, BODY)
        + text(46, 146, mail, fit(mail, 56, W - 96, 700), GOLD, 700)
        + text(48, 206, "“Life's a movie. You're the director and the protagonist.”", 20, MUTED)
    )
    cdefs, frame = panel(W, H, "fc", body, rx=24, bg=BG)
    return svg(W, H, frame, f"Email {mail}", defs=cdefs)


# ----------------------------------------------------------------- build
def main():
    if OUT.exists():
        for old in OUT.glob("*.svg"):
            old.unlink()
    print("cards/")
    write("hero.svg", hero())
    for key, label, icon in BUTTONS:
        write(f"btn-{key}.svg", button(key, label, icon))
    for slug, title in [("work", "Featured work"), ("research", "Research"), ("journey", "Journey"),
                        ("stack", "Tech stack"), ("certs", "Certifications")]:
        for mode in ("dark", "light"):
            write(f"h-{slug}-{mode}.svg", header(title, mode))
    for p in FLAGSHIPS:
        write(f"p-{p['key']}.svg", flagship(p))
    for p in COMPACT:
        write(f"p-{p['key']}.svg", compact(p))
    for p in PAPERS:
        write(f"paper-{p[0]}.svg", paper(*p))
    write("journey.svg", journey())
    write("stack.svg", stack())
    write("certs.svg", certs())
    write("footer.svg", footer())


if __name__ == "__main__":
    main()
