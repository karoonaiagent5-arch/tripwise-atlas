#!/usr/bin/env python3
"""Write approval files and live publish requests for approved videos, one commit and push per video.

Usage (after the owner's email reply was read and verified):
  python tools/schedule_approved.py --date 2026-12-12 --message-id "<reply Message-ID>" \
      --approved-at 2026-12-12T11:42:00+07:00 TWA-20261212-1:1:1 TWA-20261212-2:1:2 ...
Each positional arg is VIDEO_ID:VERSION:SLOT. publish.yml reads only the newest request file of a
push, so every video gets its own commit and push.
"""
import argparse, json, subprocess, sys, time
from datetime import datetime
from pathlib import Path

APPROVER = "karoonaiagent5@gmail.com"
GIT = ["git", "-c", "user.name=karoonaiagent5-arch", "-c", "user.email=karoonaiagent5-arch@users.noreply.github.com"]


def sh(*a):
    subprocess.run(a, check=True)


def wait_publish(sha, repo="karoonaiagent5-arch/tripwise-atlas", timeout=1500):
    t0 = time.time()
    while time.time() - t0 < timeout:
        time.sleep(30)
        out = subprocess.run(["gh", "api", f"repos/{repo}/commits/{sha}/check-runs", "--jq",
                              '.check_runs[] | select(.name=="publish") | .status + " " + (.conclusion // "")'],
                             capture_output=True, text=True).stdout.strip()
        if out.startswith("completed"):
            return out
    return "timeout (check the publish run by hand)"


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--date", required=True)
    ap.add_argument("--message-id", required=True)
    ap.add_argument("--approved-at", required=True)
    ap.add_argument("--branch", default="setup/phase-01-foundation")
    ap.add_argument("--dry-run", action="store_true")
    ap.add_argument("videos", nargs="+")
    a = ap.parse_args()
    at = datetime.fromisoformat(a.approved_at)
    if at.utcoffset() is None:
        sys.exit("approved-at needs a UTC offset, e.g. +07:00")
    if at.strftime("%Y-%m-%d") != a.date or at.strftime("%H:%M") > "15:00":
        sys.exit("REFUSED: approval is after the 15:00 deadline or on another date. Nothing scheduled.")
    reqdir = Path("publish/requests"); reqdir.mkdir(parents=True, exist_ok=True)
    seq = max([int(p.name[:4]) for p in reqdir.glob("[0-9][0-9][0-9][0-9]-*.json")] or [0])
    for spec in a.videos:
        vid, ver, slot = spec.split(":")
        job = json.loads(Path(f"jobs/{vid}.json").read_text())
        if int(job["version"]) != int(ver):
            sys.exit(f"REFUSED: jobs/{vid}.json is v{job['version']}, not v{ver}")
        appr = {"video_id": vid, "version": int(ver), "decision": "APPROVE", "channel": "email",
                "approved_by": APPROVER, "message_id": a.message_id, "approved_at": a.approved_at,
                "youtube_privacy": "public"}
        Path("approvals").mkdir(exist_ok=True)
        af = Path(f"approvals/{vid}_v{ver}.json"); af.write_text(json.dumps(appr, indent=2) + "\n")
        seq += 1
        rf = reqdir / f"{seq:04d}-live-{vid}-v{ver}-slot{slot}.json"
        rf.write_text(json.dumps({"video_id": vid, "version": int(ver), "platform": "both", "mode": "live",
                                  "slot": int(slot), "date": a.date}) + "\n")
        print("wrote", af, rf)
        if a.dry_run:
            continue
        sh(*GIT, "add", str(af), str(rf))
        sh(*GIT, "commit", "-qm", f"Schedule {vid} v{ver} for slot {slot} on {a.date} (owner email approval)")
        for i in range(4):
            if subprocess.run(["git", "push", "-q", "origin", a.branch]).returncode == 0:
                break
            time.sleep(2 ** (i + 1))
        else:
            sys.exit("push failed")
        # publish.yml runs in one concurrency group and GitHub keeps only one pending run, so wait for
        # this run to finish before pushing the next request.
        print("publish run:", wait_publish(subprocess.check_output(["git", "rev-parse", "HEAD"], text=True).strip()))


if __name__ == "__main__":
    main()
