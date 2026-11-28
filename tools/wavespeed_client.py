"""HTTP plumbing for the WaveSpeed AI gateway (REST v3).

WaveSpeed (https://wavespeed.ai) serves many third-party video models behind one
key and one async prediction contract:

    POST /api/v3/media/upload/binary        -> {"data": {"download_url": ...}}
    POST /api/v3/{model_path}               -> {"data": {"id": ...}}
    GET  /api/v3/predictions/{id}/result    -> {"data": {"status", "outputs", "error"}}

Docs: https://wavespeed.ai/docs/submit-task, /docs/get-result, /docs/error-codes
and /docs/errors-retries-timeouts (checked 2026-11-28).

Two rules keep a paid API safe to call:

* A submission is only retried when it was rejected with 429. After a dropped
  connection or a 5xx the task may already exist, and resubmitting could bill it
  twice.
* Every loop is bounded, by a deadline or by an attempt count.

`requests` is imported lazily inside functions so registry discovery stays fast.
"""

from __future__ import annotations

import os
import time
from pathlib import Path
from typing import Any, Callable

BASE_URL = "https://api.wavespeed.ai/api/v3"
UPLOAD_ENDPOINT = f"{BASE_URL}/media/upload/binary"
PREDICTION_ENDPOINT = f"{BASE_URL}/predictions"

ENV_KEY = "WAVESPEED_API_KEY"

INSTALL_INSTRUCTIONS = (
    "Set WAVESPEED_API_KEY to your WaveSpeed AI API key.\n"
    "  Get one at https://wavespeed.ai/accesskey"
)

TERMINAL_SUCCESS = {"completed"}
# Any status not listed here is treated as still in flight, as WaveSpeed documents.
TERMINAL_FAILURE = {"failed", "cancelled", "canceled", "timeout", "deleted"}

DEFAULT_POLL_TIMEOUT = 600.0
INITIAL_POLL_INTERVAL = 3.0
MAX_POLL_INTERVAL = 10.0
MIN_POLL_INTERVAL = 2.0  # "Wait at least 2 seconds between requests."

RATE_LIMIT_RETRIES = 3
MAX_CONSECUTIVE_POLL_FAILURES = 5
DOWNLOAD_ATTEMPTS = 3
_TRANSIENT_HTTP = {429, 500, 502, 503, 504}
_MAX_RETRY_DELAY = 60.0


class WaveSpeedError(RuntimeError):
    """Base class for every WaveSpeed API or transport failure."""

    def __init__(
        self,
        message: str,
        *,
        status_code: int | None = None,
        task_id: str | None = None,
    ) -> None:
        super().__init__(message)
        self.status_code = status_code
        self.task_id = task_id


class WaveSpeedAuthError(WaveSpeedError):
    """The key is invalid, or the account/IP is not allowed (401/403)."""


class WaveSpeedBalanceError(WaveSpeedError):
    """The account cannot pay for the request (402 / insufficient_credits)."""


class WaveSpeedRateLimitError(WaveSpeedError):
    """Rate or quota limit still exceeded after the bounded retries (429)."""


class WaveSpeedValidationError(WaveSpeedError):
    """The request was rejected as invalid (other 4xx / codes 1400, 1401)."""


class WaveSpeedTaskError(WaveSpeedError):
    """A submitted task reached a terminal failure state."""


class WaveSpeedTimeoutError(WaveSpeedError):
    """A task did not finish before the polling deadline."""


def get_api_key() -> str | None:
    return os.environ.get(ENV_KEY, "").strip() or None


def result_url(task_id: str) -> str:
    return f"{PREDICTION_ENDPOINT}/{task_id}/result"


def _auth(api_key: str) -> dict[str, str]:
    return {"Authorization": f"Bearer {api_key}"}


def _error_for(
    code: int | None, message: str, context: str, task_id: str | None = None
) -> WaveSpeedError:
    """Map an HTTP status, envelope code or task error code to a typed error."""
    lowered = message.lower()
    insufficient = "insufficient" in lowered and ("credit" in lowered or "balance" in lowered)
    if code in (402, 1407) or insufficient:
        cls: type[WaveSpeedError] = WaveSpeedBalanceError
    elif code in (401, 403):
        cls = WaveSpeedAuthError
    elif code == 429:
        cls = WaveSpeedRateLimitError
    elif code in (1400, 1401) or (code is not None and 400 <= code < 500):
        cls = WaveSpeedValidationError
    else:
        cls = WaveSpeedError
    label = f" (code {code})" if code is not None else ""
    return cls(f"{context} failed{label}: {message}", status_code=code, task_id=task_id)


def _parse(response: Any, context: str, task_id: str | None = None) -> dict[str, Any]:
    """Return the `data` object of a WaveSpeed envelope or raise a typed error.

    A non-200 `code` can arrive with HTTP 200, so both are checked.
    """
    status = getattr(response, "status_code", 200)
    text = str(getattr(response, "text", ""))[:500]
    if status >= 400:
        raise _error_for(status, text or "no error body", context, task_id)

    try:
        body = response.json()
    except Exception as exc:  # noqa: BLE001 - surface the raw text, not a parse trace
        raise WaveSpeedError(
            f"{context} returned a non-JSON response: {text}", task_id=task_id
        ) from exc
    if not isinstance(body, dict):
        raise WaveSpeedError(
            f"{context} returned an unexpected payload: {str(body)[:500]}", task_id=task_id
        )

    code = body.get("code")
    if code is not None and str(code) != "200":
        message = str(body.get("message") or body.get("error") or body)[:500]
        try:
            numeric: int | None = int(code)
        except (TypeError, ValueError):
            numeric = None
        raise _error_for(numeric, message, context, task_id)

    data = body.get("data")
    if not isinstance(data, dict):
        raise WaveSpeedError(
            f"{context} returned no 'data' object: {str(body)[:500]}", task_id=task_id
        )
    return data


def _retry_delay(response: Any, attempt: int) -> float:
    """Honour Retry-After when present, else back off exponentially."""
    headers = getattr(response, "headers", None) or {}
    try:
        delay = float(headers.get("Retry-After"))
    except (TypeError, ValueError):
        delay = 5.0 * (2**attempt)
    return min(max(delay, 1.0), _MAX_RETRY_DELAY)


def _post(send: Callable[[], Any], context: str, unreachable_hint: str = "") -> dict[str, Any]:
    """Run a POST, retrying only a bounded number of rate-limit rejections."""
    for attempt in range(RATE_LIMIT_RETRIES + 1):
        try:
            response = send()
        except OSError as exc:  # requests' exceptions all derive from OSError
            raise WaveSpeedError(
                f"{context} could not reach WaveSpeed: {exc}.{unreachable_hint}"
            ) from exc
        try:
            return _parse(response, context)
        except WaveSpeedRateLimitError:
            if attempt >= RATE_LIMIT_RETRIES:
                raise
            time.sleep(_retry_delay(response, attempt))
    raise AssertionError("unreachable")  # pragma: no cover


def upload_file(file_path: str | Path, api_key: str, timeout: int = 300) -> str:
    """Upload a local file and return its hosted URL.

    Uploads are not cached: every call re-uploads, since hosted files expire.
    """
    import requests

    path = Path(file_path)
    if not path.is_file():
        raise WaveSpeedValidationError(f"Cannot upload - file not found: {path}")

    def send() -> Any:
        with path.open("rb") as handle:
            return requests.post(
                UPLOAD_ENDPOINT,
                headers=_auth(api_key),
                files={"file": (path.name, handle)},
                timeout=timeout,
            )

    data = _post(send, f"WaveSpeed upload of {path.name}")
    url = data.get("download_url")
    if not url:
        raise WaveSpeedError(f"WaveSpeed upload returned no download_url: {str(data)[:500]}")
    return str(url)


def submit(model_path: str, payload: dict[str, Any], api_key: str, timeout: int = 60) -> str:
    """Submit a generation task and return its id."""
    import requests

    def send() -> Any:
        return requests.post(
            f"{BASE_URL}/{model_path}",
            headers={**_auth(api_key), "Content-Type": "application/json"},
            json=payload,
            timeout=timeout,
        )

    data = _post(
        send,
        f"WaveSpeed submission to {model_path}",
        " The task may or may not have been created; check your WaveSpeed history "
        "before submitting it again.",
    )
    task_id = data.get("id")
    if not task_id:
        raise WaveSpeedError(f"WaveSpeed did not return a task id: {str(data)[:500]}")
    return str(task_id)


def output_url(output: Any) -> str:
    """`outputs` entries are documented as strings or objects."""
    if isinstance(output, dict):
        output = output.get("url") or output.get("download_url")
    if not isinstance(output, str) or not output:
        raise WaveSpeedError(f"WaveSpeed returned an unusable output entry: {output!r}")
    return output


def poll(
    task_id: str,
    api_key: str,
    *,
    timeout: float = DEFAULT_POLL_TIMEOUT,
    interval: float = INITIAL_POLL_INTERVAL,
    max_interval: float = MAX_POLL_INTERVAL,
    request_timeout: float = 30.0,
) -> dict[str, Any]:
    """Poll a task until it terminates and return its final `data` object.

    The wait grows by one second per poll from `interval` up to `max_interval`.
    Raises WaveSpeedTaskError on a terminal failure and WaveSpeedTimeoutError
    when `timeout` seconds elapse.
    """
    import requests

    url = result_url(task_id)
    context = f"WaveSpeed poll of task {task_id}"
    deadline = time.monotonic() + timeout
    delay = max(float(interval), MIN_POLL_INTERVAL)
    ceiling = max(float(max_interval), delay)
    failures = 0
    last_status = "unknown"

    while True:
        remaining = deadline - time.monotonic()
        if remaining <= 0:
            raise WaveSpeedTimeoutError(
                f"Task {task_id} did not finish within {timeout:.0f}s "
                f"(last status: {last_status}). It may still complete and be billed - "
                f"check {url}",
                task_id=task_id,
            )

        wait = delay
        try:
            response = requests.get(
                url,
                headers=_auth(api_key),
                timeout=min(request_timeout, max(remaining, 1.0)),
            )
        except OSError as exc:
            failures += 1
            if failures >= MAX_CONSECUTIVE_POLL_FAILURES:
                raise WaveSpeedError(
                    f"{context} failed after {failures} consecutive transport errors: "
                    f"{exc}. Check {url}",
                    task_id=task_id,
                ) from exc
        else:
            if getattr(response, "status_code", 200) in _TRANSIENT_HTTP:
                failures += 1
                if failures >= MAX_CONSECUTIVE_POLL_FAILURES:
                    _parse(response, context, task_id)  # raises the typed error
                wait = max(delay, _retry_delay(response, failures - 1))
            else:
                data = _parse(response, context, task_id)
                failures = 0
                last_status = str(data.get("status", "unknown")).lower()

                if last_status in TERMINAL_SUCCESS:
                    if not data.get("outputs"):
                        raise WaveSpeedTaskError(
                            f"Task {task_id} completed but returned no outputs.",
                            task_id=task_id,
                        )
                    return data
                if last_status in TERMINAL_FAILURE:
                    detail = str(data.get("error") or "no error detail provided")
                    mapped = _error_for(None, detail, f"Task {task_id}", task_id)
                    if isinstance(mapped, WaveSpeedBalanceError):
                        raise mapped
                    raise WaveSpeedTaskError(
                        f"Task {task_id} ended as '{last_status}': {detail}",
                        task_id=task_id,
                    )

        time.sleep(max(0.0, min(wait, deadline - time.monotonic())))
        delay = min(delay + 1.0, ceiling)


def download(url: str, output_path: str | Path, timeout: int = 300) -> Path:
    """Download a generated asset, retrying since the output is already paid for.

    No Authorization header: result URLs point at the CDN, not at the API.
    """
    import requests

    path = Path(output_path)
    last_error = "unknown error"
    for attempt in range(DOWNLOAD_ATTEMPTS):
        try:
            response = requests.get(url, timeout=timeout)
        except OSError as exc:
            last_error = str(exc)
        else:
            status = getattr(response, "status_code", 200)
            if status < 400 and response.content:
                path.parent.mkdir(parents=True, exist_ok=True)
                partial = path.with_name(path.name + ".part")
                partial.write_bytes(response.content)
                partial.replace(path)
                return path
            last_error = f"HTTP {status}" if status >= 400 else "empty response body"
            if status >= 400 and status not in _TRANSIENT_HTTP:
                break
        if attempt < DOWNLOAD_ATTEMPTS - 1:
            time.sleep(2.0 * (attempt + 1))
    raise WaveSpeedError(f"Downloading WaveSpeed output failed: {last_error} ({url})")
