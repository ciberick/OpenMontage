# Asset Director — Silent UGC

## When to Use
After scene_plan approval, to solve identity in stills then animate.

## Prerequisites
Approved proposal and scene_plan, registry selectors, exact model availability and Layer 3 agent_skills for the selected tools. Read provider contracts; outputs go under `projects/<id>/assets/`. Use existing asset_manifest schema and scene linkage.

## Process
1. Resume from checkpoint metadata.partial_progress. Key each still/motion asset by actor reference, scene settings, profile, model and motion_mode. A new text does not invalidate that key.
2. Create ONE scene first. Route image_selector to a native reference-editing image model (Google preferred); pass image_paths, not an unsupported image reference to a text-only model. Either generate actor in a fresh scene from its generated/licensed reference or reconstruct the source still then replace identity with two inputs [clean frame, actor]. Inspect the final still before any paid animation. A clean source still is an internal intermediate and must never ship.
   Validated 2026-11-28: `gemini-2.5-flash-image` returned the source person unchanged on the two-image identity swap, while `gemini-3.1-flash-image` swapped correctly. Use `gemini-3.1-flash-image` (or a stronger native model) for the swap, pin `model` explicitly and always compare the result against the source frame before animating.
3. Adapted prompt recipes from the MIT source linked below:

   **Clean frame** (source first frame): Recreate the first image exactly: same vertical selfie framing, same camera angle, same pose and hand position, same clothing, same [lighting], same background, same amateur iPhone front-camera quality with mild sensor noise and soft compression. Remove all text overlays so the image is completely clean of text. Keep real skin texture, uneven lighting, no beautification, no retouching.

   **Identity replacement** (inputs [clean frame, actor reference]): Face swap. The first image is a raw TikTok video frame. The second image shows the target person. Replace the person's face in the first image with the face of the person from the second image so it is unmistakably the same person as image two: their exact facial structure, skin tone, eye colour, lips, and hair colour and length. Everything else stays identical: the pose, the expression, the clothing, the background, the framing, and the amateur iPhone quality with sensor noise and compression. Do not beautify, do not smooth the skin, do not change the lighting.

   **New room** (actor reference): Keep this actor's exact identity and hair. Place them in [room], wearing [wardrobe], under [light], holding [initial pose]. Extreme-close amateur front-camera selfie, uneven light, natural skin texture, sensor noise and compression; no text, beauty retouch or color grade.

4. For motion_mode `reference_video`, use video_selector, operation `reference_to_video`, selected WaveSpeed Seedance 2.5 route by default, reference_image_paths=[approved actor scene still], reference_video_paths=[silent source hook], resolution=480p, generate_audio=false, aspect_ratio=9:16. Inspect supported aliases and permitted durations in the selected provider's contract. Do not send first_frame_path on its references route.

   **Motion transfer**: The person in the output is the person from the reference image: keep their exact face, skin tone, eyes, eyebrows, and hair, and keep their room, outfit, and lighting. Everything else comes from the reference video. Reproduce that performance exactly: the same eye movement and gaze, the same hand movement and position, the same head movement, the same expression and timing, and the same handheld camera move. Keep the raw amateur TikTok front-camera look. Vertical 9:16, no text on screen.

5. For motion_mode `image_only`, use operation `image_to_video` with reference_image_path=the SAME approved actor still. Omit ALL video references. Translate the measured Performance Profile into explicit pose/eye/hand/head timing, holding gesture and negative actions; start at about 30% acting intensity. Keep identity, room, wardrobe and raw look. This tests the README's alternative without confusing it with reference_to_video containing only an image.
6. Before EVERY paid call, including each image pass or retry, run estimate_cost with exact selected route inputs; account for input-video seconds plus output, reserve budget and announce tool/provider/model and cost. Arcads image passes were free; these are not. No unbounded regenerations. Keep request/task IDs and distinguish estimate from billed cost.
7. Sample start/middle/end and peak-motion frames with frame_sampler; compare to actor reference, final still AND source creator. Record evidence paths in asset_manifest.metadata.identity_checks. Stop and ask if source likeness survives or returns. Also check hands, gaze, no residual text and no beautification. Present ONE scene for approval before the account batch; save sample status under partial_progress. Then generate remaining unique motion assets only.
8. Register clean still, actor still and clip provenance, scene mapping and costs. Update partial_progress after each asset (including shared motion_asset_id and completed scene IDs). Never regenerate a successful asset on resume without a changed specification.

## Quality Gate
Final face is the actor, not the creator. Still is clean of source text; clip matches profile, is silent and ready to trim. All assets have provenance and valid manifest entries.

## Common Pitfalls
Asking video prompts to fix a wrong still; leaking original face; sending first-frame fields to reference routes; relying on preferred_provider without checking the actual selection; pricing reference input as free.

## Gate Reminder
Sample approval precedes batch. Full assets checkpoint is `awaiting_human`; present filmstrip, evidence and cost, then END TURN before edit/compose.

## Attribution
Prompt recipes and acting libraries adapted from Jason Lee's [silent-ugc](https://github.com/jasonlee-breadcrumb/silent-ugc), MIT; see `docs/humming/SILENT_UGC_ATTRIBUTION.md`. README and SKILL disagree about reference-video identity: preserve both routes and measure rather than assume.
