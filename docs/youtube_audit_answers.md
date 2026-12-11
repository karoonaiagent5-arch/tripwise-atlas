# YouTube API Services — audit form draft answers (Tripwise Atlas)

Form: YouTube API Services - Audit and Quota Extension Form (https://support.google.com/youtube/contact/yt_api_form)
Submit from: karoontar@gmail.com (owner of Google Cloud project `tripwise-atlas-publisher`)

- Organization / developer name: Tripwise Atlas (individual creator)
- Website: https://karoonaiagent5-arch.github.io/
- Privacy policy: https://karoonaiagent5-arch.github.io/privacy.html
- Terms: https://karoonaiagent5-arch.github.io/terms.html
- Contact email: karoonaiagent5@gmail.com
- Google Cloud project number/ID: 776290131236 / tripwise-atlas-publisher
- API client: internal tool, not public; runs in a private GitHub Actions workflow.
- Channel(s) served: only our own channel, Tripwise Atlas (UCEEcjQerELhc3jbP90KsrVg).
- Number of users: 1 (the channel owner). No third-party users.
- API features used: videos.insert (upload own Shorts), channels.list (mine=true, verify channel),
  playlistItems.list + videos.list (own uploads, to avoid duplicate uploads).
- Expected volume: about 3 uploads/day (~4,800 units/day incl. reads); default 10,000 units is enough,
  no quota increase requested.
- Use case (free text):
  "Tripwise Atlas is a faceless travel-tips channel. Each short video is created by the owner's own
  pipeline, reviewed and approved by the owner by email, and then uploaded to the owner's own channel
  by a private GitHub Actions workflow using the YouTube Data API. The tool never accesses any other
  user's data, never uploads without the owner's explicit approval, and stores the OAuth refresh token
  only as an encrypted GitHub secret. We request the audit so that approved uploads can be set to public
  instead of being locked to private."
- Screenshots/demo to attach: GitHub Actions run log of a private test upload (run #2, video 4gcjzKn7SDo)
  and the approval email format.
