"""Riso-print switch shots (owner request 2026-12-15).

Turns chosen time windows of an existing render into a two-ink risograph / halftone print look in
brand colours, then cuts back to the normal style. Everything else passes through untouched.

Look (own design, brand CI only):
  paper   Ivory Sand #F4F0E7 with grain
  ink A   Ocean Teal #297D87, dot screen at 15 deg
  ink B   Desert Gold #D6AE70, dot screen at 75 deg
  key     Atlas Navy #142D3B for outlines and solids
  misregistration jitter on twos, registration marks, printer colour bars, double border
  each window opens as navy line art and fills in with dots (outline -> filled reveal)
Subtitle box and logo are kept from the original frame so they stay sharp and on-CI.

usage: python riso.py in.mp4 out.mp4 --fmt 9x16|16x9|4x5 --win 15.167:18.251 --win 27.933:30.557
"""
import argparse, subprocess, sys
import numpy as np

FPS = 30
PAPER = np.array([0xF4, 0xF0, 0xE7], np.float32) / 255
TEAL = np.array([0x29, 0x7D, 0x87], np.float32) / 255
GOLD = np.array([0xD6, 0xAE, 0x70], np.float32) / 255
NAVY = np.array([0x14, 0x2D, 0x3B], np.float32) / 255

# inner 9:16 picture and logo circle for each export layout (measured from the S6 renders)
LAYOUT = {
    "9x16": dict(inner=(0, 1080), logo=(978, 100, 64)),
    "16x9": dict(inner=(656, 1264), logo=(1800, 118, 66)),
    "4x5": dict(inner=(160, 920), logo=(971, 107, 56)),
}

REVEAL = 0.9    # seconds of outline -> fill
OUTRO = 0.2     # seconds of dissolve back to the normal look


def smooth(e0, e1, x):
    t = np.clip((x - e0) / (e1 - e0), 0, 1)
    return t * t * (3 - 2 * t)


def shift(a, dx, dy):
    return np.roll(np.roll(a, dy, 0), dx, 1)


def blur3(a):
    return (a + shift(a, 1, 0) + shift(a, -1, 0) + shift(a, 0, 1) + shift(a, 0, -1)) / 5


class Screen:
    """AM dot screen: returns ink coverage (0..1) for a density map."""

    def __init__(self, h, w, cell, angle):
        y, x = np.mgrid[0:h, 0:w].astype(np.float32)
        a = np.deg2rad(angle)
        u = (x * np.cos(a) + y * np.sin(a)) / cell
        v = (-x * np.sin(a) + y * np.cos(a)) / cell
        self.d = np.hypot(u - np.round(u), v - np.round(v)) * cell  # px to nearest dot centre
        self.cell = cell

    def __call__(self, dens):
        r = np.sqrt(np.clip(dens, 0, 1)) * self.cell * 0.62
        return np.clip(r - self.d + 0.75, 0, 1) * (dens > 0.03)


def edges(lum):
    gx = shift(lum, -1, 0) - shift(lum, 1, 0)
    gy = shift(lum, 0, -1) - shift(lum, 0, 1)
    g = np.hypot(gx, gy)
    e = smooth(0.10, 0.25, g)
    return np.maximum(e, blur3(e) * 1.2).clip(0, 1)  # thicken a little


def marks(h, w, x0, x1, seed):
    """Registration crosshairs, colour bars and a double border as (navy, teal, gold) coverage."""
    y, x = np.mgrid[0:h, 0:w].astype(np.float32)
    nav = np.zeros((h, w), np.float32); tea = np.zeros_like(nav); gol = np.zeros_like(nav)
    iw = x1 - x0
    m = max(26, int(iw * 0.04))
    cross = [(x0 + m, m * 2.2), (x1 - m, m * 2.2), (x0 + m, h - m * 2.2), (x1 - m, h - m * 2.2),
             (x0 + m, h / 2), (x1 - m, h / 2)]
    for i, (cx, cy) in enumerate(cross):
        for lay, (ox, oy) in ((nav, (0, 0)), (tea, (3, -2))):
            d = np.hypot(x - cx - ox, y - cy - oy)
            ring = np.clip(1.6 - np.abs(d - m * 0.42), 0, 1)
            arm = ((np.abs(x - cx - ox) < 1.3) & (np.abs(y - cy - oy) < m * 0.8)) | \
                  ((np.abs(y - cy - oy) < 1.3) & (np.abs(x - cx - ox) < m * 0.8))
            lay[:] = np.maximum(lay, np.maximum(ring, arm))
    # colour bars (top centre): solid / tint steps of each ink
    bw, bh = int(iw * 0.035), int(iw * 0.022)
    bx = x0 + iw / 2 - bw * 4.5; by = m * 1.2
    for i in range(8):
        lay = (tea, gol)[i // 4]; tint = (1.0, 0.7, 0.45, 0.25)[i % 4]
        sel = (x >= bx + i * bw * 1.15) & (x < bx + i * bw * 1.15 + bw) & (y >= by) & (y < by + bh)
        lay[sel] = np.maximum(lay[sel], tint)
    # double border round the picture (navy + teal, slightly off register)
    ins = m * 1.9
    for lay, off, wdt in ((nav, 0, 2.2), (tea, 9, 1.6)):
        l, r, t, b = x0 + ins + off, x1 - ins - off, ins * 1.7 + off, h - ins * 1.7 - off
        ex = np.minimum(np.abs(x - l), np.abs(x - r)); ey = np.minimum(np.abs(y - t), np.abs(y - b))
        inside_x = (x >= l - wdt) & (x <= r + wdt); inside_y = (y >= t - wdt) & (y <= b + wdt)
        line = ((ex < wdt) & inside_y) | ((ey < wdt) & inside_x)
        lay[:] = np.maximum(lay, line.astype(np.float32))
    return nav, tea, gol


def sub_box(f, y0):
    """Bounding box of the navy subtitle box below y0, or None."""
    d = np.abs(f[y0:].astype(np.int16) - np.array([0x14, 0x2D, 0x3B], np.int16)).sum(2) < 40
    rows = np.where(d.sum(1) > 120)[0]
    if len(rows) < 20:
        return None
    runs = np.split(rows, np.where(np.diff(rows) > 3)[0] + 1)  # longest band of box rows
    rows = max(runs, key=len)
    if len(rows) < 20:
        return None
    cols = np.where(d[rows[0]:rows[-1] + 1].sum(0) > (rows[-1] - rows[0]) * 0.5)[0]
    if len(cols) < 40:
        return None
    return y0 + rows[0] - 4, y0 + rows[-1] + 5, cols[0] - 4, cols[-1] + 5


class Riso:
    def __init__(self, h, w, fmt):
        self.h, self.w = h, w
        L = LAYOUT[fmt]
        self.x0, self.x1 = L["inner"]
        iw = self.x1 - self.x0
        cell = max(7.0, iw / 120)
        self.scr_t = Screen(h, w, cell, 15)
        self.scr_g = Screen(h, w, cell, 75)
        rng = np.random.default_rng(7)
        g = rng.normal(0, 1, (h // 2 + 1, w // 2 + 1)).astype(np.float32)
        g = np.kron(g, np.ones((2, 2), np.float32))[:h, :w]
        self.grain = blur3(g) * 0.018
        self.fiber = np.clip(rng.normal(0, 1, (h, w)).astype(np.float32), -3, 3)
        y, x = np.mgrid[0:h, 0:w]
        lx, ly, lr = L["logo"]
        self.logo = (np.hypot(x - lx, y - ly) < lr).astype(np.float32)
        self.marks = marks(h, w, self.x0, self.x1, 0)
        self.outside = np.zeros((h, w), bool)
        self.outside[:, :self.x0] = True; self.outside[:, self.x1:] = True
        self.sub_y0 = int(h * 0.55)

    def frame(self, f, t, fi):
        """f: uint8 HxWx3, t: seconds since window start, fi: frame index (for jitter)."""
        src = f.astype(np.float32) / 255
        R, G, B = src[..., 0], src[..., 1], src[..., 2]
        lum = 0.299 * R + 0.587 * G + 0.114 * B
        # separations: cool/dark -> teal, warm -> gold, very dark -> navy solid
        teal_d = np.clip((1 - R) * 1.25 - 0.22, 0, 1) ** 1.15
        gold_d = np.clip((R - B) * 1.5 - 0.12 + (1 - lum) * 0.3, 0, 1)
        key_d = smooth(0.18, 0.08, lum)
        ed = edges(lum)
        ed[self.outside] = 0
        p = smooth(0, 1, np.float32((t - 0.25) / REVEAL))  # wait for the scene's own entrance  # global reveal 0..1
        # diagonal sweep so dots fill from top-left to bottom-right
        yy = np.linspace(0, 1, self.h, dtype=np.float32)[:, None]
        xx = np.linspace(0, 1, self.w, dtype=np.float32)[None, :]
        fill = smooth(0, 1, p * 1.6 - (xx * 0.35 + yy * 0.65) * 0.6)
        # outline stage keeps a faint dot texture on the paper, like the reference's first beat
        teal_d = teal_d * (0.18 + 0.82 * fill)
        gold_d = gold_d * fill
        key_d = key_d * fill
        for a in (teal_d, gold_d, key_d):
            a[self.outside] = 0
        # misregistration, held for 2 frames (riso "boil")
        rng = np.random.default_rng(fi // 2)
        j = lambda s: (int(rng.integers(-s, s + 1)), int(rng.integers(-s, s + 1)))
        tdx, tdy = j(3); gdx, gdy = j(3)
        cov_t = shift(self.scr_t(shift(teal_d, tdx, tdy)), 0, 0)
        cov_g = self.scr_g(shift(gold_d, gdx + 4, gdy - 3))
        cov_n = np.maximum(ed, key_d)
        mn, mt, mg = self.marks
        cov_n = np.maximum(cov_n, mn); cov_t = np.maximum(cov_t, mt); cov_g = np.maximum(cov_g, mg)
        # ink speckle / uneven coverage
        uneven = 0.88 + 0.12 * np.clip(self.fiber * 0.5 + 0.5, 0, 1)
        out = PAPER[None, None, :] + self.grain[..., None]
        for cov, ink, op in ((cov_g, GOLD, 0.95), (cov_t, TEAL, 0.92), (cov_n, NAVY, 0.96)):
            a = (cov * op * uneven)[..., None]
            out = out * (1 - a + a * ink[None, None, :])  # multiply, like overprinted ink
        out = np.clip(out, 0, 1)
        # keep logo and subtitle box from the original frame
        keep = self.logo.copy()
        sb = sub_box(f, self.sub_y0)
        if sb:
            y0, y1, x0, x1 = sb
            keep[max(0, y0):y1, max(0, x0):x1] = 1
        out = out * (1 - keep[..., None]) + src * keep[..., None]
        return (out * 255 + 0.5).astype(np.uint8)


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("src"); ap.add_argument("dst")
    ap.add_argument("--fmt", required=True, choices=LAYOUT)
    ap.add_argument("--win", action="append", required=True, help="start:end seconds")
    a = ap.parse_args()
    wins = [tuple(map(float, w.split(":"))) for w in a.win]
    probe = subprocess.check_output(["ffprobe", "-v", "error", "-select_streams", "v:0", "-show_entries",
                                     "stream=width,height", "-of", "csv=p=0", a.src]).decode().split(",")
    w, h = int(probe[0]), int(probe[1])
    dec = subprocess.Popen(["ffmpeg", "-v", "error", "-i", a.src, "-f", "rawvideo", "-pix_fmt", "rgb24", "-"],
                           stdout=subprocess.PIPE)
    enc = subprocess.Popen(["ffmpeg", "-v", "error", "-y", "-f", "rawvideo", "-pix_fmt", "rgb24", "-s", f"{w}x{h}",
                            "-r", str(FPS), "-i", "-", "-i", a.src, "-map", "0:v", "-map", "1:a",
                            "-c:v", "libx264", "-preset", "medium", "-crf", "18", "-pix_fmt", "yuv420p",
                            "-c:a", "copy", "-movflags", "+faststart", "-shortest", a.dst], stdin=subprocess.PIPE)
    r = Riso(h, w, a.fmt)
    n = 0; done = 0
    while True:
        buf = dec.stdout.read(w * h * 3)
        if len(buf) < w * h * 3:
            break
        f = np.frombuffer(buf, np.uint8).reshape(h, w, 3)
        t = n / FPS
        for s, e in wins:
            if s - 1e-6 <= t < e:
                g = r.frame(f, t - s, n)
                tail = (e - t) / OUTRO
                if tail < 1:  # dissolve back on the exit beat
                    k = smooth(0, 1, np.float32(tail))
                    g = (g.astype(np.float32) * k + f.astype(np.float32) * (1 - k)).astype(np.uint8)
                f = g; done += 1
                break
        enc.stdin.write(np.ascontiguousarray(f).tobytes())
        n += 1
    enc.stdin.close(); enc.wait(); dec.wait()
    print(f"{a.dst}: {n} frames, {done} riso ({done / max(n, 1):.1%})")


if __name__ == "__main__":
    main()
