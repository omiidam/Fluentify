"""Provider-neutral LLM interface and the verified ArvanCloud adapter.

Verified contract (docs.arvancloud.ir, AIaaS, checked 2026-12-01):

    POST <endpoint>/chat/completions
    Authorization: apikey <machine-user key>
    Content-Type: application/json
    {"model": "...", "messages": [...], "max_tokens": 300, "temperature": 0.7}

The response is OpenAI-shaped: ``choices[0].message.content`` plus ``usage``.
The supplied endpoint is an AIaaS endpoint base, so the route is appended once.
Native tool calling and ``response_format`` are not documented for AIaaS and
are therefore off by default (``FLUENTIFY_AI_NATIVE_TOOLS`` / ``_JSON_MODE``).
"""

from __future__ import annotations

import json
import socket
import time
import urllib.error
import urllib.request
from dataclasses import dataclass, field

from .. import config


class LlmError(Exception):
    def __init__(self, code: str, message: str, status: int = 0, retryable: bool = False,
                 input_tokens: int = 0, output_tokens: int = 0):
        super().__init__(message)
        self.code = code
        self.message = message
        self.status = status
        self.retryable = retryable
        self.input_tokens = input_tokens
        self.output_tokens = output_tokens


@dataclass
class Completion:
    text: str
    model: str
    input_tokens: int = 0
    output_tokens: int = 0
    cached_tokens: int = 0
    latency_ms: int = 0
    raw_usage: dict = field(default_factory=dict)


def _redact(text: str) -> str:
    key = config.ARVAN_AI_API_KEY
    if key and key in text:
        text = text.replace(key, "[redacted]")
    return text[:400]


class ArvanCloudProvider:
    """The only place that knows ArvanCloud's wire format."""

    name = "arvancloud"

    def __init__(self, *, endpoint: str | None = None, model: str | None = None,
                 api_key: str | None = None, timeout: int | None = None):
        self.endpoint = (endpoint if endpoint is not None else config.ARVAN_AI_ENDPOINT).rstrip("/")
        self.model = model if model is not None else config.ARVAN_AI_MODEL
        self.api_key = api_key if api_key is not None else config.ARVAN_AI_API_KEY
        self.timeout = timeout if timeout is not None else config.AI_TIMEOUT

    @property
    def configured(self) -> bool:
        return bool(self.api_key and self.endpoint and self.model)

    def url(self) -> str:
        if self.endpoint.endswith("/chat/completions"):
            return self.endpoint
        return self.endpoint + "/chat/completions"

    # Kept separate so tests can substitute a transport without a network.
    def _post(self, url: str, body: bytes, headers: dict, timeout: int) -> tuple[int, bytes]:
        request = urllib.request.Request(url, data=body, headers=headers, method="POST")
        try:
            with urllib.request.urlopen(request, timeout=timeout) as response:
                return response.status, response.read()
        except urllib.error.HTTPError as exc:
            return exc.code, exc.read()[:4000]
        except (urllib.error.URLError, socket.timeout, TimeoutError, OSError) as exc:
            raise LlmError("provider_unreachable", _redact(str(exc)), retryable=True)

    def complete(self, messages: list[dict], *, max_tokens: int = 300,
                 temperature: float = 0.2, json_mode: bool = False,
                 reasoning_effort: str | None = None,
                 no_thinking: bool = False,
                 retries: int = 1) -> Completion:
        if not self.configured:
            raise LlmError("not_configured",
                           "The intelligence provider is not configured on this server.")
        payload: dict = {
            "model": self.model,
            "messages": messages,
            "max_tokens": max(1, min(int(max_tokens), 4000)),
            "temperature": max(0.0, min(float(temperature), 1.5)),
        }
        # Only send optional fields when an operator has confirmed support with
        # a controlled call; AIaaS docs do not promise them.
        if json_mode and config.AI_JSON_MODE:
            payload["response_format"] = {"type": "json_object"}
        if reasoning_effort and config.AI_NATIVE_TOOLS:
            payload["reasoning_effort"] = reasoning_effort
        if no_thinking and config.AI_NO_THINKING:
            # Verified: the gateway accepts this and returns content only.
            payload["thinking"] = {"type": "disabled"}
        body = json.dumps(payload, ensure_ascii=False).encode("utf-8")
        headers = {"Authorization": f"apikey {self.api_key}",
                   "Content-Type": "application/json",
                   "Accept": "application/json"}
        started = time.monotonic()
        attempts = 0
        while True:
            attempts += 1
            status, raw = self._post(self.url(), body, headers, self.timeout)
            if status == 200:
                break
            message = ""
            try:
                error = json.loads(raw.decode("utf-8", "replace"))
                message = str((error.get("error") or {}).get("message")
                              or error.get("message") or "")[:300]
            except (ValueError, AttributeError):
                message = raw.decode("utf-8", "replace")[:200]
            if status in (429, 500, 502, 503, 504) and attempts <= retries:
                # Safe: a chat completion without side effects is idempotent.
                delay = (1.5 ** attempts) + 0.25
                retry_after = 0.0
                try:
                    retry_after = float(message) if message else 0.0
                except ValueError:
                    pass
                time.sleep(min(10.0, max(delay, retry_after)))
                continue
            code = ("rate_limited" if status == 429 else
                    "provider_auth" if status in (401, 403) else
                    "provider_error")
            hint = ("Check ARVAN_AI_API_KEY and the endpoint's rate limit."
                    if status in (401, 403, 429) else "The provider rejected the request.")
            raise LlmError(code, hint, status, retryable=status >= 500)
        latency = int((time.monotonic() - started) * 1000)
        data = {}
        usage = {}
        try:
            data = json.loads(raw.decode("utf-8"))
            usage = data.get("usage") if isinstance(data.get("usage"), dict) else {}
            content = data["choices"][0]["message"]["content"]
            if not isinstance(content, str) or not content.strip():
                raise ValueError("empty content")
        except (ValueError, KeyError, IndexError, TypeError):
            raise LlmError(
                "malformed_response",
                "The provider returned a response this server could not read.",
                input_tokens=int(usage.get("prompt_tokens") or 0),
                output_tokens=int(usage.get("completion_tokens") or 0))
        usage = data.get("usage") if isinstance(data.get("usage"), dict) else {}
        return Completion(
            text=content.strip(),
            model=str(data.get("model") or self.model),
            input_tokens=int(usage.get("prompt_tokens") or 0),
            output_tokens=int(usage.get("completion_tokens") or 0),
            cached_tokens=int(usage.get("prompt_cache_hit_tokens")
                              or usage.get("cached_tokens") or 0),
            latency_ms=latency,
            raw_usage=usage,
        )


# The single seam business code uses; swapping providers does not touch it.
provider = ArvanCloudProvider()


def health() -> dict:
    configured = config.ai_configured()
    return {
        "enabled": config.AI_ENABLED,
        "configured": configured,
        "provider": "ArvanCloud AI",
        "model": config.ARVAN_AI_MODEL,
        "endpoint_host": config.ARVAN_AI_ENDPOINT.split("/")[2] if "//" in config.ARVAN_AI_ENDPOINT else "",
        "route": "/chat/completions",
        "auth": "Authorization: apikey (backend only)",
        "native_tools": bool(config.AI_NATIVE_TOOLS),
        "json_mode": bool(config.AI_JSON_MODE),
        # AIaaS documentation shows non-streaming chat completions only.
        "streaming": False,
        "streaming_note": "Enable only after a controlled call proves the endpoint streams.",
    }
