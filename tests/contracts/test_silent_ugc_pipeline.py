"""Offline contract for the silent app-ad workflow and its approval boundaries."""

import json
from pathlib import Path

import jsonschema
import yaml


ROOT = Path(__file__).resolve().parents[2]


def manifest():
    return yaml.safe_load((ROOT / "pipeline_defs/silent-ugc.yaml").read_text(encoding="utf-8"))


def test_silent_ugc_manifest_and_skills():
    spec = manifest()
    schema = json.loads((ROOT / "schemas/pipelines/pipeline_manifest.schema.json").read_text())
    jsonschema.Draft202012Validator(schema).validate(spec)
    for skill in spec["required_skills"]:
        assert (ROOT / "skills" / f"{skill}.md").is_file(), skill
    for stage in spec["stages"]:
        assert stage["skill"] in spec["required_skills"]
        for artifact in stage["produces"]:
            assert (ROOT / "schemas/artifacts" / f"{artifact}.schema.json").is_file()


def test_silent_ugc_gates_and_routes():
    spec = manifest()
    stages = {s["name"]: s for s in spec["stages"]}
    assert list(stages) == ["research", "proposal", "scene_plan", "assets", "edit", "compose", "publish"]
    assert {n for n, s in stages.items() if s["human_approval_default"]} == {
        "proposal", "scene_plan", "assets", "publish"
    }
    assert stages["assets"]["sub_stages"][0]["human_approval_default"]
    assert {"image_selector", "video_selector"} <= set(stages["assets"]["required_tools"])
    assert "wavespeed_video" in stages["assets"]["fallback_tools"]
    assert "atlas_video" in stages["assets"]["fallback_tools"]
    assert spec["reference_input"]["supported"]
    assert spec["metadata"]["default_motion_mode"] == "reference_video"
    assert set(spec["metadata"]["motion_modes"]) == {"reference_video", "image_only"}
    assert spec["orchestration"]["budget_default_usd"] <= 4
