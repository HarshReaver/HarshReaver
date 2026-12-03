"""Builds every image in the profile README (assets/*.svg).

    python tools/build.py          everything
    python tools/build.py --now    only the live parts, for the daily Action:
                                   the Binge Log tile (latest titles) and the LeetCode count

Needs: pip install fonttools brotli pillow
Every word is drawn as an outline from Barlow and Barlow Condensed (tools/fonts, SIL Open Font License),
so the images look the same on every machine. The city is the v3-glitch LinkedIn banner, set moving.
GitHub shows README images through <img>, so each SVG carries its own CSS animation, and reduced motion stops it.
"""
import base64, io, json, math, os, random, sys, unicodedata, urllib.request

from fontTools.pens.svgPathPen import SVGPathPen
from fontTools.ttLib import TTFont

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
OUT = os.path.join(ROOT, "assets")
TOOLS = os.path.join(ROOT, "tools")
W = 1584
BINGE = "https://binge.harver.in"
NIGHT, PANEL, INK = "#06061c", "#120a30", "#0b0716"
YELLOW, RED, CYAN, TEXT, MUTED, WHITE, LAMP = "#ffe14d", "#ff2d55", "#19e3ff", "#d9d4f5", "#b3acd9", "#ffffff", "#fff1c1"
REDUCED = "@media (prefers-reduced-motion: reduce) { * { animation: none !important; } }"
PATTERNS = """<pattern id="benday" width="6" height="6" patternUnits="userSpaceOnUse" patternTransform="rotate(45)"><rect width="6" height="6" fill="#120826"/><circle cx="3" cy="3" r="1.25" fill="#2c1758"/></pattern>
<pattern id="bendayFar" width="5" height="5" patternUnits="userSpaceOnUse" patternTransform="rotate(45)"><rect width="5" height="5" fill="#3a1466"/><circle cx="2.5" cy="2.5" r="1.4" fill="#7c2a88"/></pattern>
<pattern id="hatch" width="4" height="4" patternUnits="userSpaceOnUse" patternTransform="rotate(-35)"><rect width="1.3" height="4" fill="#000" fill-opacity="0.55"/></pattern>
<pattern id="grain" width="3" height="3" patternUnits="userSpaceOnUse"><circle cx="1.5" cy="1.5" r="0.55" fill="#fff" fill-opacity="0.05"/></pattern>"""


def f(v):
    return f"{v:.1f}".rstrip("0").rstrip(".")


def esc(s):
    return str(s).replace("&", "&amp;").replace('"', "&quot;").replace("<", "&lt;").replace(">", "&gt;")


DOC = {}  # glyph outlines used by the SVG being built: each letter is defined once, then reused


class Font:
    def __init__(self, path, prefix, number=0):
        self.prefix = prefix
        self.font = TTFont(path, fontNumber=number) if path.lower().endswith(".ttc") else TTFont(path)
        self.glyphs = self.font.getGlyphSet()
        self.cmap = self.font.getBestCmap()
        self.upm = self.font["head"].unitsPerEm
        self.hmtx = self.font["hmtx"]

    def clean(self, s):
        out = []
        for ch in str(s):
            if ord(ch) in self.cmap:
                out.append(ch)
            else:  # an accented letter falls back to the plain one; anything else is dropped
                d = unicodedata.normalize("NFKD", ch).encode("ascii", "ignore").decode()
                out.append("".join(c for c in d if ord(c) in self.cmap))
        return "".join(out)

    def width(self, s, size, track=0.0):
        s = self.clean(s)
        return sum(self.hmtx[self.cmap[ord(c)]][0] for c in s) * size / self.upm + track * max(len(s) - 1, 0)

    def fit(self, s, size, maxw, track=0.0):
        s = self.clean(s)
        if self.width(s, size, track) <= maxw:
            return s
        while s and self.width(s.rstrip() + "...", size, track) > maxw:
            s = s[:-1]
        return s.rstrip(" ,:;-") + "..."

    def wrap(self, s, size, maxw, track=0.0):
        lines, cur = [], ""
        for word in self.clean(s).split():
            t = f"{cur} {word}".strip()
            if not cur or self.width(t, size, track) <= maxw:
                cur = t
            else:
                lines.append(cur)
                cur = word
        return lines + ([cur] if cur else [])

    def path(self, s, size, x, y, anchor="start", track=0.0, **attrs):
        """A run of text: one scaled group that reuses each letter's outline (defined once per SVG)."""
        s = self.clean(s)
        x -= {"start": 0, "middle": self.width(s, size, track) / 2, "end": self.width(s, size, track)}[anchor]
        k = size / self.upm
        uses, adv = [], 0.0
        for ch in s:
            name = self.cmap[ord(ch)]
            gid = f"{self.prefix}{self.font.getGlyphID(name)}"
            if gid not in DOC:
                pen = SVGPathPen(self.glyphs, ntos=lambda v: str(round(v)))
                self.glyphs[name].draw(pen)
                DOC[gid] = pen.getCommands()
            if DOC[gid]:
                uses.append(f'<use href="#{gid}" x="{round(adv)}"/>')
            adv += self.hmtx[name][0] + track / k
        extra = "".join(f' {a.replace("_", "-")}="{v}"' for a, v in attrs.items())
        return f'<g transform="translate({f(x)} {f(y)}) scale({k:.5f} {-k:.5f})"{extra}>{"".join(uses)}</g>'

    def para(self, s, size, x, y, maxw, lh, anchor="start", **attrs):
        lines = self.wrap(s, size, maxw)
        return "".join(self.path(t, size, x, y + i * lh, anchor, **attrs) for i, t in enumerate(lines)), y + (len(lines) - 1) * lh


def save(name, parts):
    os.makedirs(OUT, exist_ok=True)
    data = "\n".join(parts)
    if DOC:  # the letters this image uses, each outline once
        glyphs = "".join(f'<path id="{g}" d="{d}"/>' for g, d in sorted(DOC.items()) if d)
        data = data[: data.rindex("</svg>")] + f"<defs>{glyphs}</defs>\n</svg>"
    DOC.clear()
    with open(os.path.join(OUT, name), "w", encoding="utf-8", newline="\n") as fh:
        fh.write(data + "\n")
    print(f"{name}: {len(data) // 1024} KB")


def svg(w, h, label, css=""):
    return [f'<svg xmlns="http://www.w3.org/2000/svg" xmlns:xlink="http://www.w3.org/1999/xlink" viewBox="0 0 {w} {h}" width="{w}" height="{h}" role="img" aria-label="{esc(label)}">',
            f"<style>{css}{REDUCED}</style>", f"<defs>{PATTERNS}</defs>"]


def caption(font, text, x, y, h, fill, shadow, angle=0.0, size=26, w=None):
    """A comic caption box: an offset block of colour, an ink-bordered panel, condensed capitals."""
    tw = font.width(text, size, size * 0.06)
    w = w or tw + 34
    if tw > w - 26:
        size *= (w - 26) / tw
    g = f'<g transform="rotate({angle} {x} {y})">' if angle else "<g>"
    return (g + f'<rect x="{f(x + 6)}" y="{f(y + 6)}" width="{f(w)}" height="{h}" fill="{shadow}"/>'
            f'<rect x="{f(x)}" y="{f(y)}" width="{f(w)}" height="{h}" fill="{fill}" stroke="{INK}" stroke-width="3"/>'
            + font.path(text, size, x + w / 2, y + h / 2 + size * 0.35, "middle", size * 0.06, fill=INK) + "</g>")


def frame(w, h, shadow):
    """A comic panel: offset colour block, dark halftone panel, heavy ink border."""
    iw, ih = w - 14, h - 14
    return (f'<rect x="11" y="11" width="{iw}" height="{ih}" fill="{shadow}"/>'
            f'<rect x="3" y="3" width="{iw}" height="{ih}" fill="{PANEL}"/>'
            f'<rect x="3" y="3" width="{iw}" height="{ih}" fill="url(#bendayFar)" fill-opacity="0.16"/>'
            f'<rect x="3" y="3" width="{iw}" height="{ih}" fill="none" stroke="{INK}" stroke-width="5"/>')


def pixels(rows, x, y, px, colours):
    """Pixel art from strings: one path per colour."""
    paths = {}
    for r, row in enumerate(rows):
        for c, ch in enumerate(row):
            if ch in colours:
                paths.setdefault(ch, []).append(f"M{x + c * px},{y + r * px}h{px}v{px}h-{px}Z")
    return "".join(f'<path d="{"".join(d)}" fill="{colours[k]}"/>' for k, d in paths.items())


def train(x, y, cars, carw=46, carh=13, east=True):
    """A Mumbai local: yellow cars, a red stripe, lit windows, a headlamp at the front."""
    p = []
    for i in range(cars):
        cx = x + i * (carw + 3)
        p.append(f'<rect x="{cx}" y="{y}" width="{carw}" height="{carh}" rx="2" fill="{YELLOW}" stroke="{INK}" stroke-width="1.5"/>'
                 f'<rect x="{cx}" y="{f(y + carh - 4)}" width="{carw}" height="2.5" fill="{RED}"/>')
        win = "".join(f"M{wx},{f(y + 3)}h5v4h-5Z" for wx in range(cx + 5, cx + carw - 7, 9))
        p.append(f'<path d="{win}" fill="{LAMP}"/>')
    hx = x + cars * (carw + 3) - 5 if east else x + 2
    p.append(f'<circle cx="{hx}" cy="{f(y + carh / 2)}" r="2.4" fill="{LAMP}"/>')
    return "".join(p)


def fetch(url, timeout=40):
    req = urllib.request.Request(url, headers={"User-Agent": "harshreaver-profile-readme"})
    with urllib.request.urlopen(req, timeout=timeout) as r:
        return r.read()


# ---------------------------------------------------------------- header: name over the moving city
def header(bold, semi):
    random.seed(7)
    H, DY = 560, 164
    HORIZON, DECK, PX, PTOP = 328, 300, 770, 150  # banner coordinates; the city is drawn DY lower
    towers, x = [], 0
    while x < W:
        w = random.randint(26, 60)
        towers.append(dict(x=x, w=w, top=random.randint(212, 290), kind="flat", far=True))
        x += w + random.randint(-6, 6)
    for (x, w, t, k) in [(6, 46, 190, "crown"), (74, 34, 236, "flat"), (122, 50, 172, "spire"), (196, 38, 214, "flat"),
                         (250, 52, 182, "crown"), (330, 32, 244, "flat"), (378, 48, 198, "step"), (448, 34, 256, "flat"),
                         (1028, 30, 250, "flat"), (1078, 40, 182, "step"), (1140, 50, 128, "spire"), (1214, 34, 214, "flat"),
                         (1268, 54, 100, "crown"), (1350, 40, 168, "step"), (1410, 48, 124, "spire"), (1482, 36, 200, "flat"),
                         (1536, 48, 146, "crown")]:
        towers.append(dict(x=x, w=w, top=t, kind=k, far=False))

    def tower_path(t):
        x, w, top, b = t["x"], t["w"], t["top"], HORIZON
        if t["kind"] == "spire":
            return (f"M{x},{b}V{top+14}L{f(x+w*0.18)},{top+6}H{f(x+w*0.82)}L{x+w},{top+14}V{b}Z"
                    f"M{f(x+w/2-1.5)},{top+7}V{top-34}h3V{top+7}Z")
        if t["kind"] == "crown":
            return (f"M{x},{b}V{top}h{f(w*0.2)}v-10h{f(w*0.6)}v10h{f(w*0.2)}V{b}Z"
                    f"M{f(x+w*0.35)},{top-10}l{f(w*0.15)},-16l{f(w*0.15)},16Z")
        if t["kind"] == "step":
            return f"M{x},{b}V{top+22}h{f(w*0.15)}v-12h{f(w*0.15)}v-10h{f(w*0.4)}v10h{f(w*0.15)}v12h{f(w*0.15)}V{b}Z"
        return f"M{x},{b}V{top}H{x+w}V{b}Z"

    bridge = [f"M{PX-30},{HORIZON}L{PX-4},{PTOP+40}L{PX-2},{PTOP}h4L{PX+4},{PTOP+40}L{PX+30},{HORIZON}h-9L{PX+2},{PTOP+70}h-4L{PX-21},{HORIZON}Z",
              f"M470,{DECK}H1015v7H470Z"] + [f"M{px},{DECK+7}h6V{HORIZON}h-6Z" for px in (520, 600, 680, 860, 940)]
    css = """.f1{animation:flick 7s steps(1) infinite}.f2{animation:flick 11s steps(1) -4s infinite}
.f3{animation:flick 13s steps(1) -9s infinite}.f4{animation:flick2 9s steps(1) -2s infinite}
@keyframes flick{0%{opacity:1}62%{opacity:.08}80%{opacity:1}}@keyframes flick2{0%{opacity:.08}45%{opacity:1}}
.bl{animation:bl 2.2s steps(1) infinite}@keyframes bl{0%{opacity:1}55%{opacity:.1}}
.east{animation:east 11s linear infinite}@keyframes east{from{transform:translateX(0)}to{transform:translateX(580px)}}
.west{animation:west 13s linear infinite}@keyframes west{from{transform:translateX(0)}to{transform:translateX(-580px)}}
.train{animation:train 19s linear infinite}@keyframes train{from{transform:translateX(-900px)}to{transform:translateX(1700px)}}
.drift{animation:drift 9s ease-in-out infinite alternate}@keyframes drift{to{transform:translateX(14px)}}
.shim{animation:shim 4s ease-in-out infinite alternate}@keyframes shim{to{opacity:.45}}
.g0{animation:g0 7s steps(1) infinite}@keyframes g0{0%{transform:translate(26px,0)}38%{transform:translate(-40px,0)}41%{transform:translate(70px,0)}44%{transform:translate(26px,0)}}
.g1{animation:g1 9s steps(1) -3s infinite}@keyframes g1{0%{transform:translate(-18px,0)}61%{transform:translate(30px,0)}66%{transform:translate(-18px,0)}}
.g2{animation:g2 5s steps(1) -1s infinite}@keyframes g2{0%{transform:translate(-44px,0)}20%{transform:translate(10px,0)}24%{transform:translate(-90px,0)}27%{transform:translate(-44px,0)}}
.g3{animation:g3 8s steps(1) -5s infinite}@keyframes g3{0%{transform:translate(34px,0)}72%{transform:translate(-26px,0)}75%{transform:translate(34px,0)}}
.cf{animation:cf 6s steps(1) infinite}@keyframes cf{0%{opacity:0}37%{opacity:1}46%{opacity:0}}
.scan{animation:scan 7s linear infinite}@keyframes scan{from{transform:translateY(-10px)}to{transform:translateY(570px)}}
.j1{animation:j1 6s steps(1) infinite}@keyframes j1{0%{transform:none}40%{transform:translate(-9px,0)}42%{transform:none}71%{transform:translate(7px,2px)}72.5%{transform:none}}
.j2{animation:j2 6s steps(1) infinite}@keyframes j2{0%{transform:none}40%{transform:translate(10px,-2px)}42%{transform:none}71%{transform:translate(-6px,0)}72.5%{transform:none}}
"""
    o = svg(W, H, "Harsh Verma. Data science and machine learning. Mumbai. The Mumbai skyline at night in comic halftone, "
                  "with the sea link, a local train and the moon, and a glitch running through it. "
                  "Captions: Meanwhile, in Mumbai... A model is learning. So is Harsh.", css)
    o[2] = o[2].replace("</defs>", "")
    o.append(f"""<linearGradient id="sky" x1="0" y1="0" x2="0" y2="1">
  <stop offset="0" stop-color="#06061c"/><stop offset="0.5" stop-color="#0f0933"/><stop offset="0.68" stop-color="#2a0d52"/>
  <stop offset="0.8" stop-color="#5a1162"/><stop offset="0.9" stop-color="#b01a60"/><stop offset="1" stop-color="#ff4d5e"/></linearGradient>
<linearGradient id="sea" x1="0" y1="0" x2="0" y2="1"><stop offset="0" stop-color="#2a0b3e"/><stop offset="1" stop-color="#05040f"/></linearGradient>
<linearGradient id="fadeDown" x1="0" y1="0" x2="0" y2="1"><stop offset="0" stop-color="#fff"/><stop offset="1" stop-color="#000"/></linearGradient>
<linearGradient id="fadeUp" x1="0" y1="0" x2="0" y2="1"><stop offset="0" stop-color="#000"/><stop offset="1" stop-color="#fff"/></linearGradient>
<pattern id="dotsSky" width="11" height="22" patternUnits="userSpaceOnUse"><circle cx="2.75" cy="5.5" r="2.7" fill="#2a1d6e"/><circle cx="8.25" cy="16.5" r="2.7" fill="#2a1d6e"/></pattern>
<pattern id="dotsGlow" width="7" height="14" patternUnits="userSpaceOnUse"><circle cx="1.75" cy="3.5" r="2.1" fill="#ff7a8a"/><circle cx="5.25" cy="10.5" r="2.1" fill="#ff7a8a"/></pattern>
<mask id="mSky" maskUnits="userSpaceOnUse" x="0" y="0" width="{W}" height="380"><rect width="{W}" height="380" fill="url(#fadeDown)"/></mask>
<mask id="mGlow" maskUnits="userSpaceOnUse" x="0" y="{150+DY}" width="{W}" height="178"><rect y="{150+DY}" width="{W}" height="178" fill="url(#fadeUp)"/></mask>
<radialGradient id="vig" cx="0.5" cy="0.5" r="0.75"><stop offset="0.6" stop-color="#000" stop-opacity="0"/><stop offset="1" stop-color="#000" stop-opacity="0.45"/></radialGradient>
<filter id="otherverse" color-interpolation-filters="sRGB">
  <feColorMatrix type="matrix" values="0.3 0.59 0.11 0 0  0.3 0.59 0.11 0 0  0.3 0.59 0.11 0 0  0 0 0 1 0"/>
  <feComponentTransfer><feFuncR type="table" tableValues="0.02 0.0 0.55 1.0"/><feFuncG type="table" tableValues="0.10 0.62 0.95 1.0"/><feFuncB type="table" tableValues="0.16 0.60 0.80 0.75"/></feComponentTransfer></filter>
<clipPath id="deck"><rect x="470" y="290" width="545" height="20"/></clipPath>""")
    bands = [(116 + DY, 131 + DY), (212 + DY, 240 + DY), (171 + DY, 176 + DY), (296 + DY, 305 + DY)]
    for i, (y0, y1) in enumerate(bands):
        o.append(f'<clipPath id="band{i}"><rect x="0" y="{y0}" width="{W}" height="{y1-y0}"/></clipPath>')
    o.append("</defs>")
    A = o.append
    A('<g id="scene">')
    A(f'<rect width="{W}" height="{H}" fill="url(#sky)"/>')
    A(f'<rect width="{W}" height="380" fill="url(#dotsSky)" fill-opacity="0.6" mask="url(#mSky)"/>')
    A(f'<rect y="{150+DY}" width="{W}" height="178" fill="url(#dotsGlow)" fill-opacity="0.55" mask="url(#mGlow)"/>')
    A(f'<g transform="translate(0,{DY})">')
    MX, MY, MR = 1236, 108, 58
    A(f'<circle cx="{MX-6}" cy="{MY+2}" r="{MR}" fill="{RED}" fill-opacity="0.8"/><circle cx="{MX+6}" cy="{MY-2}" r="{MR}" fill="{CYAN}" fill-opacity="0.7"/><circle cx="{MX}" cy="{MY}" r="{MR}" fill="#ffeec2"/>')
    dots = []
    for gy in range(MY - MR, MY + MR + 1, 6):
        for gx in range(MX - MR, MX + MR + 1, 6):
            cx = gx + (3 if ((gy - MY) // 6) % 2 else 0)
            if math.hypot(cx - MX, gy - MY) > MR - 2.2:
                continue
            r = 2.7 * max(0.0, min(1.0, (cx - MX) / MR * 0.9 + 0.25 + (gy - MY) / MR * 0.25))
            if r > 0.35:
                dots.append(f"M{f(cx - r)},{gy}a{f(r)},{f(r)} 0 1 0 {f(2 * r)},0a{f(r)},{f(r)} 0 1 0 {f(-2 * r)},0")
    A(f'<path d="{"".join(dots)}" fill="#e2955a"/>')
    A(f'<path d="{"".join(tower_path(t) for t in towers if t["far"])}" fill="url(#bendayFar)"/>')
    cables = "".join(f"M{PX},{PTOP+12+i*7}L{PX-40-i*30},{DECK}M{PX},{PTOP+12+i*7}L{PX+40+i*26},{DECK}" for i in range(9))
    A(f'<path d="{cables}" stroke="#ffb3c8" stroke-opacity="0.7" stroke-width="1" fill="none"/>')
    near = "".join(tower_path(t) for t in towers if not t["far"]) + "".join(bridge)
    A(f'<path d="{near}" fill="{RED}" transform="translate(-4,1)" fill-opacity="0.9"/>')
    A(f'<path d="{near}" fill="{CYAN}" transform="translate(4,-1)" fill-opacity="0.75"/>')
    A(f'<path d="{near}" fill="url(#benday)"/>')
    for t in towers:
        if t["far"]:
            continue
        x, w, top = t["x"], t["w"], t["top"]
        A(f'<rect x="{f(x+w*0.66)}" y="{top+16}" width="{f(w*0.34)}" height="{HORIZON-top-16}" fill="url(#hatch)"/>'
          f'<rect x="{x}" y="{top+16}" width="1.6" height="{HORIZON-top-16}" fill="#ff8fb1" fill-opacity="0.55"/>')
        for wy in range(top + 24, HORIZON - 8, 12):
            for c in range(max(2, int((w - 10) // 9))):
                if random.random() < 0.26:
                    col = random.choice(["#ffd36b", "#ffd36b", "#ffb347", LAMP, "#7ff6ff"])
                    cls = random.choice(["", "", "", "f1", "f2", "f3", "f4"])
                    A(f'<rect x="{x+6+c*9}" y="{wy}" width="4" height="6" fill="{col}"' + (f' class="{cls}"' if cls else "") + "/>")
        delay = f' style="animation-delay:-{random.random()*2:.1f}s"'
        if t["kind"] == "spire":
            A(f'<circle cx="{f(x+w/2)}" cy="{top-34}" r="2.4" fill="#ff3355" class="bl"{delay}/>')
        elif random.random() < 0.6:
            A(f'<circle cx="{x+w-5}" cy="{top+3}" r="1.8" fill="#ff3355" class="bl"{delay}/>')
    A(f'<path d="{"".join(f"M{lx-1.4},{DECK+3.5}a1.4,1.4 0 1 0 2.8,0a1.4,1.4 0 1 0 -2.8,0" for lx in range(476, 1012, 14))}" fill="#ffe08a"/>')
    A(f'<circle cx="{PX}" cy="{PTOP-2}" r="2.6" fill="#ff3355" class="bl"/>')
    A('<g clip-path="url(#deck)">')
    for i in range(7):
        A(f'<rect x="450" y="295.5" width="9" height="3" rx="1" fill="{LAMP}" class="east" style="animation-delay:-{i*11/7:.2f}s"/>')
    for i in range(6):
        A(f'<rect x="1020" y="301.5" width="8" height="2.5" rx="1" fill="#ff3355" class="west" style="animation-delay:-{i*13/6+0.8:.2f}s"/>')
    A("</g>")
    A(f'<g class="train">{train(150, 313, 8)}</g>')  # the local runs along the shore, in front of the towers
    A(f'<rect x="0" y="{HORIZON}" width="{W}" height="{H-DY-HORIZON}" fill="url(#sea)"/>')
    A(f'<rect x="0" y="{HORIZON}" width="{W}" height="2" fill="#ff8fa0" fill-opacity="0.9"/>')
    A('<g class="drift">')
    for _ in range(170):
        y = HORIZON + 4 + int(random.random() ** 1.5 * (H - DY - HORIZON - 8))
        w = random.randint(6, 46) * (1 - (y - HORIZON) / (H - DY - HORIZON) * 0.5)
        col = random.choice(["#ffd36b", "#ff7a8a", "#ff7a8a", "#7ff6ff"])
        A(f'<rect x="{random.randint(-20, W)}" y="{y}" width="{f(w)}" height="1.6" fill="{col}" fill-opacity="{f(0.25+random.random()*0.45)}"/>')
    A('</g><g class="shim">')
    for i, y in enumerate(range(HORIZON + 6, H - DY - 6, 6)):
        w = 46 - i * 3 + random.randint(-4, 4)
        A(f'<rect x="{f(MX-w/2+random.randint(-3,3))}" y="{y}" width="{f(max(w,6))}" height="2" fill="#ffeec2" fill-opacity="0.35"/>')
    A("</g></g></g>")
    A('<use href="#scene" xlink:href="#scene" clip-path="url(#band0)" transform="translate(26,0)" class="g0"/>')
    A('<g clip-path="url(#band1)"><use href="#scene" xlink:href="#scene" transform="translate(-18,0)" filter="url(#otherverse)" class="g1"/></g>')
    A('<use href="#scene" xlink:href="#scene" clip-path="url(#band2)" transform="translate(-44,0)" class="g2"/>')
    A('<use href="#scene" xlink:href="#scene" clip-path="url(#band3)" transform="translate(34,0)" class="g3"/>')
    for y, col in [(212, "#7ff6ff"), (240, RED), (116, WHITE), (131, CYAN)]:
        A(f'<rect x="0" y="{y+DY}" width="{W}" height="1" fill="{col}" fill-opacity="0.55"/>')
    random.seed(11)
    for i in range(16):
        y = random.choice([112, 134, 168, 180, 202, 250, 292, 309]) + random.randint(-3, 3) + DY
        x, w, h = random.randint(480, 1460), random.randint(14, 90), random.choice([2, 3, 4, 6])
        col = random.choice([CYAN, RED, WHITE, "#ffd36b"])
        cls = f' class="cf" style="animation-delay:-{random.random()*6:.1f}s"' if i % 2 else ""
        A(f'<rect x="{x}" y="{y}" width="{w}" height="{h}" fill="{col}" fill-opacity="{f(0.45+random.random()*0.4)}"{cls}/>')
    A(f'<rect width="{W}" height="{H}" fill="url(#grain)"/><rect width="{W}" height="{H}" fill="url(#vig)"/>')
    A(f'<rect width="{W}" height="2" fill="{CYAN}" fill-opacity="0.22" class="scan"/>')
    # the name, misregistered like a cheap print run, slipping now and then
    name = lambda col: bold.path("HARSH VERMA", 128, 48, 200, track=2.5, fill=col)
    A(f'<g transform="translate(-6,4)"><g class="j1">{name(RED)}</g></g>')
    A(f'<g transform="translate(6,-3)"><g class="j2">{name(CYAN)}</g></g>')
    A(name(WHITE))
    A(semi.path("Data science and machine learning. Mumbai.", 34, 52, 256, fill=WHITE))
    A(caption(bold, "MEANWHILE, IN MUMBAI...", 48, 30, 44, YELLOW, RED, -1.5, 26))
    A(caption(bold, "...A MODEL IS LEARNING. SO IS HARSH.", 1080, 318 + DY, 44, WHITE, CYAN, 1.2, 24, w=440))
    A("</svg>")
    save("header.svg", o)


# ---------------------------------------------------------------- dividers: a strip of city with the local running through it
def divider(n, seed, extra, east, speed):
    random.seed(seed)
    DH, base = 86, 76
    towers, x = [], 0
    while x < W:
        w = random.randint(18, 46)
        top = base - random.choice([random.randint(12, 28), random.randint(12, 28), random.randint(28, 56)])
        towers.append((x, w, top))
        x += w + random.randint(0, 10)
    d = "".join(f"M{x},{base}V{t}H{x+w}V{base}Z" for x, w, t in towers) + f"M0,{base}H{W}v4H0Z"
    go = f"translateX(-700px)}}to{{transform:translateX(1700px)" if east else f"translateX(1700px)}}to{{transform:translateX(-700px)"
    css = (".f1{animation:flick 6s steps(1) infinite}.f2{animation:flick 10s steps(1) -3s infinite}"
           "@keyframes flick{0%{opacity:1}60%{opacity:.08}78%{opacity:1}}"
           ".bl{animation:bl 2s steps(1) infinite}@keyframes bl{0%{opacity:1}55%{opacity:.1}}"
           f".train{{animation:train {speed}s linear infinite}}@keyframes train{{from{{transform:{go}}}}}"
           ".fly{animation:fly 26s linear infinite}@keyframes fly{from{transform:translateX(-60px)}to{transform:translateX(1650px)}}"
           ".sweep{animation:sweep 6s ease-in-out infinite}@keyframes sweep{0%{transform:translateX(-300px)}100%{transform:translateX(1700px)}}")
    o = svg(W, DH, "", css)
    o += [f'<path d="{d}" fill="{RED}" transform="translate(-3,1)" fill-opacity="0.85"/>',
          f'<path d="{d}" fill="{CYAN}" transform="translate(3,-1)" fill-opacity="0.7"/>',
          f'<path d="{d}" fill="url(#benday)"/>']
    for x, w, t in towers:
        for wy in range(t + 5, base - 4, 8):
            for c in range(max(1, (w - 6) // 8)):
                if random.random() < 0.22:
                    cls = random.choice(["", "", "f1", "f2"])
                    o.append(f'<rect x="{x+4+c*8}" y="{wy}" width="3" height="4" fill="{random.choice(["#ffd36b", LAMP, "#7ff6ff"])}"' + (f' class="{cls}"' if cls else "") + "/>")
    for x, w, t in sorted(towers, key=lambda t: t[2])[:3]:
        o.append(f'<circle cx="{x + w // 2}" cy="{t - 2}" r="1.8" fill="#ff3355" class="bl" style="animation-delay:-{random.random()*2:.1f}s"/>')
    o.append(f'<g class="train">{train(260, base - 14, 8, 44, 13, east)}</g>')
    if extra == "plane":
        o.append(f'<g class="fly"><rect x="0" y="9" width="16" height="2" rx="1" fill="{TEXT}"/><circle cx="16" cy="10" r="1.6" fill="#ff3355" class="bl"/><circle cx="0" cy="10" r="1.3" fill="{LAMP}" class="bl" style="animation-delay:-1s"/></g>')
    elif extra == "sweep":
        o.append(f'<g class="sweep"><rect x="0" y="0" width="140" height="{DH}" fill="{CYAN}" fill-opacity="0.14"/><rect x="40" y="34" width="60" height="3" fill="{RED}"/><rect x="0" y="52" width="90" height="2" fill="{CYAN}"/></g>')
    o.append("</svg>")
    save(f"divider-{n}.svg", o)


# ---------------------------------------------------------------- caption-box images: section headings and link buttons
def button(bold, name, text, fill, shadow, size):
    DOC.clear()
    w = bold.width(text, size, size * 0.06) + 36
    o = [f'<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 {f(w + 10)} 56" width="{f(w + 10)}" height="56" role="img" aria-label="{esc(text.title())}">',
         f'<rect x="8" y="10" width="{f(w)}" height="42" fill="{shadow}"/>',
         f'<rect x="2" y="4" width="{f(w)}" height="42" fill="{fill}" stroke="{INK}" stroke-width="3"/>',
         bold.path(text, size, 2 + w / 2, 25 + size * 0.35, "middle", size * 0.06, fill=INK), "</svg>"]
    save(name, o)


HEADS = [("models", "MODELS, CORRECTED", YELLOW, RED), ("builds", "BUILT. SHIPPED. STILL RUNNING.", WHITE, CYAN),
         ("smaller", "SMALLER BUILDS", YELLOW, CYAN), ("origin", "ORIGIN", WHITE, RED), ("offduty", "OFF DUTY", YELLOW, RED),
         ("elsewhere", "ELSEWHERE", WHITE, CYAN)]
LINKS = [("linkedin", "LINKEDIN", WHITE, CYAN), ("leetcode", "LEETCODE", YELLOW, RED), ("instagram", "INSTAGRAM", WHITE, RED)]


# ---------------------------------------------------------------- models: case files with the number that matters
MODELS = [
    ("churn", "CUSTOMER CHURN PREDICTION", "Python · pandas · scikit-learn", "43.7%", "churn recall, up from 8.2%",
     "The baseline let nine in ten leaving customers walk out unnoticed. That was corrected.", "BCG X job simulation · 3,652 held-out customers", RED),
    ("loan", "LOAN APPROVAL PREDICTION", "Python · scikit-learn · XGBoost", "90.3%", "hold-out accuracy, F1 0.933",
     "Eight classifiers. Seven made identical calls. I kept the only one that could explain itself.", "614 applicants · logistic regression kept", CYAN),
    ("summarizer", "DIALOGUE SUMMARIZER", "T5-small · FastAPI · Colab T4", "4,000", "dialogues it learned from",
     "Humans talk too much. T5-small learned to cut them short. FastAPI serves the result.", "SAMSum subset · 4-beam decoding", CYAN),
    ("scratch", "ML FROM SCRATCH", "Python · NumPy", "0", "scikit-learn imports",
     "Linear and logistic regression and KNN, built from NumPy up. Dependence is a weakness.", "Gradient descent and the normal equation", RED),
]


def model_card(bold, semi, slug, title, stack, metric, label, copy, foot, shadow):
    w, h = 780, 440
    o = svg(w, h, f"{title}. {metric} {label}. {copy} {foot}.")
    o.append(frame(w, h, shadow))
    o.append(bold.path(title, 42, 34, 72, track=1.2, fill=WHITE))
    o.append(semi.path(stack, 23, 35, 108, fill=CYAN))
    for dx, dy, col in ((-5, 4, RED), (5, -3, CYAN), (0, 0, YELLOW)):
        o.append(bold.path(metric, 150, 34 + dx, 290 + dy, track=1, fill=col))
    o.append(semi.path(label, 25, 37, 332, fill=MUTED))
    body, _ = semi.para(copy, 26, 440, 176, 300, 35, fill=TEXT)
    o.append(body)
    o.append(semi.path(foot, 21, 37, 400, fill=MUTED))
    o.append(caption(bold, "READ THE CODE", w - 200, h - 76, 38, YELLOW, shadow, 0, 20))
    o.append("</svg>")
    save(f"card-{slug}.svg", o)


# ---------------------------------------------------------------- live sites: a screenshot in a comic frame
SITES = [
    ("marvel", "MARVEL TIMELINES", "marvel.harver.in", "Every Marvel screen timeline, untangled into story order and release order. Someone had to.", RED),
    ("stash", "EXAM STASH", "stash.harver.in", "Previous-year papers, question banks and notes for TCET IT, first year to semester VII. The next batch suffers less.", CYAN),
    ("prep", "DS INTERVIEW PREP SHEET", "harshreaver.github.io/DS-Interview-Prep-Sheet", "Every free data science interview question worth asking. Duplicates merged, paywalls not invited, a plan for each day.", CYAN),
]


def tile_shell(bold, semi, title, url, copy, shadow, label, inner):
    w, h = 780, 590
    o = svg(w, h, label)
    o[2] = o[2].replace("</defs>", '<clipPath id="shot"><rect x="22" y="22" width="736" height="400"/></clipPath></defs>')
    o.append(frame(w, h, shadow))
    o.append(f'<rect x="22" y="22" width="736" height="400" fill="{NIGHT}"/>')
    o.append(f'<g clip-path="url(#shot)">{inner}</g>')
    o.append(f'<rect x="22" y="22" width="736" height="400" fill="none" stroke="{INK}" stroke-width="3"/>')
    o.append(caption(bold, title, 36, 396, 50, YELLOW, shadow, -1.2, 30))
    body, _ = semi.para(copy, 24, 38, 488, 700, 31, fill=TEXT)
    o.append(body)
    o.append(bold.path(url, 24, 38, 560, track=0.6, fill=CYAN))
    o.append("</svg>")
    return o


def site_tile(bold, semi, slug, title, url, copy, shadow):
    from PIL import Image
    im = Image.open(os.path.join(TOOLS, "shots", f"{slug}.webp")).convert("RGB").resize((736, 460), Image.LANCZOS).crop((0, 0, 736, 400))
    buf = io.BytesIO()
    im.save(buf, "WEBP", quality=74, method=6)
    img = base64.b64encode(buf.getvalue()).decode()
    inner = f'<image x="22" y="22" width="736" height="400" href="data:image/webp;base64,{img}"/>'
    save(f"tile-{slug}.svg", tile_shell(bold, semi, title, url, copy, shadow, f"{title}, {url}: {copy}", inner))


MONTHS = "Jan Feb Mar Apr May Jun Jul Aug Sep Oct Nov Dec".split()


def when(d):
    p = (d or "").split("-")
    return f"{MONTHS[int(p[1]) - 1]} {p[0]}" if len(p) > 1 else (p[0] if p[0] else "")


def binge_tile(bold, semi):
    """Binge Log's tile shows the four latest titles, redrawn every day by the Action."""
    from PIL import Image
    items = json.loads(fetch(f"{BINGE}/data/list.json").decode("utf-8"))["items"]
    seen = [i for i in items if i.get("status") in ("watched", "watching", "ongoing") and (i.get("to") or i.get("from"))]
    seen.sort(key=lambda i: ("9" if i["status"] == "watching" else "") + (i.get("to") or i.get("from")), reverse=True)
    pick, inner = seen[:4], []
    inner.append(f'<rect x="22" y="22" width="736" height="400" fill="url(#bendayFar)" fill-opacity="0.25"/>')
    inner.append(semi.path("Latest on Binge Log, updated daily", 20, 44, 58, fill=MUTED))
    for n, it in enumerate(pick):
        x, y = 44 + n * 180, 76
        inner.append(f'<rect x="{x-4}" y="{y+3}" width="150" height="225" fill="{RED}" fill-opacity="0.85"/><rect x="{x+4}" y="{y-3}" width="150" height="225" fill="{CYAN}" fill-opacity="0.7"/>')
        img = None
        if it.get("poster"):
            try:
                im = Image.open(io.BytesIO(fetch(f"{BINGE}/posters/{it['poster']}"))).convert("RGB").resize((200, 300), Image.LANCZOS)
                buf = io.BytesIO()
                im.save(buf, "WEBP", quality=62, method=6)
                img = base64.b64encode(buf.getvalue()).decode()
            except Exception as e:
                print("poster failed:", it["title"], e)
        if img:
            inner.append(f'<image x="{x}" y="{y}" width="150" height="225" preserveAspectRatio="xMidYMid slice" href="data:image/webp;base64,{img}"/>')
        else:
            inner.append(f'<rect x="{x}" y="{y}" width="150" height="225" fill="url(#benday)"/>' + bold.path(it["title"][:1].upper(), 90, x + 75, y + 145, "middle", fill=YELLOW))
        inner.append(f'<rect x="{x}" y="{y}" width="150" height="225" fill="none" stroke="{INK}" stroke-width="3"/>')
        inner.append(semi.path(semi.fit(it["title"], 22, 166), 22, x + 75, y + 262, "middle", fill=WHITE))
        if it["status"] == "watching":
            label, col = "Watching now", "#ff8fa0"
        else:
            label, col = ("Caught up " if it["status"] == "ongoing" else "Finished ") + when(it.get("to") or it.get("from")), CYAN
        inner.append(semi.path(label, 18, x + 75, y + 290, "middle", fill=col))
    titles = "; ".join(i["title"] for i in pick)
    save("tile-binge.svg", tile_shell(bold, semi, "BINGE LOG", "binge.harver.in",
                                      "Every anime, film and web series I have watched, with dates. The posters find themselves.",
                                      RED, f"Binge Log, binge.harver.in. Latest titles: {titles}.", "".join(inner)))


# ---------------------------------------------------------------- smaller builds: one card each, with a drawn motif
SMALL = [
    ("resume", "RESUME BUILDER", "WEB APP", "Type, and an A4 resume assembles itself. Your data never leaves your device.", "OPEN IT", YELLOW),
    ("photo", "FORM PHOTO FIXER", "WEB APP", "Exact pixels, exact kilobytes, for every form that demands them. Offline.", "OPEN IT", CYAN),
    ("bill", "BILL BOOK", "OFFLINE WEB APP", "Shop billing: tax to the paisa, a UPI QR code for the exact total. Offline.", "OPEN IT", RED),
    ("rally", "AUTO RALLY", "GAME", "Three laps of auto-rickshaw racing. Installs on a phone, runs in flight mode.", "PLAY IT", YELLOW),
    ("goblin", "TAB GOBLIN", "CHROME EXTENSION", "Eats the tabs you abandoned. Spares half-written forms. Mercy is a feature.", "READ THE CODE", CYAN),
    ("spy", "STYLE SPY", "CHROME EXTENSION", "Any website gives up its colours and fonts as CSS variables. It tells no one.", "READ THE CODE", RED),
]


def motif(kind, x, y):
    if kind == "resume":
        lines = "".join(f'<rect x="{x+34}" y="{y+40+i*13}" width="{60 - (i % 3) * 12}" height="5" fill="{MUTED}"/>' for i in range(6))
        return (f'<rect x="{x+20}" y="{y}" width="90" height="124" fill="{WHITE}" stroke="{INK}" stroke-width="3"/>'
                f'<rect x="{x+20}" y="{y}" width="90" height="26" fill="{YELLOW}" stroke="{INK}" stroke-width="3"/>' + lines)
    if kind == "photo":
        c = f'stroke="{CYAN}" stroke-width="5" fill="none"'
        return (f'<rect x="{x+18}" y="{y+8}" width="94" height="110" fill="{NIGHT}" stroke="{INK}" stroke-width="3"/>'
                f'<circle cx="{x+65}" cy="{y+50}" r="18" fill="{MUTED}"/><path d="M{x+33},{y+118}c4-30 60-30 64 0Z" fill="{MUTED}"/>'
                f'<path d="M{x+8},{y+24}V{y}h24M{x+98},{y}h24v24M{x+122},{y+104}v24h-24M{x+32},{y+128}H{x+8}v-24" {c}/>')
    if kind == "bill":
        zig = "".join(f"l7,8l7,-8" for _ in range(6))
        qr = pixels(["XX.X", "X..X", ".XX.", "X.XX"], x + 74, y + 74, 7, {"X": INK})
        return (f'<path d="M{x+24},{y}h84v112{zig}Z" fill="{WHITE}" stroke="{INK}" stroke-width="3"/>'
                + "".join(f'<rect x="{x+36}" y="{y+16+i*13}" width="{56 if i % 2 else 40}" height="5" fill="{MUTED}"/>' for i in range(4)) + qr)
    if kind == "rally":
        sq = "".join(f'<rect x="{x+34+c*16}" y="{y+8+r*16}" width="16" height="16" fill="{WHITE if (r + c) % 2 else INK}"/>' for r in range(4) for c in range(5))
        return f'<rect x="{x+26}" y="{y}" width="8" height="128" fill="{MUTED}"/>' + sq + f'<rect x="{x+34}" y="{y+8}" width="80" height="64" fill="none" stroke="{INK}" stroke-width="3"/>'
    if kind == "goblin":
        tab = lambda tx, col: f'<path d="M{tx},{y+70}l10,-30h50l10,30Z" fill="{col}" stroke="{INK}" stroke-width="3"/>'
        return (tab(x + 2, MUTED) + tab(x + 58, MUTED) + tab(x + 30, YELLOW)
                + f'<circle cx="{x+86}" cy="{y+40}" r="13" fill="{PANEL}"/>'
                + f'<rect x="{x}" y="{y+70}" width="130" height="58" fill="{WHITE}" stroke="{INK}" stroke-width="3"/>'
                + f'<path d="M{x+38},{y+92}l8,8l8,-8M{x+76},{y+92}l8,8l8,-8M{x+44},{y+114}h42" stroke="{INK}" stroke-width="4" fill="none"/>')
    if kind == "spy":
        return (f'<circle cx="{x+30}" cy="{y+96}" r="22" fill="{RED}" stroke="{INK}" stroke-width="3"/>'
                f'<circle cx="{x+70}" cy="{y+96}" r="22" fill="{YELLOW}" stroke="{INK}" stroke-width="3"/>'
                f'<circle cx="{x+110}" cy="{y+96}" r="22" fill="{CYAN}" stroke="{INK}" stroke-width="3"/>'
                f'<path d="M{x+64},{y+58}L{x+112},{y+10}" stroke="{WHITE}" stroke-width="9" stroke-linecap="round"/>'
                f'<path d="M{x+64},{y+58}L{x+112},{y+10}" stroke="{INK}" stroke-width="3" stroke-linecap="round"/>')
    return ""


def small_card(bold, semi, slug, title, kind, copy, action, shadow):
    w, h = 520, 330
    o = svg(w, h, f"{title}, {kind.lower()}: {copy}")
    o.append(frame(w, h, shadow))
    o.append(bold.path(kind, 21, 34, 56, track=1.2, fill=CYAN))
    o.append(bold.path(bold.fit(title, 42, 450, 1), 42, 34, 104, track=1, fill=WHITE))
    body, _ = semi.para(copy, 22, 34, 146, 300, 29, fill=TEXT)
    o.append(body)
    o.append(motif(slug, 356, 136))
    o.append(bold.path(action, 21, 34, 298, track=1.2, fill=YELLOW))
    o.append("</svg>")
    save(f"small-{slug}.svg", o)


# ---------------------------------------------------------------- origin: a local-train route map
STATIONS = [("2023", "B.E. INFORMATION TECHNOLOGY", "TCET, University of Mumbai. CGPA 9.25 out of 10."),
            ("JUL 2024", "MICROSOFT LEARN STUDENT AMBASSADOR", "3 hands-on sessions for 100+ participants."),
            ("NOV 2025", "AZURE AI FUNDAMENTALS", "Microsoft Certified, AI-900."),
            ("DEC 2025", "NETWORK ENGINEER INTERN", "TechFlex Solutions, on-site at Finacus."),
            ("OCT 2026", "MLOPS ENGINEER ASSOCIATE", "Microsoft Certified, AI-300.")]


def origin(bold, semi):
    w, h, ly = W, 560, 250
    xs = [170 + i * 296 for i in range(len(STATIONS))]
    css = ".run{animation:run 16s linear infinite}@keyframes run{0%{transform:translateX(0)}88%{transform:translateX(1190px)}100%{transform:translateX(1190px)}}"
    o = svg(w, h, "Origin, drawn as a local train line. " + " ".join(f"{d}: {t}, {x}" for d, t, x in STATIONS), css)
    o.append(frame(w, h, RED))
    o.append(bold.path("ORIGIN LINE · ALL STATIONS", 26, 40, 66, track=1.5, fill=YELLOW))
    o.append(f'<path d="M{xs[0]-80},{ly}H{xs[-1]}" stroke="{INK}" stroke-width="22" stroke-linecap="round"/>')
    o.append(f'<path d="M{xs[0]-80},{ly}H{xs[-1]}" stroke="{YELLOW}" stroke-width="12" stroke-linecap="round"/>')
    o.append(f'<path d="M{xs[-1]+30},{ly}H{w-40}" stroke="{YELLOW}" stroke-width="8" stroke-dasharray="14 12" stroke-opacity="0.6"/>')
    for x, (date, title, detail) in zip(xs, STATIONS):
        o.append(bold.path(date, 32, x, ly - 40, "middle", 1.5, fill=CYAN))
        o.append(f'<circle cx="{x}" cy="{ly}" r="16" fill="{WHITE}" stroke="{INK}" stroke-width="5"/>')
        t, last = bold.para(title, 30, x, ly + 64, 262, 33, "middle", fill=WHITE)
        d, _ = semi.para(detail, 22, x, last + 38, 250, 28, "middle", fill=MUTED)
        o += [t, d]
    o.append(f'<g class="run">{train(xs[0] - 96, ly - 7, 3, 34, 14)}</g>')
    o.append("</svg>")
    save("origin.svg", o)


TROPHY = ["..YYYYYY..", ".YyYYYYyY.", "YY.YYYY.YY", "YY.YYYY.YY", ".YYYYYYYY.", "..YYYYYY..", "...yYYy...", "....YY....", "...yYYy...", "..YYYYYY.."]


def achievements(bold, semi, lc):
    """Three toasts, the way a certain block game announces progress."""
    w, h = W, 214
    css = ".t{animation:t .7s cubic-bezier(.2,.8,.2,1) both}@keyframes t{from{transform:translateY(-24px);opacity:0}}"
    lc_text = (f"LeetCode: {lc['total']} problems solved ({lc['easy']} easy, {lc['medium']} medium, {lc['hard']} hard)."
               if lc else "LeetCode: problems solved, counted on the profile.")
    toasts = ["GATE 2026 (CS): All India Rank 15,677, top 7.5% of about 2.1 lakh.",
              "Naukri Campus Young Turks 2026: 93.35 percentile in Round 1.", lc_text]
    o = svg(w, h, "Achievement get! " + " ".join(toasts), css)
    for n, text in enumerate(toasts):
        x, y = 16 + n * 522, 22
        o.append(f'<g class="t" style="animation-delay:{0.25 + n * 0.35:.2f}s">')
        o.append(f'<rect x="{x}" y="{y}" width="500" height="170" fill="#202026" stroke="#08080a" stroke-width="4"/>'
                 f'<rect x="{x+6}" y="{y+6}" width="488" height="158" fill="none" stroke="#4a4a56" stroke-width="3"/>')
        o.append(pixels(TROPHY, x + 26, y + 46, 7, {"Y": YELLOW, "y": "#c9a227"}))
        o.append(semi.path("Achievement get!", 25, x + 118, y + 52, fill=YELLOW))
        body, _ = semi.para(text, 22, x + 118, y + 88, 356, 28, fill=WHITE)
        o.append(body + "</g>")
    o.append("</svg>")
    save("achievements.svg", o)


def leetcode():
    """The solved count from the same public stats services harver.in uses; the last good answer is kept."""
    cache_p = os.path.join(OUT, "live.json")
    cache = json.load(open(cache_p, encoding="utf-8")) if os.path.exists(cache_p) else {}
    for url, key in (("https://leetcode-api-faisalshohag.vercel.app/HarshVVVV", "totalSolved"),
                     ("https://alfa-leetcode-api.onrender.com/HarshVVVV/solved", "solvedProblem")):
        try:
            d = json.loads(fetch(url, 60).decode("utf-8"))
            if isinstance(d.get(key), int) and d[key] > 0:
                cache["leetcode"] = {"total": d[key], "easy": d.get("easySolved"), "medium": d.get("mediumSolved"), "hard": d.get("hardSolved")}
                break
        except Exception as e:
            print("leetcode:", url, e)
    with open(cache_p, "w", encoding="utf-8", newline="\n") as fh:
        json.dump(cache, fh, indent=1, sort_keys=True)
        fh.write("\n")
    return cache.get("leetcode")


# ---------------------------------------------------------------- off duty: a quest log
QUESTS = [("anime", "ANIME AND WEBTOONS", "ONGOING", "Purely for fun. Not everything needs a loss function.", CYAN),
          ("games", "VIDEO GAMES", "A FEW FINISHED", "Horror, stealth, open worlds, and Minecraft, naturally. The rest are waiting.", YELLOW),
          ("japanese", "JAPANESE", "IN PROGRESS", "Python, SQL, C++, and now Japanese. I collect languages. This one is for fun.", CYAN),
          ("typing", "TYPING", "FOR SPORT", "Monkeytype, for sport. There is a Ratatype certificate somewhere.", YELLOW)]
SCREEN = ["SSSSSSSSSSSS", "S..........S", "S...P......S", "S...PP.....S", "S...PPP....S", "S...PPPP...S", "S...PPP....S",
          "S...PP.....S", "S...P......S", "SSSSSSSSSSSS", "....SSSS....", "..SSSSSSSS.."]
PAD = ["............", "..GGG..GGG..", ".GGGGGGGGGG.", "GGGWGGGGRGGG", "GGWWWGGYGRGG", "GGGWGGGGRGGG", "GGGGGGGGGGGG",
       "GGGG.GG.GGGG", "GGG......GGG", ".G........G.", "............", "............"]


def quest_icon(kind, x, y, jp):
    if kind == "anime":
        return pixels(SCREEN, x, y + 6, 9, {"S": CYAN, "P": YELLOW})
    if kind == "games":
        return pixels(PAD, x, y + 14, 9, {"G": "#7c6cf0", "W": WHITE, "R": RED, "Y": YELLOW})
    if kind == "japanese" and jp:
        return (jp.path("語", 96, x + 54 - 4, y + 92 + 3, "middle", fill=RED) + jp.path("語", 96, x + 54 + 4, y + 92 - 3, "middle", fill=CYAN)
                + jp.path("語", 96, x + 54, y + 92, "middle", fill=YELLOW))
    if kind == "typing":
        out = []
        for k, (kx, ky) in zip("WASD", ((36, 6), (6, 52), (36, 52), (66, 52))):
            out.append(f'<rect x="{x+kx}" y="{y+ky}" width="40" height="40" rx="5" fill="{WHITE}" stroke="{INK}" stroke-width="3"/>')
            out.append(QUEST_FONT.path(k, 24, x + kx + 20, y + ky + 29, "middle", fill=INK))
        return "".join(out)
    return ""


def offduty(bold, semi, jp):
    w, h = W, 470
    o = svg(w, h, "Off duty, as a quest log. Everything here passed one filter: curious, useful or fun. The rest was discarded. "
                  + " ".join(f"{t.title()}, {s.lower()}: {c}" for _, t, s, c, _ in QUESTS))
    o.append(frame(w, h, CYAN))
    o.append(bold.path("QUEST LOG", 32, 44, 70, track=2, fill=YELLOW))
    o.append(semi.path("Everything here passed one filter: curious, useful or fun. The rest was discarded.", 23, 224, 68, fill=MUTED))
    for n, (kind, title, status, copy, chip) in enumerate(QUESTS):
        x0, y0 = 44 + (n % 2) * 768, 112 + (n // 2) * 172
        o.append(quest_icon(kind, x0, y0, jp))
        o.append(bold.path(title, 40, x0 + 134, y0 + 44, track=1.2, fill=WHITE))
        cx = x0 + 134 + bold.width(title, 40, 1.2) + 18
        o.append(caption(bold, status, cx, y0 + 12, 34, chip, INK, 0, 19))
        body, _ = semi.para(copy, 24, x0 + 134, y0 + 86, 560, 31, fill=TEXT)
        o.append(body)
    o.append("</svg>")
    save("offduty.svg", o)


QUEST_FONT = None

if __name__ == "__main__":
    bold = Font(os.path.join(TOOLS, "fonts", "barlow-condensed-700.woff2"), "b")
    semi = Font(os.path.join(TOOLS, "fonts", "barlow-600.woff2"), "s")
    QUEST_FONT = bold
    if "--now" not in sys.argv:
        jp_path = r"C:\Windows\Fonts\YuGothB.ttc"  # only for the one kanji in Off duty; skipped where it is missing
        jp = Font(jp_path, "j") if os.path.exists(jp_path) else None
        header(bold, semi)
        for n, (seed, extra, east, speed) in enumerate([(3, "plane", True, 14), (5, "sweep", False, 16), (8, "", True, 12)], 1):
            divider(n, seed, extra, east, speed)
        for slug, text, fill, shadow in HEADS:
            button(bold, f"head-{slug}.svg", text, fill, shadow, 30)
        for slug, text, fill, shadow in LINKS:
            button(bold, f"link-{slug}.svg", text, fill, shadow, 26)
        for m in MODELS:
            model_card(bold, semi, *m)
        for s in SITES:
            site_tile(bold, semi, *s)
        for s in SMALL:
            small_card(bold, semi, *s)
        origin(bold, semi)
        offduty(bold, semi, jp)
    binge_tile(bold, semi)
    achievements(bold, semi, leetcode())
