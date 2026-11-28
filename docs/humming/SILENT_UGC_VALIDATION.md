# Phase 02 — implementation ready, validation blocked

Branch: `feat/silent-ugc-pipeline`. No phase 01 files changed. No push, merge or PR.

## Implementation

- New `pipeline_defs/silent-ugc.yaml` and eight directors under
  `skills/pipelines/silent-ugc/`.
- Existing canonical artifact schemas reused; no helper/orchestrator or new schema.
- Added routing to AGENT_GUIDE and video-reference-analyst.
- Offline contracts in `tests/contracts/test_silent_ugc_pipeline.py`.
- MIT source attribution in `SILENT_UGC_ATTRIBUTION.md`.
- Installed yt-dlp 2026.11.23 into the venv using uv (venv has no pip).
  Registry reports video_downloader, wavespeed_video and google_imagen available.

## Tests

Targeted command: `.venv/Scripts/python.exe -m pytest tests/contracts/test_silent_ugc_pipeline.py -q`

Result: `2 passed, 1 warning in 0.10s`. Warning: sandbox cannot write existing
pytest cache; pytest-asyncio also emits its existing unset-loop-scope deprecation.
`git diff --check` passed.

Required broad command was started with `-k "pipeline or manifest or contract"`
and cache disabled. It did not return results during the investigation and was
interrupted; a bounded diagnostic retry was also started. This is NOT a passing
full-suite result.

## Real validation

No paid generation calls made; total spend USD 0. No source actor image was
assumed to be generated merely from its filename. Existing phase 01 project
assets were inventoried, not modified or claimed as new phase 02 evidence.

| mode | motion_mode | cost | time | Actor identity + frame | Observation |
|---|---|---|---|---|---|
| clone | reference_video | USD 0 spent | not run | not measured | Preflight blocked |
| clone | image_only | USD 0 spent | not run | not measured | Preflight blocked |
| 3 text rotations | winner pending | USD 0 spent | not run | not measured | Requires A/B winner |

Keep reference_video as specified default; there is no new empirical basis yet
to recommend a winner. Prior phase 01 identity success supports trying that
route but is not a controlled comparison against image_only for this phase.

## Blocker and proposed next action

Global `registry.provider_menu_summary()` did not complete. A diagnostic with
`faulthandler.dump_traceback_later(25, exit=True)` stopped inside:

```
provider_menu_summary -> provider_menu -> comfyui_video.get_info
 -> operation_statuses -> tools/_comfyui/client.py:is_available
 -> requests.get -> urllib3 connection creation
```

Discovery and individual status queries complete. The client does specify a
five-second timeout, but the global menu repeats synchronous availability/model
probes; the exact cumulative delay and network cause remain unverified. Do not
label this a confirmed WaveSpeed bug or silently remove ComfyUI from the registry.

Proposed fix: investigate bounded/cached availability probes in the global
preflight in a separate upstream-fix commit, with offline coverage. Alternative:
user-approved scoped preflight for this pipeline's capabilities. Stopped before
paid validation per the user's explicit blocker rule; user decision required.

The pre-existing untracked `_tool_names_temp.txt` was preserved and is unrelated
to this change. All phase 02 implementation files are committed.
