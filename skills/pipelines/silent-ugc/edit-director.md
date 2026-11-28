# Edit Director — Silent UGC

## When to Use
After assets approval, for trims and free text rotations.

## Prerequisites
Approved assets, proposal and scene_plan; existing edit_decisions schema and approved render_runtime. Read relevant composition/editing Layer 3 skills before tools.

## Process
1. Resolve each scene_id → motion_asset_id → local clip. Trim precisely to the approved 2–4 second hook, removing all audio. Keep one silent trimmed master per unique motion asset.
2. Build independent edit decisions per variant, using existing canonical cuts and metadata.variant_jobs for the per-export mapping. Preserve the approved runtime, delivery promise and composition mode. Text-only variants reuse the same video path and trim, and incur no generation calls.
3. Render text using video_compose overlays or standalone FFmpeg drawtext. Use textfile inputs for arbitrary text, not shell interpolation of user text; use a local font with required glyphs. Text is white with black outline, lowercase, 2–3 centered lines, under 12 words, visible from hook frame one through its last frame. Size against actual output width and check mobile readability. Avoid TikTok UI zones and the actor's eyes.
4. Attach only the user's own 5–8 second demo in validation. Hook and demo are silent, with a hard cut and no fade, beautify filter, grade or invented voice/music. No original creator face, watermarks, text or demo in output.
5. Record variant text, trim, asset links and claims disposition in edit_decisions.metadata. New text must pass claim review even when the video is unchanged.

## Quality Gate
Schema-valid edit_decisions cover every matrix row and preserve runtime. Confirm zero regenerated videos for text rotations, hook length and readable glyphs/outline.

## Common Pitfalls
Applying hook text over the demo, re-rendering motion for a text change, escaping user text as shell code, or converting all variants into one long cut list.

## Gate Reminder
Automatic after self-review: checkpoint completed and continue to compose. Stop for any change requiring a revised proposal or compliance approval.
