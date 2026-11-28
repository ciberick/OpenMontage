# Research Director — Silent UGC

## When to Use
Before proposing an app hook or choosing acting prompts.

## Prerequisites
App store/landing link, goal (installs, trials or awareness), source URL or local MP4, actor and user's own demo. Search the project first; ask only for missing inputs. Read tool `agent_skills` before use.

## Process
1. Inspect the app page: category, supported features, audience, pricing and reviews, separating facts from opinions. Cite URLs and dates in schema-valid `research_brief`. Do not invent an app benefit from a filename.
2. Inspect all supplied media and write canonical `source_media_review` with probes, content summary and planning implications. Record source URL/local provenance, permission basis, actor origin and demo ownership. Actor should be frontal, well lit, at least 700 px; validation must use a generated face, never a real person's photo.
3. For URL input, use registry `video_downloader` (`max_resolution: 480p` in validation), with bounded retries for transient TikTok challenge errors. Local equivalent MP4 is supported. Do not automatically bypass unavailable tools.
4. Use `scene_detect`, visually confirm the first hook/demo boundary, and cut a frame-accurate silent hook with `video_trimmer`. It must last 2–4 seconds. Keep the source demo out of deliverable assets.
5. Use `frame_sampler` and inspect all hook frames (batch extraction if needed). Record frame paths/timestamps and observations for the scene director: initial hand position, hold/transition, peak 1–10 intensity, eye choreography, head amplitude and actions never performed. Do not infer these from a single still. Silent sources need no invented transcript.
6. Record at least three distinct app-relevant angles for the proposal; preserve format and movement, not the source face or its claims.

## Quality Gate
Research and source review validate against existing schemas. Source hook boundaries and ownership are grounded, and the demo is 5–8 seconds for validation.

## Common Pitfalls
Downloading a whole profile without selecting a source, treating scene score as visual confirmation, retaining source audio, or assuming a public video grants unrestricted reuse rights.

## Gate Reminder
Research is automatic after self-review; checkpoint `completed` and continue to proposal. Missing rights or tools are blockers, not implicit permission to substitute.
