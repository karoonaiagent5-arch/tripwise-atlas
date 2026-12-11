"""Tripwise Atlas 'toon' style: a cute mascot acts out each tip in bright comic scenes.

Scene types (job scene.graphic.type): skit_hook, skit_trap, skit_receipt, skit_nope, skit_win.
Each renderer draws one frame; render_scene() returns sound cues [(t, name)] for audio_fx.
Texts come from the job so the same skits can carry other tips. No invented figures.
"""
import math, random, subprocess

import cairo

from motion import (W, H, FPS, rgb, clamp, seg, ease_out, ease_in_out, back_out, rrect, font, text, fit_size,
                    Footage, icon, draw_check)

INK = "#22184F"
PALETTES = [("#14C8D4", "#6C4BFF"), ("#FF5FA2", "#FF9A3D"), ("#6C4BFF", "#FF5FA2"), ("#2BD67B", "#14C8D4"),
            ("#FFB020", "#FF5FA2")]
BODY = "#14C8D4"
YEL, PINK, RED, GREEN, WHITE = "#FFD23F", "#FF5FA2", "#FF4D4D", "#2BD67B", "#FFFFFF"
TERM, SCREEN, BTN, BTN_OFF, KEY, PURPLE, AQUA = "#3B3F8F", "#F7F2FF", "#DCD6F7", "#C9C6D9", "#5A5FB8", "#6C4BFF", "#14C8D4"


PAPER = False
FLAT = False
LINE = "#2B2B3A"
_GRAIN = None


def set_style(style):
    """'toon' (ink outlines, candy colours) or 'paper' (paper-cut layers, soft shadows, muted craft colours)."""
    global FLAT, PAPER, INK, PALETTES, BODY, YEL, PINK, RED, GREEN, WHITE, TERM, SCREEN, BTN, BTN_OFF, KEY, PURPLE, AQUA
    PAPER = style == "paper"
    FLAT = style == "flat"
    if FLAT:
        INK = LINE
        PALETTES = [("#6CC3D5", "#5BB6CA")] * 5
        BODY = "#E84A7F"
        YEL, PINK, RED, GREEN, WHITE = "#F7C548", "#E84A7F", "#E8505B", "#3BB37B", "#FFFFFF"
        TERM, SCREEN, BTN, BTN_OFF, KEY, PURPLE, AQUA = "#2B2B3A", "#FFFFFF", "#E9F6F9", "#D8DDE2", "#4A4A5E", "#E84A7F", "#3FA9BF"
    if PAPER:
        TERM, SCREEN, BTN, BTN_OFF, KEY, PURPLE, AQUA = "#3E5C76", "#FBF8F1", "#E4DED2", "#D3CEC4", "#58789A", "#2F7F8F", "#5FA8B8"
        INK = "#1F3B57"
        PALETTES = [("#CFE6F2", "#A9D2E6")] * 5
        BODY = "#2F7F8F"
        YEL, PINK, RED, GREEN, WHITE = "#E9B949", "#E58A8A", "#D9604C", "#4E9A7A", "#FBF8F1"


def _paper_shadow(c, path, dx=7, dy=11, a=0.2):
    c.save(); c.translate(dx, dy); c.new_path(); c.append_path(path); c.set_source_rgba(0.06, 0.12, 0.2, a); c.fill(); c.restore()
    c.save(); c.translate(dx * 0.4, dy * 0.4); c.new_path(); c.append_path(path); c.set_source_rgba(0.06, 0.12, 0.2, a * 0.8); c.fill(); c.restore()


def outline(c, w=7):
    if FLAT:
        c.set_source_rgba(*rgb(LINE)); c.set_line_width(min(w, 4)); c.set_line_join(cairo.LINE_JOIN_ROUND); c.stroke(); return
    if PAPER:
        c.set_source_rgba(0.06, 0.12, 0.2, 0.18); c.set_line_width(min(w, 3)); c.stroke(); return
    c.set_source_rgba(*rgb(INK)); c.set_line_width(w); c.set_line_join(cairo.LINE_JOIN_ROUND); c.stroke()


def fill_out(c, col, w=7):
    if PAPER:
        path = c.copy_path(); _paper_shadow(c, path)
        c.new_path(); c.append_path(path); c.set_source_rgba(*rgb(col)); c.fill_preserve()
        c.set_source_rgba(1, 1, 1, 0.22); c.set_line_width(2); c.stroke(); return
    c.set_source_rgba(*rgb(col)); c.fill_preserve(); outline(c, w)


def toon_text(c, s, x, y, size, col=WHITE, stroke=INK, sw=None, rot=0.0, face="Anton"):
    c.save(); c.translate(x, y); c.rotate(rot)
    font(c, face, size); ext = c.text_extents(s)
    c.move_to(-ext.x_advance / 2, size * 0.36); c.text_path(s)
    if FLAT:
        c.set_source_rgba(*rgb(col)); c.fill(); c.restore(); return
    if PAPER:
        path = c.copy_path(); _paper_shadow(c, path, 4, 7, 0.25); c.new_path(); c.append_path(path)
        c.set_source_rgba(*rgb(col)); c.fill(); c.restore(); return
    c.set_line_width(sw or size * 0.16); c.set_line_join(cairo.LINE_JOIN_ROUND); c.set_source_rgba(*rgb(stroke)); c.stroke_preserve()
    c.set_source_rgba(*rgb(col)); c.fill(); c.restore()


def sticker(c, s, x, y, size, bg, fg=WHITE, rot=-0.06, p=1.0):
    if p <= 0:
        return
    c.save(); c.translate(x, y); c.rotate(rot); k = back_out(clamp(p)); c.scale(k, k)
    font(c, "Anton", size); w = c.text_extents(s).x_advance + size * 0.9; h = size * 1.45
    if not PAPER:
        rrect(c, -w / 2 + 8, -h / 2 + 10, w, h, h * 0.3); c.set_source_rgba(*rgb(INK)); c.fill()
    rrect(c, -w / 2, -h / 2, w, h, h * (0.12 if PAPER else 0.3)); fill_out(c, bg, 6)
    text(c, s, 0, size * 0.36, size, fg, "Anton"); c.restore()


def bubble(c, s, x, y, size, p, tail=(-1, 1)):
    if p <= 0:
        return
    c.save(); c.translate(x, y); k = back_out(clamp(p)); c.scale(k, k)
    font(c, "Anton", size); w = c.text_extents(s).x_advance + size * 1.1; h = size * 1.6
    rrect(c, -w / 2, -h / 2, w, h, h * 0.45)
    c.move_to(tail[0] * w * 0.15, h / 2 - 2); c.line_to(tail[0] * w * 0.32, h / 2 + 40); c.line_to(tail[0] * w * 0.02, h / 2 - 2)
    fill_out(c, WHITE, 6)
    text(c, s, 0, size * 0.36, size, INK, "Anton"); c.restore()


def mascot(c, x, y, s, t, expr="happy", pose="idle", col=None, look=(0, 0), squash=0.0, cape=False):
    """Round travel robot. s = head radius. expr: happy, shock, sweat, wink, smug, grin. pose: idle, reach, point, cheer, nope, dance."""
    if FLAT:
        return presenter(c, x, y, s, t, expr=expr, pose=pose, look=look, squash=squash, cape=cape)
    col = col or BODY
    bob = math.sin(t * 6) * s * 0.03
    c.save(); c.translate(x, y + bob); c.scale(1 + squash, 1 - squash)
    if cape:
        c.move_to(-s * 0.7, s * 0.9); c.curve_to(-s * 1.6, s * 2.0, -s * 0.9 + math.sin(t * 8) * 20, s * 2.6, -s * 0.2, s * 2.4)
        c.line_to(s * 0.6, s * 1.0); c.close_path(); fill_out(c, RED)
    # body
    rrect(c, -s * 0.78, s * 0.72, s * 1.56, s * 1.25, s * 0.5); fill_out(c, col)
    rrect(c, -s * 0.42, s * 1.0, s * 0.84, s * 0.55, s * 0.18); fill_out(c, INK, 4)
    c.arc(0, s * 1.27, s * 0.12, 0, 2 * math.pi); c.set_source_rgba(*rgb(YEL)); c.fill()
    # backpack strap
    c.move_to(-s * 0.55, s * 0.8); c.line_to(-s * 0.35, s * 1.9); c.set_line_width(s * 0.1); c.set_source_rgba(*rgb(PINK)); c.stroke()
    # arms by pose
    arms = {"idle": [(-1.05, 1.35), (1.05, 1.35)], "reach": [(-1.05, 1.35), (1.55, 0.55)], "point": [(-1.05, 1.35), (1.7, 0.2)],
            "cheer": [(-1.3, -0.2), (1.3, -0.2)], "nope": [(-1.05, 1.35), (1.25, 0.1)],
            "dance": [(-1.3 + math.sin(t * 10) * 0.2, 0.2 + math.sin(t * 10) * 0.5), (1.3 + math.sin(t * 10 + 3) * 0.2, 0.2 - math.sin(t * 10) * 0.5)]}[pose]
    for (ax, ay), sh in zip(arms, (-0.7, 0.7)):
        c.move_to(sh * s, s * 1.0); c.line_to(ax * s, ay * s); c.set_line_width(s * 0.2); c.set_line_cap(cairo.LINE_CAP_ROUND)
        c.set_source_rgba(*rgb(INK)); c.stroke()
        c.move_to(sh * s, s * 1.0); c.line_to(ax * s, ay * s); c.set_line_width(s * 0.11); c.set_source_rgba(*rgb(col)); c.stroke()
        c.arc(ax * s, ay * s, s * 0.2, 0, 2 * math.pi); fill_out(c, WHITE, 5)
    if pose == "nope":  # wagging finger
        a = math.sin(t * 14) * 0.35
        c.save(); c.translate(1.25 * s, 0.1 * s); c.rotate(a)
        rrect(c, -s * 0.06, -s * 0.42, s * 0.12, s * 0.36, s * 0.06); fill_out(c, WHITE, 4); c.restore()
    # antenna
    c.move_to(0, -s); c.line_to(0, -s * 1.38); c.set_line_width(6); c.set_source_rgba(*rgb(INK)); c.stroke()
    c.arc(0, -s * 1.45, s * 0.15, 0, 2 * math.pi); fill_out(c, YEL if expr != "shock" else RED, 5)
    # head
    c.arc(0, 0, s, 0, 2 * math.pi); fill_out(c, WHITE, 8)
    # travel cap
    c.save(); c.arc(0, 0, s, 0, 2 * math.pi); c.clip()
    c.move_to(-s * 1.1, -s * 0.32); c.curve_to(-s * 0.6, -s * 0.52, s * 0.6, -s * 0.52, s * 1.1, -s * 0.32); c.line_to(s * 1.1, -s * 1.2); c.line_to(-s * 1.1, -s * 1.2)
    c.close_path(); c.set_source_rgba(*rgb(col)); c.fill(); c.restore()
    c.move_to(s * 0.2, -s * 0.42); c.curve_to(s * 0.8, -s * 0.48, s * 1.2, -s * 0.36, s * 1.35, -s * 0.22); c.curve_to(s * 0.9, -s * 0.26, s * 0.5, -s * 0.3, s * 0.2, -s * 0.3)
    c.close_path(); fill_out(c, col, 5)
    c.arc(0, 0, s, 0, 2 * math.pi); outline(c, 8)
    lx, ly = look[0] * s * 0.08, look[1] * s * 0.08
    blink = (t % 3.7) < 0.12
    for side in (-1, 1):
        ex, ey = side * s * 0.36 + lx, s * 0.08 + ly
        if expr == "shock":
            c.arc(ex, ey, s * 0.22, 0, 2 * math.pi); fill_out(c, WHITE, 5)
            c.arc(ex, ey, s * 0.07, 0, 2 * math.pi); c.set_source_rgba(*rgb(INK)); c.fill()
        elif expr in ("grin", "smug") or (expr == "wink" and side == 1) or blink:
            c.move_to(ex - s * 0.13, ey + s * 0.04); c.curve_to(ex - s * 0.05, ey - s * 0.12, ex + s * 0.05, ey - s * 0.12, ex + s * 0.13, ey + s * 0.04)
            c.set_line_width(s * 0.07); c.set_line_cap(cairo.LINE_CAP_ROUND); c.set_source_rgba(*rgb(INK)); c.stroke()
        else:
            c.save(); c.translate(ex, ey); c.scale(1, 1.4); c.arc(0, 0, s * 0.11, 0, 2 * math.pi); c.restore()
            c.set_source_rgba(*rgb(INK)); c.fill()
            c.arc(ex + s * 0.04, ey - s * 0.07, s * 0.04, 0, 2 * math.pi); c.set_source_rgba(1, 1, 1, 1); c.fill()
        c.save(); c.translate(side * s * 0.62, s * 0.38); c.scale(1, 0.6); c.arc(0, 0, s * 0.14, 0, 2 * math.pi); c.restore()
        c.set_source_rgba(*rgb("#FF8FB8", 0.9)); c.fill()
    my = s * 0.48
    if expr == "shock":
        c.save(); c.translate(0, my + s * 0.06); c.scale(1, 1.3); c.arc(0, 0, s * 0.11, 0, 2 * math.pi); c.restore(); fill_out(c, INK, 3)
    elif expr in ("grin", "happy", "wink"):
        c.move_to(-s * 0.2, my - s * 0.02); c.curve_to(-s * 0.1, my + s * 0.2, s * 0.1, my + s * 0.2, s * 0.2, my - s * 0.02); c.close_path()
        fill_out(c, PINK, 5)
    elif expr == "sweat":
        c.move_to(-s * 0.18, my + s * 0.04)
        for k in range(1, 5):
            c.line_to(-s * 0.18 + k * s * 0.09, my + (s * 0.05 if k % 2 else -s * 0.03))
        c.set_line_width(5); c.set_source_rgba(*rgb(INK)); c.stroke()
        dy = (t * 120) % (s * 0.6)
        c.move_to(s * 0.85, -s * 0.2 + dy); c.curve_to(s * 0.75, -s * 0.0 + dy, s * 0.95, -s * 0.0 + dy, s * 0.85, -s * 0.2 + dy)
        c.arc(s * 0.85, -s * 0.03 + dy, s * 0.08, 0, math.pi); fill_out(c, "#7FD8FF", 3)
    else:  # smug
        c.move_to(-s * 0.15, my); c.curve_to(0, my + s * 0.1, s * 0.12, my + s * 0.06, s * 0.22, my - s * 0.06)
        c.set_line_width(6); c.set_line_cap(cairo.LINE_CAP_ROUND); c.set_source_rgba(*rgb(INK)); c.stroke()
    c.restore()


def _ik(sx, sy, tx, ty, a, b, side):
    """Two-bone arm: returns the elbow for shoulder (sx,sy) reaching (tx,ty); bends away from the body."""
    dx, dy = tx - sx, ty - sy; d = math.hypot(dx, dy)
    d = max(1e-3, min(d, a + b - 1e-3)); ux, uy = dx / math.hypot(dx, dy), dy / math.hypot(dx, dy)
    tx, ty = sx + ux * d, sy + uy * d
    cosA = (a * a + d * d - b * b) / (2 * a * d); ang = math.acos(max(-1, min(1, cosA)))
    best = None
    for sg in (1, -1):
        ca, sa = math.cos(sg * ang), math.sin(sg * ang)
        ex, ey = sx + a * (ux * ca - uy * sa), sy + a * (ux * sa + uy * ca)
        score = ex * side + ey * 0.15
        if best is None or score > best[0]:
            best = (score, ex, ey)
    return best[1], best[2], tx, ty


def presenter(c, x, y, s, t, expr="happy", pose="idle", look=(0, 0), squash=0.0, cape=False):
    """Flat 2D presenter with believable proportions (about 4.4 heads tall, stylised):
    head, neck, shoulders, two-bone arms with elbows, mitten hands, tee, jeans and shoes. Thin dark line art."""
    L = LINE; skin = "#F3C9A8"; skin_d = "#E2AE8C"; hair = "#4A2C3F"; shirt = "#FFFFFF"; jeans = "#2E3350"
    hh = s * 0.82                      # head height
    bob = math.sin(t * 4) * 3
    c.save(); c.translate(x, y + bob - hh * 0.25); c.scale(1 + squash * 0.5, 1 - squash * 0.5)
    lw = 3.5

    def fo(col, w=lw):
        c.set_source_rgba(*rgb(col)); c.fill_preserve(); c.set_source_rgba(*rgb(L)); c.set_line_width(w)
        c.set_line_join(cairo.LINE_JOIN_ROUND); c.stroke()

    def limb(x1, y1, x2, y2, w, col):
        c.set_line_cap(cairo.LINE_CAP_ROUND)
        c.move_to(x1, y1); c.line_to(x2, y2); c.set_source_rgba(*rgb(L)); c.set_line_width(w + lw * 2); c.stroke()
        c.move_to(x1, y1); c.line_to(x2, y2); c.set_source_rgba(*rgb(col)); c.set_line_width(w); c.stroke()

    sh_y, hip_y, knee_y, foot_y = 0.78 * hh, 2.3 * hh, 3.2 * hh, 4.08 * hh
    sh_w, hip_w = 0.62 * hh, 0.42 * hh
    if cape:
        c.move_to(-sh_w * 0.9, sh_y); c.curve_to(-sh_w * 1.8, hip_y, -sh_w * 1.2 + math.sin(t * 8) * 18, knee_y, -sh_w * 0.2, knee_y)
        c.line_to(sh_w * 0.8, sh_y + 10); c.close_path(); fo(RED)
    # legs (jeans) with knees, then shoes
    step = math.sin(t * 9) * hh * 0.12 if pose == "dance" else 0.0
    for side in (-1, 1):
        hx = side * hip_w * 0.5
        kx = side * hip_w * 0.55 + side * step * 0.5
        fx = side * hip_w * 0.6 + side * step
        limb(hx, hip_y, kx, knee_y, hh * 0.34, jeans)
        limb(kx, knee_y, fx, foot_y - hh * 0.05, hh * 0.28, jeans)
        c.move_to(fx - side * hh * 0.12, foot_y - hh * 0.12)
        c.curve_to(fx + side * hh * 0.05, foot_y - hh * 0.2, fx + side * hh * 0.42, foot_y - hh * 0.08, fx + side * hh * 0.4, foot_y + hh * 0.02)
        c.line_to(fx - side * hh * 0.14, foot_y + hh * 0.02); c.close_path(); fo("#F4F4F4")
        c.move_to(fx - side * hh * 0.14, foot_y - hh * 0.005); c.line_to(fx + side * hh * 0.4, foot_y - hh * 0.005)
        c.set_source_rgba(*rgb(PINK)); c.set_line_width(5); c.stroke()
    # belt / waist
    rrect(c, -hip_w - 4, hip_y - hh * 0.1, hip_w * 2 + 8, hh * 0.22, 8); fo(jeans)
    # torso: tee with rounded shoulders, gentle taper
    c.move_to(-hh * 0.16, sh_y - hh * 0.1)
    c.curve_to(-sh_w * 0.7, sh_y - hh * 0.08, -sh_w, sh_y - hh * 0.02, -sh_w, sh_y + hh * 0.22)
    c.line_to(-hip_w - 6, hip_y + hh * 0.04); c.line_to(hip_w + 6, hip_y + hh * 0.04)
    c.line_to(sh_w, sh_y + hh * 0.22)
    c.curve_to(sh_w, sh_y - hh * 0.02, sh_w * 0.7, sh_y - hh * 0.08, hh * 0.16, sh_y - hh * 0.1)
    c.close_path(); fo(shirt)
    text(c, "TRIP", 0, sh_y + hh * 0.62, hh * 0.3, L, "Anton"); text(c, "WISE", 0, sh_y + hh * 0.92, hh * 0.3, PINK, "Anton")
    # arms: shoulder -> elbow -> hand
    targets = {"idle": [(-0.66, 2.22), (0.66, 2.22)], "reach": [(-0.66, 2.22), (1.7, 1.05)], "point": [(-0.66, 2.22), (1.25, 0.1)],
               "cheer": [(-1.05, -0.45), (1.05, -0.45)], "nope": [(-0.66, 2.22), (1.0, 0.35)],
               "dance": [(-1.0 + math.sin(t * 9) * 0.15, 0.4 + math.sin(t * 9) * 0.35), (1.0, 0.4 - math.sin(t * 9) * 0.35)]}[pose]
    ua, fa = 0.85 * hh, 0.8 * hh
    for (tx, ty), side in zip(targets, (-1, 1)):
        sxp, syp = side * (sh_w - hh * 0.1), sh_y + hh * 0.08
        ex, ey, hx, hy = _ik(sxp, syp, tx * hh, ty * hh, ua, fa, side)
        limb(ex, ey, hx, hy, hh * 0.17, skin)
        limb(sxp, syp, ex, ey, hh * 0.2, skin)
        # sleeve
        mx, my = sxp + (ex - sxp) * 0.42, syp + (ey - syp) * 0.42
        limb(sxp, syp, mx, my, hh * 0.3, shirt)
        # hand: palm + thumb; pointing finger when needed
        ang = math.atan2(hy - ey, hx - ex)
        c.save(); c.translate(hx, hy); c.rotate(ang)
        if pose in ("point", "nope") and side == 1:
            wag = math.sin(t * 14) * 0.4 if pose == "nope" else 0
            c.save(); c.rotate(-math.pi / 2 - ang + wag)
            rrect(c, -hh * 0.035, -hh * 0.3, hh * 0.07, hh * 0.26, hh * 0.035); fo(skin, 3); c.restore()
        c.save(); c.scale(1.15, 0.9); c.arc(hh * 0.05, 0, hh * 0.11, 0, 2 * math.pi); c.restore(); fo(skin, 3)
        c.save(); c.translate(0, -side * hh * 0.08); c.scale(1, 0.6); c.arc(0, 0, hh * 0.05, 0, 2 * math.pi); c.restore(); fo(skin, 2.5)
        c.restore()
    # neck with shadow
    c.rectangle(-hh * 0.11, hh * 0.42, hh * 0.22, sh_y - hh * 0.36); fo(skin)
    c.rectangle(-hh * 0.11 + 2, hh * 0.46, hh * 0.22 - 4, hh * 0.08); c.set_source_rgba(*rgb(skin_d)); c.fill()
    c.move_to(-hh * 0.16, sh_y - hh * 0.1); c.curve_to(-hh * 0.08, sh_y + hh * 0.02, hh * 0.08, sh_y + hh * 0.02, hh * 0.16, sh_y - hh * 0.1)
    c.set_source_rgba(*rgb(L)); c.set_line_width(lw); c.stroke()
    # head: oval skull, softer jaw, ears
    hw = hh * 0.39
    for side in (-1, 1):
        c.save(); c.translate(side * hw * 0.98, hh * 0.02); c.scale(0.6, 1); c.arc(0, 0, hh * 0.1, 0, 2 * math.pi); c.restore(); fo(skin, 3)
    c.move_to(0, -hh * 0.5)
    c.curve_to(hw * 0.75, -hh * 0.5, hw, -hh * 0.28, hw, -hh * 0.02)
    c.curve_to(hw, hh * 0.25, hw * 0.55, hh * 0.48, 0, hh * 0.5)
    c.curve_to(-hw * 0.55, hh * 0.48, -hw, hh * 0.25, -hw, -hh * 0.02)
    c.curve_to(-hw, -hh * 0.28, -hw * 0.75, -hh * 0.5, 0, -hh * 0.5); c.close_path(); fo(skin)
    # hair: volume on top, short sides
    c.move_to(-hw * 1.02, -hh * 0.02)
    pts = [(-1.08, -0.3), (-0.95, -0.55), (-1.1, -0.68), (-0.6, -0.72), (-0.55, -0.92), (-0.2, -0.74), (0.15, -0.95), (0.35, -0.72),
           (0.75, -0.86), (0.78, -0.62), (1.1, -0.55), (1.02, -0.22), (1.02, -0.02)]
    for px, py in pts:
        c.line_to(px * hw + math.sin(t * 2.5 + px * 4) * 1.5, py * hh)
    c.curve_to(hw * 0.8, -hh * 0.28, hw * 0.3, -hh * 0.36, -hw * 0.1, -hh * 0.3)
    c.curve_to(-hw * 0.5, -hh * 0.26, -hw * 0.8, -hh * 0.18, -hw * 1.02, -hh * 0.02); c.close_path(); fo(hair)
    # glasses, eyes, brows
    lx, ly = look[0] * hh * 0.025, look[1] * hh * 0.02
    blink = (t % 3.9) < 0.12
    ey0 = hh * 0.02
    for side in (-1, 1):
        gx = side * hw * 0.45
        rrect(c, gx - hw * 0.36, ey0 - hh * 0.1, hw * 0.72, hh * 0.2, hh * 0.04)
        c.set_source_rgba(1, 1, 1, 0.55); c.fill_preserve(); c.set_source_rgba(*rgb(L)); c.set_line_width(hh * 0.045); c.stroke()
        ex, ey = gx + lx, ey0 + ly
        if expr == "shock":
            c.arc(ex, ey, hh * 0.035, 0, 2 * math.pi); c.set_source_rgba(*rgb(L)); c.fill()
        elif expr in ("grin", "smug") or blink:
            c.move_to(ex - hh * 0.05, ey + hh * 0.015); c.curve_to(ex - hh * 0.02, ey - hh * 0.035, ex + hh * 0.02, ey - hh * 0.035, ex + hh * 0.05, ey + hh * 0.015)
            c.set_source_rgba(*rgb(L)); c.set_line_width(3.5); c.stroke()
        else:
            c.save(); c.translate(ex, ey); c.scale(1, 1.3); c.arc(0, 0, hh * 0.03, 0, 2 * math.pi); c.restore(); c.set_source_rgba(*rgb(L)); c.fill()
        by = ey0 - hh * 0.17 - (hh * 0.05 if expr == "shock" else 0)
        c.move_to(gx - side * hw * 0.25, by + (hh * 0.02 if expr == "smug" and side == 1 else 0)); c.line_to(gx + side * hw * 0.25, by - hh * 0.015)
        c.set_source_rgba(*rgb(hair)); c.set_line_width(hh * 0.035); c.set_line_cap(cairo.LINE_CAP_ROUND); c.stroke()
    c.move_to(-hw * 0.09, ey0); c.line_to(hw * 0.09, ey0); c.set_source_rgba(*rgb(L)); c.set_line_width(hh * 0.04); c.stroke()
    # nose and mouth
    c.move_to(0, hh * 0.1); c.curve_to(hw * 0.08, hh * 0.18, hw * 0.06, hh * 0.21, -hw * 0.02, hh * 0.22)
    c.set_source_rgba(*rgb(skin_d)); c.set_line_width(3); c.stroke()
    my = hh * 0.31
    if expr == "shock":
        c.save(); c.translate(0, my); c.scale(1, 1.3); c.arc(0, 0, hh * 0.045, 0, 2 * math.pi); c.restore(); fo("#8A2E3B", 3)
    elif expr == "sweat":
        c.move_to(-hw * 0.2, my); c.curve_to(-hw * 0.07, my - hh * 0.03, hw * 0.07, my + hh * 0.03, hw * 0.2, my)
        c.set_source_rgba(*rgb(L)); c.set_line_width(3.5); c.stroke()
        dy = (t * 70) % (hh * 0.3)
        c.move_to(hw * 0.95, -hh * 0.2 + dy); c.curve_to(hw * 0.85, -hh * 0.08 + dy, hw * 1.05, -hh * 0.08 + dy, hw * 0.95, -hh * 0.2 + dy); fo("#8FD3F0", 2.5)
    elif expr == "smug":
        c.move_to(-hw * 0.18, my); c.curve_to(0, my + hh * 0.04, hw * 0.12, my + hh * 0.03, hw * 0.26, my - hh * 0.04)
        c.set_source_rgba(*rgb(L)); c.set_line_width(3.5); c.stroke()
    else:
        c.move_to(-hw * 0.26, my - hh * 0.02); c.curve_to(-hw * 0.12, my + hh * 0.11, hw * 0.12, my + hh * 0.11, hw * 0.26, my - hh * 0.02)
        c.close_path(); fo(WHITE, 3)
    c.restore()


def toon_terminal(c, cx, cy, w, h, labels, lit=None, pressed=None, dim=None, t=0.0, title="PAY IN:"):
    x, y = cx - w / 2, cy - h / 2
    rrect(c, x + 10, y + 14, w, h, 46); c.set_source_rgba(*rgb(INK)); c.fill()
    rrect(c, x, y, w, h, 46); fill_out(c, TERM, 7)
    sx, sy, sw, sh = x + w * 0.1, y + h * 0.08, w * 0.8, h * 0.5
    rrect(c, sx, sy, sw, sh, 22); fill_out(c, SCREEN, 5)
    size = fit_size(c, title, "Anton", sh * 0.15, sw * 0.8)
    text(c, title, cx, sy + sh * 0.2, size, INK, "Anton")
    for i, lab in enumerate(labels):
        by = sy + sh * (0.3 + i * 0.36); bh = sh * 0.3
        on = lit == i; prs = pressed == i; off = dim == i
        col = (GREEN if i == 0 else PINK) if (on or prs) else BTN
        if off:
            col = BTN_OFF
        k = 0.94 if prs else 1.0
        c.save(); c.translate(cx, by + bh / 2); c.scale(k, k)
        rrect(c, -sw * 0.42, -bh / 2, sw * 0.84, bh, bh * 0.3); fill_out(c, col, 5)
        sz = fit_size(c, lab, "Anton", bh * 0.48, sw * 0.72)
        text(c, lab, 0, sz * 0.36, sz, INK if not (on or prs) else WHITE, "Anton", alpha=0.45 if off else 1)
        c.restore()
    kx, ky, kw, kh = x + w * 0.16, y + h * 0.64, w * 0.68 / 3, h * 0.3 / 3
    for r in range(3):
        for k in range(3):
            col = [RED, YEL, GREEN][k] if r == 2 else KEY
            rrect(c, kx + k * kw + 8, ky + r * kh + 6, kw - 16, kh - 12, 12); fill_out(c, col, 4)


class Toon:
    def __init__(self, idx, seed=11):
        rnd = random.Random(seed + idx)
        self.pal = PALETTES[idx % len(PALETTES)]
        self.shapes = [(rnd.random() * W, rnd.random() * H, rnd.uniform(14, 34), rnd.choice("sco"), rnd.uniform(0.5, 1.5), rnd.random() * 6)
                       for _ in range(26)]
        self.conf = [(rnd.uniform(-1, 1), rnd.uniform(-1.6, -0.6), rnd.choice([YEL, PINK, GREEN, "#14C8D4", "#6C4BFF", WHITE]),
                      rnd.uniform(10, 22), rnd.uniform(0, 6)) for _ in range(140)]
        self.coins = [(rnd.uniform(80, W - 80), rnd.uniform(-1600, -100), rnd.uniform(300, 700), rnd.choice("€$£¥")) for _ in range(22)]

    def paper_bg(self, c, t):
        g = cairo.LinearGradient(0, 0, 0, H); g.add_color_stop_rgb(0, *rgb("#D8ECF6")[:3]); g.add_color_stop_rgb(1, *rgb("#A8D0E4")[:3])
        c.set_source(g); c.paint()
        # far mountains, near mountains (paper layers)
        for layer, (base, col, amp, step, ph) in enumerate([(760, "#BFDCEA", 230, 150, 0.0), (860, "#9FC8DC", 260, 190, 1.7), (960, "#7FB2C9", 200, 230, 3.1)]):
            c.move_to(-50, H)
            x = -50; k = 0
            while x < W + 200:
                peak = base - amp * (0.6 + 0.4 * math.sin(k * 1.9 + ph))
                c.line_to(x + step / 2, peak); c.line_to(x + step, base - 40 * math.sin(k + ph))
                x += step; k += 1
            c.line_to(W + 60, H); c.close_path()
            fill_out(c, col)
            # snow caps
            x = -50; k = 0
            while x < W + 200 and layer < 2:
                peak = base - amp * (0.6 + 0.4 * math.sin(k * 1.9 + ph))
                c.move_to(x + step / 2, peak); c.line_to(x + step / 2 - step * 0.16, peak + 60); c.line_to(x + step / 2 - 10, peak + 46)
                c.line_to(x + step / 2 + 8, peak + 64); c.line_to(x + step / 2 + step * 0.16, peak + 58); c.close_path()
                c.set_source_rgba(*rgb("#FBF8F1")); c.fill()
                x += step; k += 1
        # little paper city
        for k, (bx, bw, bh, col) in enumerate([(40, 90, 190, "#E7D9C4"), (140, 70, 260, "#F2E6D3"), (220, 110, 150, "#D9C7AE"), (760, 100, 230, "#E7D9C4"),
                                               (870, 80, 300, "#F2E6D3"), (960, 110, 180, "#D9C7AE")]):
            c.rectangle(bx, 1000 - bh, bw, bh + 100); fill_out(c, col)
            for wy in range(int(1000 - bh + 22), 1000, 40):
                for wx in range(bx + 14, bx + bw - 18, 26):
                    c.rectangle(wx, wy, 12, 18); c.set_source_rgba(*rgb("#7FB2C9", 0.7)); c.fill()
        # hanging clouds on strings
        for k, (cx, cy, sc) in enumerate([(170, 330, 1.0), (560, 250, 0.8), (900, 360, 1.1)]):
            sw = math.sin(t * 1.2 + k * 2) * 8
            c.move_to(cx, 0); c.line_to(cx + sw, cy - 30 * sc); c.set_source_rgba(1, 1, 1, 0.9); c.set_line_width(2); c.stroke()
            c.new_path()
            for dx, dy, r in ((-60, 10, 42), (-10, -14, 58), (50, 6, 46), (0, 22, 44)):
                c.new_sub_path(); c.arc(cx + sw + dx * sc, cy + dy * sc, r * sc, 0, 2 * math.pi)
            fill_out(c, "#FBF8F1")
        # falling paper dots
        for (x, y, r, kind, sp, ph) in self.shapes:
            yy = (y + t * 30 * sp) % H
            c.arc(x + math.sin(t + ph) * 10, yy, r * 0.25, 0, 2 * math.pi); c.set_source_rgba(1, 1, 1, 0.8); c.fill()
        # market stall awning
        for k in range(10):
            x0 = k * 112 - 20
            c.move_to(x0, 1010); c.line_to(x0 + 112, 1010); c.line_to(x0 + 112, 1050)
            c.arc(x0 + 56, 1050, 56, 0, math.pi); c.close_path()
            fill_out(c, "#D9604C" if k % 2 else "#FBF8F1")

    def flat_bg(self, c, t):
        c.set_source_rgba(*rgb("#6CC3D5")); c.paint()
        rnd = random.Random(3)
        items = [(40 + rnd.random() * (W - 80), 380 + rnd.random() * 1000, rnd.choice("xcpzd-o"), rnd.uniform(0.6, 1.2), rnd.random() * 6) for _ in range(22)]
        for (x, y, kind, sc, ph) in items:
            yy = y + math.sin(t * 1.2 + ph) * 18; xx = x + math.cos(t * 0.8 + ph) * 10
            c.save(); c.translate(xx, yy); c.scale(sc, sc)
            if kind == "x":
                c.arc(0, 0, 34, 0, 2 * math.pi); c.set_source_rgba(1, 1, 1, 0.9); c.fill()
                c.move_to(-12, -12); c.line_to(12, 12); c.move_to(12, -12); c.line_to(-12, 12); c.set_source_rgba(*rgb(LINE)); c.set_line_width(7); c.stroke()
            elif kind == "c":
                c.arc(0, 0, 32, 0, 2 * math.pi); c.set_source_rgba(*rgb("#E84A7F")); c.fill()
                draw_check(c, 2, 2, 34, 1, LINE, 7)
            elif kind == "p":
                c.move_to(-16, -22); c.line_to(24, 0); c.line_to(-16, 22); c.close_path(); c.set_source_rgba(*rgb(LINE)); c.fill()
            elif kind == "z":
                c.rectangle(-18, -24, 12, 48); c.rectangle(6, -24, 12, 48); c.set_source_rgba(*rgb(LINE)); c.fill()
            elif kind == "d":
                c.rotate(ph); c.move_to(-22, 0); c.line_to(22, 0); c.set_source_rgba(1, 1, 1, 0.85); c.set_line_width(7); c.set_line_cap(cairo.LINE_CAP_ROUND); c.stroke()
            elif kind == "-":
                c.rotate(ph); c.move_to(-18, 0); c.line_to(18, 0); c.set_source_rgba(*rgb(LINE)); c.set_line_width(6); c.stroke()
            else:
                c.arc(0, 0, 14, 0, 2 * math.pi); c.set_source_rgba(1, 1, 1, 0.8); c.fill()
            c.restore()
        for k, (x, y) in enumerate([(120, 520), (840, 1010)]):
            yy = y + math.sin(t + k) * 12
            for o in (0, 18):
                rrect(c, x + o, yy - o, 200, 130, 18); c.set_source_rgba(1, 1, 1, 0.28 if o else 0.4); c.fill()

    def bg(self, c, t, shake=0.0):
        if FLAT:
            return self.flat_bg(c, t)
        if PAPER:
            return self.paper_bg(c, t)
        a, b = self.pal
        g = cairo.LinearGradient(0, 0, W, H); g.add_color_stop_rgb(0, *rgb(a)[:3]); g.add_color_stop_rgb(1, *rgb(b)[:3])
        c.set_source(g); c.paint()
        c.save(); c.translate(W / 2, 900); c.rotate(t * 0.15)
        for k in range(18):
            c.move_to(0, 0); c.arc(0, 0, 2000, k * math.pi / 9, k * math.pi / 9 + math.pi / 18); c.close_path()
            c.set_source_rgba(1, 1, 1, 0.06); c.fill()
        c.restore()
        for gx in range(0, W + 60, 60):
            for gy in range(0, 420, 60):
                r = 7 * (1 - gy / 420)
                if r > 0.5:
                    c.arc(gx + (gy // 60 % 2) * 30, H - gy, r, 0, 2 * math.pi); c.set_source_rgba(1, 1, 1, 0.16); c.fill()
        for (x, y, r, kind, sp, ph) in self.shapes:
            yy = (y - t * 40 * sp) % (H + 100) - 50; xx = x + math.sin(t * sp + ph) * 20
            c.save(); c.translate(xx, yy); c.rotate(t * sp + ph); c.set_source_rgba(1, 1, 1, 0.22); c.set_line_width(5)
            if kind == "s":
                for k in range(5):
                    a1 = k * 2 * math.pi / 5 - math.pi / 2; a2 = a1 + math.pi / 5
                    c.line_to(math.cos(a1) * r, math.sin(a1) * r); c.line_to(math.cos(a2) * r * 0.45, math.sin(a2) * r * 0.45)
                c.close_path(); c.fill()
            elif kind == "c":
                c.arc(0, 0, r * 0.6, 0, 2 * math.pi); c.stroke()
            else:
                c.move_to(-r * 0.6, 0); c.line_to(r * 0.6, 0); c.move_to(0, -r * 0.6); c.line_to(0, r * 0.6); c.stroke()
            c.restore()
        self.shop(c, t)

    def shop(self, c, t):
        # window with skyline, clouds and a plane
        wx, wy, ww, wh = 70, 360, 330, 300
        rrect(c, wx, wy, ww, wh, 26); c.set_source_rgba(*rgb("#BFEFFF", 0.9)); c.fill()
        c.save(); rrect(c, wx, wy, ww, wh, 26); c.clip()
        for k in range(3):
            cx_ = wx + ((t * 25 + k * 140) % (ww + 160)) - 80
            for dx, r in ((0, 26), (26, 34), (56, 24)):
                c.arc(cx_ + dx, wy + 60 + k * 50, r * 0.8, 0, 2 * math.pi); c.set_source_rgba(1, 1, 1, 0.95); c.fill()
        for k, (bw, bh, col) in enumerate([(60, 120, "#7C6CF0"), (44, 170, "#9C8CFF"), (70, 100, "#6C4BFF"), (50, 150, "#8E7DFF"), (66, 90, "#5B3FE0")]):
            bx = wx + 10 + k * 66
            c.rectangle(bx, wy + wh - bh, bw, bh); c.set_source_rgba(*rgb(col)); c.fill()
            for wy2 in range(int(wy + wh - bh + 14), int(wy + wh - 10), 26):
                for wx2 in range(int(bx + 8), int(bx + bw - 10), 16):
                    c.rectangle(wx2, wy2, 8, 12); c.set_source_rgba(*rgb(YEL, 0.85 if (wx2 + wy2) % 3 else 0.3)); c.fill()
        px = wx + ((t * 90) % (ww + 200)) - 100; py = wy + 120 + math.sin(t * 2) * 8
        c.move_to(px, py); c.line_to(px - 46, py - 6); c.line_to(px - 46, py + 6); c.close_path(); c.set_source_rgba(1, 1, 1, 1); c.fill()
        c.move_to(px - 20, py); c.line_to(px - 34, py - 22); c.line_to(px - 28, py); c.close_path(); c.fill()
        c.restore()
        rrect(c, wx, wy, ww, wh, 26); outline(c, 8)
        c.move_to(wx + ww / 2, wy); c.line_to(wx + ww / 2, wy + wh); c.move_to(wx, wy + wh / 2); c.line_to(wx + ww, wy + wh / 2)
        c.set_source_rgba(*rgb(INK, 0.5)); c.set_line_width(6); c.stroke()
        # shelves with colourful goods on the right
        for row, sy in enumerate((420, 600)):
            c.rectangle(560, sy, 460, 16); fill_out(c, "#FFB86B", 5)
            x = 580
            for k in range(6):
                bw = 46 + ((k * 37 + row * 13) % 30); bh = 70 + ((k * 23 + row * 7) % 60)
                col = [PINK, YEL, GREEN, AQUA, "#C08BFF", "#FF8A5C"][(k + row * 2) % 6]
                if x + bw > 1000:
                    break
                rrect(c, x, sy - bh, bw, bh, 8); fill_out(c, col, 4)
                c.rectangle(x + 6, sy - bh * 0.6, bw - 12, bh * 0.18); c.set_source_rgba(1, 1, 1, 0.75); c.fill()
                x += bw + 12
        # hanging lamps
        for lx in (300, 780):
            sw = math.sin(t * 1.6 + lx) * 0.06
            c.save(); c.translate(lx, 0); c.rotate(sw)
            c.move_to(0, 0); c.line_to(0, 330); c.set_source_rgba(*rgb(INK)); c.set_line_width(4); c.stroke()
            c.move_to(-50, 380); c.curve_to(-50, 320, 50, 320, 50, 380); c.close_path(); fill_out(c, YEL, 5)
            g = cairo.RadialGradient(0, 390, 5, 0, 390, 220); g.add_color_stop_rgba(0, 1, 1, 0.8, 0.35); g.add_color_stop_rgba(1, 1, 1, 0.8, 0)
            c.arc(0, 390, 220, 0, 2 * math.pi); c.set_source(g); c.fill(); c.restore()
    def counter(self, c):
        if FLAT:
            c.save(); c.scale(1, 0.14); c.arc(W / 2, 1340 / 0.14, 520, 0, 2 * math.pi); c.restore()
            c.set_source_rgba(0, 0, 0, 0.10); c.fill()
            return
        if PAPER:
            c.rectangle(-10, 1095, W + 20, 40); fill_out(c, "#E7D9C4")
            c.rectangle(-10, 1135, W + 20, 220); fill_out(c, "#C99B6A")
            for k in range(9):
                c.rectangle(k * 125, 1150, 6, 190); c.set_source_rgba(0, 0, 0, 0.08); c.fill()
            c.rectangle(0, 1355, W, H - 1355); fill_out(c, "#F4EEE3")
            return
        c.rectangle(0, 1095, W, 40); fill_out(c, "#FFD9A8", 7)
        c.rectangle(-10, 1135, W + 20, 200); fill_out(c, "#FF9F5A", 7)
        for k in range(8):
            c.rectangle(k * 140 + 20, 1160, 90, 150); c.set_source_rgba(1, 1, 1, 0.16); c.fill()
        # floor dots
        c.rectangle(0, 1335, W, H - 1335); c.set_source_rgba(*rgb(INK, 0.35)); c.fill()


    def fireworks(self, c, t0, t, x, y, col):
        dt = t - t0
        if dt < 0 or dt > 1.4:
            return
        for k in range(16):
            a = k * math.pi / 8; r = 260 * ease_out(clamp(dt / 0.9))
            c.arc(x + math.cos(a) * r, y + math.sin(a) * r + 80 * dt * dt, 10 * (1 - dt / 1.4) + 2, 0, 2 * math.pi)
            c.set_source_rgba(*rgb(col, 1 - dt / 1.4)); c.fill()

    def confetti(self, c, t0, t):
        dt = t - t0
        if dt < 0:
            return
        for (vx, vy, col, sz, sp) in self.conf:
            x = W / 2 + vx * 900 * dt; y = 900 + vy * 1400 * dt + 1500 * dt * dt
            if y > H + 40:
                continue
            c.save(); c.translate(x, y); c.rotate(sp + dt * 8); c.scale(1, abs(math.cos(dt * 9 + sp)))
            c.rectangle(-sz / 2, -sz / 4, sz, sz / 2); c.set_source_rgba(*rgb(col)); c.fill(); c.restore()

    def coin_rain(self, c, t0, t):
        dt = t - t0
        if dt < 0:
            return
        for (x, y0, v, sym) in self.coins:
            y = y0 + v * dt * 2.2
            if -80 < y < H + 80:
                c.save(); c.translate(x, y); sx = abs(math.cos(dt * 6 + x)) * 0.8 + 0.2; c.scale(sx, 1)
                c.arc(0, 0, 44, 0, 2 * math.pi); fill_out(c, YEL, 5)
                c.arc(0, 0, 32, 0, 2 * math.pi); c.set_source_rgba(*rgb("#E8A600")); c.set_line_width(4); c.stroke()
                text(c, sym, 0, 16, 44, INK, "Outfit"); c.restore()

    def title(self, c, t, s):
        p = seg(t, 0.05, 0.4); size = fit_size(c, s.upper(), "Anton", 104, W - 140)
        if FLAT:
            y = 250 - (1 - back_out(p)) * 220
            font(c, "Anton", size); w = c.text_extents(s.upper()).x_advance + 90
            rrect(c, W / 2 - w / 2, y - size * 0.8, w, size * 1.6, 22); c.set_source_rgba(1, 1, 1, 0.3); c.fill_preserve()
            c.set_source_rgba(1, 1, 1, 0.85); c.set_line_width(3); c.stroke()
            text(c, s.upper(), W / 2, y + size * 0.36, size, WHITE, "Anton")
            return
        if PAPER:
            y = 250 - (1 - back_out(p)) * 220
            font(c, "Anton", size); w = c.text_extents(s.upper()).x_advance + 80
            c.save(); c.translate(W / 2, y); c.rotate(-0.02 + math.sin(t * 1.5) * 0.008)
            c.move_to(-w / 2, -size * 0.75); c.line_to(w / 2, -size * 0.7); c.line_to(w / 2 - 14, size * 0.72); c.line_to(-w / 2 + 10, size * 0.75); c.close_path()
            fill_out(c, "#FBF8F1"); text(c, s.upper(), 0, size * 0.36, size, INK, "Anton"); c.restore()
            return
        toon_text(c, s.upper(), W / 2, 250 - (1 - back_out(p)) * 220, size, YEL, INK, rot=-0.035 + math.sin(t * 2) * 0.01)

    def progress(self, c, idx, n):
        x0, wseg = 170, (W - 340 - 12 * (n - 1)) / n
        for i in range(n):
            rrect(c, x0 + i * (wseg + 12), 92, wseg, 12, 6)
            if PAPER or FLAT:
                c.set_source_rgba(*rgb(INK, 0.85 if i < idx else 0.18)); c.fill()
            else:
                c.set_source_rgba(1, 1, 1, 0.95 if i < idx else 0.35); c.fill()


# ---------- skits ----------
def skit_hook(c, t, d, g, tn, foot, cue):
    k = 1 + 0.05 * ease_in_out(seg(t, 1.2, d - 1.2))
    c.save(); c.translate(W / 2, 900); c.scale(k, k); c.translate(-W / 2, -900)
    tp = back_out(seg(t, 0.9, 0.6))
    lit = int((t - 1.5) / 0.45) % 2 if t > 1.5 else None
    toon_terminal(c, 740 + (1 - tp) * 760, 820, 440, 640, g.get("options", ["LOCAL", "HOME"]), lit=lit, title=g.get("title", "PAY IN:"))
    walk = ease_out(seg(t, 0.0, 1.0)); mx = -220 + walk * 520
    hop = abs(math.sin(t * 12)) * 26 * (1 - walk)
    # suitcase rolling behind
    sx = mx - 210
    rrect(c, sx - 70, 900 - hop * 0.3, 140, 170, 22); fill_out(c, PINK, 6)
    rrect(c, sx - 30, 870 - hop * 0.3, 60, 36, 12); outline(c, 6)
    for dx in (-40, 40):
        c.arc(sx + dx, 1080 - hop * 0.3, 14, 0, 2 * math.pi); fill_out(c, INK, 3)
    for k_, (sx2, col) in enumerate([(-30, YEL), (30, AQUA)]):
        c.arc(sx + sx2, 960 - hop * 0.3, 20, 0, 2 * math.pi); c.set_source_rgba(*rgb(col)); c.fill()
    if walk < 1:
        for k_ in range(3):
            pr = (t * 3 + k_ * 0.33) % 1
            c.arc(mx - 140 - pr * 60, 1090 - pr * 30, 18 * (1 - pr), 0, 2 * math.pi); c.set_source_rgba(1, 1, 1, 0.7 * (1 - pr)); c.fill()
    mascot(c, mx, 820 - hop, 150, t, expr="sweat" if t > d * 0.45 else "happy", look=(1, 0), pose="idle")
    tn.counter(c)
    # orbiting question marks
    if t > d * 0.45:
        for k_ in range(3):
            a_ = t * 2 + k_ * 2.1
            toon_text(c, "?", mx + math.cos(a_) * 200, 560 + math.sin(a_) * 60, 70, YEL, INK)
    ctx_end = d * 0.42
    if g.get("context") and t < ctx_end + 0.3:
        out_ = 1 - seg(t, ctx_end, 0.3)
        sticker(c, g["context"], W / 2, 430, 64, PURPLE, rot=-0.04, p=seg(t, 0.5, 0.35) * out_)
        if g.get("context2"):
            sticker(c, g["context2"], W / 2 + 60, 545, 60, YEL, fg=INK, rot=0.03, p=seg(t, 1.7, 0.35) * out_)
            cue(1.7, "pop")
        cue(0.5, "pop")
    bubble(c, g.get("think", "HMM...?"), 270, 500, 60, seg(t, ctx_end + 0.2, 0.35), tail=(1, 1))
    sticker(c, g.get("sticker", "ONE IS A TRAP!"), W / 2, 1200, 84, RED, rot=-0.05, p=seg(t, d * 0.68, 0.4))
    c.restore()
    cue(0.05, "whoosh"); cue(0.9, "pop"); cue(ctx_end + 0.2, "pop"); cue(d * 0.68, "buzz")


def skit_trap(c, t, d, g, tn, foot, cue):
    reach = ease_in_out(seg(t, 0.4, 1.4))
    freeze = t > d * 0.42
    toon_terminal(c, 760, 840, 420, 640, g.get("options", ["LOCAL", "HOME"]), lit=1 if not freeze else None, pressed=None, title=g.get("title", "PAY IN:"))
    mascot(c, 300 + reach * 80, 840, 150, t if not freeze else d * 0.42, expr="grin" if not freeze else "shock",
           pose="reach" if reach > 0.3 else "idle", look=(1, 0))
    tn.counter(c)
    bubble(c, g.get("happy_line", "OOH, MY CURRENCY!"), 330, 520, 56, seg(t, 0.5, 0.3) * (0 if freeze else 1), tail=(-1, 1))
    cue(0.5, "pop")
    if freeze:
        f = seg(t, d * 0.42, 0.25)
        c.set_source_rgba(*rgb(RED, 0.35 * (1 - f) + 0.08)); c.paint()
        # rate gauge swinging into the red
        gx, gy, gr = 300, 560, 150
        gp = back_out(seg(t, d * 0.45, 0.4))
        if gp > 0:
            c.save(); c.translate(gx, gy); c.scale(gp, gp)
            c.arc(0, 0, gr + 18, math.pi, 2 * math.pi); c.close_path(); fill_out(c, WHITE, 7)
            for k_, col in enumerate([GREEN, YEL, RED]):
                c.arc(0, 0, gr, math.pi + k_ * math.pi / 3, math.pi + (k_ + 1) * math.pi / 3); c.arc_negative(0, 0, gr - 34, math.pi + (k_ + 1) * math.pi / 3, math.pi + k_ * math.pi / 3)
                c.close_path(); c.set_source_rgba(*rgb(col)); c.fill()
            ang = math.pi + math.pi * (0.15 + 0.78 * ease_out(seg(t, d * 0.5, 0.8))) + math.sin(t * 30) * 0.03 * seg(t, d * 0.5, 0.8)
            c.move_to(0, 0); c.line_to(math.cos(ang) * (gr - 20), math.sin(ang) * (gr - 20)); c.set_line_width(12); c.set_line_cap(cairo.LINE_CAP_ROUND)
            c.set_source_rgba(*rgb(INK)); c.stroke()
            c.arc(0, 0, 18, 0, 2 * math.pi); fill_out(c, YEL, 5)
            text(c, g.get("gauge", "SHOP'S RATE"), 0, 50, 40, INK, "Anton")
            c.restore()
        toon_text(c, g.get("stamp", "DCC"), 760, 470, 200 * (1 + (1 - back_out(f)) * 0.8), RED if (PAPER or FLAT) else WHITE, RED, rot=-0.12)
        cue(d * 0.42, "record_scratch")
        lp = seg(t, d * 0.6, 0.35)
        sticker(c, g.get("note1", "SHOP / ATM SETS THE RATE"), W / 2, 1010, 58, PURPLE, p=lp)
        sticker(c, g.get("note2", "NOT YOUR BANK"), W / 2 + 120, 1130, 54, YEL, fg=INK, rot=0.05, p=seg(t, d * 0.75, 0.35))
        cue(d * 0.6, "pop"); cue(d * 0.75, "pop")


def skit_receipt(c, t, d, g, tn, foot, cue):
    mascot(c, 280, 900, 140, t, expr="shock" if t > 1.6 else "happy", look=(1, -1))
    px, py, pw = 700, 380, 400
    rrect(c, px - pw / 2, py - 70, pw, 140, 30); fill_out(c, TERM, 7)
    rrect(c, px - pw / 2 + 40, py + 20, pw - 80, 24, 10); fill_out(c, INK, 4)
    length = 120 + 900 * ease_out(seg(t, 0.3, d * 0.6))
    c.save(); c.rectangle(0, py + 30, W, 1095 - py - 30); c.clip()
    c.move_to(px - 150, py + 32); c.line_to(px + 150, py + 32); c.line_to(px + 150, py + 32 + length)
    for k in range(12):
        c.line_to(px + 150 - (k + 0.5) * 25, py + 32 + length + (14 if k % 2 == 0 else 0))
    c.line_to(px - 150, py + 32 + length); c.close_path(); fill_out(c, WHITE, 6)
    rows = g.get("lines", ["PRICE", "RATE MARKUP", "EXTRA FEES"])
    for i, r in enumerate(rows):
        ry = py + 110 + i * 120
        if ry < py + 32 + length - 40:
            money = g.get("money", True)
            col = INK if (i == 0 or not money) else RED
            text(c, r, px - 125, ry, min(40, fit_size(c, r, "Anton", 40, 235)), col, "Anton", align="l")
            text(c, ("+" if i else "") if money else "", px + 125, ry, 44, col, "Anton", align="r")
            c.move_to(px - 125, ry + 30); c.line_to(px + 125, ry + 30); c.set_dash([6, 8]); c.set_line_width(3)
            c.set_source_rgba(*rgb(INK, 0.3)); c.stroke(); c.set_dash([])
    c.restore()
    tn.counter(c)
    for k_ in (range(6) if g.get("money", True) else ()):  # flying banknotes only for money topics
        st_ = 1.4 + k_ * 0.45; dt = t - st_
        if dt < 0:
            continue
        bx = 300 + dt * 260 + k_ * 20; by = 1000 - dt * 420 + math.sin(dt * 5 + k_) * 30
        if by < -100:
            continue
        flap = math.sin(t * 18 + k_) * 0.6
        c.save(); c.translate(bx, by); c.rotate(-0.25 + math.sin(dt * 3) * 0.15)
        for side in (-1, 1):
            c.save(); c.translate(side * 30, -26); c.scale(side, 1); c.rotate(-flap)
            c.move_to(0, 0); c.curve_to(30, -50, 80, -40, 90, -10); c.curve_to(60, -16, 30, 0, 0, 0); fill_out(c, WHITE, 4); c.restore()
        rrect(c, -60, -32, 120, 64, 8); fill_out(c, "#7CD992", 5)
        c.arc(0, 0, 18, 0, 2 * math.pi); outline(c, 4)
        c.restore()
        if k_ == 0:
            cue(st_, "whoosh")
    cue(0.3, "printer")
    sticker(c, g.get("sticker", "CAN COST MORE"), 380, 1140, 76, RED, p=seg(t, d * 0.62, 0.35)); cue(d * 0.62, "boing")
    if g.get("source"):
        sticker(c, g["source"], 270, 560, 36, WHITE, fg=INK, rot=0.04, p=seg(t, 1.0, 0.3))


def skit_nope(c, t, d, g, tn, foot, cue):
    c.save(); c.translate(330, 880); c.rotate(t * 0.8)
    for k_ in range(12):
        a_ = k_ * math.pi / 6
        c.move_to(math.cos(a_) * 200, math.sin(a_) * 200); c.line_to(math.cos(a_ + 0.12) * 380, math.sin(a_ + 0.12) * 380)
        c.line_to(math.cos(a_ - 0.12) * 380, math.sin(a_ - 0.12) * 380); c.close_path(); c.set_source_rgba(*rgb(YEL, 0.35)); c.fill()
    c.restore()
    for k_ in range(10):
        a_ = k_ * 0.63 + t * 1.5; rr = 230 + math.sin(t * 3 + k_) * 30
        toon_text(c, "+", 330 + math.cos(a_) * rr, 860 + math.sin(a_) * rr, 40 + 14 * math.sin(t * 6 + k_), WHITE, INK, sw=6)
    mascot(c, 330, 860, 150, t, expr="smug", pose="nope" if t > d * 0.55 else "idle", cape=True)
    toon_terminal(c, 800, 900, 340, 520, g.get("options", ["LOCAL", "HOME"]), lit=0, dim=1 if t > d * 0.55 else None, title=g.get("title", "PAY IN:"))
    tn.counter(c)
    cx, cy = W / 2, 470
    p = back_out(seg(t, 0.2, 0.5))
    if p > 0:
        c.save(); c.translate(cx, cy); c.scale(p, p); c.rotate(0.02)
        rrect(c, -440 + 10, -150 + 12, 880, 300, 40); c.set_source_rgba(*rgb(INK)); c.fill()
        rrect(c, -440, -150, 880, 300, 40); fill_out(c, WHITE, 7)
        for i, ln in enumerate(g.get("checks", ["LOCAL = OFTEN CHEAPEST", "YOU CAN ALWAYS SAY NO"])):
            yy = -60 + i * 110; q = seg(t, 0.9 + i * 0.9, 0.4)
            c.arc(-360, yy, 38, 0, 2 * math.pi); fill_out(c, GREEN if q > 0 else BTN, 5)
            if q > 0:
                draw_check(c, -358, yy + 2, 44, q, WHITE, 10)
            sz = fit_size(c, ln, "Anton", 58, 660)
            text(c, ln, -300, yy + sz * 0.36, sz, INK, "Anton", align="l", alpha=0.35 + 0.65 * min(1, q * 3))
        c.restore()
    cue(0.2, "whoosh"); cue(0.9, "ding"); cue(1.8, "ding")
    if g.get("source"):
        sticker(c, g["source"], W / 2, 660, 34, YEL, fg=INK, rot=-0.02, p=seg(t, 1.2, 0.3))
    sticker(c, g.get("sticker", "NOPE!"), 330, 1150, 92, PINK, p=seg(t, d * 0.55, 0.35)); cue(d * 0.55, "boing")


def skit_win(c, t, d, g, tn, foot, cue):
    tap = 1.0
    pressed = 0 if t > tap else None
    toon_terminal(c, 760, 760, 400, 600, g.get("options", ["LOCAL", "HOME"]), lit=0 if t < tap else None, pressed=pressed, dim=1, title=g.get("title", "PAY IN:"))
    dancing = t > tap + 0.2
    sq = 0.06 * math.sin(t * 12) if dancing else 0
    mascot(c, 300, 820, 150, t, expr="grin" if dancing else "happy", pose="dance" if dancing else "point", squash=sq)
    if tap <= t < tap + 0.5:
        r = 40 + 200 * seg(t, tap, 0.5)
        c.arc(760, 700, r, 0, 2 * math.pi); c.set_source_rgba(1, 1, 1, 1 - seg(t, tap, 0.5)); c.set_line_width(10); c.stroke()
    tn.counter(c)
    for k_, (fx, fy, col) in enumerate([(220, 420, YEL), (860, 380, PINK), (540, 300, GREEN), (180, 650, AQUA), (900, 620, WHITE)]):
        tn.fireworks(c, tap + 0.6 + k_ * 0.55, t, fx, fy, col)
    cue(tap, "pop"); cue(tap + 0.15, "chaching")
    if g.get("money", True):
        tn.coin_rain(c, tap + 0.2, t)
    tn.confetti(c, tap + 0.1, t)
    sticker(c, g.get("sticker", "CHOOSE LOCAL!"), W / 2, 1120, 100, GREEN, p=seg(t, tap + 0.4, 0.35))
    if g.get("note"):
        sticker(c, g["note"], W / 2, 470, 34, WHITE, fg=INK, rot=0.02, p=seg(t, 2.2, 0.3))
    sticker(c, g.get("save", "SAVE FOR YOUR NEXT TRIP"), W / 2, 1270, 50, YEL, fg=INK, rot=0.03, p=seg(t, d - 2.8, 0.35))
    cue(d - 2.8, "ding")


SKITS = {"skit_hook": skit_hook, "skit_trap": skit_trap, "skit_receipt": skit_receipt, "skit_nope": skit_nope, "skit_win": skit_win}


def grain():
    """Paper fibre texture, made once: faint speckles and fibres over the whole frame."""
    global _GRAIN
    if _GRAIN is None:
        _GRAIN = cairo.ImageSurface(cairo.FORMAT_ARGB32, W, H); gc = cairo.Context(_GRAIN)
        rnd = random.Random(5)
        for _ in range(26000):
            x, y = rnd.random() * W, rnd.random() * H
            gc.rectangle(x, y, 1.6, 1.6); v = rnd.random()
            gc.set_source_rgba(1, 1, 1, 0.10) if v > 0.5 else gc.set_source_rgba(0, 0, 0, 0.05); gc.fill()
        for _ in range(900):
            x, y = rnd.random() * W, rnd.random() * H; a = rnd.random() * math.pi
            gc.move_to(x, y); gc.line_to(x + math.cos(a) * 14, y + math.sin(a) * 14)
            gc.set_source_rgba(0, 0, 0, 0.035); gc.set_line_width(1); gc.stroke()
    return _GRAIN


def render_scene(scene, idx, n, dur, out, footage=None, style="toon"):
    set_style(style)
    g = scene["graphic"]
    tn = Toon(idx)
    foot = Footage(footage, W, H, dur, g.get("footage_start", 0.0)) if footage else None
    frames = int(round(dur * FPS))
    enc = subprocess.Popen(["ffmpeg", "-y", "-v", "error", "-f", "rawvideo", "-pix_fmt", "bgra", "-s", f"{W}x{H}",
                            "-r", str(FPS), "-i", "-", "-c:v", "libx264", "-preset", "veryfast", "-crf", "17",
                            "-pix_fmt", "yuv420p", str(out)], stdin=subprocess.PIPE)
    surf = cairo.ImageSurface(cairo.FORMAT_ARGB32, W, H); c = cairo.Context(surf)
    cues = {}

    def cue(at, name):
        if 0 <= at < dur:
            cues[(round(at, 2), name)] = True
    fn = SKITS[g["type"]]
    for f in range(frames):
        t = f / FPS
        c.save(); tn.bg(c, t + idx * 5)
        fn(c, t, dur, g, tn, foot, cue)
        tn.progress(c, idx + 1, n); tn.title(c, t, scene["on_screen"])
        fade = min(seg(t, 0, 0.12), 1 - seg(t, dur - 0.08, 0.08))
        if fade < 1:
            c.set_source_rgba(1, 1, 1, 1 - fade); c.paint()
        if PAPER:
            c.set_source_surface(grain(), 0, 0); c.paint()
        c.restore(); surf.flush()
        enc.stdin.write(bytes(surf.get_data()))
    enc.stdin.close(); enc.wait()
    if foot:
        foot.close()
    if enc.returncode:
        raise RuntimeError(f"ffmpeg encode failed for scene {idx + 1}")
    return sorted(cues)
