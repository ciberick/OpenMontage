# Compose Director — Silent UGC

## When to Use
Export one silent vertical MP4 per approved scene/text variant.

## Prerequisites
Approved proposal, scene_plan and assets; canonical edit_decisions. Read render_report and final_review schemas and tool agent_skills.

## Process
1. Resume from metadata.partial_progress; verify existing successful exports before skipping. Iterate per scene_id and text_id, not one account montage.
1b. Route by the approved `render_runtime` from edit_decisions. For this format it is normally FFmpeg standalone (drawtext + video_stitch). If the proposal approved Remotion or HyperFrames instead, render with that runtime; never switch runtime silently. If hyperframes was chosen but is unavailable, stop and ask.
2. Use the approved runtime for overlays via video_compose, or approved standalone FFmpeg text processing; use video_stitch for [texted hook, owned demo]. Match dimensions, fps, pixel format, codec and sample aspect ratio before joining. Use 9:16 (e.g. 480×854 requires padding/cropping to an exact ratio or an exact 9:16 canvas such as 432×768); do not stretch faces. Respect the provider's 480p generation setting during validation and report actual dimensions separately.
3. Output `projects/<id>/renders/<scene_id>-<text_id>.mp4`. Refresh partial_progress after every export with scene ID, text ID, paths, succeeded/failed jobs and cost. Preserve successful exports on failure; stop and surface blocking tool bugs rather than silently switching runtime.
4. Probe each export with ffprobe: dimensions and SAR give 9:16, duration equals hook+demo within one frame, fps/codec valid, no audio. Verify a clean hard cut by sampling just before/after the boundary; sample opening, middle, peak and last hook frames with frame_sampler. Inspect actual text legibility, source-text absence, hands and actor identity against reference and source.
5. Write schema-valid render_report and final_review with probe data and frame evidence for every variant. For the A/B validation, record clone mode, motion_mode, exact inputs, estimate/billed costs separately, wall time, identity yes/no with evidence, motion accuracy and observations. Never claim actor identity from ffprobe alone.
6. Rotate three texts over the winner without another video generation. Track shared motion_asset_id to demonstrate reuse. Render checks must pass before publish.

## Quality Gate
All independent exports pass dimensions, hook length, cut and text checks. Identity is visually verified; final_review.status is pass. Actual bills are not inferred from ToolResult's catalog estimate.

## Common Pitfalls
Stream-copying incompatible sources, portrait dimensions without checking aspect ratio, inspecting only the input clip, or reporting a render as reviewed without sampling it.

## Gate Reminder
Automatic checkpoint after self-review; continue to publish packaging. Failed identity or unresolved compliance stops delivery.
