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
