# Phase 02: silent-ugc validation

- **Branch:** `feat/silent-ugc-pipeline`.
- **Product:** ITTSA Bus (https://www.ittsabus.com/).
- **Project:** `projects/silent-ugc-ittsa/` (gitignored). It contains the tool log (`work/tool_log.jsonl`), the inputs (`work/*.json`), the assets and the renders.
- **Date:** 2026-11-28.

## Inputs

| Input | How it was made | Rights |
|---|---|---|
| Source TikTok | Simulated instead of downloading a third-party video: a generated "creator" (young woman, hand over mouth), animated with Seedance 1.5 Pro i2v at 480p, with burned-in TikTok-style text and a 2 s fake "other app demo" after the hook | Fully synthetic; no real person |
| Actor | `google_imagen` generated a fictional young Peruvian man, frontal, 3:4. The creator and the actor deliberately differ in gender and hair, so any identity leak is obvious | Generated |
| Demo | Headless Chromium in an iPhone viewport took a tall screenshot of ittsabus.com. Two slow vertical pans (booking form, then the "Tu nueva ruta al NORTE" banner) make a 6 s clip at 432×768 | Client website; the real screen recording replaces it in phase 3 |

## Run (clone mode)

1. **Research:**
   - `scene_detect` found the hook/demo cut at 4.458 s;
   - `video_trimmer` cut the hook to 0–3 s;
   - `frame_sampler` took 9 frames.
2. **Performance Profile:**
   - the hand stays frozen over the mouth the whole time;
   - the eyes glance off-camera, then widen with the brows raised at about 2–3 s;
   - the head barely moves;
   - the creator never lowers the hand and never speaks.
3. **Clean frame:** `google_imagen` edit (`gemini-2.5-flash-image`) removed the text and kept the framing. OK.
4. **Identity swap** [clean frame, actor]:
   - `gemini-2.5-flash-image` failed: it returned the source woman unchanged;
   - `gemini-3.1-flash-image` succeeded: the actor appears with the same pose, hoodie, light and room.
   The asset director now records this lesson.
5. **A/B motion:** Seedance 2.5 on WaveSpeed, 480p, 4 s, no audio, from the same swapped still.
6. **Edit and compose:**
   - the winning clip was trimmed to a 3.0 s hook and normalized to 432×768;
   - 3 texts were drawn with FFmpeg drawtext (white with a black outline, lowercase, centered);
   - `video_stitch` made a hard cut to the demo.
   No video was regenerated for the text rotations.

## Validation table

| Mode | motion_mode | Estimated cost | Time | Actor identity preserved? | Observations |
|---|---|---|---|---|---|
| clone | reference_video | $0.88 (3.08 s ref billed as 4 s + 4 s out, at $0.11/s) | 198 s | **Yes** (`assets/video/A_reference_video.mp4`, every frame; no trace of the source woman) | Gaze darts follow the source. The model reframed tighter than the still (extreme close-up) and changed the background slightly. 480×854 |
| clone | image_only | $0.72 (4 s at $0.18/s) | 155 s | **Yes** (`assets/video/B_image_only.mp4`) | Keeps the still's exact framing. The scripted profile (side glance → widen → back to lens, hand frozen) was followed closely. 478×856, so it needs a scale and crop to 9:16 |
| 3 text rotations | image_only (winner) | $0 | <5 s each | Yes | `renders/ittsa-s01-t{1,2,3}.mp4` |

Every render was checked with ffprobe and with sampled frames:
- 432×768, SAR 1:1, 24 fps, 9.0 s (3 s hook + 6 s demo), no audio;
- the hard cut lands exactly at frame 72;
- the text is readable, including accents, `→` and `°`;
- no source text and no source face remain.

**Texts used.** Each claim is backed by the ITTSA site:
1. "pov: compras tu pasaje de bus desde el celular". The site sells tickets online.
2. "nadie me dijo que había bus lima → lambayeque a las 7:30 pm". From the site's route banner.
3. "cuando ves que hay sofá cama 160° para viajar al norte". From the site banner.

None claims a price, a result or a personal history, so none is a fictional testimonial. Text 2 is a first-person reaction; I marked it low risk, pending human review.

**Total estimated spend:** about $1.91.
- 5 images at $0.039.
- 1 Nano Banana 2 image: `google_imagen` returns no estimate for it; about $0.07 by list price.
- Source clip: $0.048.
- A: $0.88.
- B: $0.72.

In phase 01, WaveSpeed billed about 10 % below the estimate. Budget: $4.

## Recommendation: reference_video vs image_only

In this run the README's warning did not reproduce: `reference_video` did not leak the source face. This holds as long as identity is solved in the still first, which was the decisive step: the face swap. Even so, **image_only won this test**:
- it costs 18 % less, and the gap grows with longer source hooks, because reference input seconds are billed;
- it kept the approved still's framing, room and light exactly;
- when the hook is a held gesture with eye micro-acting (the profile the original SKILL calls the winner), an explicit timing prompt reproduces it well.

`reference_video` remains the better choice when the source has complex choreography (hand transitions, head moves, camera moves) that is hard to describe in text.

**Proposal:** keep both modes. Make `image_only` the default for frozen-gesture profiles, and use `reference_video` when the Performance Profile shows a gesture *transition*. The manifest still defaults to `reference_video`, as the spec required, until the owner decides.

## Gaps found in OpenMontage

| Gap | Impact | Proposed solution |
|---|---|---|
| `provider_menu_summary()` is slow: the ComfyUI availability probes block for a while. The devAI saw this as a hang | Preflight takes long, but it completes (verified) | Separate upstream fix: cache or parallelize the availability probes, or add a scoped preflight per pipeline. Not a blocker |
| `google_imagen.estimate_cost` returns no number for `gemini-3.1-flash-image` | The budget guard cannot price the swap | Add a per-image list price to the tool's table |
| `video_trimmer` cut is not frame-exact (3.0 s requested, 3.083 s produced) | The reference video is billed one extra second ($0.11) | Re-encode cuts with `-t` after `-ss`, or trim to the frame count |
| Seedance i2v at 480p outputs 478×856 (it follows the input image), not exact 9:16 | Compose has to scale and crop | Already documented in compose-director; consider a `normalize_9x16` helper |
| Two-image swap with `gemini-2.5-flash-image` silently returns the source person | Risk of shipping the creator's face | The asset director now pins `gemini-3.1-flash-image` and requires a visual comparison |
| The runtime contract tests failed for silent-ugc (proposal and compose had to name `render_runtime`, `hyperframes` and `render_runtime_selection`) | `pytest -k "pipeline or manifest or contract"`: 2 failures | Fixed in both directors. Now 1590 passed |
