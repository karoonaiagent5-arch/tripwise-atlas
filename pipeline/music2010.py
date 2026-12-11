"""Three original background-music styles in a 2010s pop feel, synthesized from scratch (no samples,
no melodies taken from existing songs), so there is nothing to license.

  tropical   - tropical house: 102 bpm, marimba-like plucks, soft off-beat chords, light four-on-floor
  futurebass - future bass: 150 bpm half-time, wobbling supersaw chord swells, big claps, vocal-like chops
  stompclap  - stomp-clap indie pop: 116 bpm, floor stomps and hand claps, strummed guitar-like plucks,
               whistle-style lead
"""
import numpy as np
from audio_fx import SR, noise, lowpass, _saw, _lp, pluck

# I-V-vi-IV in C major / vi-IV-I-V; frequencies for chord tones (mid register) and roots
PROG = {
    "pop": ([[261.63, 329.63, 392.0], [196.0, 246.94, 293.66], [220.0, 261.63, 329.63], [174.61, 220.0, 261.63]],
            [65.41, 49.0, 55.0, 43.65]),
    "minor": ([[220.0, 261.63, 329.63], [174.61, 220.0, 261.63], [261.63, 329.63, 392.0], [196.0, 246.94, 293.66]],
              [55.0, 43.65, 65.41, 49.0]),
}


class Track:
    def __init__(self, total):
        self.n = int((total + 2) * SR); self.out = np.zeros(self.n); self.total = total

    def add(self, x, at, g=1.0):
        s = int(at * SR)
        if s >= self.n or s < 0:
            return
        e = min(self.n, s + len(x)); self.out[s:e] += x[:e - s] * g

    def finish(self):
        o = self.out[:int(self.total * SR)]
        f = int(1.2 * SR); o[-f:] *= np.linspace(1, 0, f)
        return o / (np.max(np.abs(o)) or 1)


def _t(sec):
    return np.arange(int(sec * SR)) / SR


def kick(depth=110, decay=7):
    t = _t(0.35)
    return np.sin(2 * np.pi * np.cumsum(48 + depth * np.exp(-t * 30)) / SR) * np.exp(-t * decay)


def clap(len_=0.2, decay=20, seed=5):
    x = noise(len_, len_ * 0.6, seed); x = x - lowpass(x, 6)
    env = np.exp(-_t(len_)[:len(x)] * decay)
    for k in (0.0, 0.011, 0.022):  # three quick hits = hand clap
        s = int(k * SR); env[s:s + int(0.004 * SR)] += 0.6
    return x * env


def hat(seed=7, decay=70):
    x = noise(0.05, 0.03, seed); x = x - lowpass(x, 3)
    return x * np.exp(-_t(0.05)[:len(x)] * decay)


def marimba(f, dur=0.35):
    t = _t(dur)
    return (np.sin(2 * np.pi * f * t) + 0.25 * np.sin(2 * np.pi * f * 4 * t) * np.exp(-t * 30)) * np.exp(-t * 9)


def supersaw(f, dur, cutoff=2400, seed=0):
    x = _saw(f, int(dur * SR), (-0.012, -0.005, 0.0, 0.006, 0.013), seed)
    return _lp(_lp(x, cutoff), cutoff * 1.4)


def whistle(f, dur):
    t = _t(dur); vib = 1 + 0.006 * np.sin(2 * np.pi * 5.5 * t) * np.minimum(1, t * 4)
    x = np.sin(2 * np.pi * np.cumsum(f * vib) / SR) + 0.03 * noise(dur, dur, 11)[:len(t)]
    return x * np.minimum(1, t * 25) * np.minimum(1, (dur - t) * 12)


def tropical(total):
    bpm = 102; b = 60 / bpm; tr = Track(total); ch, roots = PROG["pop"]
    K, H, C = kick(90, 9), hat(), clap(0.16, 26)
    melody = [0, 2, 1, 2, 0, 1, 2, 1]  # chord-tone pattern, not a known tune
    for bar in range(int(total / (4 * b)) + 2):
        t0 = bar * 4 * b; c = ch[bar % 4]
        for k in range(4):
            if bar > 0 or k >= 2:
                tr.add(K, t0 + k * b, 0.45)
            tr.add(H, t0 + k * b + b / 2, 0.22)
            if k in (1, 3) and bar > 0:
                tr.add(C, t0 + k * b, 0.3)
            # soft off-beat chord (organ-ish sine stack)
            tt = _t(b * 0.4)
            pad = sum(np.sin(2 * np.pi * f * tt) for f in c) / 3 * np.exp(-tt * 6)
            tr.add(pad, t0 + k * b + b / 2, 0.35)
        # deep round bass on 1 and the "and" of 2
        for pos in (0, 1.5, 2.5):
            tt = _t(b * 0.8); tr.add(np.sin(2 * np.pi * roots[bar % 4] * 2 * tt) * np.exp(-tt * 3), t0 + pos * b, 0.35)
        # marimba hook in 8ths, octave up, from bar 2
        if bar >= 1:
            for i, m in enumerate(melody):
                tr.add(marimba(c[m] * 2), t0 + i * b / 2, 0.42 if i % 2 == 0 else 0.3)
    return tr.finish()


def futurebass(total):
    bpm = 150; b = 60 / bpm; tr = Track(total); ch, roots = PROG["minor"]
    K, C, H = kick(130, 6), clap(0.28, 12, 9), hat(13, 90)
    for bar in range(int(total / (4 * b)) + 2):
        t0 = bar * 4 * b; c = ch[(bar // 2) % 4]  # chord every 2 bars
        drop = bar >= 2
        if drop:
            tr.add(K, t0, 0.5); tr.add(K, t0 + 2.5 * b, 0.4)   # half-time pattern
            tr.add(C, t0 + 2 * b, 0.55)
            for k in range(8):
                tr.add(H, t0 + k * b / 2, 0.16 if k % 2 else 0.1)
        # wobbling supersaw swell: chord held a bar with 1/8 volume LFO (the future-bass "wub")
        dur = 4 * b; tt = _t(dur)
        sw = sum(supersaw(f, dur, 2600 if drop else 1400, int(f)) for f in c + [c[0] * 2]) / 4
        lfo = 0.55 + 0.45 * np.cos(2 * np.pi * tt / (b / 2)) if drop else np.minimum(1, tt / dur * 1.6)
        tr.add(sw * lfo * np.minimum(1, tt * 40), t0, 1.2)
        # sub
        tr.add(np.sin(2 * np.pi * roots[(bar // 2) % 4] * tt) * np.minimum(1, tt * 60), t0, 0.2 if drop else 0.1)
        # vocal-like chops: formant-ish sine pairs on a syncopated rhythm
        if drop:
            for i, pos in enumerate((0.5, 1.25, 1.75, 3.0, 3.5)):
                f = c[(i + bar) % 3] * 2; t2 = _t(0.18)
                v = (np.sin(2 * np.pi * f * t2) + 0.5 * np.sin(2 * np.pi * f * 2.01 * t2)) * np.exp(-t2 * 14)
                tr.add(v, t0 + pos * b, 0.3)
    return tr.finish()


def stompclap(total):
    bpm = 116; b = 60 / bpm; tr = Track(total); ch, roots = PROG["pop"]
    stomp = kick(60, 10) * 0.8 + _lp(noise(0.35, 0.2, 21)[:int(0.35 * SR)], 300) * 0.6
    C = clap(0.22, 16, 17)
    lead = [4, 2, 0, 2, 4, 4, 2, None, 0, 2, 4, 7, 4, 2, 0, None]  # scale steps, 8ths over 2 bars
    scale = [523.25, 587.33, 659.26, 698.46, 783.99, 880.0, 987.77, 1046.5]
    cache = {}
    for bar in range(int(total / (4 * b)) + 2):
        t0 = bar * 4 * b; c = ch[bar % 4]
        for k in range(4):
            if k in (0, 2):
                tr.add(stomp, t0 + k * b, 0.6)
            else:
                tr.add(C, t0 + k * b, 0.5)
        # strummed acoustic-like guitar: down-down-up-up-down-up
        for pos, down in ((0, 1), (1, 1), (1.5, 0), (2.5, 0), (3, 1), (3.5, 0)):
            notes = c + [c[0] * 2] if down else ([c[0] * 2] + c[::-1])
            for j, f in enumerate(notes):
                key = (f, j % 2)
                if key not in cache:
                    cache[key] = pluck(f, 0.9, len(cache))
                tr.add(cache[key], t0 + pos * b + j * 0.01, 0.2 if down else 0.13)
        tr.add(np.sin(2 * np.pi * roots[bar % 4] * 2 * _t(4 * b)) * np.exp(-_t(4 * b) * 0.8), t0, 0.2)
        if bar >= 2:  # whistle hook enters after 2 bars
            for i in range(8):
                step = lead[(bar % 2) * 8 + i]
                if step is not None:
                    tr.add(whistle(scale[step], b / 2 * 0.95), t0 + i * b / 2, 0.22)
    return tr.finish()


STYLES = {"tropical": tropical, "futurebass": futurebass, "stompclap": stompclap}


# ---------- mysterious / curious styles (owner request 2026-12-11) ----------
#   sneaky   - tiptoe pizzicato: staccato plucked strings in a minor key, light snaps, playful-suspicious
#   noir     - detective noir: brushed swing beat, walking bass, vibraphone minor-7 chords
#   suspense - ticking-clock synth: pulsing 16th arpeggio, low drone, clock ticks, rising tension

def pizz(f, dur=0.22):
    t = _t(dur)
    return (np.sin(2 * np.pi * f * t) + 0.35 * np.sin(2 * np.pi * f * 2 * t) + 0.15 * np.sin(2 * np.pi * f * 3 * t)) * np.exp(-t * 18) * np.minimum(1, t * 400)


def vibes(f, dur=1.2):
    t = _t(dur); trem = 0.8 + 0.2 * np.sin(2 * np.pi * 5 * t)
    return (np.sin(2 * np.pi * f * t) + 0.2 * np.sin(2 * np.pi * f * 4 * t) * np.exp(-t * 8)) * np.exp(-t * 2.2) * trem


def sneaky(total):
    bpm = 104; b = 60 / bpm; tr = Track(total)
    # A minor tiptoe line in 8ths (scale steps, original)
    A = [220.0, 246.94, 261.63, 293.66, 329.63, 349.23, 392.0, 415.3, 440.0]
    line = [0, None, 2, None, 4, 3, 2, None, 0, None, 2, None, 7, 6, 4, None]
    bass = [110.0, 110.0, 87.31, 82.41]
    snap = clap(0.08, 60, 31)
    for bar in range(int(total / (4 * b)) + 2):
        t0 = bar * 4 * b
        for k in range(4):
            tr.add(pizz(bass[bar % 4] if k % 2 == 0 else bass[bar % 4] * 1.5, 0.3), t0 + k * b, 0.55)
            if k in (1, 3):
                tr.add(snap, t0 + k * b, 0.35)
        if bar >= 1:
            for i in range(8):
                st = line[(bar % 2) * 8 + i]
                if st is not None:
                    tr.add(pizz(A[st] * 2), t0 + i * b / 2, 0.45)
        if bar % 2 == 1:  # little "uh-oh" bassoon-ish slide down
            t2 = _t(b); f = np.linspace(196, 146.8, len(t2))
            tr.add(np.sign(np.sin(2 * np.pi * np.cumsum(f) / SR)) * 0.25 * np.exp(-t2 * 2) * np.minimum(1, t2 * 30), t0 + 3 * b, 0.25)
    return tr.finish()


def noir(total):
    bpm = 92; b = 60 / bpm; tr = Track(total)
    chords = [[220.0, 261.63, 329.63, 392.0], [146.83, 174.61, 220.0, 261.63], [164.81, 207.65, 246.94, 293.66], [220.0, 261.63, 329.63, 392.0]]
    walk = [[55.0, 65.41, 73.42, 77.78], [73.42, 87.31, 98.0, 103.83], [82.41, 98.0, 103.83, 92.5], [55.0, 61.74, 65.41, 51.91]]
    brush = noise(0.25, 0.2, 41); brush = brush - lowpass(brush, 10); brush *= np.exp(-_t(0.25)[:len(brush)] * 9)
    K = kick(40, 12)
    for bar in range(int(total / (4 * b)) + 2):
        t0 = bar * 4 * b; ci = bar % 4
        for k in range(4):
            tr.add(brush, t0 + k * b, 0.2)
            tr.add(brush, t0 + k * b + b * 0.66, 0.1)  # swing
            if k in (0, 2):
                tr.add(K, t0 + k * b, 0.35)
            t2 = _t(b * 0.9)
            tr.add(np.sin(2 * np.pi * walk[ci][k] * 2 * t2) * np.exp(-t2 * 3) * np.minimum(1, t2 * 200), t0 + k * b, 0.55)
        tr.add(sum(vibes(f * 2) for f in chords[ci]) / 4, t0, 0.8)
        if bar % 2 == 1:
            tr.add(sum(vibes(f * 2, 0.6) for f in chords[ci][1:]) / 3, t0 + 2.66 * b, 0.55)
    return tr.finish()


def suspense(total):
    bpm = 120; b = 60 / bpm; tr = Track(total)
    roots = [110.0, 110.0, 87.31, 98.0]
    arps = [[220.0, 261.63, 329.63, 261.63], [220.0, 261.63, 311.13, 261.63], [174.61, 220.0, 261.63, 220.0], [196.0, 246.94, 293.66, 246.94]]
    tick = noise(0.015, 0.01, 51); tick = tick - lowpass(tick, 2); tick *= np.exp(-_t(0.015)[:len(tick)] * 300)
    tock = pizz(1760, 0.05)
    K = kick(80, 8)
    for bar in range(int(total / (4 * b)) + 2):
        t0 = bar * 4 * b; ci = bar % 4
        dur = 4 * b; t2 = _t(dur)
        drone = _lp(_saw(roots[ci] / 2, len(t2), (-0.004, 0.004), bar), 400) * np.minimum(1, t2 * 3)
        tr.add(drone, t0, 0.45)
        for k in range(4):
            tr.add(tick if k % 2 == 0 else tock, t0 + k * b, 0.5 if k % 2 == 0 else 0.25)
            if bar >= 2:
                tr.add(K, t0 + k * b, 0.35)
        if bar >= 1:
            for i in range(16):
                f = arps[ci][i % 4] * 2; t3 = _t(b / 4 * 0.9)
                x = _lp(_saw(f, len(t3), (0.0,), i), 1800) * np.exp(-t3 * 14)
                tr.add(x, t0 + i * b / 4, 0.25 + 0.1 * (bar >= 2))
        if bar % 4 == 3:  # rising whoosh into the next phrase
            n = noise(4 * b, 4 * b, 61 + bar); n = n - lowpass(n, 20)
            tr.add(n * np.linspace(0, 1, len(n)) ** 2, t0, 0.15)
    return tr.finish()


STYLES.update({"sneaky": sneaky, "noir": noir, "suspense": suspense})


# ---------- sneaky variations (owner request 2026-12-11) ----------
#   sneaky_glock - brighter and a little faster: pizzicato bass plus a glockenspiel tiptoe melody
#   sneaky_clar  - woodwind: clarinet-like lead over pizzicato bass with light brushed drums
#   sneaky_lofi  - lo-fi hip-hop beat under the pizzicato line, warm and laid-back

SNEAK_A = [220.0, 246.94, 261.63, 293.66, 329.63, 349.23, 392.0, 415.3, 440.0]
SNEAK_LINE = [0, None, 2, None, 4, 3, 2, None, 0, None, 2, None, 7, 6, 4, None]
SNEAK_BASS = [110.0, 110.0, 87.31, 82.41]


def glock(f, dur=0.6):
    t = _t(dur)
    return (np.sin(2 * np.pi * f * t) + 0.3 * np.sin(2 * np.pi * f * 2.76 * t) * np.exp(-t * 20)) * np.exp(-t * 5)


def clarinet(f, dur):
    t = _t(dur); vib = 1 + 0.004 * np.sin(2 * np.pi * 5 * t) * np.minimum(1, t * 3)
    ph = 2 * np.pi * np.cumsum(f * vib) / SR
    x = np.sin(ph) + 0.45 * np.sin(3 * ph) + 0.2 * np.sin(5 * ph) + 0.08 * np.sin(7 * ph)  # odd harmonics
    return _lp(x, 3000) * np.minimum(1, t * 30) * np.minimum(1, (dur - t) * 25)


def _sneak_bed(tr, b, bars, bass_g=0.55, snap_g=0.35):
    snap = clap(0.08, 60, 31)
    for bar in range(bars):
        t0 = bar * 4 * b
        for k in range(4):
            tr.add(pizz(SNEAK_BASS[bar % 4] if k % 2 == 0 else SNEAK_BASS[bar % 4] * 1.5, 0.3), t0 + k * b, bass_g)
            if k in (1, 3) and snap_g:
                tr.add(snap, t0 + k * b, snap_g)


def sneaky_glock(total):
    bpm = 112; b = 60 / bpm; tr = Track(total); bars = int(total / (4 * b)) + 2
    _sneak_bed(tr, b, bars, 0.5, 0.3)
    H = hat(71, 90)
    for bar in range(bars):
        t0 = bar * 4 * b
        for i in range(8):
            tr.add(H, t0 + i * b / 2, 0.1 if i % 2 else 0.05)
            st = SNEAK_LINE[(bar % 2) * 8 + i]
            if st is not None and bar >= 1:
                tr.add(glock(SNEAK_A[st] * 4), t0 + i * b / 2, 0.35)
                tr.add(pizz(SNEAK_A[st] * 2), t0 + i * b / 2, 0.25)
    return tr.finish()


def sneaky_clar(total):
    bpm = 100; b = 60 / bpm; tr = Track(total); bars = int(total / (4 * b)) + 2
    _sneak_bed(tr, b, bars, 0.55, 0.0)
    brush = noise(0.2, 0.15, 81); brush = brush - lowpass(brush, 10); brush *= np.exp(-_t(0.2)[:len(brush)] * 12)
    K = kick(45, 12)
    for bar in range(bars):
        t0 = bar * 4 * b
        for k in range(4):
            tr.add(brush, t0 + k * b + b / 2, 0.18)
            if k == 0:
                tr.add(K, t0, 0.3)
        if bar >= 1:
            for i in range(8):
                st = SNEAK_LINE[(bar % 2) * 8 + i]
                if st is not None:
                    nxt = SNEAK_LINE[(bar % 2) * 8 + i + 1] if i < 7 else 0
                    dur = b / 2 * (1.9 if nxt is None else 0.85)  # hold over rests, staccato otherwise
                    tr.add(clarinet(SNEAK_A[st], dur), t0 + i * b / 2, 0.3)
    return tr.finish()


def sneaky_lofi(total):
    bpm = 88; b = 60 / bpm; tr = Track(total); bars = int(total / (4 * b)) + 2
    _sneak_bed(tr, b, bars, 0.5, 0.0)
    K = kick(70, 9); S = clap(0.2, 18, 91); H = hat(93, 60)
    crackle = noise(total + 2, total + 2, 99); crackle = (np.abs(crackle) > 2.6) * crackle * 0.3
    tr.add(crackle, 0, 0.15)
    for bar in range(bars):
        t0 = bar * 4 * b
        for pos in (0, 1.75, 2.5):
            tr.add(K, t0 + pos * b, 0.5)
        for pos in (1, 3):
            tr.add(S, t0 + pos * b + 0.02, 0.45)  # laid-back snare
        for i in range(8):
            tr.add(H, t0 + i * b / 2 + (0.03 if i % 2 else 0), 0.14 if i % 2 else 0.09)  # swung hats
            st = SNEAK_LINE[(bar % 2) * 8 + i]
            if st is not None and bar >= 1:
                tr.add(_lp(pizz(SNEAK_A[st] * 2, 0.3), 2500), t0 + i * b / 2 + (0.03 if i % 2 else 0), 0.45)
    return tr.finish()


STYLES.update({"sneaky_glock": sneaky_glock, "sneaky_clar": sneaky_clar, "sneaky_lofi": sneaky_lofi})
