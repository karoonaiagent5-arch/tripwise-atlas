"""Object-character animation engine (owner request 2026-12-12).

Living travel objects with faces and stick limbs act out each tip. Every scene type has its own
composition, scenes alternate mirror layouts, and background colours rotate per scene and per video,
so clips do not repeat one pattern. Two looks:
  pop    - bold flat colour blocks, sunbursts, halftone dots, chunky outlined type
  paper  - tinted notebook paper, sticker cut-outs with white borders, washi tape, doodles

Frames are composed as SVG and rasterised with cairosvg, then piped to ffmpeg.
All characters and art here are original.
"""
import io, math, random, subprocess, zlib
from pathlib import Path

import cairosvg
from PIL import Image, ImageFont

W, H, FPS = 1080, 1920, 30
FONTS = Path(__file__).resolve().parent.parent / "assets" / "fonts"
_ANTON = {}
INK = "#1d1d1f"

POP = ["#F2C94C", "#FF7A59", "#3DBFA5", "#7B6CF6", "#F25F8E", "#56A8F5", "#A3C94A", "#FF9F1C"]
PAPER = ["#FFF4D6", "#E8F4FF", "#FCE8EF", "#E9F7E4", "#F1ECFF", "#FFEBDD"]


HEAD_FONT = "DM Serif Display"   # brand heading font (brand/brand.json)
_FONT_FILES = {"Anton": "Anton-Regular.ttf", HEAD_FONT: "DMSerifDisplay-Regular.ttf"}


def measure(s, size, font="Anton"):
    f = _ANTON.get((font, size))
    if f is None:
        f = _ANTON[(font, size)] = ImageFont.truetype(str(FONTS / _FONT_FILES[font]), size)
    return f.getlength(s)


def fit(s, size, maxw, font="Anton"):
    while size > 20 and measure(s, size, font) > maxw:
        size -= 2
    return size


def esc(s):
    return str(s).replace("&", "&amp;").replace("<", "&lt;").replace(">", "&gt;")


def ease(x):
    x = max(0.0, min(1.0, x)); return 1 - (1 - x) ** 3


def back(x):
    x = max(0.0, min(1.0, x)); c = 1.70158
    return 1 + (c + 1) * (x - 1) ** 3 + c * (x - 1) ** 2


def seg(t, a, d):
    return max(0.0, min(1.0, (t - a) / d)) if d > 0 else float(t >= a)


def mix(c1, c2, p):
    a = [int(c1[i:i + 2], 16) for i in (1, 3, 5)]; b = [int(c2[i:i + 2], 16) for i in (1, 3, 5)]
    return "#%02x%02x%02x" % tuple(int(a[i] + (b[i] - a[i]) * p) for i in range(3))


# ---------------------------------------------------------------- characters (100 x 120 box)
OBJ = {
    "suitcase": (30, 40, 96, (50, 66), False,
                 '<path d="M40 40v-8h20v8" fill="none" stroke="#3a2a1a" stroke-width="3.5"/>'
                 '<rect x="20" y="40" width="60" height="56" rx="8" fill="#f28c3a" stroke="#3a2a1a" stroke-width="2.4"/>'
                 '<path d="M34 40v56M66 40v56" stroke="#d9702a" stroke-width="4"/>'),
    "backpack": (28, 34, 96, (50, 60), False,
                 '<path d="M40 34q10 -10 20 0" fill="none" stroke="#2f5a2a" stroke-width="3.5"/>'
                 '<rect x="22" y="34" width="56" height="62" rx="16" fill="#6aa84f" stroke="#2f5a2a" stroke-width="2.4"/>'
                 '<rect x="30" y="74" width="40" height="18" rx="6" fill="#5a9442" stroke="#2f5a2a" stroke-width="1.6"/>'),
    "powerbank": (22, 30, 98, (50, 54), False,
                  '<rect x="28" y="30" width="44" height="68" rx="9" fill="#7fd1ae" stroke="#1f5a48" stroke-width="2.4"/>'
                  '<rect x="44" y="26" width="12" height="6" rx="2" fill="#1f5a48"/>'
                  '<rect x="36" y="74" width="28" height="18" rx="3" fill="#1f5a48"/>'
                  '<rect x="39" y="77" width="6" height="12" fill="#c8ff6a"/><rect x="47" y="77" width="6" height="12" fill="#c8ff6a"/>'
                  '<rect x="55" y="77" width="6" height="12" fill="#c8ff6a" class="bar3"/>'),
    "rulebook": (26, 32, 96, (50, 58), True,
                 '<rect x="24" y="32" width="52" height="64" rx="4" fill="#3b5bdb" stroke="#1c2d77" stroke-width="2.4"/>'
                 '<rect x="24" y="32" width="8" height="64" fill="#2c47b8"/>'
                 '<rect x="38" y="78" width="30" height="10" rx="2" fill="#fff" fill-opacity=".9"/>'),
    "flame": (24, 28, 96, (50, 68), False,
              '<path d="M50 28C58 44 76 50 76 72A26 24 0 0 1 24 72C24 58 34 52 36 42C40 52 44 54 46 50C48 42 46 36 50 28Z" '
              'fill="#ff8a3d" stroke="#a83c12" stroke-width="2.4"/>'
              '<path d="M50 56C56 64 64 68 62 78A12 11 0 0 1 38 78C38 70 46 66 50 56Z" fill="#ffd23f"/>'),
    "passport": (24, 30, 96, (50, 58), True,
                 '<rect x="26" y="30" width="48" height="66" rx="4" fill="#24407a" stroke="#14244a" stroke-width="2.4"/>'
                 '<rect x="26" y="30" width="6" height="66" fill="#1b3160"/>'
                 '<circle cx="53" cy="82" r="7" fill="none" stroke="#e8c35a" stroke-width="2"/>'),
    "ticket": (32, 42, 88, (48, 64), False,
               '<path d="M18 42h64v14a6 6 0 0 0 0 12v20h-64v-20a6 6 0 0 0 0 -12z" fill="#f6a8c8" stroke="#a24d76" stroke-width="2.4"/>'
               '<path d="M70 46v38" stroke="#a24d76" stroke-dasharray="3 3"/>'),
    "globe": (26, 32, 92, (50, 58), False,
              '<path d="M50 84v8M38 96h24" stroke="#5b4a3a" stroke-width="4" stroke-linecap="round"/>'
              '<circle cx="50" cy="58" r="26" fill="#6fb7ea" stroke="#2f5f86" stroke-width="2.4"/>'
              '<path d="M32 46q8 -6 14 2q-2 8 -10 6zM56 64q10 -4 14 4q-4 10 -12 8q-6 -6 -2 -12z" fill="#7cc46a"/>'),
    "pin": (24, 28, 96, (50, 52), False,
            '<path d="M50 96C38 78 26 66 26 52a24 24 0 0 1 48 0c0 14 -12 26 -24 44z" fill="#e8513f" stroke="#8a2a1f" stroke-width="2.4"/>'
            '<circle cx="50" cy="52" r="15" fill="#fff"/>'),
    "bottle": (18, 24, 98, (50, 66), False,
               '<rect x="43" y="16" width="14" height="10" rx="2" fill="#2f6f86"/>'
               '<path d="M42 26h16q0 8 8 14v52q0 6 -6 6h-20q-6 0 -6 -6v-52q8 -6 8 -14z" fill="#bfe7f5" stroke="#2f6f86" stroke-width="2.4"/>'
               '<rect x="34" y="58" width="32" height="18" fill="#56a8f5"/>'),
}


def face(fx, fy, t, expr, look, L, seed):
    lx, ly = look[0] * 2.2, look[1] * 1.6
    blink = (t + seed * 0.7) % 3.6 < 0.12
    o = []
    if expr == "sleep" or blink:
        o.append(f'<path d="M{fx-11} {fy}q4 3 8 0M{fx+3} {fy}q4 3 8 0" stroke="{L}" stroke-width="2.4" fill="none" stroke-linecap="round"/>')
    else:
        r = 6 if expr == "shock" else 4.4
        for ex in (fx - 7, fx + 7):
            o.append(f'<ellipse cx="{ex}" cy="{fy}" rx="{r}" ry="{r*1.2:.1f}" fill="#fff" stroke="{L}" stroke-width="1.8"/>'
                     f'<circle cx="{ex+lx:.1f}" cy="{fy+1+ly:.1f}" r="{2.4 if expr != "shock" else 2}" fill="{INK}"/>')
    bro = {"angry": (3, -1), "sad": (-3, 1), "smug": (1, 0), "shock": (-2, -2)}.get(expr, (0, 0))
    o.append(f'<path d="M{fx-12} {fy-9+bro[1]}l8 {bro[0]}M{fx+12} {fy-9+bro[1]}l-8 {bro[0]}" stroke="{L}" stroke-width="2" stroke-linecap="round"/>')
    if expr in ("happy", "cheer"):
        o.append(f'<path d="M{fx-9} {fy+8}h18q-1 10 -9 10q-8 0 -9 -10z" fill="#fff" stroke="{L}" stroke-width="2" stroke-linejoin="round"/>')
    elif expr == "shock":
        o.append(f'<ellipse cx="{fx}" cy="{fy+13}" rx="5" ry="6.5" fill="#5a1f2a" stroke="{L}" stroke-width="1.8"/>')
    elif expr == "sad":
        o.append(f'<path d="M{fx-7} {fy+14}q7 -6 14 0" stroke="{L}" stroke-width="2.2" fill="none" stroke-linecap="round"/>'
                 f'<path d="M{fx+17} {fy-14}q-3.5 6 0 7.5q3.5 -1.5 0 -7.5z" fill="#8fd3f0" stroke="{INK}" stroke-width="1"/>')
    elif expr == "smug":
        o.append(f'<path d="M{fx-6} {fy+10}q8 5 13 -3" stroke="{L}" stroke-width="2.2" fill="none" stroke-linecap="round"/>')
    else:
        o.append(f'<path d="M{fx-6} {fy+9}q6 4.5 12 0" stroke="{L}" stroke-width="2.2" fill="none" stroke-linecap="round"/>')
    return "".join(o)


def arms(hw, cy, t, pose, seed):
    lim = f'stroke="{INK}" stroke-width="3.2" fill="none" stroke-linecap="round" stroke-linejoin="round"'
    wv = math.sin(t * 9 + seed) * 6
    L, R = 50 - hw, 50 + hw
    p = {
        "idle": (f"M{L} {cy}q-9 4 -12 14", f"M{R} {cy}q9 4 12 14"),
        "wave": (f"M{L} {cy}q-9 4 -12 14", f"M{R} {cy}q10 -4 13 {-20 + wv:.1f}"),
        "cheer": (f"M{L} {cy}q-10 -6 -12 {-22 - wv:.1f}", f"M{R} {cy}q10 -6 12 {-22 + wv:.1f}"),
        "point": (f"M{L} {cy}q-9 4 -12 14", f"M{R} {cy}l20 -6"),
        "shrug": (f"M{L} {cy}q-12 -2 -14 -12", f"M{R} {cy}q12 -2 14 -12"),
        "hold": (f"M{L} {cy}q-6 10 4 16", f"M{R} {cy}q6 10 -4 16"),
        "stop": (f"M{L} {cy}q-9 4 -12 14", f"M{R} {cy}q12 0 16 -14"),
    }[pose]
    hands = ""
    if pose == "stop":
        hands = f'<circle cx="{R+16}" cy="{cy-16}" r="4.5" fill="#fff" stroke="{INK}" stroke-width="2"/>'
    return f'<path d="{p[0]}" {lim}/><path d="{p[1]}" {lim}/>' + hands


def char(kind, x, y, s, t, expr="happy", pose="idle", look=(0, 0), seed=0, squash=0.0, rot=0.0, flip=False):
    """Object character with its feet at (x, y); s = pixels per box unit (box is 100 x 120)."""
    hw, top, bot, (fx, fy), dark, body = OBJ[kind]
    L = "#fff" if dark else INK
    lim = f'stroke="{INK}" stroke-width="3.2" fill="none" stroke-linecap="round" stroke-linejoin="round"'
    bob = math.sin(t * 6 + seed) * 1.5 if pose != "idle" else math.sin(t * 2.5 + seed) * 0.8
    legs = f'<path d="M42 {bot}V112h-7M58 {bot}V112h7" {lim}/>'
    cy = (top + bot) / 2
    sx = (-1 if flip else 1) * (1 + squash * 0.25); sy = 1 - squash * 0.25
    return (f'<g transform="translate({x:.1f} {y:.1f}) rotate({rot:.2f}) scale({s*sx:.3f} {s*sy:.3f}) translate(-50 -114)">'
            f'<ellipse cx="50" cy="114" rx="26" ry="3.5" fill="#000" fill-opacity=".18"/>{legs}'
            f'<g transform="translate(0 {bob:.2f})">{arms(hw, cy, t, pose, seed)}{body}{face(fx, fy, t, expr, look, L, seed)}</g></g>')


# ---------------------------------------------------------------- type & decor
def label(s, x, y, size, fill="#fff", stroke=INK, sw=None, anchor="middle", rot=0.0, maxw=None, font="Anton"):
    if maxw:
        size = fit(s, size, maxw)
    sw = sw if sw is not None else max(6, size * 0.12)
    tr = f' transform="rotate({rot:.2f} {x:.1f} {y:.1f})"' if rot else ""
    common = f'x="{x:.1f}" y="{y:.1f}" font-family="{font}" font-size="{size}" text-anchor="{anchor}"'
    out = f'<g{tr}>'
    if stroke:
        out += f'<text {common} fill="{stroke}" stroke="{stroke}" stroke-width="{sw:.1f}" stroke-linejoin="round">{esc(s)}</text>'
    return out + f'<text {common} fill="{fill}">{esc(s)}</text></g>'


def chip(s, x, y, size, bg, fg="#fff", rot=0.0, p=1.0, theme="pop", maxw=900, font="Anton"):
    if p <= 0:
        return ""
    size = fit(s, size, maxw, font); w = measure(s, size, font) + size * 0.9; h = size * 1.35
    sc = back(p)
    if theme in MONO:
        if bg.lower() not in ("#fff", "#ffffff"):
            bg, fg = INK, (CREAM if theme == "vintage" else "#fff")
        else:
            fg = INK
    if theme == "vintage" and bg.lower() not in ("#fff", "#ffffff"):
        bg = VMAP.get(bg.lower(), bg if bg in (VRED, VTEAL, VNAVY, INK) else VTEAL)
        fg = INK if bg == VMUST else CREAM
    if theme == "blob" and bg.lower() not in ("#fff", "#ffffff", INK):
        bg = "#4A6FA5" if bg.lower() != "#e8513f" else bg
    inked = theme in ("pop", "doodle", "vintage", "blob")
    border = f'stroke="{INK}" stroke-width="{5 if theme == "doodle" else 7}"' if inked else 'stroke="#fff" stroke-width="12"'
    shadow = (f'<rect x="{-w/2+10:.1f}" y="{-h/2+12:.1f}" width="{w:.1f}" height="{h:.1f}" rx="{h*.28:.1f}" fill="{INK}"/>' if inked
              else f'<rect x="{-w/2+6:.1f}" y="{-h/2+10:.1f}" width="{w:.1f}" height="{h:.1f}" rx="{h*.28:.1f}" fill="#000" fill-opacity=".14"/>')
    return (f'<g transform="translate({x:.1f} {y:.1f}) rotate({rot:.2f}) scale({sc:.3f})">{shadow}'
            f'<rect x="{-w/2:.1f}" y="{-h/2:.1f}" width="{w:.1f}" height="{h:.1f}" rx="{h*.28:.1f}" fill="{bg}" {border}/>'
            f'<text x="0" y="{size*0.36:.1f}" font-family="{font}" font-size="{size}" text-anchor="middle" fill="{fg}">{esc(s)}</text></g>')


def sticker_wrap(inner, theme):
    """Paper theme: give a character a white sticker outline and a soft shadow."""
    if theme != "paper":
        return inner
    return (f'<g transform="translate(8 12)" opacity=".12" filter="url(#flat)">{inner}</g>{inner}')


class Look:
    def __init__(self, theme, vid, idx, colors=None):
        """colors (optional, from the job): {"backgrounds": [...], "accent": "#hex"} to pick the palette by hand."""
        self.theme = theme
        colors = colors or {}
        r = random.Random(zlib.crc32(f"{vid}".encode()))
        _THEME["v"] = theme
        base = {"pop": POP, "paper": PAPER, "doodle": ["#FFFFFF", "#FFF3B0", "#D8F3DC", "#FFD6E0", "#D6E4FF", "#FFE5CC"],
                "blob": ["#FBF8F2", "#EAF2FB", "#FDF0E4", "#EEF6EC", "#F6EEF8"],
                "vintage": ["#E8C872", "#9CC5B9", "#E79A86", "#C9D7A2", "#E6B8C0", "#A9C4D9"]}[theme]
        pal = list(colors.get("backgrounds") or base)
        if not colors.get("backgrounds"):
            r.shuffle(pal)
        self.pal = pal; self.idx = idx; self.rng = random.Random(zlib.crc32(f"{vid}-{idx}".encode()))
        self.bg = pal[idx % len(pal)]; self.prev = pal[(idx - 1) % len(pal)]
        self.accent = colors.get("accent") or (POP[(POP.index(self.bg) + 3) % len(POP)] if self.bg in POP else POP[(idx * 3 + 1) % len(POP)])
        self.flip = idx % 2 == (1 if theme in ("pop", "doodle", "vintage") else 0)
        if theme in MONO:
            self.accent = colors.get("accent") or INK
        elif theme == "blob":
            self.accent = colors.get("accent") or "#4A6FA5"
        elif theme == "vintage":
            self.accent = colors.get("accent") or [VRED, VTEAL, VNAVY][idx % 3]

    def defs(self):
        return ('<defs><filter id="stk" x="-20%" y="-20%" width="140%" height="140%">'
                '<feMorphology in="SourceAlpha" operator="dilate" radius="9" result="d"/>'
                '<feFlood flood-color="#ffffff"/><feComposite in2="d" operator="in" result="w"/>'
                '<feOffset in="d" dx="6" dy="10" result="o"/><feFlood flood-color="#000" flood-opacity=".15"/><feComposite in2="o" operator="in" result="sh"/>'
                '<feMerge><feMergeNode in="sh"/><feMergeNode in="w"/><feMergeNode in="SourceGraphic"/></feMerge></filter>'
                '<filter id="flat"><feColorMatrix type="matrix" values="0 0 0 0 0  0 0 0 0 0  0 0 0 0 0  0 0 0 1 0"/></filter>'
                '<filter id="mono"><feColorMatrix type="matrix" values=".33 .33 .33 0 0 .33 .33 .33 0 0 .33 .33 .33 0 0 0 0 0 1 0"/></filter>'
                '<filter id="sepia"><feColorMatrix type="matrix" values=".39 .77 .19 0 0 .35 .69 .17 0 0 .27 .53 .13 0 0 0 0 0 1 0"/></filter>'
                '<filter id="bluish"><feColorMatrix type="matrix" values=".2 .2 .2 0 .1 .25 .25 .25 0 .15 .3 .3 .3 0 .3 0 0 0 1 0"/></filter>'
                '<radialGradient id="vig"><stop offset=".55" stop-color="#000" stop-opacity="0"/><stop offset="1" stop-color="#2a1d0a" stop-opacity=".55"/></radialGradient>'
                '<pattern id="grid" width="54" height="54" patternUnits="userSpaceOnUse"><path d="M54 0H0V54" fill="none" stroke="#000" stroke-opacity=".07" stroke-width="2"/></pattern>'
                '<pattern id="dots" width="36" height="36" patternUnits="userSpaceOnUse"><circle cx="9" cy="9" r="5" fill="#fff" fill-opacity=".22"/></pattern>'
                '</defs>')

    def background(self, t, motif):
        bg = self.bg
        if self.theme == "pop":
            o = f'<rect width="{W}" height="{H}" fill="{bg}"/>'
            if motif == "burst":
                rays = "".join(f'<path d="M540 900L{540+1600*math.cos(a):.0f} {900+1600*math.sin(a):.0f}L{540+1600*math.cos(a+0.13):.0f} {900+1600*math.sin(a+0.13):.0f}Z"/>'
                               for a in [i * 0.26 + t * 0.15 for i in range(24)])
                o += f'<g fill="#fff" fill-opacity=".14">{rays}</g>'
            elif motif == "stripes":
                o += f'<g transform="translate({(t*40)%120:.1f} 0) rotate(-30 540 960)" fill="#fff" fill-opacity=".12">' + "".join(
                    f'<rect x="{-1200+i*120}" y="-800" width="60" height="3600"/>' for i in range(30)) + '</g>'
            elif motif == "split":
                o += f'<rect x="{W/2}" width="{W/2}" height="{H}" fill="{self.accent}"/>'
            elif motif == "blob":
                o += f'<circle cx="{820 if not self.flip else 260}" cy="520" r="{420+math.sin(t*1.5)*14:.0f}" fill="#fff" fill-opacity=".18"/>'
                o += f'<circle cx="{200 if not self.flip else 880}" cy="1500" r="300" fill="#000" fill-opacity=".06"/>'
            o += f'<rect width="{W}" height="{H}" fill="url(#dots)" opacity=".5"/>'
            return o
        if self.theme in PEOPLE:
            return self.people_bg(t)
        # paper
        o = f'<rect width="{W}" height="{H}" fill="{bg}"/><rect width="{W}" height="{H}" fill="url(#grid)"/>'
        o += f'<path d="M120 0V{H}" stroke="#e86a5a" stroke-opacity=".35" stroke-width="4"/>' if not self.flip else f'<path d="M{W-120} 0V{H}" stroke="#e86a5a" stroke-opacity=".35" stroke-width="4"/>'
        r = random.Random(self.idx * 7 + 3)
        for _ in range(5):
            x, y = r.randint(120, 960), r.choice([r.randint(160, 420), r.randint(1480, 1800)])
            col = POP[r.randint(0, len(POP) - 1)]
            kind = r.randint(0, 2)
            if kind == 0:
                o += f'<path d="M{x} {y}l10 22l24 3l-18 16l5 24l-21 -12l-21 12l5 -24l-18 -16l24 -3z" fill="none" stroke="{col}" stroke-width="5" stroke-linejoin="round" opacity=".7"/>'
            elif kind == 1:
                o += f'<path d="M{x} {y}q20 -30 40 0t40 0t40 0" fill="none" stroke="{col}" stroke-width="6" stroke-linecap="round" opacity=".6"/>'
            else:
                o += f'<circle cx="{x}" cy="{y}" r="16" fill="none" stroke="{col}" stroke-width="5" opacity=".6"/>'
        return o

    @property
    def inked(self):
        return self.theme != "paper"

    def c(self, col):
        """Colour for accents: black ink in the mono themes, blue family in blob."""
        if self.theme in MONO:
            return INK
        if self.theme == "vintage":
            return VMAP.get(col.lower(), [VRED, VTEAL, VMUST, VNAVY][POP.index(col) % 4] if col in POP else VTEAL)
        if self.theme == "blob" and col not in ("#e8513f",):
            return "#4A6FA5"
        return col

    def people_bg(self, t):
        bg = self.bg; th = self.theme
        o = f'<rect width="{W}" height="{H}" fill="{bg}"/>'
        r = random.Random(self.idx * 11 + 5)
        if th == "doodle":
            for _ in range(7):
                x, y = r.randint(80, 1000), r.choice([r.randint(160, 400), r.randint(1460, 1820)])
                k = r.randint(0, 2)
                if k == 0:
                    o += f'<path d="M{x} {y}l8 18l20 2l-15 13l4 20l-17 -10l-17 10l4 -20l-15 -13l20 -2z" fill="none" stroke="{INK}" stroke-width="4" stroke-linejoin="round"/>'
                elif k == 1:
                    o += f'<path d="M{x} {y}q16 -24 32 0t32 0t32 0" fill="none" stroke="{INK}" stroke-width="5" stroke-linecap="round"/>'
                else:
                    o += f'<path d="M{x} {y}m-14 0a14 14 0 1 0 28 0a14 14 0 1 0 -28 0" fill="none" stroke="{INK}" stroke-width="4"/>'
        elif th == "blob":
            for k in range(4):
                x, y = r.randint(100, 980), r.randint(200, 1800); rr = r.randint(140, 260)
                o += f'<ellipse cx="{x}" cy="{y}" rx="{rr}" ry="{rr*0.8:.0f}" fill="{BLUE}" fill-opacity=".28" transform="rotate({r.randint(0,90)} {x} {y})"/>'
        else:  # vintage: sun rays, vignette, grain, scratches, flicker
            rays = "".join(f'<path d="M540 960L{540+1700*math.cos(a):.0f} {960+1700*math.sin(a):.0f}L{540+1700*math.cos(a+0.11):.0f} {960+1700*math.sin(a+0.11):.0f}Z"/>'
                           for a in [i * 0.22 for i in range(29)])
            o += f'<g fill="#fff8e6" fill-opacity=".22">{rays}</g>'
        return o

    def overlay(self, t):
        if self.theme != "vintage":
            return ""
        f = int(t * 24); r = random.Random(f)
        o = f'<rect width="{W}" height="{H}" fill="url(#vig)"/>'
        for _ in range(2):
            x = r.randint(0, W)
            o += f'<path d="M{x} 0V{H}" stroke="#3a2a12" stroke-opacity="{r.uniform(.08,.22):.2f}" stroke-width="{r.choice([1,2,3])}"/>'
        for _ in range(40):
            o += f'<circle cx="{r.randint(0,W)}" cy="{r.randint(0,H)}" r="{r.uniform(1,3):.1f}" fill="#2a1d0a" fill-opacity=".25"/>'
        o += f'<rect width="{W}" height="{H}" fill="#fff" fill-opacity="{r.uniform(0,.05):.3f}"/>'
        return o

    def wipe(self, t):
        """Entry transition: previous scene colour shrinks away in a circle (pop) or slides off (paper)."""
        p = ease(seg(t, 0, 0.45))
        if p >= 1 or self.idx == 0:
            return ""
        if self.theme == "pop":
            r = 1300 * (1 - p)
            cx = 540 + (300 if self.flip else -300)
            return f'<circle cx="{cx}" cy="960" r="{r:.0f}" fill="{self.prev}"/>'
        x = -W * p if not self.flip else W * p
        grid = f'<rect x="{x:.0f}" width="{W}" height="{H}" fill="url(#grid)"/>' if self.theme == "paper" else ""
        return f'<rect x="{x:.0f}" width="{W}" height="{H}" fill="{self.prev}"/>' + grid

    def tape(self, x, y, w, rot):
        if self.theme != "paper":
            return ""
        col = POP[(self.idx * 2 + 5) % len(POP)]
        return f'<rect x="{x-w/2:.0f}" y="{y-18:.0f}" width="{w}" height="36" fill="{col}" fill-opacity=".55" transform="rotate({rot} {x} {y})"/>'

    def title(self, s, t):
        """Scene title in a different corner/size each scene."""
        p = seg(t, 0.15, 0.35)
        pos = [(540, 250, 0, 96), (300, 240, -4, 84), (780, 240, 4, 84), (320, 250, -3, 84), (540, 260, 3, 92)][self.idx % 5]
        if self.inked:
            return chip(s.upper(), pos[0], pos[1], pos[3], INK, "#fff", rot=pos[2], p=p, theme="pop", maxw=560, font=HEAD_FONT)
        return chip(s.upper(), pos[0], pos[1], pos[3], "#fff", INK, rot=pos[2], p=p, theme="paper", maxw=560, font=HEAD_FONT) + self.tape(pos[0], pos[1] - pos[3] * 0.62, 140, pos[2] - 6)

    def progress(self, idx, n):
        # leaves the top-right corner free for the brand logo (brand.json logo_position)
        y = 120; w = 130; gap = 18; x0 = (W - 190 - (n * w + (n - 1) * gap)) / 2
        c = "#fff" if self.theme == "pop" else INK
        return "".join(f'<rect x="{x0+i*(w+gap):.0f}" y="{y}" width="{w}" height="12" rx="6" fill="{c}" fill-opacity="{0.9 if i <= idx else 0.3}"/>' for i in range(n))


# ---------------------------------------------------------------- scene types
def opt_card(lb, kind, x, y, t, p, look, win=None, seed=0, s=4.2):
    """An option = a character standing on a label plate."""
    if p <= 0:
        return ""
    sc = back(p)
    expr = "happy" if win else ("sad" if win is False else "smile")
    pose = "cheer" if win else ("shrug" if win is False else "wave")
    o = f'<g transform="translate({x:.0f} {y:.0f}) scale({sc:.3f})">'
    o += sticker_wrap(char(kind, 0, 0, s, t, expr, pose, seed=seed), look.theme)
    o += chip(lb, 0, 70, 64, "#fff" if look.theme == "paper" else look.accent, INK if look.theme == "paper" else "#fff", rot=-3 if seed % 2 else 3, theme=look.theme)
    return o + "</g>"


def scene_hook(g, t, d, look, cue):
    o = look.background(t, "burst")
    hero = g.get("hero", "powerbank")
    ctx = g.get("context", [])
    ctx_end = d * 0.42 if ctx else 0
    hx = 540
    p_in = ease(seg(t, 0.1, 0.5))
    o += sticker_wrap(char(hero, hx, 1220 + (1 - p_in) * 500, 5.8, t, "shock" if t > ctx_end else "happy",
                           "shrug" if t > ctx_end else "wave", look=(0, -1), seed=1), look.theme)
    cue(0.15, "whoosh")
    for i, line in enumerate(ctx):
        a = 0.35 + i * 0.6
        if t < ctx_end + 0.3:
            o += chip(line, 540, 420 + i * 150, 70, [look.accent, "#fff"][i % 2], ["#fff", INK][i % 2] if look.inked else INK,
                      rot=[-3, 2][i % 2], p=seg(t, a, 0.3) * (1 - seg(t, ctx_end, 0.3)), theme=look.theme)
            cue(a, "pop")
    opts = g.get("options", [])
    for i, (lb, kind) in enumerate(opts):
        a = ctx_end + 0.3 + i * 0.35
        side = -1 if i == 0 else 1
        o += opt_card(lb, kind, 540 + side * 330, 700, t, seg(t, a, 0.4), look, seed=i + 2, s=3.4)
        cue(a, "pop")
    if opts:
        p = seg(t, ctx_end + 1.1, 0.3)
        if p > 0:
            o += f'<g transform="translate(540 470) scale({back(p):.3f}) rotate({math.sin(t*4)*6:.1f})">' + label("?", 0, 60, 200, "#fff", INK, 14) + "</g>"
    if g.get("sticker"):
        o += chip(g["sticker"], 540, 1600, 76, "#e8513f", "#fff", rot=-3, p=seg(t, d * 0.7, 0.35), theme=look.theme, maxw=900)
        cue(d * 0.7, "boing")
    return o


def scene_versus(g, t, d, look, cue):
    o = look.background(t, "split") if look.theme == "pop" else look.background(t, "")
    if look.theme == "paper":
        o += f'<path d="M540 300V1250" stroke="{INK}" stroke-width="6" stroke-dasharray="18 14" stroke-linecap="round"/>'
    L, R = g["left"], g["right"]
    loser = g.get("loser", "left")
    verdict = d * 0.45
    for i, (lb, kind) in enumerate((L, R)):
        x = 270 if i == 0 else 810
        lost = (loser == "left") == (i == 0)
        win = None if t < verdict else (not lost)
        o += opt_card(lb, kind, x, 1050, t, seg(t, 0.2 + i * 0.3, 0.4), look, win=win, seed=i + 5, s=5.0)
        cue(0.2 + i * 0.3, "pop")
        if lost and t >= verdict:
            p = back(seg(t, verdict, 0.3))
            o += f'<g transform="translate({x} 760) scale({p:.3f}) rotate(-12)"><path d="M-130 -130L130 130M130 -130L-130 130" stroke="{look.c("#e8513f")}" stroke-width="44" stroke-linecap="round"/></g>'
    cue(verdict, "buzz")
    pv = seg(t, 0.8, 0.3)
    if pv > 0:
        o += f'<g transform="translate(540 760) scale({back(pv):.3f}) rotate({-8+math.sin(t*3)*4:.1f})"><circle r="92" fill="{INK}"/>' + label("VS", 0, 34, 96, "#ffd23f", None) + "</g>"
    if g.get("stamp"):
        o += label(g["stamp"], 540, 470, 150, look.c("#e8513f"), "#fff" if (look.theme in MONO or not look.inked) else INK, 12, rot=-8) if t > verdict + 0.2 else ""
    if g.get("note"):
        o += chip(g["note"], 540, 1560, 64, "#fff" if look.inked else look.accent, INK if look.inked else "#fff", rot=2, p=seg(t, d * 0.6, 0.35), theme=look.theme)
    if g.get("source"):
        o += chip(g["source"], 540, 1700, 40, INK, "#fff", rot=0, p=seg(t, d * 0.7, 0.3), theme=look.theme)
    return o


def scene_list(g, t, d, look, cue):
    o = look.background(t, "stripes")
    left = not look.flip
    hx = 260 if left else 820
    o += sticker_wrap(char(g.get("hero", "flame"), hx, 1240, 5.6, t, g.get("expr", "shock"), "point" if left else "point",
                           look=(1 if left else -1, 0), seed=3, flip=not left), look.theme)
    items = g.get("items", [])
    x0 = 500 if left else 80
    for i, it in enumerate(items):
        a = 0.5 + i * (d * 0.5 / max(1, len(items)))
        p = seg(t, a, 0.35)
        if p <= 0:
            continue
        y = 470 + i * 200
        dx = (1 - ease(p)) * (500 if left else -500)
        w = 500
        o += f'<g transform="translate({x0+dx:.0f} {y})">'
        if look.inked:
            o += f'<rect x="8" y="10" width="{w}" height="150" rx="28" fill="{INK}"/><rect width="{w}" height="150" rx="28" fill="#fff" stroke="{INK}" stroke-width="7"/>'
        else:
            o += f'<rect width="{w}" height="150" rx="10" fill="#fff" transform="rotate({(-1)**i*1.5})"/>' + look.tape(w / 2, 0, 120, (-1) ** i * 4)
        o += f'<circle cx="75" cy="75" r="44" fill="{look.c(POP[(i*2+look.idx)%len(POP)])}" stroke="{INK}" stroke-width="5"/>'
        o += label(str(i + 1), 75, 101, 72, "#fff", INK, 7)
        o += label(it, 140, 103, 64, INK, None, anchor="start", maxw=w - 160) + "</g>"
        cue(a, "pop")
    if g.get("sticker"):
        o += chip(g["sticker"], 540 if not left else 600, 1110, 80, "#e8513f", "#fff", rot=-4, p=seg(t, d * 0.65, 0.35), theme=look.theme)
        cue(d * 0.65, "boing")
    if g.get("source"):
        o += chip(g["source"], 540, 1650, 42, INK, "#fff", p=seg(t, d * 0.3, 0.3), theme=look.theme)
    return o


def scene_rules(g, t, d, look, cue):
    o = look.background(t, "blob")
    left = look.flip
    hero = g.get("hero", "rulebook")
    hx = 290 if left else 790
    p_in = ease(seg(t, 0.1, 0.45))
    o += sticker_wrap(char(hero, hx, 1250, 5.2, t, "smug", "stop" if t > d * 0.3 else "idle", look=(-1 if not left else 1, 0), seed=4, flip=not left,
                           rot=(1 - p_in) * 40), look.theme)
    checks = g.get("checks", [])
    bx = 90 if not left else 450
    o += f'<g transform="translate({bx} 400)">'
    if look.inked:
        o += f'<rect x="12" y="14" width="540" height="{110+len(checks)*150}" rx="34" fill="{INK}"/>'
        o += f'<rect width="540" height="{110+len(checks)*150}" rx="34" fill="#fff" stroke="{INK}" stroke-width="8"/>'
    else:
        o += f'<rect width="540" height="{110+len(checks)*150}" rx="12" fill="#fff" transform="rotate(-1.5)"/>' + look.tape(270, 0, 180, 3)
    o += label(g.get("heading", "THE RULE"), 270, 90, 64, INK, None, maxw=480)
    for i, ck in enumerate(checks):
        a = 0.6 + i * 0.7
        p = seg(t, a, 0.3)
        y = 170 + i * 150
        o += f'<rect x="36" y="{y-18}" width="64" height="64" rx="12" fill="none" stroke="{INK}" stroke-width="6"/>'
        if p > 0:
            o += f'<path d="M48 {y+14}l14 16l30 -36" fill="none" stroke="{look.c("#3cc46a")}" stroke-width="12" stroke-linecap="round" stroke-linejoin="round" stroke-dasharray="80" stroke-dashoffset="{80*(1-p):.1f}"/>'
            cue(a, "ding")
        o += label(ck, 124, y + 36, 54, INK, None, anchor="start", maxw=390)
    o += "</g>"
    if g.get("source"):
        o += chip(g["source"], 540, 1640, 42, INK, "#fff", p=seg(t, 0.4, 0.3), theme=look.theme)
    if g.get("sticker"):
        o += chip(g["sticker"], hx, 1520, 78, "#3cc46a", "#fff", rot=3, p=seg(t, d * 0.7, 0.35), theme=look.theme)
        cue(d * 0.7, "boing")
    return o


def scene_cta(g, t, d, look, cue):
    o = look.background(t, "burst")
    cast = g.get("cast", ["powerbank", "backpack", "suitcase"])
    n = len(cast)
    for i, kind in enumerate(cast):
        x = 540 + (i - (n - 1) / 2) * 300
        jump = abs(math.sin(t * 5 + i * 1.3)) * 60 if t > 0.5 else 0
        p = seg(t, 0.1 + i * 0.2, 0.4)
        if p > 0:
            o += sticker_wrap(char(kind, x, 1240 - jump, 4.0 * back(p), t, "happy", "cheer", seed=i + 7), look.theme)
            cue(0.1 + i * 0.2, "pop")
    o += chip(g.get("sticker", "TIP!"), 540, 560, 110, "#3cc46a", "#fff", rot=-3, p=seg(t, 0.5, 0.4), theme=look.theme, maxw=940)
    cue(0.5, "ding")
    if g.get("note"):
        o += chip(g["note"], 540, 720, 48, "#fff", INK, rot=2, p=seg(t, 1.0, 0.35), theme=look.theme, maxw=940)
    o += chip(g.get("save", "SAVE FOR YOUR NEXT TRIP"), 540, 1560, 56, "#ffd23f", INK, rot=-2, p=seg(t, d - 3.0, 0.4), theme=look.theme, maxw=940)
    cue(max(0.1, d - 3.0), "pop")
    # confetti
    r = random.Random(look.idx)
    for k in range(40):
        x = r.uniform(0, W); sp = r.uniform(200, 420); y = (r.uniform(-400, 0) + (t - 0.4) * sp)
        if t > 0.4 and -50 < y < H:
            col = look.c(POP[k % len(POP)])
            o += f'<rect x="{x:.0f}" y="{y:.0f}" width="18" height="30" fill="{col}" transform="rotate({(t*200+k*37)%360:.0f} {x:.0f} {y:.0f})"/>'
    return o


SCENES = {"obj_hook": scene_hook, "obj_versus": scene_versus, "obj_list": scene_list, "obj_rules": scene_rules, "obj_cta": scene_cta}


def render_scene(scene, idx, n, dur, out, theme="pop", video_id="TWA", colors=None):
    g = scene["graphic"]; look = Look(theme, video_id, idx, colors)
    frames = int(round(dur * FPS))
    enc = subprocess.Popen(["ffmpeg", "-y", "-v", "error", "-f", "rawvideo", "-pix_fmt", "rgba", "-s", f"{W}x{H}", "-r", str(FPS),
                            "-i", "-", "-c:v", "libx264", "-preset", "veryfast", "-crf", "18", "-pix_fmt", "yuv420p", str(out)],
                           stdin=subprocess.PIPE)
    cues = {}

    def cue(at, name):
        cues.setdefault(round(at, 2), name)

    fn = SCENES[g["type"]]
    for f in range(frames):
        t = f / FPS
        body = fn(g, t, dur, look, cue)
        svg = (f'<svg xmlns="http://www.w3.org/2000/svg" width="{W}" height="{H}" viewBox="0 0 {W} {H}">{look.defs()}{body}'
               f'{look.title(scene.get("on_screen", ""), t)}{look.progress(idx, n)}{look.overlay(t)}{look.wipe(t)}</svg>')
        png = cairosvg.svg2png(bytestring=svg.encode())
        enc.stdin.write(Image.open(io.BytesIO(png)).convert("RGBA").tobytes())
    enc.stdin.close(); enc.wait()
    if idx > 0:
        cue(0.0, "whoosh")
    return sorted(cues.items())


# ---------------------------------------------------------------- people themes (owner refs 2026-12-12)
# doodle  : black-and-white ink line people on soft solid colours
# blob    : ink line drawn over an offset blue fill blob
# vintage : 1930s rubber-hose look (pie-cut eyes, white gloves, sepia paper, film grain)
# All people are original designs; only the general drawing technique follows the references.
PEOPLE = ("doodle", "blob", "vintage")
MONO = ("doodle",)
# vintage colour (owner 2026-12-12: "add more colour"): muted 1930s print colours
VRED, VTEAL, VMUST, VNAVY = "#C8442F", "#2E7D7A", "#D9A43A", "#3F5D8A"
VMAP = {"#e8513f": VRED, "#3cc46a": VTEAL, "#ffd23f": VMUST}
_THEME = {"v": "pop"}
BLUE = "#9DB7D5"; CREAM = "#F3E7CF"


def _hair(style, ink):
    f = f'fill="{ink}"'
    return [
        f'<g {f}><circle cx="34" cy="22" r="11"/><circle cx="48" cy="15" r="12"/><circle cx="63" cy="20" r="11"/><circle cx="71" cy="32" r="8"/><circle cx="28" cy="34" r="8"/></g>',
        f'<path d="M26 44C22 20 36 12 50 12S78 20 74 44V66H66V34Q50 26 34 34V66H26Z" {f}/>',
        f'<path d="M28 34Q30 14 50 14T72 34Q60 24 40 28Z" {f}/><path d="M70 22q16 6 10 40q-2 8 -8 4q6 -20 -4 -38z" {f}/>',
        f'<path d="M30 30Q34 12 52 14Q46 4 60 6Q56 12 66 16Q74 22 70 32Q56 20 30 30Z" {f}/>',
        f'<path d="M28 34Q30 14 50 14T72 34Q60 24 40 28Z" {f}/><circle cx="50" cy="9" r="8" {f}/>',
        f'<path d="M28 32L32 16L38 24L44 10L50 22L56 8L60 22L68 14L70 32Q50 24 28 32Z" {f}/>',
        f'<path d="M34 54Q50 80 66 54Q66 72 50 74Q34 72 34 54Z" {f}/>',
    ][style]


def _limb(s, e, bend, sw, ink, glove=False):
    cx, cy = (s[0] + e[0]) / 2 + bend[0], (s[1] + e[1]) / 2 + bend[1]
    o = f'<path d="M{s[0]:.1f} {s[1]:.1f}Q{cx:.1f} {cy:.1f} {e[0]:.1f} {e[1]:.1f}" stroke="{ink}" stroke-width="{sw}" fill="none" stroke-linecap="round"/>'
    if glove:
        o += f'<circle cx="{e[0]:.1f}" cy="{e[1]:.1f}" r="5.2" fill="#fff" stroke="{ink}" stroke-width="2"/>'
    return o


def restyle(svg, th):
    """Redraw an object prop in the theme's ink: light fill + black line (doodle/vintage), blue fill (blob)."""
    import re
    light = {"doodle": "#fff", "vintage": CREAM, "blob": BLUE}[th]
    if th == "vintage":  # keep the object's own colours, just ink the lines
        return re.sub(r'stroke="#[0-9a-fA-F]{6}"', f'stroke="{INK}"', svg)
    svg = re.sub(r'stroke="#[0-9a-fA-F]{6}"', f'stroke="{INK}"', svg)
    def f(m):
        c = m.group(1); r, g, b = (int(c[i:i + 2], 16) for i in (0, 2, 4))
        return f'fill="{INK if r + g + b < 300 else light}"'
    return re.sub(r'fill="#([0-9a-fA-F]{6})"', f, svg)


def person(kind, t, expr, pose, look, seed):
    th = _THEME["v"]; ink = INK
    h = zlib.crc32(kind.encode())
    hair = h % 7; rx = 21 + h % 5; ry = 23 + (h >> 3) % 4
    vint = th == "vintage"
    sw = 5 if vint else 3
    wv = math.sin(t * 9 + seed) * 6
    sL, sR = (34, 66), (66, 66)
    ends = {"idle": ((-12, 18), (12, 18)), "wave": ((-12, 18), (14, -22 + wv)), "cheer": ((-14, -24 - wv), (14, -24 + wv)),
            "point": ((-12, 18), (24, -6)), "shrug": ((-16, -10), (16, -10)), "hold": ((4, 18), (-4, 18)),
            "stop": ((-12, 18), (18, -16))}[pose]
    o = ""
    # legs
    if vint:
        o += _limb((43, 92), (40, 110), (-4, 0), sw, ink) + _limb((57, 92), (60, 110), (4, 0), sw, ink)
        o += f'<ellipse cx="36" cy="111" rx="9" ry="4.5" fill="{ink}"/><ellipse cx="64" cy="111" rx="9" ry="4.5" fill="{ink}"/>'
    else:
        o += f'<path d="M43 92V112h-7M57 92V112h7" stroke="{ink}" stroke-width="{sw}" fill="none" stroke-linecap="round" stroke-linejoin="round"/>'
    # body
    body_d = "M34 64Q50 58 66 64L70 94Q50 98 30 94Z"
    if th == "blob":
        o += f'<path d="M37 66Q52 58 70 66L73 96Q52 100 34 96Z" fill="{BLUE}"/>'
        o += f'<path d="{body_d}" fill="none" stroke="{ink}" stroke-width="{sw}" stroke-linejoin="round"/>'
    elif vint:
        outfit = [VRED, VTEAL, VMUST, VNAVY][(h + seed) % 4]
        o += f'<path d="{body_d}" fill="{outfit}" stroke="{ink}" stroke-width="3" stroke-linejoin="round"/><path d="M44 64l6 9l6 -9" fill="{CREAM}" stroke="{ink}" stroke-width="2"/>'
        o += f'<circle cx="38" cy="80" r="2.4" fill="{ink}"/><circle cx="62" cy="80" r="2.4" fill="{ink}"/>'
    else:
        o += f'<path d="{body_d}" fill="#fff" stroke="{ink}" stroke-width="{sw}" stroke-linejoin="round"/>'
    for s, e, b in ((sL, ends[0], (-6, 4)), (sR, ends[1], (6, 4))):
        o += _limb(s, (s[0] + e[0], s[1] + e[1]), b, sw, ink, glove=vint)
    # prop: the scene's travel object, small, in the hand
    if kind in OBJ and pose in ("hold", "idle", "point", "wave"):
        hx, hy = (sR[0] + ends[1][0], sR[1] + ends[1][1]) if pose != "point" else (sL[0] + ends[0][0], sL[1] + ends[0][1])
        o += f'<g transform="translate({hx-22:.1f} {hy-56:.1f}) scale(.55)">{restyle(OBJ[kind][5], th)}</g>'
    # head
    hx0, hy0 = 50, 38
    head = f'<ellipse cx="{hx0}" cy="{hy0}" rx="{rx}" ry="{ry}"'
    if th == "blob":
        o += f'<path d="M{hx0-rx+5} {hy0}q2 -{ry+4} {rx+2} -{ry}q{rx} 2 {rx-1} {ry+6}q-3 {ry} -{rx+4} {ry-2}q-{rx-6} -4 -{rx-2} -{ry}z" fill="{BLUE}"/>'
        o += head + f' fill="none" stroke="{ink}" stroke-width="{sw}"/>'
    else:
        o += head + f' fill="{CREAM if vint else "#fff"}" stroke="{ink}" stroke-width="{sw}"/>'
        o += f'<path d="M{hx0-rx+1} {hy0+4}a4 5 0 0 0 0 0" />'
    o += _hair(hair, ink)
    # face
    fy = hy0 + 2; L = ink
    blink = (t + seed * 0.7) % 3.6 < 0.12
    if vint:
        if blink or expr == "sleep":
            o += f'<path d="M40 {fy}q4 -4 8 0M52 {fy}q4 -4 8 0" stroke="{L}" stroke-width="2.6" fill="none"/>'
        else:
            for ex in (44, 56):
                o += (f'<ellipse cx="{ex}" cy="{fy}" rx="4" ry="{7 if expr=="shock" else 6}" fill="{ink}"/>'
                      f'<path d="M{ex+1} {fy-1}l3 -3v5z" fill="{CREAM}"/>')
        o += f'<ellipse cx="50" cy="{fy+8}" rx="3.5" ry="2.5" fill="{ink}"/>'
        o += f'<circle cx="35" cy="{fy+10}" r="4.5" fill="#E8836F" fill-opacity=".8"/><circle cx="65" cy="{fy+10}" r="4.5" fill="#E8836F" fill-opacity=".8"/>'
    elif th == "blob":
        big = 7 if expr == "shock" else 5.5
        for ex in (42, 58):
            o += f'<circle cx="{ex}" cy="{fy-2}" r="{big}" fill="#fff" stroke="{ink}" stroke-width="2"/>'
            if not blink:
                o += f'<circle cx="{ex+1}" cy="{fy-1}" r="3" fill="{ink}"/>'
        o += f'<path d="M50 {fy+2}q-5 4 0 7q4 1 2 -3" fill="none" stroke="{ink}" stroke-width="2"/>'
    else:
        if expr in ("happy", "cheer") or blink:
            o += f'<path d="M39 {fy}q4 -4 8 0M53 {fy}q4 -4 8 0" stroke="{L}" stroke-width="2.2" fill="none" stroke-linecap="round"/>'
        else:
            r = 3 if expr == "shock" else 2.2
            o += f'<circle cx="43" cy="{fy}" r="{r}" fill="{ink}"/><circle cx="57" cy="{fy}" r="{r}" fill="{ink}"/>'
        o += f'<path d="M50 {fy+1}l-3 9h5" stroke="{ink}" stroke-width="2" fill="none" stroke-linecap="round" stroke-linejoin="round"/>'
        if h % 2:
            o += f'<circle cx="36" cy="{fy+9}" r="4" fill="none" stroke="{ink}" stroke-width="1.6"/><circle cx="64" cy="{fy+9}" r="4" fill="none" stroke="{ink}" stroke-width="1.6"/>'
    my = fy + 15
    if expr in ("happy", "cheer"):
        o += f'<path d="M42 {my-2}q8 10 16 0z" fill="{ink}"/>' + (f'<path d="M46 {my+2}q4 3 8 0" fill="#d9786a"/>' if vint else "")
    elif expr == "shock":
        o += f'<ellipse cx="50" cy="{my}" rx="3.5" ry="4.5" fill="{ink}"/>'
    elif expr == "sad":
        o += f'<path d="M44 {my+2}q6 -6 12 0" stroke="{ink}" stroke-width="2.4" fill="none" stroke-linecap="round"/>'
        o += f'<path d="M{50+rx+2} {hy0-12}q-3 6 0 7.5q3 -1.5 0 -7.5z" fill="#fff" stroke="{ink}" stroke-width="1.2"/>'
    elif expr == "smug":
        o += f'<path d="M44 {my}q7 4 12 -3" stroke="{ink}" stroke-width="2.4" fill="none" stroke-linecap="round"/>'
    else:
        o += f'<path d="M44 {my-1}q6 5 12 0" stroke="{ink}" stroke-width="2.4" fill="none" stroke-linecap="round"/>'
    return o


_char_obj = char


def char(kind, x, y, s, t, expr="happy", pose="idle", look=(0, 0), seed=0, squash=0.0, rot=0.0, flip=False):
    if _THEME["v"] not in PEOPLE:
        return _char_obj(kind, x, y, s, t, expr, pose, look, seed, squash, rot, flip)
    bob = math.sin(t * 6 + seed) * 1.5 if pose != "idle" else math.sin(t * 2.5 + seed) * 0.8
    if _THEME["v"] == "vintage":  # rubber-hose bounce
        bob = abs(math.sin(t * 4 + seed)) * -4
    sx = (-1 if flip else 1)
    return (f'<g transform="translate({x:.1f} {y:.1f}) rotate({rot:.2f}) scale({s*sx:.3f} {s:.3f}) translate(-50 -114)">'
            f'<ellipse cx="50" cy="114" rx="26" ry="3.5" fill="#000" fill-opacity=".18"/>'
            f'<g transform="translate(0 {bob:.2f})">{person(kind, t, expr, pose, look, seed)}</g></g>')
