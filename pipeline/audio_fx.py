"""Original sound effects and a light ukulele-style music bed, synthesised in code.

Nothing is sampled or downloaded, so there is no licence to track. Output: 48 kHz stereo WAV.
"""
import math
import numpy as np
import soundfile as sf

SR = 48000


def _env(n, a=0.005, r=0.2):
    t = np.arange(n) / SR
    return np.minimum(1, t / max(a, 1e-4)) * np.exp(-t / r)


def tone(f, dur, a=0.005, r=0.2, kind="sine"):
    n = int(dur * SR); t = np.arange(n) / SR
    ph = 2 * np.pi * (np.cumsum(f) / SR if hasattr(f, "__len__") else f * t)
    w = np.sin(ph) if kind == "sine" else np.sign(np.sin(ph)) * 0.6
    return w * _env(n, a, r)


def noise(dur, r=0.2, seed=1):
    n = int(dur * SR)
    return np.random.default_rng(seed).uniform(-1, 1, n) * _env(n, 0.01, r)


def lowpass(x, k):
    return np.convolve(x, np.ones(k) / k, mode="same")


def sfx(name):
    if name == "pop":
        n = int(0.12 * SR); f = np.linspace(900, 300, n)
        return tone(f, 0.12, 0.002, 0.04) * 0.9
    if name == "whoosh":
        x = noise(0.45, 0.25, 3); x = x - lowpass(x, 40)
        return lowpass(x, 6) * np.hanning(len(x)) * 0.8
    if name == "ding":
        return (tone(1318.5, 0.7, 0.002, 0.25) + 0.5 * tone(2637, 0.7, 0.002, 0.12)) * 0.45
    if name == "buzz":
        n = int(0.4 * SR); return tone(np.full(n, 110.0), 0.4, 0.005, 0.3, "square") * 0.35
    if name == "boing":
        n = int(0.5 * SR); t = np.arange(n) / SR; f = 220 + 160 * np.sin(2 * np.pi * 9 * t) * np.exp(-t * 4)
        return tone(f, 0.5, 0.003, 0.25) * 0.6
    if name == "record_scratch":
        n = int(0.35 * SR); t = np.arange(n) / SR
        x = noise(0.35, 0.3, 5) * (0.6 + 0.4 * np.sin(2 * np.pi * 18 * t)); return lowpass(x, 3) * 0.6
    if name == "printer":
        out = np.zeros(int(2.2 * SR))
        for k in range(26):
            s = int(k * 0.08 * SR); c = noise(0.03, 0.01, 10 + k) * 0.4
            out[s:s + len(c)] += c
        return out
    if name == "chaching":
        a = sfx("ding"); b = np.concatenate([np.zeros(int(0.12 * SR)), tone(1760, 0.8, 0.002, 0.3) * 0.4])
        m = np.zeros(max(len(a), len(b))); m[:len(a)] += a; m[:len(b)] += b
        m[:int(0.1 * SR)] += noise(0.1, 0.05, 8)[:int(0.1 * SR)] * 0.5
        return m
    return np.zeros(1)


def pluck(f, dur, seed):
    """Karplus-Strong plucked string."""
    n = int(dur * SR); p = int(SR / f)
    buf = np.random.default_rng(seed).uniform(-1, 1, p)
    out = np.zeros(n)
    for i in range(n):
        out[i] = buf[i % p]
        buf[i % p] = 0.5 * (buf[i % p] + buf[(i + 1) % p]) * 0.996
    return out


def music_bed(total, bpm=104):
    """Bright I-V-vi-IV ukulele strum with a soft shaker."""
    beat = 60 / bpm
    chords = [[261.6, 329.6, 392.0, 523.3], [196.0, 246.9, 293.7, 392.0], [220.0, 261.6, 329.6, 440.0], [174.6, 220.0, 261.6, 349.2]]
    cache = {}
    out = np.zeros(int((total + 2) * SR))
    pattern = [0, 1, 1.5, 2.5, 3, 3.5]   # strum positions in beats within a bar
    bar, t, seed = 0, 0.0, 0
    while t < total:
        ch = chords[bar % 4]
        for pos in pattern:
            st = t + pos * beat
            if st >= total:
                break
            down = pos in (0, 1, 3)
            for k, f in enumerate(ch if down else ch[::-1]):
                key = (f, seed % 3)
                if key not in cache:
                    cache[key] = pluck(f, 1.2, seed); seed += 1
                s = int((st + k * 0.012) * SR); x = cache[key] * (0.22 if down else 0.14)
                e = min(len(out), s + len(x)); out[s:e] += x[:e - s]
            sh = noise(0.06, 0.02, int(st * 100)) * 0.05
            sh = sh - lowpass(sh, 8); s = int(st * SR); out[s:s + len(sh)] += sh[:max(0, len(out) - s)]
        t += 4 * beat; bar += 1
    out = out[:int(total * SR)]
    fade = int(1.5 * SR); out[-fade:] *= np.linspace(1, 0, fade)
    return out


def _saw(f, n, detune=(0.0,), phase_seed=0):
    t = np.arange(n) / SR; rng = np.random.default_rng(phase_seed); out = np.zeros(n)
    for d in detune:
        ff = f * (1 + d); ph = rng.random()
        out += 2 * ((t * ff + ph) % 1.0) - 1
    return out / len(detune)


def _lp(x, cutoff):
    """One-pole low-pass (cutoff Hz), vectorised enough for short notes."""
    a = np.exp(-2 * np.pi * cutoff / SR); y = np.empty_like(x); acc = 0.0
    for i in range(len(x)):
        acc = (1 - a) * x[i] + a * acc; y[i] = acc
    return y


def music_bed_modern(total, bpm=122):
    """Original upbeat future-pop loop: punchy kick, clap, off-beat hats, sub bass, side-chained
    supersaw chord stabs and a bright pluck arpeggio. vi-IV-I-V in A minor / C major. Synthesized here,
    no samples, so there is no licence to clear."""
    beat = 60 / bpm; n = int((total + 2) * SR); out = np.zeros(n)
    def add(x, at, g=1.0):
        s = int(at * SR)
        if s >= n: return
        e = min(n, s + len(x)); out[s:e] += x[:e - s] * g
    # drums
    kn = int(0.35 * SR); kt = np.arange(kn) / SR
    kick = np.sin(2 * np.pi * np.cumsum(50 + 110 * np.exp(-kt * 28)) / SR) * np.exp(-kt * 7)
    kick[:int(0.004 * SR)] += noise(0.004, 0.002, 3)[:int(0.004 * SR)] * 0.6
    clap = noise(0.18, 0.12, 5); clap = clap - lowpass(clap, 6); clap *= np.exp(-np.arange(len(clap)) / SR * 22)
    hat = noise(0.05, 0.03, 7); hat = hat - lowpass(hat, 3); hat *= np.exp(-np.arange(len(hat)) / SR * 70)
    # harmony: Am F C G
    roots = [110.0, 87.31, 130.81, 98.0]
    triads = [[440.0, 523.25, 659.26], [349.23, 440.0, 523.25], [392.0, 523.25, 659.26], [392.0, 493.88, 587.33]]
    stab_cache, sub_cache, pl_cache = {}, {}, {}
    bars = int(np.ceil(total / (4 * beat))) + 1
    duck = np.ones(n)
    for b in range(bars):
        t0 = b * 4 * beat; ci = b % 4
        intro = b == 0
        for k in range(4):
            at = t0 + k * beat
            if not intro or k >= 2:
                add(kick, at, 0.5)
                s = int(at * SR); dl = int(0.22 * SR)
                if s < n: duck[s:min(n, s + dl)] = np.minimum(duck[s:min(n, s + dl)], np.linspace(0.35, 1, dl)[:max(0, min(n, s + dl) - s)])
            if k in (1, 3) and not intro: add(clap, at, 0.5)
            add(hat, at + beat / 2, 0.3)
            if b % 2 == 1: add(hat, at + beat * 0.75, 0.14)
        # sub bass on the off-beats (pop "pumping" feel)
        if ci not in sub_cache:
            sn = int(beat * 0.45 * SR); st = np.arange(sn) / SR
            sub_cache[ci] = np.sin(2 * np.pi * roots[ci] * st) * np.minimum(1, st * 200) * np.exp(-st * 3)
        for k in range(4):
            add(sub_cache[ci], t0 + k * beat + beat / 2, 0.22)
        # chord stabs (rhythm: 1, 1.75, 2.5, 3.5)
        if ci not in stab_cache:
            sn = int(beat * 0.55 * SR); st = np.arange(sn) / SR
            ch = sum(_saw(f, sn, (-0.006, 0.0, 0.007), int(f)) for f in triads[ci]) / 3
            stab_cache[ci] = _lp(_lp(ch, 2200), 3200) * np.minimum(1, st * 300) * np.exp(-st * 6)
        for pos in (0, 0.75, 1.5, 2.5, 3.25):
            add(stab_cache[ci], t0 + pos * beat, 1.0 if not intro else 0.7)
        # pluck arpeggio, 16ths, from bar 2
        if b >= 1:
            notes = triads[ci] + [triads[ci][0] * 2]
            for i in range(16):
                f = notes[[0, 1, 2, 3, 2, 1, 2, 3][i % 8]]
                if f not in pl_cache:
                    pn = int(0.16 * SR); pt = np.arange(pn) / SR
                    pl_cache[f] = (np.sin(2 * np.pi * f * 2 * pt) + 0.4 * np.sin(2 * np.pi * f * 4 * pt)) * np.exp(-pt * 26)
                add(pl_cache[f], t0 + i * beat / 4, 0.3)
    # side-chain the musical parts (not the kick itself) by re-adding the kick unducked
    kick_only = np.zeros(n)
    for b in range(bars):
        for k in range(4):
            if b != 0 or k >= 2:
                s = int((b * 4 * beat + k * beat) * SR)
                if s < n: e = min(n, s + len(kick)); kick_only[s:e] += kick[:e - s] * 0.5
    out = (out - kick_only) * duck + kick_only
    out = out[:int(total * SR)]
    fade = int(1.5 * SR); out[-fade:] *= np.linspace(1, 0, fade)
    return out / (np.max(np.abs(out)) or 1)


STYLE_NAMES = ("tropical", "futurebass", "stompclap", "sneaky", "noir", "suspense", "sneaky_glock", "sneaky_clar", "sneaky_lofi")


def build(total, cues, path, music=True):
    """cues: list of (time_s, name). Writes the bed (music + effects) as stereo WAV."""
    if music == "ukulele":
        mix = music_bed(total) * 0.55
    elif music in STYLE_NAMES:
        import music2010
        mix = music2010.STYLES[music](total) * 0.55
    elif music == "modern":
        mix = music_bed_modern(total) * 0.55
    elif music:  # default: "sneaky", chosen by the owner on 2026-12-11
        import music2010
        mix = music2010.sneaky(total) * 0.55
    else:
        mix = np.zeros(int(total * SR))
    for at, name in cues:
        x = sfx(name); s = int(at * SR)
        if s >= len(mix):
            continue
        e = min(len(mix), s + len(x)); mix[s:e] += x[:e - s] * 0.8
    peak = np.max(np.abs(mix)) or 1
    mix = mix / peak * 0.7
    sf.write(path, np.stack([mix, mix], axis=1), SR)
