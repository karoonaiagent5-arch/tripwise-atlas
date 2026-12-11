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


def build(total, cues, path, music=True):
    """cues: list of (time_s, name). Writes the bed (music + effects) as stereo WAV."""
    mix = music_bed(total) * 0.55 if music else np.zeros(int(total * SR))
    for at, name in cues:
        x = sfx(name); s = int(at * SR)
        if s >= len(mix):
            continue
        e = min(len(mix), s + len(x)); mix[s:e] += x[:e - s] * 0.8
    peak = np.max(np.abs(mix)) or 1
    mix = mix / peak * 0.7
    sf.write(path, np.stack([mix, mix], axis=1), SR)
