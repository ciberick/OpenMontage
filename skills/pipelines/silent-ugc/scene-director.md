# Scene Director — Silent UGC

## When to Use
After proposal approval, before still or motion generation.

## Prerequisites
Approved proposal matrix and frame-by-frame hook observations. Canonical `scene_plan.schema.json`; `frame_sampler` for additional evidence.

## Process
1. Write `scene_plan.metadata.performance_profile`: source hook path, fps and frame evidence, initial_hand_position, gesture_hold_or_transition, peak_intensity_1_to_10, gaze_choreography, head_amplitude, never_does. Tie observations to timestamps. Include camera drift and starting pose.
2. Prefer the observed frozen gesture with eye micro-acting around 30% intensity over an invented emotional arc. If the source really transitions, preserve the observed timing rather than imposing a freeze.
3. Each account variant is a scene with canonical `id` equal to its stable scene_id, type `generated`, description and local start_seconds/end_seconds. Store richer per-variant data in `scene_plan.metadata.variants[scene_id]`; the scene schema forbids arbitrary per-scene metadata. Local timelines may all start at zero because these are independent exports. Store hook_seconds, demo path, total duration, motion_asset_id, text_id, still references and motion_mode in that map.
4. Choose one gesture per scene: hand over mouth; finger to lips; palm forward; eyes closed then open; hand held near mouth; hair adjustment with glance away; lean in; eye roll into smirk. Match the source profile rather than combining every gesture.
5. Rotate room/light: dim warm bedroom; purple-blue LED bedroom; daylight bedroom; sunny room; cafe/patio; morning kitchen; parked car; bathroom mirror; couch/blanket; winter outdoors. Rotate hoodies, tanks, casual tops, nails, rings or watch. Keep the same facial identity and hair.
6. Specify extreme-close selfie framing at arm's length, uneven light, real skin texture, mild sensor noise/compression and handheld drift. No beautification or cinematic grade. Reserve a safe text zone, 2–3 centered lines, without obscuring eyes or app controls.
7. Set hook length 2–4 seconds, hard cut to the user's demo, 9:16. Generation may exceed the hook if the selected endpoint has minimum durations; price that full duration and trim in edit. Specify identity in the still before animating.

## Quality Gate
Schema-valid scene_plan; every matrix row maps to an ID and owned demo, profile has timestamped evidence and negative actions, text-only variants share a motion asset.

## Common Pitfalls
Using scene index as a mutable ID, one continuous account montage, unsupported arbitrary scene fields, or dramatic head/hand motion absent from the source.

## Gate Reminder
Write `awaiting_human`, show profile and scene matrix, END TURN. Approval is required before assets.
