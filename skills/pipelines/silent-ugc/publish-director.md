# Publish Director — Silent UGC

## When to Use
Package reviewed files for the human publisher; this stage never uploads automatically.

## Prerequisites
Passing final_review, render_report, approved proposal and append-only decision_log. Read publish_log schema. Verify current official FTC and TikTok policies rather than copying old legal assertions.

## Process
1. Build a handoff catalog in publish_log.metadata with scene_id, text_id, motion_asset_id, final file, hook duration, source/provenance, actor rights, demo rights and frame evidence. Include costs and failed/excluded variants, and preserve intermediates privately in project assets.
2. Re-check actor is generated or licensed; validation uses a generated actor. Inspect final frames for source-face likeness and source text. The source provides format and movement only; its face and demo cannot be shipped. Stop and ask if the face resembles the creator.
3. Re-review EVERY delivered hook claim: prices, results, comparisons and first-person use/history. Flag fictional testimonials for human review against FTC guidance; revise or withhold unresolved claims. A synthetic actor label does not substantiate claims. Include supporting URLs, dates, reviewer and disposition.
4. Include an explicit reminder to enable TikTok's AI-generated-content label for realistic AI actors, with a link to the current policy and review date. Include commercial/promotional disclosure requirements applicable to the post; do not imply AI disclosure replaces those.
5. Append decisions for actor-rights verification, source exclusion, claim review and AI labeling to decision_log using stable category/subject pairs on revision. Do not overwrite approval history.
6. Package MP4s, ready-to-paste reviewed texts, provenance/rights record and compliance checklist. Mark distribution pending human action; do not claim something was posted.

## Quality Gate
Schema-valid publish_log and decision_log; every delivered file passes final_review, rights and claim checks; disclosure reminders are visible in the delivery package.

## Common Pitfalls
Delivering a creator-like face, assuming a disclaimer cures a false testimonial, losing text-to-file mapping, or treating this gate as authorization to post.

## Gate Reminder
Mandatory gate: write awaiting_human, show package and compliance checklist, END TURN. Only mark completed after explicit approval; external publishing requires its own authorization.
