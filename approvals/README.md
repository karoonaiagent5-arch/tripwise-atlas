# Approvals

`publish.yml` in `live` mode publishes a video only when this folder holds
`{VIDEO_ID}_v{VERSION}.json` written from the owner's email reply:

```json
{"video_id": "TWA-20261215-1", "version": 1, "decision": "APPROVE",
 "approved_by": "karoonaiagent5@gmail.com", "message_id": "<reply Message-ID>",
 "approved_at": "2026-12-15T08:00:00+07:00", "youtube_privacy": "public"}
```

No file, a different version, or any other decision means nothing is published.
