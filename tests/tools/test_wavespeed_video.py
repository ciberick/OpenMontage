"""Behavioral tests for the WaveSpeed provider with a faked `requests` module.

No network access and no real API key: a placeholder key is set per test, which
also shadows any WAVESPEED_API_KEY loaded from the developer's .env.

Run: pytest tests/tools/test_wavespeed_video.py -v
"""

from __future__ import annotations

import sys
import types

import pytest

from tools import wavespeed_client, wavespeed_models
from tools.tool_registry import ToolRegistry
from tools.video import _shared
from tools.video.video_selector import VideoSelector
from tools.video.wavespeed_video import WavespeedVideo
from tools.base_tool import ToolStatus

BASE = "https://api.wavespeed.ai/api/v3"
S25 = "bytedance/seedance-2.5"
S15 = "bytedance/seedance-v1.5-pro/image-to-video"
KEY = "test-wavespeed-key"


class FakeResponse:
    def __init__(self, payload=None, content=b"", status_code=200, text="", headers=None):
        self._payload = payload if payload is not None else {}
        self.content = content
        self.status_code = status_code
        self.text = text or str(self._payload)
        self.headers = headers or {}

    def json(self):
        if isinstance(self._payload, Exception):
            raise self._payload
        return self._payload


class FakeClock:
    """Replaces the client's `time` module so backoff and deadlines are instant."""

    def __init__(self):
        self.now = 0.0
        self.sleeps: list[float] = []

    def monotonic(self):
        return self.now

    def sleep(self, seconds):
        self.sleeps.append(seconds)
        self.now += seconds


@pytest.fixture
def api(monkeypatch):
    """Fake `requests`; queued items are responses or exceptions to raise."""
    calls = {"post": [], "get": []}
    queues = {"post": [], "get": []}

    def handler(method):
        def call(url, **kwargs):
            if "files" in kwargs:  # read while the handle is still open
                name, handle = kwargs["files"]["file"]
                kwargs["uploaded"] = (name, handle.read())
            calls[method].append({"url": url, **kwargs})
            if not queues[method]:
                raise AssertionError(f"Unexpected {method.upper()} to {url}")
            item = queues[method].pop(0)
            if isinstance(item, Exception):
                raise item
            return item

        return call

    module = types.ModuleType("requests")
    module.post = handler("post")
    module.get = handler("get")
    clock = FakeClock()
    monkeypatch.setitem(sys.modules, "requests", module)
    monkeypatch.setattr(wavespeed_client, "time", clock)
    monkeypatch.setenv("WAVESPEED_API_KEY", KEY)
    return types.SimpleNamespace(calls=calls, queues=queues, clock=clock)


def submitted():
    return FakeResponse({"code": 200, "data": {"id": "task_123", "status": "created"}})


def status(name, **extra):
    return FakeResponse({"code": 200, "data": {"id": "task_123", "status": name, **extra}})


def completed(url="https://cdn.example.com/out.mp4"):
    return status("completed", outputs=[url])


def uploaded(url):
    return FakeResponse({"code": 200, "data": {"download_url": url}})


def video_bytes():
    return FakeResponse(content=b"MP4DATA")


def run_ok(api, tmp_path, inputs, uploads=()):
    """Queue a full successful round trip and execute."""
    api.queues["post"] = [*(uploaded(url) for url in uploads), submitted()]
    api.queues["get"] = [completed(), video_bytes()]
    result = WavespeedVideo().execute({"output_path": str(tmp_path / "out.mp4"), **inputs})
    assert result.success, result.error
    return result


def submit_call(api):
    return api.calls["post"][-1]


def touch(tmp_path, name, content=b"DATA"):
    path = tmp_path / name
    path.write_bytes(content)
    return str(path)


# ------------------------------------------------------------------
# Payload per operation and model
# ------------------------------------------------------------------

class TestPayloads:

    def test_text_to_video_round_trip(self, api, tmp_path):
        result = run_ok(api, tmp_path, {"prompt": "a rocket", "aspect_ratio": "9:16"})

        call = submit_call(api)
        assert call["url"] == f"{BASE}/{S25}/text-to-video"
        assert call["headers"]["Authorization"] == f"Bearer {KEY}"
        assert call["json"] == {
            "prompt": "a rocket", "duration": 5, "resolution": "720p", "aspect_ratio": "9:16",
        }
        assert api.calls["get"][0]["url"] == f"{BASE}/predictions/task_123/result"
        assert (tmp_path / "out.mp4").read_bytes() == b"MP4DATA"
        data = result.data
        assert data["provider"] == data["gateway"] == "wavespeed"
        assert data["model"] == f"{S25}/text-to-video"
        assert data["task_id"] == "task_123"
        assert data["prompt"] == "a rocket"
        assert data["output"] == str(tmp_path / "out.mp4")
        assert data["duration_seconds"] == 5
        assert data["cost_usd"] == result.cost_usd == pytest.approx(1.80)

    def test_download_sends_no_credentials(self, api, tmp_path):
        run_ok(api, tmp_path, {"prompt": "p"})
        assert "headers" not in api.calls["get"][-1]

    def test_turbo_variant(self, api, tmp_path):
        run_ok(api, tmp_path, {"prompt": "p", "model_variant": "turbo"})
        assert submit_call(api)["url"] == f"{BASE}/{S25}/text-to-video-turbo"

    @pytest.mark.parametrize("variant", ["standard", "turbo"])
    def test_image_to_video_uploads_first_and_last_frame(self, api, tmp_path, variant):
        result = run_ok(
            api, tmp_path,
            {
                "prompt": "p", "operation": "image_to_video", "model_variant": variant,
                "first_frame_path": touch(tmp_path, "a.png", b"AAA"),
                "last_frame_path": touch(tmp_path, "b.png", b"BBB"),
                "aspect_ratio": "9:16", "seed": 7, "generate_audio": False,
            },
            uploads=("https://h/a.png", "https://h/b.png"),
        )
        upload = api.calls["post"][0]
        assert upload["url"] == f"{BASE}/media/upload/binary"
        assert upload["uploaded"] == ("a.png", b"AAA")
        assert upload["headers"] == {"Authorization": f"Bearer {KEY}"}

        suffix = "image-to-video" + ("-turbo" if variant == "turbo" else "")
        assert submit_call(api)["url"] == f"{BASE}/{S25}/{suffix}"
        assert submit_call(api)["json"] == {
            "prompt": "p", "duration": 5, "resolution": "720p", "generate_audio": False,
            "image": "https://h/a.png", "last_image": "https://h/b.png",
        }
        # Seedance 2.5 has neither field: say so instead of dropping them quietly.
        assert sorted(result.data["ignored_params"]) == ["aspect_ratio", "seed"]

    @pytest.mark.parametrize("key", [
        "first_frame_url", "image_url", "reference_image_url", "reference_image_path",
    ])
    def test_first_frame_aliases_infer_image_to_video(self, api, tmp_path, key):
        run_ok(api, tmp_path, {"prompt": "p", key: "https://x/a.png"})
        assert submit_call(api)["url"] == f"{BASE}/{S25}/image-to-video"
        assert submit_call(api)["json"]["image"] == "https://x/a.png"
        assert len(api.calls["post"]) == 1, "hosted URLs are not re-uploaded"

    def test_seedance_15_pro(self, api, tmp_path):
        run_ok(api, tmp_path, {
            "prompt": "p", "model": S15, "resolution": "480p", "aspect_ratio": "9:16",
            "generate_audio": False, "camera_fixed": True, "seed": -1,
            "image_url": "https://x/a.png", "end_image_url": "https://x/b.png",
        })
        assert submit_call(api)["url"] == f"{BASE}/{S15}"
        assert submit_call(api)["json"] == {
            "prompt": "p", "duration": 5, "resolution": "480p", "aspect_ratio": "9:16",
            "generate_audio": False, "camera_fixed": True, "seed": -1,
            "image": "https://x/a.png", "last_image": "https://x/b.png",
        }

    def test_reference_to_video(self, api, tmp_path):
        run_ok(
            api, tmp_path,
            {
                "prompt": "@Image 1 follows @Video 1", "operation": "reference_to_video",
                "reference_image_paths": [touch(tmp_path, "face.png")],
                "reference_image_urls": ["https://x/outfit.png"],
                "reference_video_paths": [touch(tmp_path, "motion.mp4")],
                "reference_audio_urls": ["https://x/beat.mp3"],
                "reference_video_durations": [3],
                "duration": "4", "resolution": "480p", "aspect_ratio": "9:16",
                "generate_audio": False,
            },
            uploads=("https://h/face.png", "https://h/motion.mp4"),
        )
        assert submit_call(api)["url"] == f"{BASE}/{S25}/reference-to-video"
        assert submit_call(api)["json"] == {
            "prompt": "@Image 1 follows @Video 1", "duration": 4, "resolution": "480p",
            "aspect_ratio": "9:16", "generate_audio": False,
            # reference_image_urls come before reference_image_paths: this is @Image order.
            "reference_images": ["https://x/outfit.png", "https://h/face.png"],
            "reference_videos": ["https://h/motion.mp4"],
            "reference_audios": ["https://x/beat.mp3"],
        }

    def test_every_call_reuploads(self, api, tmp_path):
        frame = touch(tmp_path, "a.png")
        for _ in range(2):
            run_ok(api, tmp_path, {"prompt": "p", "image_path": frame}, uploads=("https://h/a",))
        uploads = [c for c in api.calls["post"] if c["url"].endswith("/media/upload/binary")]
        assert len(uploads) == 2

    @pytest.mark.parametrize(("inputs", "message"), [
        ({"duration": 3}, "duration"),
        ({"duration": 31}, "duration"),
        ({"duration": "4.5"}, "duration"),
        ({"resolution": "540p"}, "resolution"),
        ({"model_variant": "turbo", "resolution": "480p"}, "resolution"),
        ({"aspect_ratio": "2:1"}, "aspect_ratio"),
        ({"model": "vendor/unknown"}, "Unknown WaveSpeed model"),
        ({"model_variant": "fast"}, "no operation"),
        ({"model_version": "2.0"}, "model_version"),
        ({"model": S15, "operation": "text_to_video"}, "no operation"),
        ({"model": S15, "image_url": "https://x/a.png", "duration": 13}, "duration"),
        ({"operation": "image_to_video"}, "requires first_frame"),
        ({"operation": "reference_to_video"}, "at least one reference"),
        ({"operation": "text_to_video", "image_url": "https://x/a.png"}, "takes no media"),
        ({"operation": "image_to_video", "image_url": "https://x/a.png",
          "reference_video_urls": ["https://x/v.mp4"]}, "does not take"),
        ({"operation": "reference_to_video", "reference_image_urls": ["https://x/a.png"],
          "last_frame_url": "https://x/b.png"}, "does not anchor frames"),
        ({"reference_image_urls": [f"https://x/{i}.png" for i in range(31)]}, "at most 30"),
        ({"extra_params": {"duration": 30}}, "cannot override"),
        ({"prompt": "  "}, "prompt is required"),
    ])
    def test_invalid_requests_fail_before_any_call(self, api, tmp_path, inputs, message):
        result = WavespeedVideo().execute(
            {"prompt": "p", "output_path": str(tmp_path / "o.mp4"), **inputs}
        )
        assert not result.success
        assert message in result.error
        assert result.cost_usd == 0.0
        assert not api.calls["post"] and not api.calls["get"]

    def test_missing_local_file_uploads_nothing(self, api, tmp_path):
        result = WavespeedVideo().execute({
            "prompt": "p",
            "reference_image_paths": [touch(tmp_path, "ok.png"), str(tmp_path / "nope.png")],
        })
        assert not result.success
        assert "file not found" in result.error
        assert not api.calls["post"]


# ------------------------------------------------------------------
# Polling
# ------------------------------------------------------------------

class TestPolling:

    def run(self, api, tmp_path, gets, **inputs):
        api.queues["post"] = [submitted()]
        api.queues["get"] = list(gets)
        return WavespeedVideo().execute(
            {"prompt": "p", "output_path": str(tmp_path / "o.mp4"), **inputs}
        )

    def test_backoff_grows_from_3_to_10_seconds(self, api, tmp_path):
        gets = [status("processing") for _ in range(10)] + [completed(), video_bytes()]
        result = self.run(api, tmp_path, gets)
        assert result.success, result.error
        assert api.clock.sleeps == [3, 4, 5, 6, 7, 8, 9, 10, 10, 10]

    def test_unknown_status_keeps_polling_and_object_outputs_work(self, api, tmp_path):
        gets = [
            status("queued_somewhere_new"),
            status("completed", outputs=[{"url": "https://cdn/x.mp4"}]),
            video_bytes(),
        ]
        result = self.run(api, tmp_path, gets)
        assert result.success, result.error
        assert result.data["source_url"] == "https://cdn/x.mp4"

    @pytest.mark.parametrize("terminal", ["failed", "cancelled", "timeout", "deleted"])
    def test_terminal_failure(self, api, tmp_path, terminal):
        result = self.run(api, tmp_path, [status(terminal, error="content moderation")])
        assert not result.success
        assert result.data["error_type"] == "WaveSpeedTaskError"
        assert result.data["task_id"] == "task_123"
        assert "content moderation" in result.error
        assert result.cost_usd == 0.0

    def test_timeout_is_bounded_and_keeps_the_task_id(self, api, tmp_path):
        gets = [status("processing") for _ in range(20)]
        result = self.run(api, tmp_path, gets, poll_timeout=20)
        assert not result.success
        assert result.data["error_type"] == "WaveSpeedTimeoutError"
        assert result.data["task_id"] == "task_123"
        assert "task_123/result" in result.error
        # The task may still finish, so the budget must count it.
        assert result.data["possibly_billed"] is True
        assert result.cost_usd == pytest.approx(1.80)
        assert api.clock.now == pytest.approx(20)

    def test_default_timeout_is_ten_minutes(self, api, tmp_path):
        result = self.run(api, tmp_path, [status("processing") for _ in range(200)])
        assert result.data["error_type"] == "WaveSpeedTimeoutError"
        assert api.clock.now == pytest.approx(600)

    def test_completed_without_outputs(self, api, tmp_path):
        result = self.run(api, tmp_path, [status("completed", outputs=[])])
        assert "no outputs" in result.error

    def test_transient_errors_are_retried(self, api, tmp_path):
        gets = [
            ConnectionError("reset"),
            FakeResponse(status_code=503, text="unavailable"),
            FakeResponse(status_code=429, headers={"Retry-After": "30"}),
            completed(),
            video_bytes(),
        ]
        result = self.run(api, tmp_path, gets)
        assert result.success, result.error
        assert api.clock.sleeps[-1] == 30

    def test_transient_errors_are_bounded(self, api, tmp_path):
        result = self.run(api, tmp_path, [ConnectionError("down") for _ in range(5)])
        assert not result.success
        assert "5 consecutive transport errors" in result.error
        assert result.data["task_id"] == "task_123"
        assert len(api.calls["get"]) == 5

    def test_failed_download_is_retried_then_reports_the_url(self, api, tmp_path):
        gets = [completed()] + [FakeResponse(status_code=503) for _ in range(3)]
        result = self.run(api, tmp_path, gets)
        assert not result.success
        assert result.data["source_url"] == "https://cdn.example.com/out.mp4"
        assert result.cost_usd == pytest.approx(1.80)
        assert not (tmp_path / "o.mp4").exists()


# ------------------------------------------------------------------
# Error mapping
# ------------------------------------------------------------------

class TestErrorMapping:

    @pytest.mark.parametrize(("response", "error"), [
        (FakeResponse(status_code=401, text="Invalid API key"), "WaveSpeedAuthError"),
        (FakeResponse(status_code=403, text="IP not allowed"), "WaveSpeedAuthError"),
        (FakeResponse(status_code=402, text="payment required"), "WaveSpeedBalanceError"),
        (FakeResponse(status_code=400, text="Insufficient credits"), "WaveSpeedBalanceError"),
        (FakeResponse({"code": 1407, "message": "nope"}), "WaveSpeedBalanceError"),
        (FakeResponse(status_code=400, text="Invalid parameters"), "WaveSpeedValidationError"),
        (FakeResponse({"code": 1401, "message": "bad value"}), "WaveSpeedValidationError"),
        (FakeResponse(status_code=500, text="boom"), "WaveSpeedError"),
        (FakeResponse(ValueError("not json"), text="<html>"), "WaveSpeedError"),
    ])
    def test_submit_errors_are_typed_and_not_retried(self, api, response, error):
        api.queues["post"] = [response]
        result = WavespeedVideo().execute({"prompt": "p"})
        assert not result.success
        assert result.data["error_type"] == error
        assert len(api.calls["post"]) == 1
        assert result.cost_usd == 0.0

    def test_rate_limit_is_retried(self, api, tmp_path):
        api.queues["post"] = [
            FakeResponse(status_code=429, headers={"Retry-After": "7"}),
            submitted(),
        ]
        api.queues["get"] = [completed(), video_bytes()]
        result = WavespeedVideo().execute({"prompt": "p", "output_path": str(tmp_path / "o.mp4")})
        assert result.success, result.error
        assert api.clock.sleeps[0] == 7

    def test_rate_limit_retries_are_bounded(self, api):
        api.queues["post"] = [FakeResponse(status_code=429) for _ in range(4)]
        result = WavespeedVideo().execute({"prompt": "p"})
        assert result.data["error_type"] == "WaveSpeedRateLimitError"
        assert len(api.calls["post"]) == 4

    def test_dropped_submit_is_never_resent(self, api):
        api.queues["post"] = [ConnectionError("reset by peer")]
        result = WavespeedVideo().execute({"prompt": "p"})
        assert not result.success
        assert "check your WaveSpeed history" in result.error
        assert len(api.calls["post"]) == 1

    def test_upload_requires_code_200(self, api, tmp_path):
        api.queues["post"] = [FakeResponse({"code": 400, "message": "bad file"})]
        result = WavespeedVideo().execute({"prompt": "p", "image_path": touch(tmp_path, "a.png")})
        assert result.data["error_type"] == "WaveSpeedValidationError"
        assert "upload" in result.error

    def test_api_key_never_appears_in_errors(self, api):
        api.queues["post"] = [FakeResponse(status_code=401, text=f"bad key {KEY}")]
        result = WavespeedVideo().execute({"prompt": "p"})
        assert KEY not in result.error


# ------------------------------------------------------------------
# Cost
# ------------------------------------------------------------------

class TestEstimateCost:

    @pytest.mark.parametrize(("inputs", "expected"), [
        ({}, 1.80),
        ({"resolution": "480p", "duration": 4}, 0.72),
        ({"resolution": "4k", "duration": "10"}, 18.0),
        ({"operation": "image_to_video", "resolution": "1080p"}, 4.50),
        ({"model_variant": "turbo"}, 1.00),
        ({"model_variant": "turbo", "operation": "image_to_video", "resolution": "1080p"}, 1.10),
        ({"model": S15}, 0.26),
        ({"model": S15, "resolution": "480p"}, 0.12),
        ({"model": S15, "resolution": "480p", "generate_audio": False}, 0.06),
        # Audio does not change the 2.5 price.
        ({"resolution": "480p", "generate_audio": False}, 0.90),
        # Reference images only: the normal output rate.
        ({"reference_image_urls": ["https://x/a.png"], "resolution": "480p"}, 0.90),
    ])
    def test_output_priced_requests(self, inputs, expected):
        assert WavespeedVideo().estimate_cost(inputs) == pytest.approx(expected)

    @pytest.mark.parametrize(("durations", "output", "expected"), [
        ([5], 5, 1.10),        # doc example: 5 s input + 5 s output at 480p
        ([10], 5, 1.65),       # doc table
        ([30], 5, 3.85),       # doc table
        ([3], 4, 0.77),        # input 3 s equals the two-thirds floor
        ([2], 5, 0.99),        # floor: at least 4 s billed for a 5 s output
        ([3.2], 4, 0.88),      # rounded up to a whole second
        ([1, 1], 4, 0.88),     # each clip counts as at least 2 s
        ([25, 25], 5, 3.85),   # combined input capped at 30 s
    ])
    def test_reference_video_adds_billed_input_seconds(self, durations, output, expected):
        cost = WavespeedVideo().estimate_cost({
            "resolution": "480p", "duration": output,
            "reference_video_urls": [f"https://x/{i}.mp4" for i in range(len(durations))],
            "reference_video_durations": durations,
        })
        assert cost == pytest.approx(expected)

    def test_local_reference_video_is_probed(self, monkeypatch, tmp_path):
        monkeypatch.setattr(_shared, "probe_output", lambda path: {"duration_seconds": 3.0})
        cost = WavespeedVideo().estimate_cost({
            "resolution": "480p", "duration": 4,
            "reference_video_path": touch(tmp_path, "m.mp4"),
        })
        assert cost == pytest.approx(0.77)

    def test_unknown_reference_length_is_priced_at_the_cap(self):
        cost = WavespeedVideo().estimate_cost({
            "resolution": "480p", "duration": 5, "reference_video_urls": ["https://x/m.mp4"],
        })
        assert cost == pytest.approx(3.85)


# ------------------------------------------------------------------
# Status, discovery, selector routing
# ------------------------------------------------------------------

class TestStatusAndDiscovery:

    def test_status_follows_env_var(self, monkeypatch):
        monkeypatch.delenv("WAVESPEED_API_KEY", raising=False)
        assert WavespeedVideo().get_status() == ToolStatus.UNAVAILABLE
        monkeypatch.setenv("WAVESPEED_API_KEY", "   ")
        assert WavespeedVideo().get_status() == ToolStatus.UNAVAILABLE
        monkeypatch.setenv("WAVESPEED_API_KEY", KEY)
        assert WavespeedVideo().get_status() == ToolStatus.AVAILABLE

    def test_execute_without_key(self, monkeypatch):
        monkeypatch.delenv("WAVESPEED_API_KEY", raising=False)
        result = WavespeedVideo().execute({"prompt": "p"})
        assert not result.success
        assert "WAVESPEED_API_KEY" in result.error

    def test_registry_discovers_tool_and_menu_lists_provider(self, monkeypatch):
        monkeypatch.setenv("WAVESPEED_API_KEY", KEY)
        registry = ToolRegistry()
        registry.discover()
        assert registry.get("wavespeed_video") is not None
        video = next(
            c for c in registry.provider_menu_summary()["capabilities"]
            if c["capability"] == "video_generation"
        )
        assert "wavespeed" in video["available_providers"]

    @pytest.mark.parametrize("operation", [
        "text_to_video", "image_to_video", "reference_to_video",
    ])
    def test_selector_candidates(self, monkeypatch, operation):
        monkeypatch.setenv("WAVESPEED_API_KEY", KEY)
        tool = WavespeedVideo()
        candidates = VideoSelector()._filter_candidates(
            {"operation": operation, "model": f"{S25}/{operation.replace('_', '-')}"}, [tool]
        )
        assert candidates == [tool]
        assert not VideoSelector()._filter_candidates({"operation": "video_edit"}, [tool])

    def test_selector_leaves_local_image_for_the_tool_to_upload(
        self, api, monkeypatch, tmp_path
    ):
        """video_selector otherwise uploads reference_image_path to fal.ai first."""

        def no_fal(_path):
            raise AssertionError("must not upload to fal.ai")

        monkeypatch.setattr(_shared, "upload_image_fal", no_fal)
        monkeypatch.setattr(VideoSelector, "_providers", lambda self: [WavespeedVideo()])
        api.queues["post"] = [uploaded("https://h/a.png"), submitted()]
        api.queues["get"] = [completed(), video_bytes()]

        result = VideoSelector().execute({
            "prompt": "p", "operation": "image_to_video",
            "reference_image_path": touch(tmp_path, "a.png"),
            "output_path": str(tmp_path / "o.mp4"),
        })

        assert result.success, result.error
        assert result.data["selected_tool"] == "wavespeed_video"
        assert submit_call(api)["json"]["image"] == "https://h/a.png"


# ------------------------------------------------------------------
# Extensibility: a new family is only a catalog entry
# ------------------------------------------------------------------

class TestNewFamilyIsOnlyACatalogEntry:
    """Fictitious "kling-test" family with different fields, enums and a flat rate."""

    @pytest.fixture(autouse=True)
    def catalog(self, monkeypatch):
        spec = wavespeed_models._video_spec
        common = {
            "durations": (5, 10),
            "ratio_key": "ratio",
            "ratios": ("16:9", "9:16"),
            "optional_fields": ("negative_prompt", "guidance_scale"),
            "price_source": "https://example.invalid/doc",
            "price_checked": "2026-01-01",
        }
        entries = {
            "kuaishou/kling-test/text-to-video": spec(
                "kuaishou/kling-test", "text_to_video", 0.07, **common
            ),
            "kuaishou/kling-test/image-to-video": spec(
                "kuaishou/kling-test", "image_to_video", 0.07,
                media_style="frames",
                media_fields={"first_frame": "start_image", "last_frame": "end_image"},
                **common,
            ),
            "kuaishou/kling-test/reference-to-video": spec(
                "kuaishou/kling-test", "reference_to_video", 0.09,
                media_style="references",
                media_fields={"images": "elements", "videos": "video"},
                scalar_fields=("video",),
                media_limits={"images": 4, "videos": 1},
                **common,
            ),
        }
        for model_id, entry in entries.items():
            monkeypatch.setitem(wavespeed_models.VIDEO_MODELS, model_id, entry)

    def test_text_to_video(self, api, tmp_path):
        result = run_ok(api, tmp_path, {
            "prompt": "p", "model": "kuaishou/kling-test", "duration": 10,
            "negative_prompt": "blur", "guidance_scale": 0.5,
        })
        assert submit_call(api)["url"] == f"{BASE}/kuaishou/kling-test/text-to-video"
        # No resolution key: the fictitious model has none.
        assert submit_call(api)["json"] == {
            "prompt": "p", "duration": 10, "negative_prompt": "blur", "guidance_scale": 0.5,
        }
        assert result.cost_usd == pytest.approx(0.70)

    def test_image_to_video_uses_its_own_field_names(self, api, tmp_path):
        run_ok(api, tmp_path, {
            "prompt": "p", "model": "kuaishou/kling-test/image-to-video", "aspect_ratio": "9:16",
            "first_frame_url": "https://x/a.png", "last_frame_url": "https://x/b.png",
        })
        assert submit_call(api)["json"] == {
            "prompt": "p", "duration": 5, "ratio": "9:16",
            "start_image": "https://x/a.png", "end_image": "https://x/b.png",
        }

    def test_reference_to_video_with_scalar_video_field(self, api, tmp_path):
        result = run_ok(
            api, tmp_path,
            {
                "prompt": "p", "model": "kuaishou/kling-test",
                "reference_image_urls": ["https://x/a.png"],
                "reference_video_path": touch(tmp_path, "m.mp4"),
            },
            uploads=("https://h/m.mp4",),
        )
        assert submit_call(api)["json"] == {
            "prompt": "p", "duration": 5,
            "elements": ["https://x/a.png"], "video": "https://h/m.mp4",
        }
        assert result.cost_usd == pytest.approx(0.45)

    def test_discoverable_and_validated(self):
        tool = WavespeedVideo()
        info = tool.get_info()
        assert "kuaishou/kling-test/image-to-video" in info["model_catalog"]
        assert "kuaishou/kling-test" in info["provider_matrix"]
        with pytest.raises(ValueError, match="duration"):
            tool.estimate_cost({"model": "kuaishou/kling-test", "duration": 7})
