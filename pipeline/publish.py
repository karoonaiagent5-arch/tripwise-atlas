"""Publish one rendered video to YouTube and/or a Facebook Page as a Reel.

Idempotent: every upload has a key P-{VIDEO_ID}-{YT|FB}-v{VERSION}. Before uploading, the
script checks (1) the publish register and (2) the platform itself (recent YouTube uploads
carrying the key as a tag; recent Page reels with the same caption). A key that is already
done is skipped, never uploaded twice.

Modes
  test  YouTube privacy=private, Facebook video_state=DRAFT. No approval needed. Never public.
  live  Needs approvals/{VIDEO_ID}_v{VERSION}.json with decision APPROVE from the approval
        mailbox. Without it the script refuses. YouTube privacy comes from the approval file
        (default "public"); an unaudited API project forces private anyway.

Secrets (environment): YT_CLIENT_ID, YT_CLIENT_SECRET, YT_REFRESH_TOKEN, FB_PAGE_ID,
FB_PAGE_TOKEN. No third-party libraries: only `requests`.
"""
import argparse, json, os, re, sys, time, datetime as dt
from datetime import datetime, timezone, timedelta
from pathlib import Path
import requests

GRAPH = "https://graph.facebook.com/v25.0"
RUPLOAD = "https://rupload.facebook.com/video-upload/v25.0"
APPROVAL_SENDER = "karoonaiagent5@gmail.com"
YT_CHANNEL_ID = "UCEEcjQerELhc3jbP90KsrVg"


def env(name):
    """Read a secret, tolerating pasted whitespace or surrounding quotes."""
    return os.environ.get(name, "").strip().strip('"').strip("'").strip()


def log(*a):
    print(*a, flush=True)


def now():
    return dt.datetime.now(dt.timezone.utc).isoformat(timespec="seconds")


def load_register(path):
    p = Path(path)
    return json.loads(p.read_text()) if p.exists() else {"entries": {}}


def save_register(path, reg):
    Path(path).parent.mkdir(parents=True, exist_ok=True)
    Path(path).write_text(json.dumps(reg, indent=2, ensure_ascii=False) + "\n")


def check_approval(job, approvals_dir):
    f = Path(approvals_dir) / f"{job['video_id']}_v{job['version']}.json"
    if not f.exists():
        sys.exit(f"REFUSED: live mode needs {f} (owner email approval). Nothing was published.")
    a = json.loads(f.read_text())
    # channel "email" (default): reply from the approval mailbox; channel "chat": the owner's own
    # message in the Claude project chat, recorded with its message id.
    by = a.get("approved_by", "").lower()
    src_ok = by == APPROVAL_SENDER if a.get("channel", "email") == "email" else (a.get("channel") == "chat" and by == "owner")
    ok = (a.get("video_id") == job["video_id"] and int(a.get("version", -1)) == int(job["version"])
          and a.get("decision") == "APPROVE" and src_ok and a.get("message_id"))
    if not ok:
        sys.exit(f"REFUSED: {f} is not a valid APPROVE for this video/version. Nothing was published.")
    return a


# ---------------- YouTube ----------------
def yt_token():
    r = requests.post("https://oauth2.googleapis.com/token", data={
        "client_id": env("YT_CLIENT_ID"), "client_secret": env("YT_CLIENT_SECRET"),
        "refresh_token": env("YT_REFRESH_TOKEN"), "grant_type": "refresh_token"}, timeout=30)
    if r.status_code != 200:
        sys.exit(f"YouTube token refresh failed: {r.status_code} {r.text[:300]}")
    return r.json()["access_token"]


def yt_find_existing(tok, key):
    """Look through the 50 newest uploads for a video tagged with the idempotency key."""
    h = {"Authorization": f"Bearer {tok}"}
    ch = requests.get("https://www.googleapis.com/youtube/v3/channels", headers=h,
                      params={"part": "id,contentDetails", "mine": "true"}, timeout=30).json()
    items = ch.get("items") or []
    if not items:
        sys.exit(f"YouTube: token has no channel: {json.dumps(ch)[:300]}")
    if items[0]["id"] != YT_CHANNEL_ID:
        sys.exit(f"YouTube: token belongs to channel {items[0]['id']}, expected {YT_CHANNEL_ID}. Refusing.")
    uploads = items[0]["contentDetails"]["relatedPlaylists"]["uploads"]
    pl = requests.get("https://www.googleapis.com/youtube/v3/playlistItems", headers=h, params={
        "part": "contentDetails", "playlistId": uploads, "maxResults": 50}, timeout=30).json()
    ids = [i["contentDetails"]["videoId"] for i in pl.get("items", [])]
    if not ids:
        return None
    vs = requests.get("https://www.googleapis.com/youtube/v3/videos", headers=h, params={
        "part": "snippet,status", "id": ",".join(ids)}, timeout=30).json()
    for v in vs.get("items", []):
        if key.lower() in [t.lower() for t in v["snippet"].get("tags", [])]:
            return v
    return None


# Daily posting slots (owner, 2026-12-11): approve by 15:00, post at 18:00, 18:40, 19:00 Bangkok time.
BKK = timezone(timedelta(hours=7))
SLOTS = {1: (18, 0), 2: (18, 40), 3: (19, 0)}
DEADLINE = (15, 0)
_cfg = Path(__file__).resolve().parent.parent / "config" / "project.yaml"
if _cfg.exists():  # config/project.yaml schedule wins over the defaults above
    _t = _cfg.read_text()
    _m = re.search(r"publish_slots:\s*\[([^\]]*)\]", _t)
    if _m:
        SLOTS = {i + 1: tuple(int(x) for x in v.strip().strip('"\'').split(":"))
                 for i, v in enumerate(_m.group(1).split(","))}
    _m = re.search(r"approval_deadline:\s*\"?(\d\d):(\d\d)", _t)
    if _m:
        DEADLINE = (int(_m.group(1)), int(_m.group(2)))
MIN_LEAD_MIN = 20  # a scheduled time must be at least this far ahead when the upload runs


def resolve_publish_at(publish_at="", date="", slot=None, approved_at=""):
    """Return the scheduled publish time as an aware datetime, or None to publish at once."""
    if slot not in (None, ""):
        h, m = SLOTS[int(slot)]
        d = datetime.strptime(date, "%Y-%m-%d") if date else datetime.now(BKK)
        t = datetime(d.year, d.month, d.day, h, m, tzinfo=BKK)
        if approved_at:  # approvals after the day's deadline are not posted that day
            ap = datetime.fromisoformat(approved_at.replace("Z", "+00:00"))
            dl = datetime(d.year, d.month, d.day, *DEADLINE, tzinfo=BKK)
            if ap > dl:
                sys.exit(f"Approved at {ap.isoformat()}, after the {dl.isoformat()} deadline for this slot; "
                         "nothing uploaded. Use a slot on a later day.")
    elif publish_at:
        t = datetime.fromisoformat(publish_at)
        if t.tzinfo is None:
            t = t.replace(tzinfo=BKK)
    else:
        return None
    lead = (t - datetime.now(timezone.utc)).total_seconds() / 60
    if lead < MIN_LEAD_MIN:
        sys.exit(f"Scheduled time {t.isoformat()} is only {lead:.0f} min away (need >= {MIN_LEAD_MIN}); "
                 "nothing uploaded. Choose a later slot.")
    return t


def yt_upload(job, video, key, privacy, publish_at=None):
    tok = yt_token()
    found = yt_find_existing(tok, key)
    if found:
        log(f"YouTube: {key} already uploaded as {found['id']} ({found['status']['privacyStatus']}); skipping.")
        return {"platform_id": found["id"], "privacy": found["status"]["privacyStatus"], "found_existing": True}
    pub = job["publishing"]
    tags = list(pub.get("youtube_tags", [])) + ["tripwise atlas", key.lower()]
    body = {
        "snippet": {"title": pub["youtube_title"][:100], "description": pub["youtube_description"][:5000],
                    "tags": tags, "categoryId": str(pub.get("youtube_category_id", "19")),
                    "defaultLanguage": "en", "defaultAudioLanguage": "en"},
        "status": {"privacyStatus": privacy, "selfDeclaredMadeForKids": False,
                   "containsSyntheticMedia": bool(pub.get("youtube_contains_synthetic_media", False))},
    }
    if publish_at is not None:  # YouTube needs privacy=private with publishAt; it turns public at that time
        body["status"]["privacyStatus"] = "private"
        body["status"]["publishAt"] = publish_at.astimezone(timezone.utc).strftime("%Y-%m-%dT%H:%M:%S.000Z")
    size = Path(video).stat().st_size
    init = requests.post(
        "https://www.googleapis.com/upload/youtube/v3/videos?uploadType=resumable&part=snippet,status",
        headers={"Authorization": f"Bearer {tok}", "Content-Type": "application/json; charset=UTF-8",
                 "X-Upload-Content-Type": "video/mp4", "X-Upload-Content-Length": str(size)},
        data=json.dumps(body), timeout=60)
    if init.status_code != 200:
        sys.exit(f"YouTube upload init failed: {init.status_code} {init.text[:500]}")
    url = init.headers["Location"]
    for attempt in range(5):
        with open(video, "rb") as fh:
            r = requests.put(url, data=fh, headers={"Content-Type": "video/mp4"}, timeout=600)
        if r.status_code in (200, 201):
            v = r.json()
            log(f"YouTube: uploaded {v['id']} privacy={v['status']['privacyStatus']} publishAt={v['status'].get('publishAt')}")
            return {"platform_id": v["id"], "privacy": v["status"]["privacyStatus"],
                    "publish_at": v["status"].get("publishAt"), "found_existing": False}
        if r.status_code in (500, 502, 503, 504):
            time.sleep(2 ** attempt * 5)
            continue
        sys.exit(f"YouTube upload failed: {r.status_code} {r.text[:500]}")
    sys.exit("YouTube upload failed after retries")


# ---------------- Facebook ----------------
def fb_page_token():
    """FB_PAGE_TOKEN may hold the Page token itself or a long-lived user token of a Page admin.
    In the second case, exchange it for the Page token (a Page token got from a long-lived
    user token does not expire)."""
    tok, page = env("FB_PAGE_TOKEN"), env("FB_PAGE_ID")
    me = requests.get(f"{GRAPH}/me", params={"fields": "id", "access_token": tok}, timeout=30).json()
    if me.get("id") == page:
        return tok
    r = requests.get(f"{GRAPH}/{page}", params={"fields": "access_token", "access_token": tok}, timeout=30).json()
    if "access_token" not in r:
        sys.exit(f"Facebook: could not get the Page token: {r.get('error', {}).get('message')}")
    return r["access_token"]


def fb_find_existing(page, tok, caption, exclude=()):
    since = int(time.time()) - 14 * 86400
    r = requests.get(f"{GRAPH}/{page}/video_reels", params={
        "access_token": tok, "since": since, "fields": "id,description,updated_time"}, timeout=30).json()
    if "error" in r:
        sys.exit(f"Facebook list reels failed: {r['error'].get('message')}")
    for v in r.get("data", []):
        if v["id"] not in exclude and (v.get("description") or "").strip() == caption.strip():
            return v
    return None


def fb_upload(job, video, key, state, exclude=(), publish_at=None):
    page, tok = env("FB_PAGE_ID"), fb_page_token()
    caption = job["publishing"]["facebook_caption"]
    found = fb_find_existing(page, tok, caption, exclude)
    if found:
        log(f"Facebook: a reel with this caption already exists ({found['id']}); skipping {key}.")
        return {"platform_id": found["id"], "state": "existing", "found_existing": True}
    s = requests.post(f"{GRAPH}/{page}/video_reels", data={"upload_phase": "start", "access_token": tok}, timeout=60).json()
    if "video_id" not in s:
        sys.exit(f"Facebook start failed: {json.dumps(s)[:500]}")
    vid = s["video_id"]
    size = Path(video).stat().st_size
    with open(video, "rb") as fh:
        u = requests.post(f"{RUPLOAD}/{vid}", data=fh, timeout=600, headers={
            "Authorization": f"OAuth {tok}", "offset": "0", "file_size": str(size),
            "Content-Type": "application/octet-stream"}).json()
    if not u.get("success"):
        sys.exit(f"Facebook upload failed: {json.dumps(u)[:500]}")
    finish = {"access_token": tok, "video_id": vid, "upload_phase": "finish",
              "video_state": state, "description": caption}
    if publish_at is not None and state == "PUBLISHED":
        state = finish["video_state"] = "SCHEDULED"
        finish["scheduled_publish_time"] = str(int(publish_at.timestamp()))
    f = requests.post(f"{GRAPH}/{page}/video_reels", data=finish, timeout=60).json()
    if not f.get("success"):
        sys.exit(f"Facebook finish failed (video {vid}): {json.dumps(f)[:500]}")
    for _ in range(30):
        st = requests.get(f"{GRAPH}/{vid}", params={"fields": "status", "access_token": tok}, timeout=30).json()
        status = st.get("status", {})
        if status.get("video_status") in ("ready", "error") or status.get("processing_phase", {}).get("status") == "complete":
            break
        time.sleep(10)
    log(f"Facebook: reel {vid} finished with video_state={state}; status={json.dumps(status)[:300]}")
    return {"platform_id": vid, "state": state, "found_existing": False,
            "publish_at": publish_at.isoformat() if publish_at is not None else None}


def check_credentials(platform):
    """Verify secrets without uploading anything."""
    ok = True
    if platform in ("youtube", "both"):
        if not os.environ.get("YT_REFRESH_TOKEN"):
            log("YouTube: secrets missing"); ok = False
        else:
            tok = yt_token()
            ch = requests.get("https://www.googleapis.com/youtube/v3/channels", headers={"Authorization": f"Bearer {tok}"},
                              params={"part": "id,snippet", "mine": "true"}, timeout=30).json()
            items = ch.get("items") or []
            got = items[0]["id"] if items else None
            log(f"YouTube: token works; channel={got} title={items[0]['snippet']['title'] if items else None}; expected={YT_CHANNEL_ID}")
            ok &= got == YT_CHANNEL_ID
    if platform in ("facebook", "both"):
        if not os.environ.get("FB_PAGE_TOKEN"):
            log("Facebook: secrets missing"); ok = False
        else:
            r = requests.get(f"{GRAPH}/{env('FB_PAGE_ID')}", params={
                "fields": "id,name", "access_token": env("FB_PAGE_TOKEN")}, timeout=30).json()
            dbg = requests.get(f"{GRAPH}/debug_token", params={"input_token": env("FB_PAGE_TOKEN"),
                               "access_token": env("FB_PAGE_TOKEN")}, timeout=30).json().get("data", {})
            t = env("FB_PAGE_TOKEN")
            log(f"Facebook: token length={len(t)} starts_with_EAA={t.startswith('EAA')} has_space={' ' in t}")
            log(f"Facebook: page={r.get('id')} {r.get('name')} err={r.get('error', {}).get('message')}; "
                f"token type={dbg.get('type')} expires_at={dbg.get('expires_at')} scopes={dbg.get('scopes')}")
            ptok = fb_page_token()
            me = requests.get(f"{GRAPH}/me", params={"fields": "id", "access_token": ptok}, timeout=30).json()
            pd = requests.get(f"{GRAPH}/debug_token", params={"input_token": ptok, "access_token": ptok}, timeout=30).json().get("data", {})
            is_page = me.get("id") == env("FB_PAGE_ID")
            log(f"Facebook: page token ok={is_page} type={pd.get('type')} expires_at={pd.get('expires_at')} "
                f"data_access_expires_at={pd.get('data_access_expires_at')}; user token data_access_expires_at={dbg.get('data_access_expires_at')}")
            ok &= "error" not in r and is_page
    if not ok:
        sys.exit("CHECK FAILED")
    log("CHECK OK")


def verify(register):
    """Read back the live state of every non-test entry and write it next to the register."""
    reg = load_register(register)
    out = {"at": now(), "items": {}}
    tok = None
    for key, e in reg["entries"].items():
        if key.endswith("-TEST"):
            continue
        if "-YT-" in key:
            tok = tok or yt_token()
            v = requests.get("https://www.googleapis.com/youtube/v3/videos", headers={"Authorization": f"Bearer {tok}"},
                             params={"part": "status,snippet", "id": e["platform_id"]}, timeout=30).json().get("items", [])
            st = v[0]["status"] if v else {}
            out["items"][key] = {"url": f"https://www.youtube.com/shorts/{e['platform_id']}",
                                 "privacyStatus": st.get("privacyStatus"), "publishAt": st.get("publishAt"),
                                 "uploadStatus": st.get("uploadStatus"),
                                 "rejectionReason": st.get("rejectionReason"), "failureReason": st.get("failureReason"),
                                 "title": v[0]["snippet"]["title"] if v else None}
        else:
            ptok = fb_page_token()
            r = requests.get(f"{GRAPH}/{e['platform_id']}", params={
                "fields": "status,permalink_url,published,description,scheduled_publish_time", "access_token": ptok}, timeout=30).json()
            out["items"][key] = {"permalink_url": r.get("permalink_url"), "published": r.get("published"),
                                 "scheduled_publish_time": r.get("scheduled_publish_time"),
                                 "status": r.get("status"), "error": r.get("error", {}).get("message")}
    log(json.dumps(out, indent=1, ensure_ascii=False))
    Path(register).with_name("verify.json").write_text(json.dumps(out, indent=2, ensure_ascii=False) + "\n")


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("job")
    ap.add_argument("--video", required=True)
    ap.add_argument("--platform", choices=["youtube", "facebook", "both"], default="both")
    ap.add_argument("--mode", choices=["check", "verify", "test", "live"], default="test")
    ap.add_argument("--register", default="state/publish_register.json")
    ap.add_argument("--approvals", default="approvals")
    ap.add_argument("--publish-at", default="", help="ISO time; Bangkok time if no offset")
    ap.add_argument("--date", default="", help="YYYY-MM-DD (Bangkok) for --slot; default today")
    ap.add_argument("--slot", default="", help="daily slot 1=18:00, 2=18:40, 3=19:00 Bangkok")
    a = ap.parse_args()

    if a.mode == "check":
        return check_credentials(a.platform)
    if a.mode == "verify":
        return verify(a.register)
    job = json.loads(Path(a.job).read_text())
    approval = check_approval(job, a.approvals) if a.mode == "live" else None
    publish_at = resolve_publish_at(a.publish_at, a.date, a.slot or None,
                                    (approval or {}).get("approved_at", "")) if a.mode == "live" else None
    if publish_at is not None:
        log(f"Scheduled for {publish_at.astimezone(BKK).isoformat()} (Bangkok)")
    reg = load_register(a.register)
    vid, ver = job["video_id"], job["version"]
    plats = ["youtube", "facebook"] if a.platform == "both" else [a.platform]
    for p in plats:
        key = f"P-{vid}-{'YT' if p == 'youtube' else 'FB'}-v{ver}" + ("-TEST" if a.mode == "test" else "")
        done = reg["entries"].get(key)
        if done and done.get("status") == "done":
            log(f"{key}: already done ({done.get('platform_id')}); skipping.")
            continue
        if p == "youtube":
            privacy = "private" if a.mode == "test" else approval.get("youtube_privacy", "public")
            res = yt_upload(job, a.video, key, privacy, publish_at)
        else:
            state = "DRAFT" if a.mode == "test" else "PUBLISHED"
            test_ids = {e.get("platform_id") for k, e in reg["entries"].items() if k.endswith("-TEST")}
            res = fb_upload(job, a.video, key, state, test_ids, publish_at)
        reg["entries"][key] = {"status": "done", "at": now(), "mode": a.mode,
                               "approval_message_id": approval and approval["message_id"], **res}
        save_register(a.register, reg)  # saved after each platform, so a failure later keeps this one
    log(json.dumps(reg["entries"], indent=1))


if __name__ == "__main__":
    main()
