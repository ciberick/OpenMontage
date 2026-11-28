"""WaveSpeed AI video generation, driven entirely by `tools/wavespeed_models.py`.

There is no per-model code here: routes, validation, payload field names and
prices all come from the catalog entry.
"""

from __future__ import annotations

import math
import time
from pathlib import Path
from typing import Any

from tools import wavespeed_client
from tools.base_tool import (
    BaseTool,
    Determinism,
    ExecutionMode,
    ResourceProfile,
    RetryPolicy,
    ToolResult,
    ToolRuntime,
    ToolStability,
    ToolStatus,
    ToolTier,
)
from tools.wavespeed_models import DEFAULT_FAMILY, VIDEO_MODELS, find_models, operation_routes

_OPERATIONS = ("text_to_video", "image_to_video", "reference_to_video")

# Input aliases, in priority order. They cover the names used by seedance_video,
# atlas_video and video_selector, so no adapter is needed.
_FIRST_FRAME_KEYS = (
    "first_frame_url", "image_url", "reference_image_url",
    "first_frame_path", "image_path", "reference_image_path",
)
_LAST_FRAME_KEYS = (
    "last_frame_url", "last_image_url", "end_image_url",
    "last_frame_path", "last_image_path", "end_image_path",
)
# For reference_to_video every value counts. Their order is the order the prompt
# refers to them (@Image 1, @Video 1, @Audio 1).
_REFERENCE_KEYS = {
    "images": (
        "reference_image_url", "reference_image_path", "image_url", "image_path",
        "reference_images", "reference_image_urls", "reference_image_paths",
    ),
    "videos": (
        "reference_video_url", "reference_video_path", "video_url", "video_path",
        "reference_videos", "reference_video_urls", "reference_video_paths",
    ),
    "audios": ("reference_audios", "reference_audio_urls", "reference_audio_paths"),
}
# Keys that unambiguously mean "reference conditioning" when no operation is given.
_REFERENCE_ONLY_KEYS = (
    "reference_images", "reference_image_urls", "reference_image_paths",
    "reference_videos", "reference_video_urls", "reference_video_paths",
    "reference_video_url", "reference_video_path",
    "reference_audios", "reference_audio_urls", "reference_audio_paths",
)
# Reported back in `ignored_params` when the chosen model has no such field.
_TUNING_KEYS = ("seed", "generate_audio", "camera_fixed", "output_format", "watermark")


def _is_remote(value: str) -> bool:
    return value.strip().lower().startswith(("http://", "https://"))


def _first(inputs: dict[str, Any], keys: tuple[str, ...]) -> str | None:
    return next((str(inputs[key]) for key in keys if inputs.get(key)), None)


def _collect(inputs: dict[str, Any], keys: tuple[str, ...]) -> list[str]:
    values: list[str] = []
    for key in keys:
        raw = inputs.get(key)
        if not raw:
            continue
        items = raw if isinstance(raw, (list, tuple)) else [raw]
        values.extend(str(item) for item in items if item)
    return list(dict.fromkeys(values))


class WavespeedVideo(BaseTool):
    name = "wavespeed_video"
    version = "0.1.0"
    tier = ToolTier.GENERATE
    capability = "video_generation"
    provider = "wavespeed"
    stability = ToolStability.BETA
    execution_mode = ExecutionMode.SYNC
    determinism = Determinism.STOCHASTIC
    runtime = ToolRuntime.API

    dependencies = ["env:WAVESPEED_API_KEY"]
    install_instructions = wavespeed_client.INSTALL_INSTRUCTIONS
    agent_skills = ["seedance-2-5", "seedance-2-0", "ai-video-gen"]
    # Tells video_selector this tool uploads local files itself.
    uploads_local_media = True

    capabilities = list(_OPERATIONS)
    supports = {
        "text_to_video": True,
        "image_to_video": True,
        "reference_to_video": True,
        "first_last_frame": True,
        "reference_image": True,
        "multiple_reference_images": True,
        "mixed_media_references": True,
        "native_audio": True,
        "custom_duration": True,
        "aspect_ratio": True,
        "multi_model_gateway": True,
    }
    provider_matrix = operation_routes()
    best_for = [
        "Seedance 2.5 text, image, and reference-to-video through one WaveSpeed key",
        "motion transfer from a reference video onto a character from reference images",
        "low-cost 480p drafts with exact per-model request validation and cost estimates",
    ]
    not_good_for = ["offline generation", "video editing or extension (not cataloged)"]
    fallback_tools = ["atlas_video", "seedance_video", "kling_video", "minimax_video"]
    quality_score = 0.86

    input_schema = {
        "type": "object",
        "required": ["prompt"],
        "properties": {
            "prompt": {
                "type": "string",
                "description": "For reference_to_video, cite assets as @Image 1, @Video 1, @Audio 1.",
            },
            "operation": {"type": "string", "enum": list(_OPERATIONS), "default": "text_to_video"},
            "model": {
                "type": "string",
                "description": (
                    "Exact model path or family id from get_info()['model_catalog']. "
                    f"Default family: {DEFAULT_FAMILY}."
                ),
            },
            "model_variant": {
                "type": "string",
                "description": "Route variant, e.g. standard (default) or turbo.",
            },
            "model_version": {
                "type": "string",
                "description": "Optional guard: fails if the resolved model is another version.",
            },
            "duration": {"type": ["integer", "string"], "default": 5},
            "aspect_ratio": {
                "type": "string",
                "description": "Ignored by image-to-video models that follow the input image.",
            },
            "resolution": {"type": "string", "description": "e.g. 480p, 720p (default), 1080p."},
            "generate_audio": {"type": "boolean", "description": "The API default is true."},
            "seed": {"type": "integer"},
            "camera_fixed": {"type": "boolean"},
            "output_format": {"type": "string", "enum": ["mp4", "mov"]},
            "first_frame_url": {"type": "string"},
            "first_frame_path": {"type": "string"},
            "last_frame_url": {"type": "string"},
            "last_frame_path": {"type": "string"},
            "image_url": {"type": "string", "description": "Alias of first_frame_url."},
            "image_path": {"type": "string", "description": "Alias of first_frame_path."},
            "reference_image_url": {"type": "string"},
            "reference_image_path": {"type": "string"},
            "last_image_url": {"type": "string"},
            "last_image_path": {"type": "string"},
            "end_image_url": {"type": "string"},
            "end_image_path": {"type": "string"},
            "reference_images": {"type": "array", "items": {"type": "string"}},
            "reference_image_urls": {"type": "array", "items": {"type": "string"}},
            "reference_image_paths": {"type": "array", "items": {"type": "string"}},
            "reference_videos": {"type": "array", "items": {"type": "string"}},
            "reference_video_url": {"type": "string"},
            "reference_video_path": {"type": "string"},
            "reference_video_urls": {"type": "array", "items": {"type": "string"}},
            "reference_video_paths": {"type": "array", "items": {"type": "string"}},
            "video_url": {"type": "string"},
            "video_path": {"type": "string"},
            "reference_audios": {"type": "array", "items": {"type": "string"}},
            "reference_audio_urls": {"type": "array", "items": {"type": "string"}},
            "reference_audio_paths": {"type": "array", "items": {"type": "string"}},
            "reference_video_durations": {
                "type": "array",
                "items": {"type": "number"},
                "description": (
                    "Seconds per reference video, for cost estimates of remote URLs. "
                    "Local files are probed; unknown lengths are billed at the 30s cap."
                ),
            },
            "extra_params": {
                "type": "object",
                "description": "Extra API fields. Cannot override validated ones.",
            },
            "poll_interval": {"type": "number", "default": 3.0},
            "poll_timeout": {"type": "number", "default": 600.0},
            "output_path": {"type": "string"},
        },
    }

    resource_profile = ResourceProfile(cpu_cores=1, ram_mb=512, disk_mb=500, network_required=True)
    # Only rate limits are safe to retry: a resubmitted task is billed again.
    retry_policy = RetryPolicy(max_retries=2, retryable_errors=["rate_limit"])
    idempotency_key_fields = [
        "prompt", "model", "model_variant", "operation", "duration", "resolution",
        "aspect_ratio", "generate_audio", "seed",
        *dict.fromkeys(
            _FIRST_FRAME_KEYS + _LAST_FRAME_KEYS
            + tuple(key for keys in _REFERENCE_KEYS.values() for key in keys)
        ),
    ]
    side_effects = [
        "writes video file to output_path",
        "uploads local reference media to WaveSpeed",
        "calls WaveSpeed API (paid)",
    ]
    user_visible_verification = [
        "Watch the generated clip for prompt fidelity, motion coherence, and audio",
        "For reference_to_video, compare identity against the images and motion against the video",
    ]

    def get_status(self) -> ToolStatus:
        if wavespeed_client.get_api_key():
            return ToolStatus.AVAILABLE
        return ToolStatus.UNAVAILABLE

    def get_info(self) -> dict[str, Any]:
        info = super().get_info()
        info["provider_matrix"] = operation_routes()
        info["model_catalog"] = {
            model_id: {
                "family": spec["family"],
                "operation": spec["operation"],
                "variant": spec["variant"],
                "cost_per_second": spec["cost_per_second"],
                "durations": list(spec["durations"]),
                "resolutions": list(spec["resolutions"]),
                "aspect_ratios": list(spec["ratios"]),
                "media_style": spec["media_style"],
                "price_source": spec["price_source"],
                "price_checked": spec["price_checked"],
            }
            for model_id, spec in VIDEO_MODELS.items()
        }
        return info

    def is_operation_available(self, operation: str) -> bool:
        return any(spec["operation"] == operation for spec in VIDEO_MODELS.values())

    def estimate_runtime(self, inputs: dict[str, Any]) -> float:
        return 180.0

    # ------------------------------------------------------------------
    # Resolution and validation
    # ------------------------------------------------------------------

    @staticmethod
    def _infer_operation(inputs: dict[str, Any]) -> str:
        if any(inputs.get(key) for key in _REFERENCE_ONLY_KEYS):
            return "reference_to_video"
        if _first(inputs, _FIRST_FRAME_KEYS + _LAST_FRAME_KEYS):
            return "image_to_video"
        return "text_to_video"

    def _resolve_model(self, inputs: dict[str, Any]) -> str:
        """Map model (path or family) + operation + variant to a catalog path."""
        requested = inputs.get("model")
        operation = inputs.get("operation")
        variant = inputs.get("model_variant")
        spec = VIDEO_MODELS.get(requested) if requested else None

        if spec:
            family = spec["family"]
            operation = operation or spec["operation"]
            variant = variant or spec["variant"]
        else:
            family = requested or DEFAULT_FAMILY
            if requested and requested not in {s["family"] for s in VIDEO_MODELS.values()}:
                raise ValueError(
                    f"Unknown WaveSpeed model {requested!r}. "
                    f"Choose one of {sorted(VIDEO_MODELS)}."
                )
            operation = operation or self._infer_operation(inputs)
            variant = variant or "standard"

        if spec and (spec["operation"], spec["variant"]) == (operation, variant):
            resolved = requested
        else:
            matches = find_models(family, operation, variant)
            if not matches:
                raise ValueError(
                    f"{family} has no operation={operation!r}, variant={variant!r} route. "
                    f"Available: {sorted(operation_routes().get(family, {}))}"
                )
            resolved = matches[0]

        wanted = inputs.get("model_version")
        actual = VIDEO_MODELS[resolved]["model_version"]
        if wanted and str(wanted) != str(actual):
            raise ValueError(
                f"model_version={wanted!r} was requested but {resolved} is version {actual}. "
                "Pass `model` with a path from get_info()['model_catalog']."
            )
        return resolved

    @staticmethod
    def _validate_choice(name: str, value: Any, allowed: tuple[Any, ...]) -> Any:
        if value not in allowed:
            raise ValueError(f"{name}={value!r} is not supported; choose one of {list(allowed)}")
        return value

    def _duration(self, inputs: dict[str, Any], spec: dict[str, Any]) -> int:
        raw = inputs.get("duration")
        if raw in (None, "", "auto"):
            return spec["default_duration"]
        number = float(raw)
        value = int(number) if number.is_integer() else raw
        return self._validate_choice("duration", value, spec["durations"])

    def _resolution(self, inputs: dict[str, Any], spec: dict[str, Any]) -> str | None:
        value = inputs.get("resolution") or spec["default_resolution"]
        if not spec["resolutions"]:
            if inputs.get("resolution"):
                raise ValueError("This model has no resolution setting")
            return None
        return self._validate_choice("resolution", value, spec["resolutions"])

    # ------------------------------------------------------------------
    # Cost
    # ------------------------------------------------------------------

    @staticmethod
    def _rate(table: dict[str, float] | float, resolution: str | None) -> float:
        return float(table[resolution]) if isinstance(table, dict) else float(table)

    @staticmethod
    def _reference_durations(inputs: dict[str, Any], videos: list[str]) -> list[float] | None:
        """Seconds of each reference video, or None when any of them is unknown."""
        declared = inputs.get("reference_video_durations")
        if declared and len(declared) == len(videos):
            return [float(value) for value in declared]

        from tools.video._shared import probe_output

        durations: list[float] = []
        for video in videos:
            path = Path(video)
            if _is_remote(video) or not path.is_file():
                return None
            seconds = probe_output(path).get("duration_seconds")
            if not seconds:
                return None
            durations.append(float(seconds))
        return durations

    def _billed_reference_seconds(
        self,
        inputs: dict[str, Any],
        videos: list[str],
        output_seconds: int,
        billing: dict[str, Any],
    ) -> int:
        cap = billing["max_total_seconds"]
        durations = self._reference_durations(inputs, videos)
        if durations is None:
            total = float(cap)  # unknown length: assume the most it can cost
        else:
            floor = billing["min_seconds_per_clip"]
            total = min(cap, sum(min(cap, max(floor, value)) for value in durations))
        numerator, denominator = billing["min_billed_output_fraction"]
        minimum = math.ceil(output_seconds * numerator / denominator)
        return max(math.ceil(round(total, 3)), minimum)

    def estimate_cost(self, inputs: dict[str, Any]) -> float:
        spec = VIDEO_MODELS[self._resolve_model(inputs)]
        duration = self._duration(inputs, spec)
        resolution = self._resolution(inputs, spec)

        billing = spec["reference_video_billing"]
        videos = _collect(inputs, _REFERENCE_KEYS["videos"])
        if billing and videos and "videos" in spec["media_fields"]:
            seconds = duration + self._billed_reference_seconds(inputs, videos, duration, billing)
            return round(self._rate(billing["cost_per_second"], resolution) * seconds, 4)

        table = spec["cost_per_second"]
        if inputs.get("generate_audio") is False and spec["cost_per_second_no_audio"]:
            table = spec["cost_per_second_no_audio"]
        return round(self._rate(table, resolution) * duration, 4)

    # ------------------------------------------------------------------
    # Payload and media
    # ------------------------------------------------------------------

    def _media_payload(self, inputs: dict[str, Any], model: str) -> dict[str, Any]:
        """Media fields of the request, still holding URLs or local paths."""
        spec = VIDEO_MODELS[model]
        style = spec["media_style"]
        fields = spec["media_fields"]
        operation = spec["operation"]

        if style == "none":
            keys = _FIRST_FRAME_KEYS + _LAST_FRAME_KEYS + _REFERENCE_ONLY_KEYS
            given = [key for key in (*keys, "video_url", "video_path") if inputs.get(key)]
            if given:
                raise ValueError(
                    f"{model} takes no media but got {given}; "
                    "use operation=image_to_video or reference_to_video"
                )
            return {}

        if style == "frames":
            # reference_image_url/path double as first-frame aliases here.
            unused = [
                key for key in (*_REFERENCE_ONLY_KEYS, "video_url", "video_path")
                if inputs.get(key)
            ]
            if unused:
                raise ValueError(
                    f"{model} does not take {unused}; use operation=reference_to_video"
                )
            first = _first(inputs, _FIRST_FRAME_KEYS)
            if not first:
                raise ValueError(f"{operation} requires first_frame_url or first_frame_path")
            media = {fields["first_frame"]: first}
            last = _first(inputs, _LAST_FRAME_KEYS)
            if last:
                if "last_frame" not in fields:
                    raise ValueError(f"{model} does not accept a last frame")
                media[fields["last_frame"]] = last
            return media

        if style == "references":
            frame_only = [
                key for key in _LAST_FRAME_KEYS + ("first_frame_url", "first_frame_path")
                if inputs.get(key)
            ]
            if frame_only:
                raise ValueError(
                    f"{model} does not anchor frames ({frame_only}); use image_to_video "
                    "or pass them as reference images"
                )
            media = {}
            for slot, keys in _REFERENCE_KEYS.items():
                values = _collect(inputs, keys)
                if not values:
                    continue
                if slot not in fields:
                    raise ValueError(f"{model} does not accept reference {slot}")
                limit = spec["media_limits"].get(slot)
                if limit is not None and len(values) > limit:
                    raise ValueError(
                        f"{model} accepts at most {limit} reference {slot}; got {len(values)}"
                    )
                field = fields[slot]
                media[field] = values[0] if field in spec["scalar_fields"] else values
            if not media:
                raise ValueError(f"{operation} requires at least one reference image or video")
            return media

        raise ValueError(f"Unknown media_style {style!r} in the catalog entry for {model}")

    def _build_payload(self, inputs: dict[str, Any], model: str) -> dict[str, Any]:
        spec = VIDEO_MODELS[model]
        prompt = str(inputs.get("prompt") or "").strip()
        if not prompt:
            raise ValueError("prompt is required")

        payload: dict[str, Any] = {"prompt": prompt, "duration": self._duration(inputs, spec)}
        resolution = self._resolution(inputs, spec)
        if resolution:
            payload["resolution"] = resolution

        if spec["ratio_key"]:
            ratio = inputs.get("aspect_ratio") or spec["default_ratio"]
            if ratio:
                payload[spec["ratio_key"]] = self._validate_choice(
                    "aspect_ratio", ratio, spec["ratios"]
                )

        for field in spec["optional_fields"]:
            if inputs.get(field) is not None:
                payload[field] = inputs[field]

        payload.update(self._media_payload(inputs, model))

        extra = inputs.get("extra_params")
        if isinstance(extra, dict):
            clashes = sorted(set(extra) & set(payload))
            if clashes:
                raise ValueError(f"extra_params cannot override validated fields: {clashes}")
            payload.update(extra)
        return payload

    @staticmethod
    def _ignored_params(inputs: dict[str, Any], payload: dict[str, Any], model: str) -> list[str]:
        ignored = [
            key for key in _TUNING_KEYS if inputs.get(key) is not None and key not in payload
        ]
        ratio = inputs.get("aspect_ratio")
        if ratio not in (None, "", "auto", "adaptive") and not VIDEO_MODELS[model]["ratio_key"]:
            ignored.append("aspect_ratio")
        return ignored

    def _resolve_media(
        self, payload: dict[str, Any], model: str, api_key: str
    ) -> dict[str, Any]:
        """Upload every local file in the media fields and swap in its URL."""
        fields = [f for f in VIDEO_MODELS[model]["media_fields"].values() if f in payload]
        local = [
            value
            for field in fields
            for value in (payload[field] if isinstance(payload[field], list) else [payload[field]])
            if not _is_remote(value)
        ]
        # Check them all first, so a typo does not cost a round of uploads.
        missing = [value for value in local if not Path(value).is_file()]
        if missing:
            raise ValueError(f"Cannot upload - file not found: {', '.join(missing)}")

        def hosted(value: str) -> str:
            if _is_remote(value):
                return value
            return wavespeed_client.upload_file(value, api_key)

        resolved = dict(payload)
        for field in fields:
            value = resolved[field]
            resolved[field] = [hosted(v) for v in value] if isinstance(value, list) else hosted(value)
        return resolved

    # ------------------------------------------------------------------
    # Execution
    # ------------------------------------------------------------------

    def execute(self, inputs: dict[str, Any]) -> ToolResult:
        api_key = wavespeed_client.get_api_key()
        if not api_key:
            return ToolResult(
                success=False, error="WAVESPEED_API_KEY not set. " + self.install_instructions
            )

        started = time.time()
        model: str | None = None
        task_id: str | None = None
        source_url: str | None = None
        estimate = 0.0
        try:
            model = self._resolve_model(inputs)
            # Validate and price the request before spending anything on it.
            payload = self._build_payload(inputs, model)
            estimate = self.estimate_cost(inputs)
            ignored = self._ignored_params(inputs, payload, model)
            payload = self._resolve_media(payload, model, api_key)

            task_id = wavespeed_client.submit(model, payload, api_key)
            data = wavespeed_client.poll(
                task_id,
                api_key,
                timeout=float(inputs.get("poll_timeout", wavespeed_client.DEFAULT_POLL_TIMEOUT)),
                interval=float(
                    inputs.get("poll_interval", wavespeed_client.INITIAL_POLL_INTERVAL)
                ),
            )
            source_url = wavespeed_client.output_url(data["outputs"][0])
            suffix = payload.get("output_format", "mp4")
            output_path = Path(inputs.get("output_path") or f"wavespeed_video.{suffix}")
            wavespeed_client.download(source_url, output_path)
        except Exception as exc:  # noqa: BLE001 - every failure becomes a ToolResult
            # Once a task exists it can be billed even if we failed to collect it.
            billable = task_id is not None and not isinstance(
                exc,
                (wavespeed_client.WaveSpeedTaskError, wavespeed_client.WaveSpeedBalanceError),
            )
            message = str(exc).replace(api_key, "***")
            return ToolResult(
                success=False,
                error=f"WaveSpeed video generation failed [{type(exc).__name__}]: {message}",
                data={
                    "provider": "wavespeed",
                    "gateway": "wavespeed",
                    "model": model,
                    "error_type": type(exc).__name__,
                    "task_id": task_id,
                    "source_url": source_url,
                    "possibly_billed": billable,
                },
                cost_usd=estimate if billable else 0.0,
                duration_seconds=round(time.time() - started, 2),
                model=model,
            )

        from tools.video._shared import probe_output

        return ToolResult(
            success=True,
            data={
                "provider": "wavespeed",
                "gateway": "wavespeed",
                "model": model,
                "prompt": payload["prompt"],
                "operation": VIDEO_MODELS[model]["operation"],
                "output": str(output_path),
                "output_path": str(output_path),
                "task_id": task_id,
                "source_url": source_url,
                "format": output_path.suffix.lstrip("."),
                # Catalog estimate, not the billed amount.
                "cost_usd": estimate,
                "request_params": payload,
                "ignored_params": ignored,
                # Requested length, replaced by the measured one when ffprobe exists.
                "duration_seconds": payload["duration"],
                **probe_output(output_path),
            },
            artifacts=[str(output_path)],
            cost_usd=estimate,
            duration_seconds=round(time.time() - started, 2),
            model=model,
        )
