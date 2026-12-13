#!/usr/bin/env python3
"""Tripwise Atlas render pipeline: job JSON -> 1080x1920 H.264/AAC MP4 + QC + rights record.

Deterministic, no AI calls. Stages: narration (Kokoro TTS), footage (Pixabay API),
scene clips, subtitles (ASS), end card, mix and loudness, QC.

Usage: python pipeline/render.py jobs/TWA-....json --out out/
Env:   PIXABAY_API_KEY (optional locally; required in CI)
"""
import urllib.error
import sys as _s, os as _o
_s.path.insert(0, _o.path.dirname(_o.path.abspath(__file__)))
import argparse, datetime, hashlib, json, os, re, shutil, subprocess, sys, urllib.parse, urllib.request
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
FONTS = ROOT / "assets" / "fonts"
LOGO = ROOT / "brand" / "logo_1024_transparent.png"
W, H, FPS, SR = 1080, 1920, 30, 48000
BRAND = json.loads((ROOT / "brand" / "brand.json").read_text())
NAVY, TEAL, GOLD, SAND = (BRAND["colors"][k] for k in ("primary", "secondary", "accent", "text"))
HEAD_FONT, SUB_FONT = BRAND["fonts"]["heading"], BRAND["fonts"]["subtitle"]
LOGO = ROOT / BRAND["logo"]
# extra deliverables besides the 9:16 master: ratio -> (width, height)
EXPORTS = {"9:16": (1080, 1920), "16:9": (1920, 1080), "4:5": (1080, 1350), "1:1": (1080, 1080)}
GAP = 0.18          # silence between scenes (s)
END_CARD = 2.2      # end card length (s)


def run(cmd, **kw):
    print("+", " ".join(str(c) for c in cmd)[:300], flush=True)
    return subprocess.run([str(c) for c in cmd], check=True, **kw)


def probe_duration(path):
    out = subprocess.run(["ffprobe", "-v", "error", "-show_entries", "format=duration", "-of", "csv=p=0", str(path)],
                         capture_output=True, text=True, check=True).stdout.strip()
    return float(out)


# ---------- narration ----------
def tts_scene(text, voice, wav, log, speed=1.0):
    """Kokoro (Apache-2.0). Fallback: espeak-ng. Last resort (local only): silent placeholder."""
    try:
        from kokoro import KPipeline  # type: ignore
        import numpy as np, soundfile as sf  # type: ignore
        global _KP
        if "_KP" not in globals():
            _KP = KPipeline(lang_code=voice[0])
        parts = [a for _, _, a in _KP(text, voice=voice, speed=speed)]
        audio = np.concatenate([p.numpy() if hasattr(p, "numpy") else p for p in parts])
        sf.write(wav, audio, 24000)
        log["tts_engine"] = "kokoro-82m:" + voice
        return
    except Exception as e:  # noqa
        log.setdefault("warnings", []).append(f"kokoro unavailable: {e.__class__.__name__}: {e}"[:200])
    if shutil.which("espeak-ng"):
        run(["espeak-ng", "-v", "en-us", "-s", "165", "-w", wav, text])
        log["tts_engine"] = "espeak-ng (fallback)"
        return
    secs = max(1.5, len(text.split()) / 2.6)
    run(["ffmpeg", "-y", "-v", "error", "-f", "lavfi", "-i", f"anullsrc=r=24000:cl=mono", "-t", f"{secs:.2f}", wav])
    log["tts_engine"] = "PLACEHOLDER_SILENCE"


# ---------- footage ----------
BANNED_TAGS = {"text", "text overlay", "typography", "disease", "dementia", "alzheimer's disease", "depression",
               "anxiety", "mental health", "programming", "source code", "coding", "terminal", "error", "death",
               "funeral", "war", "weapon", "blood", "accident", "protest", "politics", "religion", "nude", "bikini",
               "logo", "brand", "advertisement", "animation", "cartoon", "3d", "render", "abstract"}


def _relevance(query, tags):
    words = {w for w in re.findall(r"[a-z]+", query.lower()) if len(w) > 2}
    tagset = {t.strip().lower() for t in tags.split(",")}
    tagwords = set(re.findall(r"[a-z]+", " ".join(tagset)))
    if tagset & BANNED_TAGS:
        return -1
    return sum(1 for w in words if w in tagwords or w.rstrip("s") in tagwords)


def pixabay_pick(queries, need_s, used, cache, log):
    """Search each query in order; keep only hits whose tags share words with the query
    and carry no banned tag. Pinned 'pixabay:ID' entries are fetched by id."""
    key = os.environ.get("PIXABAY_API_KEY")
    if not key:
        log.setdefault("warnings", []).append("PIXABAY_API_KEY not set: using brand colour background")
        return None, None
    if isinstance(queries, str):
        queries = [queries]
    best, considered = None, []
    for query in queries:
        params = {"key": key, "safesearch": "true", "per_page": 50, "video_type": "film", "order": "popular"}
        pinned = query.startswith("pixabay:")
        if pinned:
            params["id"] = query.split(":", 1)[1]
        else:
            params["q"] = query
        url = "https://pixabay.com/api/videos/?" + urllib.parse.urlencode(params)
        req = urllib.request.Request(url, headers={"User-Agent": "Mozilla/5.0 (X11; Linux x86_64) tripwise-atlas-render/1.0",
                                                   "Accept": "application/json"})
        try:
            with urllib.request.urlopen(req, timeout=30) as r:
                data = json.load(r)
        except urllib.error.HTTPError as e:
            body = e.read(300).decode("utf-8", "replace")
            print(f"Pixabay API HTTP {e.code}: {body}", file=sys.stderr)
            raise
        for hit in data.get("hits", []):
            rel = 99 if pinned else _relevance(query, hit.get("tags", ""))
            considered.append({"id": hit["id"], "query": query, "rel": rel, "tags": hit.get("tags", "")[:120]})
            if hit["id"] in used or rel < 1 or hit.get("duration", 0) < min(need_s, 6):
                continue
            for size in ("large", "medium"):
                v = hit["videos"].get(size) or {}
                if v.get("url") and v.get("height", 0) >= 720:
                    score = rel * 4 + (v["height"] >= 1080) + (v["height"] > v["width"]) * 3 + min(hit.get("duration", 0), 30) / 30
                    if not best or score > best[0]:
                        best = (score, hit, v, query)
                    break
        if best:
            break
    log.setdefault("footage_candidates", []).append(considered[:15])
    if not best:
        log.setdefault("warnings", []).append(f"no relevant Pixabay result for {queries}")
        return None, None
    _, hit, v, query = best
    used.add(hit["id"])
    dest = cache / f"pixabay_{hit['id']}.mp4"
    if not dest.exists():
        req = urllib.request.Request(v["url"], headers={"User-Agent": "tripwise-atlas-render/1.0"})
        with urllib.request.urlopen(req, timeout=120) as r, open(dest, "wb") as f:
            shutil.copyfileobj(r, f)
    rights = {
        "asset_id": f"pixabay-{hit['id']}", "source": "Pixabay", "source_url": hit.get("pageURL"),
        "creator": hit.get("user"), "license": "Pixabay Content License",
        "license_url": "https://pixabay.com/service/license-summary/", "commercial_ok": True,
        "attribution_required": False, "downloaded_on": datetime.date.today().isoformat(),
        "tags": hit.get("tags"), "query": query, "resolution": f"{v.get('width')}x{v.get('height')}",
        "restrictions": "No standalone redistribution; no commercial use of recognisable trademarks; check recognisable people",
    }
    return dest, rights


def scene_clip(src, color, dur, out):
    vf = (f"scale={W}:{H}:force_original_aspect_ratio=increase,crop={W}:{H},setsar=1,fps={FPS},"
          f"eq=brightness=-0.05:saturation=1.05,"
          f"drawbox=x=0:y={H-760}:w={W}:h=760:color=black@0.35:t=fill")
    if src:
        run(["ffmpeg", "-y", "-v", "error", "-stream_loop", "-1", "-i", src, "-t", f"{dur:.3f}", "-an",
             "-vf", vf, "-c:v", "libx264", "-preset", "veryfast", "-crf", "18", "-pix_fmt", "yuv420p", out])
    else:
        run(["ffmpeg", "-y", "-v", "error", "-f", "lavfi", "-i", f"color=c={color}:s={W}x{H}:r={FPS}", "-t", f"{dur:.3f}",
             "-vf", "noise=alls=6:allf=t", "-c:v", "libx264", "-preset", "veryfast", "-crf", "18", "-pix_fmt", "yuv420p", out])


SNEAKY_SET = ["sneaky", "tropical", "sneaky_glock", "futurebass", "sneaky_clar", "sneaky_lofi"]  # owner 2026-12-11/12: 4 sneaky + tropical + futurebass


THEMES = ("pop", "paper", "vintage")  # owner 2026-12-12: rotate A (pop), B (paper), E (colour vintage)


def pick_theme(video_id):
    """Rotate the approved looks clip to clip; the order shifts every day."""
    import re, zlib
    m = re.match(r"TWA-(\d{8})-(\d+)$", video_id)
    if m:
        from datetime import date
        d = date(int(m[1][:4]), int(m[1][4:6]), int(m[1][6:]))
        return THEMES[(d.toordinal() + int(m[2])) % len(THEMES)]
    return THEMES[zlib.crc32(video_id.encode()) % len(THEMES)]


def pick_music(video_id):
    """Rotate the four sneaky versions so the 3 clips of a day differ and the set shifts day to day."""
    import re, zlib
    m = re.match(r"TWA-(\d{8})-(\d+)$", video_id)
    if m:
        from datetime import date
        d = date(int(m[1][:4]), int(m[1][4:6]), int(m[1][6:]))
        return SNEAKY_SET[(d.toordinal() * 3 + int(m[2]) - 1) % len(SNEAKY_SET)]
    return SNEAKY_SET[zlib.crc32(video_id.encode()) % len(SNEAKY_SET)]


def end_card(out, dur):
    from PIL import Image, ImageDraw, ImageFont
    img = Image.new("RGB", (W, H), NAVY)
    logo = Image.open(LOGO).convert("RGBA").resize((620, 620), Image.LANCZOS)
    img.paste(logo, ((W - 620) // 2, 520), logo)
    d = ImageDraw.Draw(img)
    f = ImageFont.truetype(str(FONTS / "DMSerifDisplay-Regular.ttf"), 72)
    t = BRAND["tagline"]
    tw = d.textlength(t, font=f)
    d.text(((W - tw) / 2, 1200), t, font=f, fill=GOLD)
    png = Path(out).with_suffix(".png")
    img.save(png)
    run(["ffmpeg", "-y", "-v", "error", "-loop", "1", "-i", png, "-t", f"{dur:.3f}", "-r", str(FPS),
         "-vf", "fade=t=in:st=0:d=0.35", "-c:v", "libx264", "-preset", "veryfast", "-crf", "18", "-pix_fmt", "yuv420p", out])


# ---------- subtitles ----------
def ass_color(hexc, alpha=0):
    r, g, b = hexc[1:3], hexc[3:5], hexc[5:7]
    return f"&H{alpha:02X}{b}{g}{r}".upper()


def ts(t):
    h, m = int(t // 3600), int(t % 3600 // 60)
    return f"{h}:{m:02d}:{t % 60:05.2f}"


def build_ass(scenes, path, toon_style=False, size=(W, H)):
    """English-only subtitles, brand box style (owner rule 2026-12-13). Size-aware for every export ratio."""
    w, h = size
    k = min(w, h) / 1080                                   # font scale
    portrait = h > w
    fs = round((64 if portrait else 50) * k)
    margin_v = round(h * (0.24 if h >= w * 1.5 else 0.08 if portrait else 0.025))  # 9:16 clears platform UI; 16:9 sits under source stickers
    head = f"""[Script Info]
ScriptType: v4.00+
PlayResX: {w}
PlayResY: {h}
WrapStyle: 0
ScaledBorderAndShadow: yes

[V4+ Styles]
Format: Name, Fontname, Fontsize, PrimaryColour, SecondaryColour, OutlineColour, BackColour, Bold, Italic, Underline, StrikeOut, ScaleX, ScaleY, Spacing, Angle, BorderStyle, Outline, Shadow, Alignment, MarginL, MarginR, MarginV, Encoding
Style: Sub,{SUB_FONT},{fs},{ass_color(SAND)},{ass_color(GOLD)},{ass_color(NAVY, 0x10)},{ass_color(NAVY, 0x10)},-1,0,0,0,100,100,0.5,0,3,{round(16 * k)},0,2,{round(w * 0.08)},{round(w * 0.08)},{margin_v},1
Style: Head,{HEAD_FONT},{round(88 * k)},{ass_color(SAND)},{ass_color(SAND)},{ass_color(NAVY)},{ass_color(NAVY)},0,0,0,0,100,100,0,0,3,{round(22 * k)},0,8,80,80,{round(h * 0.15)},1

[Events]
Format: Layer, Start, End, Style, Name, MarginL, MarginR, MarginV, Effect, Text
"""
    ev = []
    for s in scenes:
        st, en = s["start"], s["start"] + s["dur"]
        if not s.get("graphic"):
            ev.append(f"Dialogue: 1,{ts(st)},{ts(en)},Head,,0,0,0,,{{\\fad(150,100)}}{s['on_screen']}")
        words = s["narration"].replace("A T M", "ATM").replace("E U ", "EU ").split()
        chunks, cur = [], []
        for w_ in words:
            cur.append(w_)
            if len(cur) >= 4 or re.search(r"[.,:?!]$", w_):
                chunks.append(" ".join(cur)); cur = []
        if cur:
            chunks.append(" ".join(cur))
        total = sum(len(c) for c in chunks) or 1
        t = st + 0.05
        span = s["speech"] - 0.1
        for c in chunks:
            d = span * len(c) / total
            ev.append(f"Dialogue: 0,{ts(t)},{ts(min(t + d, en))},Sub,,0,0,0,,{{\\fad(60,40)}}{c}")
            t += d
    Path(path).write_text(head + "\n".join(ev) + "\n", encoding="utf-8")


def finish_ratio(clean, ass, out, size, logo_until):
    """Clean 9:16 master -> one platform size: blurred fill, centred frame, box subtitles, logo top-right."""
    w, h = size
    lw = round(w * (0.12 if h >= w else 0.08))
    m = round(min(w, h) * 0.04)
    if (w, h) == (W, H):
        base = "[0:v]null[f]"
    else:
        base = (f"[0:v]split[a][b];[a]scale={w}:{h}:force_original_aspect_ratio=increase,crop={w}:{h},boxblur=28:2,eq=brightness=-0.06[bg];"
                f"[b]scale=-2:{h}[fg];[bg][fg]overlay=(W-w)/2:0[f]")
    fc = (f"{base};[f]ass={ass}:fontsdir={FONTS}[s];[1:v]scale={lw}:-1[l];"
          f"[s][l]overlay=W-w-{m}:{m}:enable='lt(t,{logo_until:.2f})'[vo]")
    run(["ffmpeg", "-y", "-v", "error", "-i", clean, "-i", LOGO, "-filter_complex", fc, "-map", "[vo]", "-map", "0:a",
         "-c:v", "libx264", "-preset", "medium", "-crf", "20", "-pix_fmt", "yuv420p", "-r", str(FPS),
         "-c:a", "copy", "-movflags", "+faststart", out])


# ---------- QC ----------
def qc(mp4, job, log):
    p = json.loads(subprocess.run(["ffprobe", "-v", "error", "-show_streams", "-show_format", "-of", "json", str(mp4)],
                                  capture_output=True, text=True, check=True).stdout)
    v = next(s for s in p["streams"] if s["codec_type"] == "video")
    a = next((s for s in p["streams"] if s["codec_type"] == "audio"), {})
    dur = float(p["format"]["duration"])
    dec = subprocess.run(["ffmpeg", "-v", "error", "-i", str(mp4), "-f", "null", "-"], capture_output=True, text=True)
    lo = subprocess.run(["ffmpeg", "-hide_banner", "-i", str(mp4), "-af", "ebur128=peak=true", "-f", "null", "-"],
                        capture_output=True, text=True).stderr
    i_lufs = re.findall(r"I:\s+(-?[\d.]+) LUFS", lo)
    tp = re.findall(r"Peak:\s+(-?[\d.]+) dBFS", lo)
    checks = {
        "resolution_1080x1920": (v["width"], v["height"]) == (W, H),
        "codec_h264": v["codec_name"] == "h264",
        "pix_fmt_yuv420p": v.get("pix_fmt") == "yuv420p",
        "fps_30": v.get("r_frame_rate") == f"{FPS}/1",
        "audio_aac": a.get("codec_name") == "aac",
        "audio_48k": a.get("sample_rate") == str(SR),
        "duration_15_60": 15 <= dur <= 60,
        "decodes_cleanly": dec.returncode == 0 and not dec.stderr.strip(),
        "loudness_-14_lufs_pm1.5": bool(i_lufs) and abs(float(i_lufs[-1]) + 14) <= 1.5,
        "true_peak_le_-1": bool(tp) and float(tp[-1]) <= -1.0,
        "real_narration": log.get("tts_engine", "").startswith("kokoro"),
        "visuals_complete": all(s.get("rights") or s.get("graphic") for s in log["scenes"]),
    }
    return {"video_id": job["video_id"], "version": job["version"], "stage": "F_technical (deterministic)",
            "duration_s": round(dur, 2), "integrated_lufs": float(i_lufs[-1]) if i_lufs else None,
            "true_peak_dbfs": float(tp[-1]) if tp else None, "checks": checks,
            "decision": "PASS" if all(checks.values()) else "REVISE",
            "note": "Deterministic checks only. Editorial, factual and rights review (A10) and Director review follow."}


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("job"); ap.add_argument("--out", default="out")
    a = ap.parse_args()
    job = json.loads(Path(a.job).read_text())
    vid = f"{job['video_id']}_v{job['version']}"
    out = Path(a.out) / job["video_id"] / f"v{job['version']}"
    work = out / "work"; cache = Path(a.out) / "cache"
    for d in (work, cache):
        d.mkdir(parents=True, exist_ok=True)
    log = {"video_id": job["video_id"], "version": job["version"], "started": datetime.datetime.now(datetime.timezone.utc).isoformat(), "scenes": []}
    used, t, scenes, cues = set(), 0.0, [], []
    for s in job["scenes"]:
        wav = work / f"s{s['id']}.wav"
        tts_scene(s["narration"], job.get("voice", "af_heart"), wav, log, job.get("voice_speed", 1.0))
        speech = probe_duration(wav)
        dur = speech + GAP
        g = s.get("graphic")
        src, rights = (None, None)
        if not g or g.get("footage"):
            src, rights = pixabay_pick(s.get("footage_queries") or s["footage_query"], dur, used, cache, log)
        clip = work / f"s{s['id']}.mp4"
        if g and g["type"].startswith("skit_"):
            import toon
            for at, name in toon.render_scene(s, len(scenes), len(job["scenes"]), dur, clip, footage=src, style=job.get("style", "toon")):
                cues.append((t + at, name))
        elif g and g["type"].startswith("obj_"):
            import objtoon
            for at, name in objtoon.render_scene(s, len(scenes), len(job["scenes"]), dur, clip,
                                                 theme=job.get("theme") or pick_theme(job["video_id"]),
                                                 video_id=job["video_id"], colors=job.get("colors")):
                cues.append((t + at, name))
        elif g:
            import motion
            motion.render_scene(s, len(scenes), len(job["scenes"]), dur, clip, footage=src)
        else:
            scene_clip(src, s.get("fallback_color", NAVY), dur, clip)
        scenes.append({**s, "start": t, "dur": dur, "speech": speech, "wav": wav, "clip": clip})
        log["scenes"].append({"id": s["id"], "speech_s": round(speech, 2), "rights": rights,
                              "graphic": (g or {}).get("type"), "footage_wanted": bool(not g or g.get("footage"))})
        t += dur
    ec = work / "endcard.mp4"; end_card(ec, END_CARD)
    # concat video
    lst = work / "v.txt"
    lst.write_text("".join(f"file '{p.resolve()}'\n" for p in [s["clip"] for s in scenes] + [ec]))
    run(["ffmpeg", "-y", "-v", "error", "-f", "concat", "-safe", "0", "-i", lst, "-c", "copy", work / "video.mp4"])
    # audio: scene speech + gap, then silence for end card
    alst = work / "a.txt"; parts = []
    for s in scenes:
        padded = work / f"s{s['id']}_pad.wav"
        run(["ffmpeg", "-y", "-v", "error", "-i", s["wav"], "-af", f"aresample={SR},apad=pad_dur={GAP}", "-ac", "2", padded])
        parts.append(padded)
    sil = work / "end_sil.wav"
    run(["ffmpeg", "-y", "-v", "error", "-f", "lavfi", "-i", f"anullsrc=r={SR}:cl=stereo", "-t", f"{END_CARD}", sil])
    parts.append(sil)
    alst.write_text("".join(f"file '{p.resolve()}'\n" for p in parts))
    run(["ffmpeg", "-y", "-v", "error", "-f", "concat", "-safe", "0", "-i", alst, "-c:a", "pcm_s16le", work / "voice.wav"])
    toon_style = job.get("style") in ("toon", "paper", "flat")
    final = out / f"{vid}.mp4"
    total = t + END_CARD
    bed = work / "bed.wav"
    if toon_style:
        import audio_fx
        audio_fx.build(total, cues, bed, music=job.get("music") or pick_music(job["video_id"]))
        log["audio_bed"] = {"music": "original ukulele loop synthesised in code", "sfx_cues": len(cues)}
    else:
        run(["ffmpeg", "-y", "-v", "error", "-f", "lavfi", "-i", f"anullsrc=r={SR}:cl=stereo", "-t", f"{total:.3f}", bed])
    fc = (f"[0:v]null[vo];"
          f"[1:a]aresample={SR}[va];[2:a]aresample={SR},volume={job.get('bed_volume', 0.3)}[ba];"
          f"[va][ba]amix=inputs=2:duration=first:normalize=0,loudnorm=I=-14:TP=-2:LRA=11,aresample={SR},lowpass=f=15000,alimiter=limit=0.79:level=false:attack=1:release=50[ao]")
    run(["ffmpeg", "-y", "-v", "error", "-i", work / "video.mp4", "-i", work / "voice.wav", "-i", bed,
         "-filter_complex", fc,
         "-map", "[vo]", "-map", "[ao]", "-c:v", "libx264", "-preset", "medium", "-crf", "20", "-pix_fmt", "yuv420p",
         "-r", str(FPS), "-c:a", "aac", "-b:a", "192k", "-ar", str(SR), "-ac", "2", "-movflags", "+faststart", "-shortest", work / "clean.mp4"])
    exports = {}
    for ratio in job.get("exports") or BRAND["exports"]:
        size = EXPORTS[ratio]
        ass = work / f"subs_{size[0]}x{size[1]}.ass"
        build_ass(scenes, ass, toon_style, size)
        dst = final if ratio == "9:16" else out / f"{vid}_{ratio.replace(':', 'x')}.mp4"
        finish_ratio(work / "clean.mp4", ass, dst, size, total - END_CARD)
        exports[ratio] = dst.name
    log["exports"] = exports
    report = qc(final, job, log)
    report["exports"] = exports
    sha = hashlib.sha256(final.read_bytes()).hexdigest()
    report["sha256"] = sha; log["sha256"] = sha
    log["finished"] = datetime.datetime.now(datetime.timezone.utc).isoformat()
    (out / "qc_technical.json").write_text(json.dumps(report, indent=2))
    (out / "render_log.json").write_text(json.dumps(log, indent=2, default=str))
    (out / "rights.json").write_text(json.dumps([s["rights"] for s in log["scenes"] if s["rights"]], indent=2))
    shutil.rmtree(work)
    print(json.dumps(report, indent=2))
    return 0


if __name__ == "__main__":
    sys.exit(main())
