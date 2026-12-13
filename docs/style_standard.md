# Production style standard (locked 2026-12-11)

Owner approved TWA-20261211-T1 v6 as the design standard for all production videos.

- Job field `"style": "flat"` (style B, flat 2D) for every new job.
- Presenter: flat line-art man drawn by `toon.presenter()` with realistic proportions
  (about 4.5 heads tall, neck, shoulders, two-bone arms with elbows, hands, knees, shoes).
- Background: `flat_bg` (#6CC3D5) with floating UI icons; ground shadow under the presenter.
- Structure: context hook ("When you travel abroad...") then skit scenes, title panel per scene,
  sticker callouts, on-screen source labels, CTA at the end.
- Audio: Kokoro af_heart at 1.08, original synthesized sneaky music, rotating 4 versions (0.3, owner choice 2026-12-11) and SFX,
  loudnorm -14 LUFS, true peak <= -1 dBFS.
- Reference render: renders branch `renders/TWA-20261211-T1/v6/`.


## Update 2026-12-12: object characters are the main concept
Owner liked both samples (A pop, B paper) and asked to alternate them in production, with colours
adjustable per clip. Engine: `pipeline/objtoon.py`. Theme alternates automatically (`render.pick_theme`);
`"colors"` in a job overrides the palette. Every scene uses a different layout and background colour;
character and title positions mirror scene to scene. All characters are original drawings.

Update (same day): owner picked sample E (vintage people) with more colour and added it to the rotation:
pop / paper / vintage. In vintage the cast are original 1930s-style people (pie-cut eyes, white gloves,
coloured outfits) who hold the scene's travel object; muted print colours, sun rays, film grain.

## Brand CI rules (owner standing rule, 2026-12-13)
- Source of truth: `brand/brand.json` (read by pipeline/render.py and pipeline/objtoon.py).
- Colours: primary #142D3B, secondary #297D87, accent #D6AE70, text/base #F4F0E7. Scene characters and the
  pop / paper / vintage themes keep their own palettes; brand colours drive subtitles, headings, end card and the
  blurred-fill frames.
- Fonts: headings DM Serif Display (scene title chips, end-card tagline); body and subtitles Outfit Bold. No Thai font.
- Logo `brand/logo_1024_transparent.png` top-right on every frame except the end card (which shows it large).
  Objtoon progress bar is shifted left to keep that corner free.
- Subtitles: English only, box style (sand text on a navy box). On 9:16 they sit above the bottom 24%.
- Exports by default: 9:16 master (`<id>_v<n>.mp4`, the file that is published) plus `_16x9.mp4` and `_4x5.mp4`
  (whole 9:16 frame centred over a blurred fill). 1:1 on request via `"exports": ["9:16","1:1"]` in the job.
- Work skills: video-editing (cut/reframe/subtitles/logo/export) and motion-graphics (animated graphics).

## Skill map and work standards (owner, 2026-12-13)
- Links, reference images or music files from the owner → reference-analyzer first (brief), then work to the CI.
- Illustrations, icons, mascots → illustration, following `docs/illustration-style.md` (if it does not exist yet:
  draft 3 options for the owner to choose, then write that file).
- Posters / still art → canvas-design. Patterns, generative backgrounds → algorithmic-art.
- GIF stickers / emoji → slack-gif-creator. Editing, subtitles, audio → video-editing.
  Title cards, lower thirds, kinetic text → motion-graphics.
- Video exports 9:16, 16:9, 4:5 by default (1:1 on request).
- Subtitles: English only, box style (the owner's later decision overrides the template's Thai-over-English line).
- With music from a reference, cut to the beat from reference-analyzer's analysis.
- New work may follow a reference's direction, but never copy its images, logos, characters or music.
