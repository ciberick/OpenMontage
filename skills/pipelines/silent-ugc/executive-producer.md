# Executive Producer — Silent UGC

## When to Use
For a TikTok app ad inspired by a source hook, or an account of 10–20 independent ads with one actor. Clone produces one deliverable. This is a beta pipeline; explain that before production.

## Prerequisites
Read `pipeline_defs/silent-ugc.yaml`, all seven directors here, `meta/checkpoint-protocol` and `meta/reviewer`. Discover tools through the registry and present `provider_menu_summary()`; audit each stage with `get_stage_tools`, capability coverage and uncovered capabilities. A local source removes the download requirement, not the analysis requirement.

## Process
1. Initialize `projects/<id>/` using `init_project(..., pipeline_type="silent-ugc")` and open Backlot. Resume with `get_next_stage` and existing partial progress.
2. Execute research → proposal → scene_plan → assets → edit → compose → publish, reading the director before each stage. Use existing canonical schemas, not a Python orchestrator. Write `in_progress` on entry, review before checkpointing.
3. Track mode, motion_mode (default `reference_video`), actor provenance, source, owned demo, scene IDs, text IDs, selected routes and budget. Identity is solved in the still before animation.
4. The proposal's scene × gesture × text matrix is the inventory. Scene IDs represent independent exports, not one long montage. Text-only variants share a motion asset. Never concatenate the account scenes together.
5. Before every paid call: estimate_cost on the selected route with exact inputs; reserve within the project ceiling; announce tool/provider/model, estimate and sample/batch scope. Reconcile results, including possibly billed failures. Include image passes and retries: Arcads free-image pricing does not transfer. Validation is capped at USD 4, video at 480p. Stop before exceeding the ceiling.
6. Assets must produce one scene first. Record sample approval before batching; review all scene assets again at the final assets gate. After each asset/export refresh `metadata.partial_progress` with completed scene IDs, asset IDs, output paths, costs and task IDs. Check file existence and provenance before skipping on resume.
7. Stop and ask on missing tools, endpoint differences, upstream bugs, or source-face leakage. Do not silently change provider/model/runtime or turn motion into stills. Do not resubmit an unresolved paid task.

## Quality Gate
Every canonical artifact validates; every scene has an actor-owned identity, a 2–4 second silent hook, no residual source text, and a hard cut to the user's demo. Compliance decisions are append-only `decision_log` entries.

## Common Pitfalls
Copying a source person's identity, overacting, billing every text rotation as a new video, assuming preferred_provider guarantees routing, or using the source demo.

## Gate Reminder
Proposal, scene_plan, assets and publish require human approval. Write `awaiting_human`, present evidence and end the turn. Explicit full-run preauthorization must be recorded under `approval_policy`; never infer approval from silence. Publish here means delivery packaging, not permission to upload.
