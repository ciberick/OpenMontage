# Proposal Director — Silent UGC

## When to Use
Before generating any paid asset.

## Prerequisites
Schema-valid `research_brief` and `source_media_review`; registry availability and estimates. Read `schemas/artifacts/proposal_packet.schema.json` and `decision_log.schema.json`.

## Process
1. Present at least three distinct concept options as required by the canonical proposal schema. Select clone (one export) or account (normally 10–20) with explicit count. Store `mode`, `motion_mode`, actor provenance, source hook, owned demo and variant matrix in `proposal_packet.metadata`.
2. Matrix rows contain scene_id, motion_asset_id, text_id, text, gesture, room, light, wardrobe, hook duration and source. Text-only rows share motion_asset_id. Show which rows require new stills/videos versus free local text renders.
3. Propose 10–20 hooks across seven angles: human-alternative price comparison, confession, gatekeeping, mistake callout, beginner anxiety, convenience/laziness, transformation. Keep each under 12 words, casual lowercase, with a curiosity gap. These are creative categories, not licenses to make claims.
4. Review each text for factual support and fictional first-person testimony, including prices, results and elapsed-use claims. Flag or rewrite unsupported statements; never present the generated actor as a real customer. Document evidence, reviewer and disposition for every claim. Consult current FTC endorsement/testimonial guidance and TikTok AI-content policy, retaining links and review date. Require TikTok AI labeling in the handoff.
5. Verify generated/licensed actor rights and owned demo permission. No unlicensed real face. Log actor rights, source-use scope, claim review and AI labeling as separate `decision_log` decisions. Any resemblance to the source creator requires stopping and asking.
6. Default motion_mode is `reference_video`; also offer `image_only`. The original README warns that reference video leaks identity; its SKILL recommends that route. Neither is a universal fact. Test the same still/scene on both routes and inspect frames before choosing. Show exact selected routes, cost per image/video and input-video billing from estimate_cost. Never reuse Arcads credit prices.
7. Use image_selector with Google native Gemini reference editing preferred; video_selector with WaveSpeed Seedance 2.5 preferred. Discover fallback tools from the manifest and registry; switching needs approval. Verify the selector's selected route before spending (explicit tool/provider pin if required).
8. Runtime: present both render runtimes that are available (Remotion and hyperframes), with brief-specific tradeoffs, plus FFmpeg standalone for local trim/text/concat. Recommend FFmpeg for this simple silent cut when appropriate, but wait for explicit approval and log the options and the choice as a `render_runtime_selection` decision in decision_log. Resolve music explicitly: silent validation has no voice, music or generated audio. Record composition mode and delivery promise; keep the approved render_runtime consistent in production_plan and edit_decisions.

## Quality Gate
Schema-valid proposal has the matrix, rights and claim review, per-item estimate, full ceiling and explicit approval. No unresolved testimonial claims or source likeness.

## Common Pitfalls
Approving only a count without a scene/text matrix; treating fictional confession as authentic evidence; assuming images are free; silently choosing a fallback.

## Gate Reminder
Mandatory human gate: checkpoint `awaiting_human`, present full plan, actor, compliance and cost, then END TURN. Only explicit approval permits assets after the scene_plan gate.
