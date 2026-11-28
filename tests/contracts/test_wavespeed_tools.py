"""Contract tests for the WaveSpeed video gateway and its model catalog."""

from pathlib import Path

import pytest

from tools.base_tool import BaseTool, ExecutionMode, ToolRuntime, ToolStability, ToolTier
from tools.video.seedance_video import SeedanceVideo
from tools.video.wavespeed_video import WavespeedVideo
from tools.wavespeed_models import DEFAULT_FAMILY, VIDEO_MODELS, find_models

PROJECT_ROOT = Path(__file__).resolve().parent.parent.parent


def test_contract_identity():
    tool = WavespeedVideo()
    assert issubclass(WavespeedVideo, BaseTool)
    assert tool.name == "wavespeed_video"
    assert tool.capability == "video_generation"
    assert tool.provider == "wavespeed"
    assert tool.tier == ToolTier.GENERATE
    assert tool.stability == ToolStability.BETA
    assert tool.runtime == ToolRuntime.API
    assert tool.execution_mode == ExecutionMode.SYNC
    assert tool.dependencies == ["env:WAVESPEED_API_KEY"]
    assert tool.agent_skills == ["seedance-2-5", "seedance-2-0", "ai-video-gen"]
    assert "prompt" in tool.input_schema["required"]
    for attribute in (
        "supports", "best_for", "fallback_tools", "idempotency_key_fields",
        "side_effects", "user_visible_verification",
    ):
        assert getattr(tool, attribute), attribute
    assert tool.retry_policy.retryable_errors == ["rate_limit"]


def test_shares_field_names_with_seedance_video():
    shared = set(SeedanceVideo.input_schema["properties"])
    assert shared <= set(WavespeedVideo.input_schema["properties"])


def test_initial_catalog_routes():
    assert set(VIDEO_MODELS) == {
        "bytedance/seedance-2.5/text-to-video",
        "bytedance/seedance-2.5/text-to-video-turbo",
        "bytedance/seedance-2.5/image-to-video",
        "bytedance/seedance-2.5/image-to-video-turbo",
        "bytedance/seedance-2.5/reference-to-video",
        "bytedance/seedance-v1.5-pro/image-to-video",
    }
    assert DEFAULT_FAMILY == "bytedance/seedance-2.5"


@pytest.mark.parametrize("model_id", sorted(VIDEO_MODELS))
def test_catalog_entry_is_coherent(model_id):
    spec = VIDEO_MODELS[model_id]
    assert model_id.startswith(spec["family"])
    assert find_models(spec["family"], spec["operation"], spec["variant"]) == [model_id]
    assert spec["default_duration"] in spec["durations"]
    assert spec["default_resolution"] in spec["resolutions"]
    assert set(spec["cost_per_second"]) == set(spec["resolutions"])
    if spec["default_ratio"]:
        assert spec["default_ratio"] in spec["ratios"]
    assert bool(spec["ratio_key"]) == bool(spec["ratios"])
    assert spec["media_style"] in {"none", "frames", "references"}
    assert (spec["media_style"] == "none") == (not spec["media_fields"])
    assert spec["price_source"].startswith("https://wavespeed.ai/docs/")
    assert spec["price_checked"]


def test_env_example_documents_the_key():
    text = (PROJECT_ROOT / ".env.example").read_text(encoding="utf-8")
    assert "\nWAVESPEED_API_KEY=\n" in text


def test_provider_docs_and_skill_mention_wavespeed():
    providers = (PROJECT_ROOT / "docs" / "PROVIDERS.md").read_text(encoding="utf-8")
    assert "wavespeed_video" in providers
    skill = PROJECT_ROOT / ".agents" / "skills" / "seedance-2-5" / "SKILL.md"
    assert "wavespeed_video" in skill.read_text(encoding="utf-8")


def test_registry_discovers_wavespeed(isolated_tool_registry):
    isolated_tool_registry.discover()
    assert isolated_tool_registry.get("wavespeed_video") is not None
