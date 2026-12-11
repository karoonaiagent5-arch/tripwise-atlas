# Publishing (YouTube + Facebook) — set up 2026-12-11

## How to publish
Push a request file `publish/requests/<seq>-<name>.json`; `.github/workflows/publish.yml` runs on it.

```json
{"video_id": "TWA-20261211-T1", "version": 5, "platform": "both", "mode": "test"}
```

| mode  | YouTube | Facebook | needs approval |
|-------|---------|----------|----------------|
| check | verifies token + channel, no upload | verifies Page token, no upload | no |
| test  | uploads **private** | uploads reel as **DRAFT** | no |
| live  | uploads public* | publishes reel | **yes**: `approvals/{VIDEO_ID}_v{N}.json` with decision APPROVE from karoonaiagent5@gmail.com |

*While the Google Cloud project is unaudited, YouTube locks API uploads to private regardless.

Video comes from the `renders` branch (`renders/{ID}/v{N}/{ID}_v{N}.mp4`), metadata from `jobs/{ID}.json` → `publishing`.

Idempotency: key `P-{ID}-{YT|FB}-v{N}` (+`-TEST`). Checked in `state/publish_register.json` on branch
`publish-state`, then on the platform itself (YouTube tag on recent uploads; Facebook reel with identical
caption in the last 14 days). A done key is skipped.

## Accounts and secrets
- Google Cloud project `tripwise-atlas-publisher` (no billing), YouTube Data API v3, OAuth client
  `tripwise-atlas-github-actions` (web, redirect = OAuth Playground). Scopes: youtube.upload, youtube.readonly.
  Consent screen: External, **In production** since 2026-12-11 (unverified; home/privacy/terms on
  https://karoonaiagent5-arch.github.io/). Refresh token re-issued after leaving Testing (no 7-day expiry). Client secret rotated
  2026-12-11 (old ****X0PF disabled; current ****GDa0).
- Meta app `Tripwise Atlas Publisher` (ID 1147825864712340), use case "Manage everything on your Page",
  **Live** since 2026-12-11 (privacy/terms URLs set, category Business and Pages). Page Tripwise Atlas, Page ID 1463084423558157.
- Repo secrets: YT_CLIENT_ID, YT_CLIENT_SECRET, YT_REFRESH_TOKEN, FB_PAGE_ID, FB_PAGE_TOKEN.
  FB_PAGE_TOKEN holds a long-lived user token (never expires; data access expires 2027-03-11);
  the script exchanges it for the Page token at run time.

## Verified 2026-12-11
- check: YouTube channel UCEEcjQerELhc3jbP90KsrVg OK; Facebook Page token type PAGE, expires never.
- test: YouTube private upload 4gcjzKn7SDo; re-run skipped (idempotent).
- test: Facebook reel 1499107318827037 DRAFT, processed, no copyright match.

## Open items
1. Done 2026-12-11: Google app In production, Meta app Live, site at karoonaiagent5-arch.github.io.
2. YouTube API compliance audit, so API uploads can be public. Draft answers: docs/youtube_audit_answers.md.
4. Re-authorize Facebook before 2027-03-11 (data access expiry).

## Daily schedule (owner, 2026-12-11)
- Approval deadline 15:00 Bangkok; posts at 18:00, 18:40, 19:00 Bangkok (slot N = video N of the day, both platforms).
- Slots are read from `config/project.yaml` `schedule.publish_slots` / `approval_deadline`.
- A live request carries the slot, for example:
  `{"video_id": "TWA-20261212-1", "version": 1, "platform": "both", "mode": "live", "slot": 1, "date": "2026-12-12"}`
- The workflow uploads right away and schedules the post on each platform: YouTube `privacyStatus=private` + `publishAt`,
  Facebook Reel `video_state=SCHEDULED` + `scheduled_publish_time`. This is exact to the minute (GitHub cron can lag).
- Refused, nothing uploaded: approval file `approved_at` later than 15:00 on that date, or the slot is less than 20 minutes away.
- `verify` mode now also reports YouTube `publishAt` and Facebook `scheduled_publish_time`.
