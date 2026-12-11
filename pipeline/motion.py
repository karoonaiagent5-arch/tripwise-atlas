"""Tripwise Atlas motion-graphics scenes (graphics first, a little real footage).

Each scene is drawn frame by frame with Cairo at 1080x1920 and piped to FFmpeg.
Scene types: terminal_choice, flow, cost_bars, verdict, cta. Every scene shares the
brand background (navy field, turning wireframe globe, flight arcs, drifting dots),
a kinetic headline and a progress rail. Subtitles are added later by render.py.
Nothing here invents numbers: comparison bars are labelled illustrative.
"""
import math, random, subprocess
from pathlib import Path

import cairo

W, H, FPS = 1080, 1920, 30
NAVY, DEEP, TEAL, GOLD, SAND, CORAL = "#142D3B", "#0B1A22", "#297D87", "#D6AE70", "#F4F0E7", "#E0705A"
LIGHT_TEAL = "#4FB3BD"
ROOT = Path(__file__).resolve().parent.parent
LOGO = ROOT / "brand" / "logo_1024_transparent.png"


def rgb(h, a=1.0):
    h = h.lstrip("#")
    return tuple(int(h[i:i + 2], 16) / 255 for i in (0, 2, 4)) + (a,)


def clamp(x, a=0.0, b=1.0):
    return max(a, min(b, x))


def seg(t, start, length):
    """0..1 progress of t inside [start, start+length]."""
    return clamp((t - start) / length) if length > 0 else float(t >= start)


def ease_out(p):
    return 1 - (1 - p) ** 3


def ease_in_out(p):
    return 3 * p * p - 2 * p ** 3


def back_out(p, s=1.7):
    p -= 1
    return p * p * ((s + 1) * p + s) + 1


# ---------- primitives ----------
def rrect(c, x, y, w, h, r):
    r = min(r, w / 2, h / 2)
    c.new_sub_path()
    c.arc(x + w - r, y + r, r, -math.pi / 2, 0)
    c.arc(x + w - r, y + h - r, r, 0, math.pi / 2)
    c.arc(x + r, y + h - r, r, math.pi / 2, math.pi)
    c.arc(x + r, y + r, r, math.pi, 1.5 * math.pi)
    c.close_path()


def font(c, face, size, bold=True):
    c.select_font_face(face, cairo.FONT_SLANT_NORMAL, cairo.FONT_WEIGHT_BOLD if bold else cairo.FONT_WEIGHT_NORMAL)
    c.set_font_size(size)


def text(c, s, x, y, size, color=SAND, face="Anton", align="c", alpha=1.0, bold=True, spacing=0):
    font(c, face, size, bold)
    ext = c.text_extents(s)
    width = ext.x_advance + spacing * (len(s) - 1)
    x0 = x - width / 2 if align == "c" else (x - width if align == "r" else x)
    c.set_source_rgba(*rgb(color, alpha))
    if spacing:
        for ch in s:
            c.move_to(x0, y); c.show_text(ch); x0 += c.text_extents(ch).x_advance + spacing
    else:
        c.move_to(x0, y); c.show_text(s)
    c.new_path()
    return width


def fit_size(c, s, face, size, max_w):
    font(c, face, size)
    w = c.text_extents(s).x_advance
    return size * min(1, max_w / w) if w else size


def soft_shadow(c, x, y, w, h, r, a=0.45):
    for i in range(6):
        rrect(c, x - i * 3, y + 14 - i * 2 + i * 3, w + i * 6, h + i * 4, r + i * 3)
        c.set_source_rgba(0, 0, 0, a / 8)
        c.fill()


# ---------- icons ----------
def draw_card(c, x, y, w, h, tilt=0.0, alpha=1.0):
    c.save(); c.translate(x + w / 2, y + h / 2); c.rotate(tilt); c.translate(-w / 2, -h / 2)
    soft_shadow(c, 0, 0, w, h, h * 0.09, 0.5 * alpha)
    g = cairo.LinearGradient(0, 0, w, h)
    g.add_color_stop_rgba(0, *rgb(LIGHT_TEAL, alpha)); g.add_color_stop_rgba(1, *rgb(TEAL, alpha))
    rrect(c, 0, 0, w, h, h * 0.09); c.set_source(g); c.fill()
    c.set_source_rgba(1, 1, 1, 0.12 * alpha)
    c.move_to(w * 0.45, 0); c.curve_to(w * 0.7, h * 0.4, w * 0.85, h * 0.6, w, h * 0.55); c.line_to(w, 0); c.close_path(); c.fill()
    rrect(c, w * 0.09, h * 0.3, w * 0.16, h * 0.22, 6); c.set_source_rgba(*rgb(GOLD, alpha)); c.fill()
    c.set_source_rgba(*rgb(DEEP, 0.35 * alpha)); c.set_line_width(2)
    for i in range(1, 3):
        c.move_to(w * 0.09, h * 0.3 + i * h * 0.073); c.line_to(w * 0.25, h * 0.3 + i * h * 0.073); c.stroke()
    for i in range(4):
        rrect(c, w * (0.09 + i * 0.2), h * 0.66, w * 0.16, h * 0.07, 4); c.set_source_rgba(1, 1, 1, 0.55 * alpha); c.fill()
    c.arc(w * 0.82, h * 0.8, h * 0.09, 0, 2 * math.pi); c.set_source_rgba(*rgb(CORAL, 0.9 * alpha)); c.fill()
    c.arc(w * 0.89, h * 0.8, h * 0.09, 0, 2 * math.pi); c.set_source_rgba(*rgb(GOLD, 0.9 * alpha)); c.fill()
    c.restore()


def draw_coin(c, x, y, r, sym, alpha=1.0, spin=0.0):
    sx = abs(math.cos(spin)) * 0.85 + 0.15
    c.save(); c.translate(x, y); c.scale(sx, 1)
    c.arc(0, r * 0.12, r, 0, 2 * math.pi); c.set_source_rgba(*rgb("#9c7a3f", alpha)); c.fill()
    g = cairo.RadialGradient(-r * 0.3, -r * 0.4, r * 0.1, 0, 0, r)
    g.add_color_stop_rgba(0, *rgb("#f3d9a4", alpha)); g.add_color_stop_rgba(1, *rgb(GOLD, alpha))
    c.arc(0, 0, r, 0, 2 * math.pi); c.set_source(g); c.fill()
    c.arc(0, 0, r * 0.78, 0, 2 * math.pi); c.set_source_rgba(*rgb("#a8823f", 0.6 * alpha)); c.set_line_width(r * 0.06); c.stroke()
    c.restore()
    if sx > 0.45:
        c.save(); c.translate(x, y); c.scale(sx, 1)
        text(c, sym, 0, r * 0.36, r * 1.0, "#6b4c1c", "Outfit", alpha=alpha)
        c.restore()


def draw_terminal(c, cx, cy, w, h, screen, alpha=1.0):
    """Generic card terminal; screen(c, x, y, w, h) draws the display."""
    x, y = cx - w / 2, cy - h / 2
    soft_shadow(c, x, y, w, h, 48, 0.6 * alpha)
    g = cairo.LinearGradient(x, y, x + w, y + h)
    g.add_color_stop_rgba(0, *rgb("#2a3a44", alpha)); g.add_color_stop_rgba(1, *rgb("#101a20", alpha))
    rrect(c, x, y, w, h, 48); c.set_source(g); c.fill()
    rrect(c, x + 6, y + 6, w - 12, h - 12, 44); c.set_source_rgba(1, 1, 1, 0.06 * alpha); c.set_line_width(3); c.stroke()
    sx, sy, sw, sh = x + w * 0.09, y + h * 0.07, w * 0.82, h * 0.5
    rrect(c, sx, sy, sw, sh, 22); c.set_source_rgba(*rgb(SAND, alpha)); c.fill()
    c.save(); rrect(c, sx, sy, sw, sh, 22); c.clip(); screen(c, sx, sy, sw, sh); c.restore()
    kx, ky = x + w * 0.14, y + h * 0.63
    kw, kh = w * 0.72 / 3, h * 0.3 / 4
    for r_ in range(4):
        for k in range(3):
            col = [CORAL, GOLD, "#5fae74"][k] if r_ == 3 else "#3a4a54"
            rrect(c, kx + k * kw + 8, ky + r_ * kh + 6, kw - 16, kh - 12, 12)
            c.set_source_rgba(*rgb(col, alpha)); c.fill()


def draw_check(c, x, y, s, p, color=LIGHT_TEAL, width=None):
    pts = [(x - s * 0.5, y), (x - s * 0.15, y + s * 0.35), (x + s * 0.55, y - s * 0.4)]
    l1 = math.dist(pts[0], pts[1]); l2 = math.dist(pts[1], pts[2]); L = (l1 + l2) * p
    c.set_source_rgba(*rgb(color)); c.set_line_width(width or s * 0.18)
    c.set_line_cap(cairo.LINE_CAP_ROUND); c.set_line_join(cairo.LINE_JOIN_ROUND)
    c.move_to(*pts[0])
    if L <= l1:
        f = L / l1; c.line_to(pts[0][0] + (pts[1][0] - pts[0][0]) * f, pts[0][1] + (pts[1][1] - pts[0][1]) * f)
    else:
        f = (L - l1) / l2; c.line_to(*pts[1]); c.line_to(pts[1][0] + (pts[2][0] - pts[1][0]) * f, pts[1][1] + (pts[2][1] - pts[1][1]) * f)
    c.stroke()


def icon(c, kind, x, y, s, color=SAND):
    c.save(); c.set_source_rgba(*rgb(color)); c.set_line_width(s * 0.08)
    c.set_line_cap(cairo.LINE_CAP_ROUND); c.set_line_join(cairo.LINE_JOIN_ROUND)
    if kind == "card":
        rrect(c, x - s * 0.5, y - s * 0.32, s, s * 0.64, s * 0.08); c.stroke()
        c.move_to(x - s * 0.5, y - s * 0.12); c.line_to(x + s * 0.5, y - s * 0.12); c.stroke()
    elif kind == "terminal":
        rrect(c, x - s * 0.32, y - s * 0.5, s * 0.64, s, s * 0.1); c.stroke()
        rrect(c, x - s * 0.2, y - s * 0.36, s * 0.4, s * 0.3, s * 0.04); c.fill()
        for i in range(3):
            for j in range(2):
                c.arc(x - s * 0.16 + i * s * 0.16, y + s * 0.12 + j * s * 0.16, s * 0.04, 0, 2 * math.pi); c.fill()
    elif kind == "shop":
        c.move_to(x - s * 0.5, y - s * 0.15); c.line_to(x - s * 0.4, y - s * 0.45); c.line_to(x + s * 0.4, y - s * 0.45)
        c.line_to(x + s * 0.5, y - s * 0.15); c.close_path(); c.stroke()
        c.rectangle(x - s * 0.42, y - s * 0.15, s * 0.84, s * 0.6); c.stroke()
        c.rectangle(x - s * 0.12, y + s * 0.1, s * 0.24, s * 0.35); c.stroke()
    elif kind == "percent":
        c.arc(x - s * 0.22, y - s * 0.22, s * 0.13, 0, 2 * math.pi); c.stroke()
        c.arc(x + s * 0.22, y + s * 0.22, s * 0.13, 0, 2 * math.pi); c.stroke()
        c.move_to(x + s * 0.35, y - s * 0.38); c.line_to(x - s * 0.35, y + s * 0.38); c.stroke()
    elif kind == "home":
        c.move_to(x - s * 0.45, y - s * 0.02); c.line_to(x, y - s * 0.45); c.line_to(x + s * 0.45, y - s * 0.02); c.stroke()
        c.rectangle(x - s * 0.32, y - s * 0.08, s * 0.64, s * 0.5); c.stroke()
    elif kind == "bookmark":
        c.move_to(x - s * 0.3, y - s * 0.45); c.line_to(x + s * 0.3, y - s * 0.45); c.line_to(x + s * 0.3, y + s * 0.45)
        c.line_to(x, y + s * 0.2); c.line_to(x - s * 0.3, y + s * 0.45); c.close_path(); c.fill()
    c.restore()


# ---------- shared background ----------
class Stage:
    def __init__(self, seed=7):
        rnd = random.Random(seed)
        self.dots = [(rnd.random() * W, rnd.random() * H, rnd.uniform(1.5, 4), rnd.uniform(8, 30)) for _ in range(70)]
        self.arcs = [((rnd.uniform(-100, 300), rnd.uniform(300, 900)), (rnd.uniform(800, 1180), rnd.uniform(200, 800)),
                      rnd.uniform(160, 380), rnd.uniform(0, 1)) for _ in range(3)]
        self.logo = cairo.ImageSurface.create_from_png(str(LOGO)) if LOGO.exists() else None

    def background(self, c, t, globe_alpha=1.0):
        g = cairo.RadialGradient(W * 0.5, H * 0.35, 80, W * 0.5, H * 0.55, H * 0.9)
        g.add_color_stop_rgb(0, *rgb("#1d4457")[:3]); g.add_color_stop_rgb(0.55, *rgb(NAVY)[:3]); g.add_color_stop_rgb(1, *rgb(DEEP)[:3])
        c.set_source(g); c.paint()
        self.globe(c, W * 0.5, H * 0.86, 720, t * 0.09, 0.16 * globe_alpha)
        c.save(); c.translate(W / 2, 780)
        for k, (rad, sp, dash) in enumerate([(470, 0.12, [3, 18]), (420, -0.2, [40, 20]), (360, 0.3, [2, 10])]):
            c.save(); c.rotate(t * sp); c.set_dash(dash); c.set_line_width(3 if k != 1 else 2)
            c.arc(0, 0, rad, 0, 2 * math.pi); c.set_source_rgba(*rgb(LIGHT_TEAL if k != 1 else GOLD, 0.16)); c.stroke(); c.restore()
        c.set_dash([]); c.restore()
        c.set_source_rgba(*rgb(GOLD, 0.55)); c.set_line_width(4)
        for (bx, by, sx, sy) in [(50, 330, 1, 1), (W - 50, 330, -1, 1), (50, 1230, 1, -1), (W - 50, 1230, -1, -1)]:
            c.move_to(bx, by + sy * 60); c.line_to(bx, by); c.line_to(bx + sx * 60, by); c.stroke()
        sy_ = 330 + (t * 160) % 900
        g2 = cairo.LinearGradient(0, sy_ - 40, 0, sy_)
        g2.add_color_stop_rgba(0, *rgb(LIGHT_TEAL, 0)); g2.add_color_stop_rgba(1, *rgb(LIGHT_TEAL, 0.10))
        c.rectangle(50, sy_ - 40, W - 100, 40); c.set_source(g2); c.fill()
        for x, y, r, sp in self.dots:
            yy = (y - t * sp) % H
            c.arc(x, yy, r, 0, 2 * math.pi); c.set_source_rgba(*rgb(SAND, 0.10)); c.fill()
        for (a, b, lift, ph) in self.arcs:
            mx, my = (a[0] + b[0]) / 2, min(a[1], b[1]) - lift
            c.set_source_rgba(*rgb(GOLD, 0.18)); c.set_line_width(2.5); c.set_dash([10, 14], -t * 40)
            c.move_to(*a); c.curve_to(mx, my, mx, my, *b); c.stroke(); c.set_dash([])
            u = (t * 0.12 + ph) % 1
            px = (1 - u) ** 2 * a[0] + 2 * (1 - u) * u * mx + u * u * b[0]
            py = (1 - u) ** 2 * a[1] + 2 * (1 - u) * u * my + u * u * b[1]
            c.arc(px, py, 6, 0, 2 * math.pi); c.set_source_rgba(*rgb(GOLD, 0.6)); c.fill()

    def globe(self, c, cx, cy, R, rot, a):
        c.set_line_width(2); c.set_source_rgba(*rgb(LIGHT_TEAL, a))
        tilt = math.radians(18)

        def proj(lat, lon):
            x = math.cos(lat) * math.sin(lon + rot); y = math.sin(lat); z = math.cos(lat) * math.cos(lon + rot)
            y2 = y * math.cos(tilt) - z * math.sin(tilt); z2 = y * math.sin(tilt) + z * math.cos(tilt)
            return cx + R * x, cy - R * y2, z2
        for lon_d in range(0, 360, 20):
            started = False
            for lat_d in range(-90, 91, 6):
                x, y, z = proj(math.radians(lat_d), math.radians(lon_d))
                if z < 0:
                    started = False; continue
                (c.line_to if started else c.move_to)(x, y); started = True
            c.stroke()
        for lat_d in range(-80, 81, 20):
            started = False
            for lon_d in range(0, 361, 6):
                x, y, z = proj(math.radians(lat_d), math.radians(lon_d))
                if z < 0:
                    started = False; continue
                (c.line_to if started else c.move_to)(x, y); started = True
            c.stroke()
        c.arc(cx, cy, R, 0, 2 * math.pi); c.set_source_rgba(*rgb(LIGHT_TEAL, a * 1.3)); c.stroke()

    def chrome(self, c, t, idx, n, title):
        # progress rail
        gap, x0, wseg = 12, 150, (W - 300 - 12 * (n - 1)) / n
        for i in range(n):
            rrect(c, x0 + i * (wseg + gap), 96, wseg, 8, 4); c.set_source_rgba(*rgb(SAND, 0.18)); c.fill()
            fill = 1 if i < idx else 0
            if fill:
                rrect(c, x0 + i * (wseg + gap), 96, wseg * fill, 8, 4); c.set_source_rgba(*rgb(GOLD)); c.fill()
        if self.logo:
            c.save(); s = 84 / self.logo.get_width(); c.translate(42, 60); c.scale(s, s)
            c.set_source_surface(self.logo, 0, 0); c.paint(); c.restore()
        # kinetic headline
        p = ease_out(seg(t, 0.05, 0.5))
        size = fit_size(c, title.upper(), "Anton", 104, W - 160)
        font(c, "Anton", size); tw = c.text_extents(title.upper()).x_advance
        bar_w = (tw + 60) * ease_out(seg(t, 0.0, 0.45))
        rrect(c, W / 2 - (tw + 60) / 2, 182, bar_w, size + 34, 14); c.set_source_rgba(*rgb(GOLD)); c.fill()
        c.save(); c.rectangle(0, 170, W, size + 60); c.clip()
        text(c, title.upper(), W / 2, 182 + 17 + size * 0.9 + (1 - p) * 60, size, NAVY, "Anton", alpha=p)
        c.restore()


class Footage:
    """Reads a real clip, scaled to a box, frame by frame (BGRA)."""
    def __init__(self, path, w, h, dur, start=0.0):
        self.w, self.h = int(w), int(h)
        self.proc = subprocess.Popen(
            ["ffmpeg", "-v", "error", "-ss", f"{start:.2f}", "-stream_loop", "-1", "-i", str(path), "-t", f"{dur + 0.5:.2f}",
             "-vf", f"scale={self.w}:{self.h}:force_original_aspect_ratio=increase,crop={self.w}:{self.h},fps={FPS},format=bgra",
             "-f", "rawvideo", "-"], stdout=subprocess.PIPE, stderr=subprocess.DEVNULL)
        self.last = None

    def frame(self):
        buf = self.proc.stdout.read(self.w * self.h * 4)
        if len(buf) == self.w * self.h * 4:
            self.last = cairo.ImageSurface.create_for_data(bytearray(buf), cairo.FORMAT_ARGB32, self.w, self.h)
        return self.last

    def close(self):
        self.proc.kill(); self.proc.stdout.close(); self.proc.wait()


# ---------- scenes ----------
def sc_terminal_choice(c, t, d, g, st, foot):
    a = g.get("options", ["LOCAL CURRENCY", "YOUR HOME CURRENCY"])
    intro = g.get("footage_intro", 1.4) if foot else 0
    p = ease_out(seg(t, intro + 0.1, 0.7))
    cy = 790 + (1 - back_out(seg(t, intro, 0.8))) * 900 + math.sin(t * 2) * 6

    def screen(c, x, y, w, h):
        text(c, g.get("prompt", "PAY IN:"), x + w / 2, y + 92, 58, NAVY, "Anton")
        for i, lab in enumerate(a):
            by = y + 140 + i * 150
            on = int((t - intro) / 0.7) % 2 == i and t < d - 1.2
            rrect(c, x + 30, by, w - 60, 118, 20)
            c.set_source_rgba(*rgb(TEAL if i == 0 else CORAL, 1 if on else 0.22)); c.fill()
            size = fit_size(c, lab, "Anton", 50, w - 110)
            text(c, lab, x + w / 2, by + 59 + size * 0.36, size, SAND if on else NAVY, "Anton")
    for k, (sym, ang) in enumerate([("€", 0), ("$", 1.57), ("£", 3.14), ("¥", 4.71)]):
        an = ang + t * 0.9
        draw_coin(c, W / 2 + math.cos(an) * 410, cy + math.sin(an) * 400, 62, sym, alpha=p, spin=t * 2 + k)
    draw_terminal(c, W / 2, cy, 560, 820, screen, alpha=1)
    q = back_out(seg(t, intro + 2.6, 0.5))
    if q > 0:
        c.save(); c.translate(860, cy - 420); c.scale(q, q); c.rotate(0.18)
        c.arc(0, 0, 92, 0, 2 * math.pi); c.set_source_rgba(*rgb(GOLD)); c.fill()
        text(c, "?", 0, 50, 140, NAVY, "Anton"); c.restore()
    if foot and t < intro + 0.6:
        fr = foot.frame()
        r = (1 - ease_in_out(seg(t, intro - 0.2, 0.8))) * 1400
        if fr and r > 0:
            c.save(); c.arc(W / 2, 800, r, 0, 2 * math.pi); c.clip(); c.set_source_surface(fr, 0, 0); c.paint()
            c.set_source_rgba(0, 0, 0, 0.15); c.paint(); c.restore()
            c.arc(W / 2, 800, r, 0, 2 * math.pi); c.set_source_rgba(*rgb(GOLD)); c.set_line_width(10); c.stroke()


def sc_flow(c, t, d, g, st, foot):
    nodes = g["nodes"]; n = len(nodes)
    top, step = 420, 200
    hi = g.get("highlight", -1)
    for i, nd in enumerate(nodes):
        appear = 0.3 + i * (d - 1.8) / n
        p = back_out(seg(t, appear, 0.5)); y = top + i * step
        if i > 0:
            lp = ease_out(seg(t, appear - 0.35, 0.4))
            c.set_source_rgba(*rgb(GOLD, 0.8)); c.set_line_width(6); c.set_dash([4, 14], -t * 60)
            c.move_to(W / 2, y - step + 70); c.line_to(W / 2, y - step + 70 + (step - 140) * lp); c.stroke(); c.set_dash([])
            if lp >= 1:
                u = (t * 0.9 + i * 0.3) % 1
                c.arc(W / 2, y - step + 70 + (step - 140) * u, 9, 0, 2 * math.pi); c.set_source_rgba(*rgb(GOLD)); c.fill()
        if p <= 0:
            continue
        c.save(); c.translate(W / 2, y); c.scale(p, p)
        w_, h_ = 820, 140
        is_hi = i == hi
        if is_hi:
            glow = 0.35 + 0.25 * math.sin(t * 5)
            rrect(c, -w_ / 2 - 12, -h_ / 2 - 12, w_ + 24, h_ + 24, 34); c.set_source_rgba(*rgb(CORAL, glow)); c.fill()
        soft_shadow(c, -w_ / 2, -h_ / 2, w_, h_, 26, 0.5)
        rrect(c, -w_ / 2, -h_ / 2, w_, h_, 26); c.set_source_rgba(*rgb(CORAL if is_hi else SAND)); c.fill()
        c.arc(-w_ / 2 + 80, 0, 50, 0, 2 * math.pi); c.set_source_rgba(*rgb(NAVY)); c.fill()
        icon(c, nd.get("icon", "card"), -w_ / 2 + 80, 0, 56, GOLD)
        size = fit_size(c, nd["label"], "Outfit", 50, w_ - 200)
        text(c, nd["label"], -w_ / 2 + 160, size * 0.35, size, SAND if is_hi else NAVY, "Outfit", align="l")
        if is_hi and nd.get("tag"):
            rrect(c, w_ / 2 - 150, -h_ / 2 - 34, 170, 64, 18); c.set_source_rgba(*rgb(NAVY)); c.fill()
            text(c, nd["tag"], w_ / 2 - 65, -h_ / 2 + 14, 46, GOLD, "Anton")
        c.restore()


def sc_cost_bars(c, t, d, g, st, foot):
    rows = g["rows"]; x0, maxw = 100, 880
    for r_i, row in enumerate(rows):
        y = 520 + r_i * 380
        lp = ease_out(seg(t, 0.2 + r_i * 0.6, 0.5))
        text(c, row["label"], x0, y - 26, 52, SAND, "Anton", align="l", alpha=lp)
        acc = 0
        for s_i, sg in enumerate(row["segments"]):
            p = ease_out(seg(t, 0.6 + r_i * 1.4 + s_i * 0.7, 0.7))
            w_ = maxw * sg["share"] * p
            if w_ < 1:
                continue
            rrect(c, x0 + acc, y, w_, 150, 18); c.set_source_rgba(*rgb(sg.get("color", TEAL))); c.fill()
            if sg.get("hatch"):
                c.save(); rrect(c, x0 + acc, y, w_, 150, 18); c.clip(); c.set_source_rgba(1, 1, 1, 0.18); c.set_line_width(6)
                for k in range(-10, 40):
                    c.move_to(x0 + acc + k * 28, y + 150); c.line_to(x0 + acc + k * 28 + 150, y); c.stroke()
                c.restore()
            if p > 0.6:
                size = max(30, fit_size(c, sg["label"], "Outfit", 38, max(60, w_ + 4)))
                text(c, sg["label"], x0 + acc + w_ / 2, y + 200, size, SAND, "Outfit", alpha=seg(p, 0.6, 0.4))
            acc += w_ + 6
        if row.get("callout") and seg(t, 0.6 + r_i * 1.4 + len(row["segments"]) * 0.7, 0.4) > 0:
            q = back_out(seg(t, 0.6 + r_i * 1.4 + len(row["segments"]) * 0.7, 0.5))
            c.save(); c.translate(x0 + acc - 40, y - 70); c.scale(q, q); c.rotate(-0.06)
            rrect(c, -230, -48, 330, 86, 22); c.set_source_rgba(*rgb(CORAL)); c.fill()
            text(c, row["callout"], -65, 16, 46, SAND, "Anton"); c.restore()
    if g.get("note"):
        text(c, g["note"], W / 2, 1230, 34, GOLD, "Outfit", alpha=0.9)


def sc_verdict(c, t, d, g, st, foot):
    p = ease_out(seg(t, 0.2, 0.6))
    x, y, w_, h_ = 100, 380 + (1 - p) * 80, 880, 470
    soft_shadow(c, x, y, w_, h_, 36, 0.5 * p)
    rrect(c, x, y, w_, h_, 36); c.set_source_rgba(*rgb(SAND, p)); c.fill()
    text(c, "“", x + 90, y + 190, 260, GOLD, "Anton", alpha=p)
    lines = g["quote"]
    for i, ln in enumerate(lines):
        lp = ease_out(seg(t, 0.5 + i * 0.35, 0.5))
        size = fit_size(c, ln, "Outfit", 60, w_ - 140)
        text(c, ln, x + 70, y + 170 + i * 82, size, NAVY, "Outfit", align="l", alpha=lp)
    text(c, g.get("source", ""), x + 70, y + h_ - 50, 32, TEAL, "Outfit", align="l", alpha=ease_out(seg(t, 1.6, 0.5)))
    q = back_out(seg(t, g.get("stamp_at", d * 0.55), 0.5))
    if q > 0:
        c.save(); c.translate(W / 2, 1040); c.rotate(-0.07); c.scale(q * 1.0 + (1 - q) * 2.4, q * 1.0 + (1 - q) * 2.4)
        rrect(c, -360, -80, 720, 160, 30); c.set_source_rgba(*rgb(TEAL, min(1, q))); c.fill()
        rrect(c, -350, -70, 700, 140, 24); c.set_source_rgba(*rgb(SAND, 0.8)); c.set_line_width(5); c.stroke()
        c.arc(-260, 0, 52, 0, 2 * math.pi); c.set_source_rgba(*rgb(SAND)); c.fill()
        draw_check(c, -258, 2, 60, seg(t, g.get("stamp_at", d * 0.55) + 0.3, 0.4), TEAL)
        size = fit_size(c, g.get("stamp", "YOU CAN SAY NO"), "Anton", 76, 480)
        text(c, g.get("stamp", "YOU CAN SAY NO"), 50, size * 0.36, size, SAND, "Anton")
        c.restore()


def sc_cta(c, t, d, g, st, foot):
    if foot:
        fr = foot.frame()
        if fr:
            c.save(); c.set_source_surface(fr, 0, 0); c.paint_with_alpha(0.55); c.restore()
            gr = cairo.LinearGradient(0, 0, 0, H); gr.add_color_stop_rgba(0, *rgb(DEEP, 0.85)); gr.add_color_stop_rgba(0.5, *rgb(NAVY, 0.35))
            gr.add_color_stop_rgba(1, *rgb(DEEP, 0.9)); c.set_source(gr); c.paint()
    p = back_out(seg(t, 0.2, 0.7))
    draw_card(c, 230, 420 + (1 - p) * 400, 420, 264, tilt=-0.16 + math.sin(t * 1.5) * 0.03, alpha=clamp(p))
    tap = seg(t, 1.3, 0.6)

    def screen(c, x, y, w, h):
        text(c, "PAY IN:", x + w / 2, y + 66, 44, NAVY, "Anton")
        rrect(c, x + 24, y + 96, w - 48, 96, 18); c.set_source_rgba(*rgb(TEAL, 0.3 + 0.7 * tap)); c.fill()
        text(c, "LOCAL", x + w / 2, y + 162, 56, SAND if tap > 0.5 else NAVY, "Anton")
        rrect(c, x + 24, y + 210, w - 48, 70, 18); c.set_source_rgba(*rgb(NAVY, 0.12)); c.fill()
        text(c, "HOME", x + w / 2, y + 260, 40, NAVY, "Anton", alpha=0.45)
    draw_terminal(c, 700, 660 + (1 - ease_out(seg(t, 0.4, 0.7))) * 600, 400, 600, screen)
    if 0 < tap < 1:
        c.arc(700, 660 - 300 + 400 * 0.07 + 145, 40 + 120 * tap, 0, 2 * math.pi)
        c.set_source_rgba(*rgb(GOLD, 1 - tap)); c.set_line_width(8); c.stroke()
    q = back_out(seg(t, 2.0, 0.5))
    if q > 0:
        c.save(); c.translate(W / 2, 1090); c.rotate(-0.05); s = q + (1 - q) * 2.2; c.scale(s, s)
        rrect(c, -400, -95, 800, 190, 34); c.set_source_rgba(*rgb(GOLD, clamp(q))); c.fill()
        text(c, g.get("stamp", "CHOOSE LOCAL"), 0, 42, 118, NAVY, "Anton"); c.restore()
    bp = back_out(seg(t, d - 3.4, 0.6))
    if bp > 0:
        c.save(); c.translate(W / 2, 1280); c.scale(bp, bp)
        rrect(c, -300, -56, 600, 112, 56); c.set_source_rgba(*rgb(SAND)); c.fill()
        icon(c, "bookmark", -220, 0, 60 + math.sin(t * 6) * 4, CORAL)
        text(c, g.get("save", "SAVE FOR YOUR TRIP"), 30, 20, 50, NAVY, "Anton")
        c.restore()


SCENES = {"terminal_choice": sc_terminal_choice, "flow": sc_flow, "cost_bars": sc_cost_bars,
          "verdict": sc_verdict, "cta": sc_cta}


def render_scene(scene, idx, n, dur, out, footage=None, seed=7):
    g = scene["graphic"]
    st = Stage(seed)
    foot = Footage(footage, W, H, dur, g.get("footage_start", 0.0)) if footage else None
    frames = int(round(dur * FPS))
    enc = subprocess.Popen(["ffmpeg", "-y", "-v", "error", "-f", "rawvideo", "-pix_fmt", "bgra", "-s", f"{W}x{H}",
                            "-r", str(FPS), "-i", "-", "-c:v", "libx264", "-preset", "veryfast", "-crf", "17",
                            "-pix_fmt", "yuv420p", str(out)], stdin=subprocess.PIPE)
    surf = cairo.ImageSurface(cairo.FORMAT_ARGB32, W, H)
    c = cairo.Context(surf)
    fn = SCENES[g["type"]]
    for f in range(frames):
        t = f / FPS
        c.save()
        st.background(c, t + idx * 7)
        fn(c, t, dur, g, st, foot)
        st.chrome(c, t, idx + 1, n, scene["on_screen"])
        # quick fade between scenes
        fade = min(seg(t, 0, 0.18), 1 - seg(t, dur - 0.12, 0.12))
        if fade < 1:
            c.set_source_rgba(*rgb(DEEP, 1 - fade)); c.paint()
        c.restore()
        surf.flush()
        enc.stdin.write(bytes(surf.get_data()))
    enc.stdin.close(); enc.wait()
    if foot:
        foot.close()
    if enc.returncode:
        raise RuntimeError(f"ffmpeg encode failed for scene {idx + 1}")
