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
  Consent screen: External, **Testing** — refresh tokens of Testing apps expire after 7 days.
- Meta app `Tripwise Atlas Publisher` (ID 1147825864712340), use case "Manage everything on your Page",
  development mode. Page Tripwise Atlas, Page ID 1463084423558157.
- Repo secrets: YT_CLIENT_ID, YT_CLIENT_SECRET, YT_REFRESH_TOKEN, FB_PAGE_ID, FB_PAGE_TOKEN.
  FB_PAGE_TOKEN holds a long-lived user token (never expires; data access expires 2027-03-11);
  the script exchanges it for the Page token at run time.

## Verified 2026-12-11
- check: YouTube channel UCEEcjQerELhc3jbP90KsrVg OK; Facebook Page token type PAGE, expires never.
- test: YouTube private upload 4gcjzKn7SDo; re-run skipped (idempotent).
- test: Facebook reel 1499107318827037 DRAFT, processed, no copyright match.

## Open items
1. Leave Google "Testing" (needs home page + privacy policy on an authorized domain) so the
   refresh token stops expiring every 7 days. Draft pages: `site/` (project files).
2. YouTube API compliance audit, so API uploads can be public.
3. Meta app is in development mode: reels published by it may be visible only to app roles until the
   app is switched to Live (needs privacy policy URL).
4. Re-authorize Facebook before 2027-03-11 (data access expiry).
