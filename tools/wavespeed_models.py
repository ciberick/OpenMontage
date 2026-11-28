"""WaveSpeed AI video model catalog, read by `tools/video/wavespeed_video.py`.

The tool has no per-model code: it resolves, validates, builds the payload and
estimates cost from these entries. Adding a model means adding an entry.

The key of each entry is the exact model path, i.e. the part of the submit URL
after `https://api.wavespeed.ai/api/v3/`.

Entry schema (see `_video_spec` for defaults)
---------------------------------------------
family            Groups sibling routes, e.g. "bytedance/seedance-2.5".
model_version     Value a caller may pin with `model_version`.
operation         "text_to_video" | "image_to_video" | "reference_to_video".
variant           "standard", "turbo", ... (callers pick with `model_variant`).
                  (family, operation, variant) must be unique.
cost_per_second   USD per second: {resolution: rate}, or one number for a flat
                  rate. This is the price with the API's default `generate_audio`.
cost_per_second_no_audio
                  Same shape; only when `generate_audio=False` changes the price.
reference_video_billing
                  Only when reference videos change the price: reduced
                  `cost_per_second`, `min_seconds_per_clip`, `max_total_seconds`
                  and `min_billed_output_fraction` (numerator, denominator).
                  Billed seconds = billed reference input + output.
durations         Allowed whole seconds.        default_duration
resolutions       Allowed values, as sent.      default_resolution
ratio_key         API field for the aspect ratio, or None when the model has
                  none (the output follows the input image).
ratios            Allowed values.
default_ratio     Sent when the caller gives none; None sends nothing.
media_style       "none" (prompt only), "frames" (first frame required, last
                  frame optional) or "references" (at least one reference).
media_fields      Canonical slot -> API field. Frames: "first_frame",
                  "last_frame". References: "images", "videos", "audios".
                  A slot that is absent is rejected, never silently dropped.
scalar_fields     Reference API fields that take one string instead of a list
                  (set the matching media_limits value to 1).
media_limits      Max items per reference slot.
optional_fields   Inputs forwarded unchanged when present; same name in the API.
price_source      Doc URL the price and schema were read from.
price_checked     Date (YYYY-MM-DD) they were read.

How to add a family (for example Kling or Wan)
----------------------------------------------
1. Open the official doc of every route you add
   (https://wavespeed.ai/docs/docs-api/<vendor>/...) and verify, never guess:
   * the exact model path;
   * prompt and media field names (Kling-style models do not necessarily call
     the last frame `last_image`), which media is required, and whether a media
     field takes a string or a list;
   * allowed durations (often an enum such as 5/10, not a range), resolutions
     (some models have none: use `resolutions=()`), aspect ratios, and the field
     name for the ratio;
   * optional fields (`negative_prompt`, `guidance_scale`, `seed`, `sound`, ...)
     and their exact names: list them in `optional_fields`;
   * price per second for each resolution, with and without audio, and how
     reference or input video is billed. Record URL and date.
2. Add the entries with `_video_spec`. A media slot or a billing rule that the
   schema above cannot express is the only reason to touch the tool.
3. Add one payload test per family in `tests/tools/test_wavespeed_video.py`
   (copy `TestNewFamilyIsOnlyACatalogEntry`): assert the submit URL, the exact
   JSON body for each operation, and `estimate_cost`.
4. Optional inputs the tool does not yet declare can be sent through
   `extra_params`; add them to `input_schema` only for discoverability.
5. Run one real generation (<= USD 1, lowest resolution) and compare the billed
   amount (`POST /api/v3/billings/search`) with `estimate_cost`.
"""

from __future__ import annotations

from typing import Any

DEFAULT_FAMILY = "bytedance/seedance-2.5"

_DOCS = "https://wavespeed.ai/docs/docs-api/bytedance/bytedance-"
_CHECKED = "2026-11-28"


def _video_spec(
    family: str,
    operation: str,
    cost_per_second: dict[str, float] | float,
    *,
    durations: tuple[int, ...],
    price_source: str,
    price_checked: str,
    default_duration: int = 5,
    resolutions: tuple[str, ...] = (),
    default_resolution: str | None = None,
    ratio_key: str | None = None,
    ratios: tuple[str, ...] = (),
    default_ratio: str | None = None,
    media_style: str = "none",
    media_fields: dict[str, str] | None = None,
    scalar_fields: tuple[str, ...] = (),
    media_limits: dict[str, int] | None = None,
    optional_fields: tuple[str, ...] = (),
    variant: str = "standard",
    model_version: str | None = None,
    cost_per_second_no_audio: dict[str, float] | float | None = None,
    reference_video_billing: dict[str, Any] | None = None,
) -> dict[str, Any]:
    return {
        "family": family,
        "model_version": model_version,
        "operation": operation,
        "variant": variant,
        "cost_per_second": cost_per_second,
        "cost_per_second_no_audio": cost_per_second_no_audio,
        "reference_video_billing": reference_video_billing,
        "durations": durations,
        "default_duration": default_duration,
        "resolutions": resolutions,
        "default_resolution": default_resolution,
        "ratio_key": ratio_key,
        "ratios": ratios,
        "default_ratio": default_ratio,
        "media_style": media_style,
        "media_fields": media_fields or {},
        "scalar_fields": scalar_fields,
        "media_limits": media_limits or {},
        "optional_fields": optional_fields,
        "price_source": price_source,
        "price_checked": price_checked,
    }


# ---------------------------------------------------------------------------
# Seedance 2.5
#
# The doc pages show two prices per cell ($0.18 and $0.162). Real charges on
# 2026-11-28 matched the lower one (4 s i2v 480p: $0.648; 3 s reference + 4 s
# output: $0.693). The discount is unlabelled and may end, so estimates keep the
# higher price and read about 11% above the bill. 1.5 Pro billed at list price.
# ---------------------------------------------------------------------------
_SEEDANCE_25 = "bytedance/seedance-2.5"
_S25_RATES = {"480p": 0.18, "720p": 0.36, "1080p": 0.90, "4k": 1.80}
_S25_TURBO_RATES = {"720p": 0.20, "1080p": 0.22}
_S25_REFERENCE_BILLING = {
    "cost_per_second": {"480p": 0.11, "720p": 0.22, "1080p": 0.55, "4k": 1.10},
    "min_seconds_per_clip": 2,
    "max_total_seconds": 30,
    "min_billed_output_fraction": (2, 3),
}
_S25_RATIOS = ("16:9", "9:16", "4:3", "3:4", "1:1", "21:9")
_S25_DURATIONS = tuple(range(4, 31))
_FRAMES = {"first_frame": "image", "last_frame": "last_image"}
_REFERENCES = {
    "images": "reference_images",
    "videos": "reference_videos",
    "audios": "reference_audios",
}


def _seedance_25(operation: str, suffix: str, **extra: Any) -> dict[str, Any]:
    turbo = suffix.endswith("-turbo")
    frames = operation == "image_to_video"
    return _video_spec(
        _SEEDANCE_25,
        operation,
        _S25_TURBO_RATES if turbo else _S25_RATES,
        model_version="2.5",
        variant="turbo" if turbo else "standard",
        durations=_S25_DURATIONS,
        resolutions=tuple(_S25_TURBO_RATES if turbo else _S25_RATES),
        default_resolution="720p",
        # image-to-video has no aspect ratio field: it follows the input image.
        ratio_key=None if frames else "aspect_ratio",
        ratios=() if frames else _S25_RATIOS,
        default_ratio=None if frames else "16:9",
        optional_fields=("generate_audio",) if turbo else ("generate_audio", "output_format"),
        price_source=f"{_DOCS}seedance-2.5-{suffix}",
        price_checked=_CHECKED,
        **extra,
    )


VIDEO_MODELS: dict[str, dict[str, Any]] = {
    f"{_SEEDANCE_25}/text-to-video": _seedance_25("text_to_video", "text-to-video"),
    f"{_SEEDANCE_25}/text-to-video-turbo": _seedance_25(
        "text_to_video", "text-to-video-turbo"
    ),
    f"{_SEEDANCE_25}/image-to-video": _seedance_25(
        "image_to_video", "image-to-video", media_style="frames", media_fields=_FRAMES
    ),
    f"{_SEEDANCE_25}/image-to-video-turbo": _seedance_25(
        "image_to_video", "image-to-video-turbo", media_style="frames", media_fields=_FRAMES
    ),
    f"{_SEEDANCE_25}/reference-to-video": _seedance_25(
        "reference_to_video",
        "reference-to-video",
        media_style="references",
        media_fields=_REFERENCES,
        media_limits={"images": 30, "videos": 10, "audios": 10},
        reference_video_billing=_S25_REFERENCE_BILLING,
    ),
    # -----------------------------------------------------------------------
    # Seedance 1.5 Pro. Its doc page carries a retirement notice (checked
    # 2026-11-28): generations "may fall back to alternative models without
    # notice". Never the default; prefer 2.5 for anything that matters.
    # -----------------------------------------------------------------------
    "bytedance/seedance-v1.5-pro/image-to-video": _video_spec(
        "bytedance/seedance-v1.5-pro",
        "image_to_video",
        {"480p": 0.024, "720p": 0.052, "1080p": 0.104},
        cost_per_second_no_audio={"480p": 0.012, "720p": 0.026, "1080p": 0.052},
        model_version="1.5",
        durations=tuple(range(4, 13)),
        resolutions=("480p", "720p", "1080p"),
        default_resolution="720p",
        ratio_key="aspect_ratio",
        ratios=("21:9", "16:9", "4:3", "1:1", "3:4", "9:16"),
        media_style="frames",
        media_fields=_FRAMES,
        optional_fields=("generate_audio", "camera_fixed", "seed"),
        price_source=f"{_DOCS}seedance-v1.5-pro-image-to-video",
        price_checked=_CHECKED,
    ),
}


def find_models(family: str, operation: str, variant: str) -> list[str]:
    """Model paths matching a route. Read live so added entries are picked up."""
    return [
        model_id
        for model_id, spec in VIDEO_MODELS.items()
        if (spec["family"], spec["operation"], spec["variant"]) == (family, operation, variant)
    ]


def operation_routes() -> dict[str, dict[str, str]]:
    """family -> operation[_variant] -> model path."""
    routes: dict[str, dict[str, str]] = {}
    for model_id, spec in VIDEO_MODELS.items():
        key = spec["operation"]
        if spec["variant"] != "standard":
            key = f"{key}_{spec['variant']}"
        routes.setdefault(spec["family"], {})[key] = model_id
    return routes
