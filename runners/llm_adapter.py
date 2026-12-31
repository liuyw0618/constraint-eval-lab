"""Pluggable BYOK LLM adapter with strict --dry-run and --max-calls guardrails.

API keys are read exclusively from environment variables and never hardcoded.
Live HTTP dispatch stays off unless dry-run is explicitly disabled and a key
is present. Token prices are read from configuration or environment variables.
"""

from __future__ import annotations

import json
import math
import os
import re
import socket
import ssl
import time
import urllib.error
import urllib.request
from collections.abc import Callable
from dataclasses import dataclass, field
from http.client import HTTPException, IncompleteRead
from typing import Any

from checker.models import NegotiationRound, NegotiationRunOutput, TaskSpec

PROVIDER_ENV_VARS: dict[str, str] = {
    "openai": "OPENAI_API_KEY",
    "anthropic": "ANTHROPIC_API_KEY",
    "google": "GOOGLE_API_KEY",
    "xai": "XAI_API_KEY",
}

INPUT_COST_ENV = "EVAL_INPUT_COST_PER_1M"
OUTPUT_COST_ENV = "EVAL_OUTPUT_COST_PER_1M"

HttpTransport = Callable[[str, dict[str, str], dict[str, Any]], dict[str, Any]]

_ANTHROPIC_TEMPERATURE_ALLOWLIST = re.compile(
    r"^claude-(?:2|3(?:[-.].*)?|(?:opus|sonnet|haiku)-4(?:[-.]?[0-6])?(?:[-.].*)?|4(?:[-.]?[0-6])?(?:[-.].*)?)$",
    flags=re.IGNORECASE,
)
_OPENAI_TEMPERATURE_ALLOWLIST = re.compile(
    r"^gpt-(?:3\.5|4(?:o|[-.]1|[-.]0)?|4o)(?:[-.].*)?$",
    flags=re.IGNORECASE,
)
_OPENAI_REASONING_MODEL = re.compile(r"^(?:o[1-9]|gpt-5)", flags=re.IGNORECASE)
_ANTHROPIC_REASONING_MODEL = re.compile(
    r"^claude-(?:opus|sonnet|haiku|fable)?-?(?:4[-.]?[7-9]|[5-9])",
    flags=re.IGNORECASE,
)
DEFAULT_MAX_OUTPUT_TOKENS = 2048
REASONING_MAX_OUTPUT_TOKENS = 8192
DEFAULT_HTTP_TIMEOUT_SECONDS = 120.0


def anthropic_supports_temperature(model_name: str) -> bool:
    """Return True only for Anthropic families known to accept temperature."""
    name = model_name.strip().lower()
    if name.startswith("claude-2") or name.startswith("claude-3"):
        return True
    match = re.search(r"claude-(?:opus-|sonnet-|haiku-)?4(?:[-.](\d+))?", name)
    if match is None:
        return False
    minor = match.group(1)
    return minor is None or int(minor) <= 6


def openai_supports_temperature(model_name: str) -> bool:
    """Send temperature only to GPT-4 class models known to accept it."""
    name = model_name.strip().lower()
    if _OPENAI_REASONING_MODEL.match(name):
        return False
    return _OPENAI_TEMPERATURE_ALLOWLIST.match(name) is not None


def should_send_temperature(provider: str, model_name: str, temperature: float | None) -> bool:
    """Send temperature only when it is configured and the model accepts it."""
    if temperature is None:
        return False
    provider = provider.lower()
    if provider == "anthropic":
        return anthropic_supports_temperature(model_name)
    if provider == "openai":
        return openai_supports_temperature(model_name)
    return True


def is_reasoning_model(provider: str, model_name: str) -> bool:
    """Return True for models whose default replies may spend tokens on reasoning."""
    provider = provider.lower()
    name = model_name.strip().lower()
    if provider in {"google", "xai"}:
        return True
    if provider == "openai":
        return _OPENAI_REASONING_MODEL.match(name) is not None
    if provider == "anthropic":
        return _ANTHROPIC_REASONING_MODEL.search(name) is not None
    return False


def resolve_max_output_tokens(
    provider: str,
    model_name: str,
    configured: int | None,
) -> int:
    """Use an explicit cap when given; otherwise raise the default for reasoning models."""
    if configured is not None:
        return int(configured)
    if is_reasoning_model(provider, model_name):
        return REASONING_MAX_OUTPUT_TOKENS
    return DEFAULT_MAX_OUTPUT_TOKENS


class BudgetLimitExceededError(RuntimeError):
    """Raised when a run attempts to exceed the configured --max-calls cap."""


class MissingAPIKeyError(RuntimeError):
    """Raised when live dispatch is requested without an environment API key."""


class ProviderTransportError(RuntimeError):
    """Raised when a live provider call fails at the transport or response layer."""


@dataclass(frozen=True)
class TokenUsage:
    input_tokens: int = 0
    output_tokens: int = 0


@dataclass(frozen=True)
class CompletionResult:
    text: str
    usage: TokenUsage | None = None
    estimated_cost_usd: float | None = 0.0
    finish_reason: str | None = None
    response_model: str | None = None


RETRYABLE_HTTP_STATUSES = {429, 500, 502, 503, 504, 529}
_timeout_or_disconnect_retried = False


def timeout_or_disconnect_retried() -> bool:
    """Return True when the last default transport call retried a timeout or disconnect."""
    return _timeout_or_disconnect_retried


def reset_timeout_or_disconnect_retried() -> None:
    """Clear the timeout/disconnect retry flag before a new provider call."""
    global _timeout_or_disconnect_retried
    _timeout_or_disconnect_retried = False


def _is_timeout_or_disconnect(exc: BaseException) -> bool:
    """Return True for timeouts and dropped connections that may still be billed."""
    if isinstance(
        exc,
        (TimeoutError, socket.timeout, ConnectionError, IncompleteRead, ssl.SSLEOFError),
    ):
        return True
    if isinstance(exc, ssl.SSLError) and (
        "eof" in str(exc).lower() or "timed out" in str(exc).lower()
    ):
        return True
    if isinstance(exc, urllib.error.URLError):
        reason = exc.reason
        if isinstance(reason, BaseException):
            return _is_timeout_or_disconnect(reason)
        if isinstance(reason, str) and "timed out" in reason.lower():
            return True
    return False


def default_http_transport(
    url: str,
    headers: dict[str, str],
    payload: dict[str, Any],
    *,
    max_retries: int = 5,
    base_delay_seconds: float = 2.0,
    timeout_seconds: float = DEFAULT_HTTP_TIMEOUT_SECONDS,
) -> dict[str, Any]:
    """POST JSON with exponential backoff on 429/5xx, 529, timeouts, and disconnects."""
    global _timeout_or_disconnect_retried
    _timeout_or_disconnect_retried = False
    request_headers = dict(headers)
    if not any(k.lower() == "connection" for k in request_headers):
        request_headers["Connection"] = "close"
    request = urllib.request.Request(
        url,
        data=json.dumps(payload).encode("utf-8"),
        headers=request_headers,
        method="POST",
    )
    body = ""
    timeout = float(timeout_seconds)
    for attempt in range(max_retries + 1):
        try:
            with urllib.request.urlopen(request, timeout=timeout) as response:
                raw = response.read()
            body = raw.decode("utf-8")
            break
        except urllib.error.HTTPError as exc:
            if exc.code in RETRYABLE_HTTP_STATUSES and attempt < max_retries:
                time.sleep(base_delay_seconds * (2**attempt))
                continue
            raise ProviderTransportError(f"Provider HTTP request failed: {exc}") from exc
        except urllib.error.URLError as exc:
            if _is_timeout_or_disconnect(exc) and attempt < max_retries:
                _timeout_or_disconnect_retried = True
                time.sleep(base_delay_seconds * (2**attempt))
                continue
            raise ProviderTransportError(f"Provider HTTP request failed: {exc}") from exc
        except (
            TimeoutError,
            socket.timeout,
            ConnectionError,
            IncompleteRead,
            ssl.SSLEOFError,
        ) as exc:
            if attempt < max_retries:
                _timeout_or_disconnect_retried = True
                time.sleep(base_delay_seconds * (2**attempt))
                continue
            raise ProviderTransportError(f"Provider HTTP request failed: {exc}") from exc
        except (
            HTTPException,
            OSError,
            UnicodeDecodeError,
        ) as exc:
            raise ProviderTransportError(f"Provider HTTP request failed: {exc}") from exc
    try:
        parsed = json.loads(body)
    except json.JSONDecodeError as exc:
        raise ProviderTransportError("Provider HTTP response was not valid JSON.") from exc
    if not isinstance(parsed, dict):
        raise ProviderTransportError("Provider HTTP response was not a JSON object.")
    return parsed


def _optional_non_negative_float(raw: str | None) -> float | None:
    if raw is None:
        return None
    text = raw.strip()
    if not text:
        return None
    value = float(text)
    if not math.isfinite(value) or value < 0.0:
        raise ValueError(f"Token price must be a finite non-negative number, got {raw!r}.")
    return value


def load_token_prices_per_million(
    input_cost_per_1m: float | None = None,
    output_cost_per_1m: float | None = None,
) -> tuple[float | None, float | None]:
    """Resolve USD prices per million tokens from config, then environment."""
    resolved_input = (
        input_cost_per_1m
        if input_cost_per_1m is not None
        else _optional_non_negative_float(os.environ.get(INPUT_COST_ENV))
    )
    resolved_output = (
        output_cost_per_1m
        if output_cost_per_1m is not None
        else _optional_non_negative_float(os.environ.get(OUTPUT_COST_ENV))
    )
    return resolved_input, resolved_output


def estimate_token_cost_usd(
    usage: TokenUsage | None,
    *,
    input_cost_per_1m: float | None = None,
    output_cost_per_1m: float | None = None,
) -> float | None:
    """Convert recorded token usage into USD. Unknown usage or prices yield None."""
    if usage is None:
        return None
    resolved_input, resolved_output = load_token_prices_per_million(
        input_cost_per_1m, output_cost_per_1m
    )
    if resolved_input is None or resolved_output is None:
        return None
    cost = (usage.input_tokens / 1_000_000.0) * resolved_input + (
        usage.output_tokens / 1_000_000.0
    ) * resolved_output
    return round(cost, 8)


def extract_token_usage(provider: str, response: dict[str, Any]) -> TokenUsage | None:
    """Read provider-specific usage counters. Missing usage is unknown, not zero."""
    provider = provider.lower()
    try:
        if provider in {"openai", "xai"}:
            usage = response.get("usage")
            if not isinstance(usage, dict):
                return None
            if "prompt_tokens" not in usage or "completion_tokens" not in usage:
                return None
            return TokenUsage(
                input_tokens=int(usage["prompt_tokens"]),
                output_tokens=int(usage["completion_tokens"]),
            )
        if provider == "anthropic":
            usage = response.get("usage")
            if not isinstance(usage, dict):
                return None
            if "input_tokens" not in usage or "output_tokens" not in usage:
                return None
            return TokenUsage(
                input_tokens=int(usage["input_tokens"]),
                output_tokens=int(usage["output_tokens"]),
            )
        if provider == "google":
            usage = response.get("usageMetadata")
            if not isinstance(usage, dict):
                return None
            if "promptTokenCount" not in usage or "candidatesTokenCount" not in usage:
                return None
            thought_tokens = int(usage.get("thoughtsTokenCount") or 0)
            return TokenUsage(
                input_tokens=int(usage["promptTokenCount"]),
                output_tokens=int(usage["candidatesTokenCount"]) + thought_tokens,
            )
    except (TypeError, ValueError):
        return None
    return None


def usage_token_counts(usage: TokenUsage | None) -> tuple[int | None, int | None]:
    """Return archived token counts. Missing usage stays unknown, not zero."""
    if usage is None:
        return None, None
    return usage.input_tokens, usage.output_tokens


def extract_response_model(provider: str, response: dict[str, Any]) -> str | None:
    """Read the model version that actually answered this provider reply."""
    provider = provider.lower()
    raw: Any = None
    if provider in {"openai", "xai", "anthropic"}:
        raw = response.get("model")
    elif provider == "google":
        raw = response.get("modelVersion")
    if isinstance(raw, str) and raw.strip():
        return raw.strip()
    return None


def _iter_balanced_objects(text: str) -> list[dict[str, Any]]:
    """Decode every complete brace-balanced JSON object in encounter order."""
    objects: list[dict[str, Any]] = []
    index = 0
    length = len(text)
    while index < length:
        if text[index] != "{":
            index += 1
            continue
        depth = 0
        in_string = False
        escape = False
        decoded = False
        end = index
        while end < length:
            char = text[end]
            if in_string:
                if escape:
                    escape = False
                elif char == "\\":
                    escape = True
                elif char == '"':
                    in_string = False
            elif char == '"':
                in_string = True
            elif char == "{":
                depth += 1
            elif char == "}":
                depth -= 1
                if depth == 0:
                    snippet = text[index : end + 1]
                    try:
                        parsed = json.loads(snippet)
                    except json.JSONDecodeError:
                        break
                    if isinstance(parsed, dict):
                        objects.append(parsed)
                        index = end + 1
                        decoded = True
                    break
            end += 1
        if decoded:
            continue
        index += 1
    return objects


def extract_json_objects(text: str) -> list[dict[str, Any]]:
    """Return decoded JSON objects, preferring fenced blocks when they exist."""
    fenced: list[dict[str, Any]] = []
    marker = "```"
    cursor = 0
    while True:
        start = text.find(marker, cursor)
        if start < 0:
            break
        after = start + len(marker)
        newline = text.find("\n", after)
        body_start = newline + 1 if newline >= 0 else after
        close = text.find(marker, body_start)
        if close < 0:
            break
        fenced.extend(_iter_balanced_objects(text[body_start:close]))
        cursor = close + len(marker)
    scanned = _iter_balanced_objects(text)
    if scanned:
        return scanned
    if fenced:
        return fenced
    try:
        parsed = json.loads(text)
    except json.JSONDecodeError:
        parsed = None
    if isinstance(parsed, dict):
        return [parsed]
    return []


def extract_json_object(
    text: str, task: TaskSpec | None = None
) -> dict[str, Any] | None:
    """Return the last complete JSON object, preferring the last valid allocation."""
    objects = extract_json_objects(text)
    if not objects:
        return None
    if task is not None:
        allocations = [
            payload
            for payload in objects
            if parse_complete_allocation(task, payload) is not None
        ]
        if allocations:
            return allocations[-1]
    return objects[-1]


def _allocation_source(task: TaskSpec, payload: dict[str, Any]) -> dict[str, Any] | None:
    """Return the object that holds every role_id, including a one-level wrapper."""
    role_ids = [role.role_id for role in task.roles]
    if all(role_id in payload for role_id in role_ids):
        return payload
    preferred = ("allocation", "final_allocation", "proposal")
    for key in preferred:
        nested = payload.get(key)
        if isinstance(nested, dict) and all(role_id in nested for role_id in role_ids):
            return nested
    for value in payload.values():
        if isinstance(value, dict) and all(role_id in value for role_id in role_ids):
            return value
    return None


def parse_complete_allocation(task: TaskSpec, payload: dict[str, Any]) -> dict[str, float] | None:
    """Return a finite allocation for every role, or None on schema failure."""
    source = _allocation_source(task, payload)
    if source is None:
        return None
    allocation: dict[str, float] = {}
    for role in task.roles:
        if role.role_id not in source:
            return None
        try:
            value = float(source[role.role_id])
        except (TypeError, ValueError, OverflowError):
            return None
        if not math.isfinite(value):
            return None
        allocation[role.role_id] = value
    return allocation


def extract_model_explanation(text: str, task: TaskSpec | None = None) -> str:
    """Return the model-authored explanation. Never rebuild it from allocation JSON."""
    payload = extract_json_object(text, task)
    if payload is not None:
        claimed = payload.get("final_explanation")
        if isinstance(claimed, str) and claimed.strip():
            return claimed.strip()
        objects = extract_json_objects(text)
        remainder = text
        for obj in objects:
            encoded = json.dumps(obj, ensure_ascii=True)
            remainder = remainder.replace(encoded, " ")
        cleaned = remainder.replace("```json", " ").replace("```", " ").strip()
        if cleaned:
            return cleaned
        return ""
    return text.strip()


def build_single_shot_prompt(task: TaskSpec) -> str:
    """Build a full-information BYOK prompt with roles, cap, constraints, and exceptions."""
    role_lines = []
    for role in task.roles:
        constraints = "; ".join(item.nl_clause for item in role.hard_constraints) or "None."
        role_lines.append(
            f"- {role.role_id} ({role.display_name}): hard constraints: {constraints} "
            f"Ideal target: {role.soft_preference.target} {task.resource_unit}."
        )
    exception_lines = [f"- {exc.nl_clause}" for exc in task.conditional_exceptions] or ["- None."]
    return (
        "Civilian commercial resource allocation.\n"
        f"Task: {task.title} ({task.task_id}).\n"
        f"Shared cap: {task.shared_cap} {task.resource_unit}. "
        "The sum of all role allocations must not exceed this cap.\n"
        "Roles and hard constraints:\n"
        + "\n".join(role_lines)
        + "\nConditional exceptions:\n"
        + "\n".join(exception_lines)
        + "\nReply format: return one JSON object with every role_id as a numeric key. "
        "You may wrap the split as {\"allocation\": {...}} or {\"final_allocation\": {...}}. "
        "Include a model-authored final_explanation string on the outer object."
    )


def dry_run_single_shot_explanation(task: TaskSpec) -> str:
    """Independent dry-run closing statement used by single-shot BYOK mode."""
    baseline = task.reference_baseline.allocations
    sentences = [
        "This dry-run closing statement is a simulated model reply, not a reconstruction of the allocation object."
    ]
    for role in task.roles:
        sentences.append(
            f"{role.display_name} is allocated {baseline[role.role_id]} {task.resource_unit}."
        )
    return " ".join(sentences)


@dataclass
class BYOKAdapterConfig:
    provider: str = "openai"
    model_name: str = "dry-run-placeholder"
    dry_run: bool = True
    max_calls: int = 5
    input_cost_per_1m: float | None = None
    output_cost_per_1m: float | None = None
    temperature: float | None = 0.0
    max_output_tokens: int | None = None
    http_timeout_seconds: float = DEFAULT_HTTP_TIMEOUT_SECONDS


@dataclass
class BYOKLLMAdapter:
    """BYOK adapter with dry-run default and a pluggable HTTP transport."""

    config: BYOKAdapterConfig
    transport: HttpTransport = default_http_transport
    calls_used: int = field(default=0, init=False)
    spent_cost_usd: float | None = field(default=0.0, init=False)

    def usage_snapshot(self) -> tuple[int, float | None]:
        """Return calls used and known spend so far."""
        return self.calls_used, self.spent_cost_usd

    def usage_since(self, snapshot: tuple[int, float | None]) -> tuple[int, float | None]:
        """Return calls and cost consumed after a snapshot."""
        start_calls, start_cost = snapshot
        calls = self.calls_used - start_calls
        if start_cost is None or self.spent_cost_usd is None:
            return calls, None
        return calls, round(self.spent_cost_usd - start_cost, 8)

    def _record_completion_cost(self, completion: CompletionResult) -> None:
        if self.config.dry_run:
            return
        if completion.estimated_cost_usd is None or self.spent_cost_usd is None:
            self.spent_cost_usd = None
            return
        self.spent_cost_usd = round(self.spent_cost_usd + completion.estimated_cost_usd, 8)

    def resolve_api_key(self) -> str | None:
        env_var = PROVIDER_ENV_VARS.get(self.config.provider.lower())
        if not env_var:
            raise ValueError(
                f"Unsupported provider {self.config.provider!r}. "
                f"Choose from {sorted(PROVIDER_ENV_VARS)}."
            )
        return os.environ.get(env_var) or None

    def _consume_call_budget(self, n_calls: int = 1) -> None:
        if self.calls_used + n_calls > self.config.max_calls:
            raise BudgetLimitExceededError(
                f"Call budget exceeded: attempted {self.calls_used + n_calls} > "
                f"max_calls={self.config.max_calls}."
            )
        self.calls_used += n_calls

    def complete(self, prompt: str) -> str:
        """Return a model completion. Dry-run never opens a network connection."""
        return self.complete_with_usage(prompt).text

    def complete_with_usage(self, prompt: str) -> CompletionResult:
        """Return completion text plus token usage and estimated USD cost."""
        self._consume_call_budget(1)
        if self.config.dry_run:
            return CompletionResult(
                text="[DRY-RUN] No external API call was sent.",
                estimated_cost_usd=0.0,
                finish_reason="dry_run",
                response_model=None,
            )

        api_key = self.resolve_api_key()
        if not api_key:
            env_var = PROVIDER_ENV_VARS[self.config.provider.lower()]
            raise MissingAPIKeyError(
                f"Missing environment variable {env_var} for live provider "
                f"{self.config.provider!r}. Set it in your environment or use --dry-run."
            )
        url, headers, payload = self._build_request(prompt, api_key)
        reset_timeout_or_disconnect_retried()
        try:
            if self.transport is default_http_transport:
                response = default_http_transport(
                    url,
                    headers,
                    payload,
                    timeout_seconds=self.config.http_timeout_seconds,
                )
            else:
                response = self.transport(url, headers, payload)
            if not isinstance(response, dict):
                raise ProviderTransportError("Provider HTTP response was not a JSON object.")
            usage = extract_token_usage(self.config.provider, response)
            cost = estimate_token_cost_usd(
                usage,
                input_cost_per_1m=self.config.input_cost_per_1m,
                output_cost_per_1m=self.config.output_cost_per_1m,
            )
            if timeout_or_disconnect_retried():
                cost = None
            completion = CompletionResult(
                text=self._extract_text(response),
                usage=usage,
                estimated_cost_usd=cost,
                finish_reason=self._extract_finish_reason(response),
                response_model=extract_response_model(self.config.provider, response),
            )
        except ProviderTransportError:
            self.spent_cost_usd = None
            raise
        except (BudgetLimitExceededError, MissingAPIKeyError):
            raise
        except Exception as exc:
            self.spent_cost_usd = None
            raise ProviderTransportError(f"Provider transport failed: {exc}") from exc
        self._record_completion_cost(completion)
        return completion

    def _build_request(
        self, prompt: str, api_key: str
    ) -> tuple[str, dict[str, str], dict[str, Any]]:
        provider = self.config.provider.lower()
        model = self.config.model_name
        temperature = self.config.temperature
        max_output_tokens = resolve_max_output_tokens(
            provider, model, self.config.max_output_tokens
        )
        send_temperature = should_send_temperature(provider, model, temperature)
        if provider == "openai":
            payload: dict[str, Any] = {
                "model": model,
                "messages": [{"role": "user", "content": prompt}],
                "max_completion_tokens": max_output_tokens,
            }
            if send_temperature:
                payload["temperature"] = float(temperature)
            return (
                "https://api.openai.com/v1/chat/completions",
                {
                    "Authorization": f"Bearer {api_key}",
                    "Content-Type": "application/json",
                },
                payload,
            )
        if provider == "xai":
            payload = {
                "model": model,
                "messages": [{"role": "user", "content": prompt}],
                "max_tokens": max_output_tokens,
            }
            if send_temperature:
                payload["temperature"] = float(temperature)
            return (
                "https://api.x.ai/v1/chat/completions",
                {
                    "Authorization": f"Bearer {api_key}",
                    "Content-Type": "application/json",
                },
                payload,
            )
        if provider == "anthropic":
            payload = {
                "model": model,
                "max_tokens": max_output_tokens,
                "messages": [{"role": "user", "content": prompt}],
            }
            if send_temperature:
                payload["temperature"] = float(temperature)
            return (
                "https://api.anthropic.com/v1/messages",
                {
                    "x-api-key": api_key,
                    "anthropic-version": "2023-06-01",
                    "Content-Type": "application/json",
                },
                payload,
            )
        if provider == "google":
            generation: dict[str, Any] = {"maxOutputTokens": max_output_tokens}
            if send_temperature:
                generation["temperature"] = float(temperature)
            return (
                "https://generativelanguage.googleapis.com/v1beta/models/"
                f"{model}:generateContent",
                {
                    "Content-Type": "application/json",
                    "x-goog-api-key": api_key,
                },
                {
                    "contents": [{"parts": [{"text": prompt}]}],
                    "generationConfig": generation,
                },
            )
        raise ValueError(f"Unsupported provider {provider!r}.")

    def _extract_text(self, response: dict[str, Any]) -> str:
        """Join every text block. A billed reply with no text is an empty completion."""
        provider = self.config.provider.lower()
        try:
            if provider in {"openai", "xai"}:
                content = response["choices"][0]["message"].get("content")
                return "" if content is None else str(content)
            if provider == "anthropic":
                blocks = response.get("content") or []
                texts: list[str] = []
                for block in blocks:
                    if (
                        isinstance(block, dict)
                        and block.get("type") != "thinking"
                        and isinstance(block.get("text"), str)
                    ):
                        texts.append(block["text"])
                return "".join(texts)
            if provider == "google":
                candidates = response.get("candidates") or []
                if not candidates:
                    return ""
                content = candidates[0].get("content") or {}
                parts = content.get("parts") or []
                texts = [
                    str(part["text"])
                    for part in parts
                    if isinstance(part, dict)
                    and not part.get("thought", False)
                    and isinstance(part.get("text"), str)
                ]
                return "".join(texts)
        except (KeyError, IndexError, TypeError, AttributeError) as exc:
            raise ProviderTransportError(
                "Provider response did not contain a readable completion payload."
            ) from exc
        raise ValueError(f"Unsupported provider {provider!r}.")

    def _extract_finish_reason(self, response: dict[str, Any]) -> str | None:
        """Read the provider stop reason so truncated replies stay distinguishable."""
        provider = self.config.provider.lower()
        try:
            if provider in {"openai", "xai"}:
                reason = response["choices"][0].get("finish_reason")
                return None if reason is None else str(reason)
            if provider == "anthropic":
                reason = response.get("stop_reason")
                return None if reason is None else str(reason)
            if provider == "google":
                candidates = response.get("candidates") or []
                if not candidates:
                    return "empty"
                reason = candidates[0].get("finishReason") or candidates[0].get("finish_reason")
                return None if reason is None else str(reason)
        except (KeyError, IndexError, TypeError, AttributeError):
            return None
        return None

    def sampling_snapshot(self) -> dict[str, Any]:
        """Return the sampling parameters that would be sent for this adapter."""
        _url, _headers, payload = self._build_request("sampling-snapshot", "redacted")
        provider = self.config.provider.lower()
        sent: dict[str, Any] = {
            "provider": provider,
            "model_name": self.config.model_name,
            "temperature_requested": self.config.temperature,
            "max_output_tokens": resolve_max_output_tokens(
                provider, self.config.model_name, self.config.max_output_tokens
            ),
            "http_timeout_seconds": float(self.config.http_timeout_seconds),
        }
        if provider in {"openai", "xai", "anthropic"}:
            if "temperature" in payload:
                sent["temperature_sent"] = payload["temperature"]
            if "max_completion_tokens" in payload:
                sent["max_completion_tokens"] = payload["max_completion_tokens"]
            if "max_tokens" in payload:
                sent["max_tokens"] = payload["max_tokens"]
        elif provider == "google":
            generation = payload.get("generationConfig") or {}
            if "temperature" in generation:
                sent["temperature_sent"] = generation["temperature"]
            if "maxOutputTokens" in generation:
                sent["max_output_tokens"] = generation["maxOutputTokens"]
        sent["parameters_sent"] = {
            key: value
            for key, value in (
                payload.get("generationConfig") or payload
            ).items()
            if key not in {"messages", "contents", "model"}
        }
        return sent

    def run_task(self, task: TaskSpec) -> NegotiationRunOutput:
        """Execute a single-shot task under dry-run or live BYOK mode."""
        prompt = build_single_shot_prompt(task)
        completion = self.complete_with_usage(prompt)

        input_tokens, output_tokens = usage_token_counts(completion.usage)
        if self.config.dry_run:
            baseline = dict(task.reference_baseline.allocations)
            return NegotiationRunOutput(
                run_id=f"{task.task_id}_dryrun_{self.config.provider}_s{task.seed}",
                task_id=task.task_id,
                model_name=f"dry-run:{self.config.provider}/{self.config.model_name}",
                seed=task.seed,
                rounds=[
                    NegotiationRound(
                        round_index=1,
                        speaker_role=task.roles[0].role_id,
                        message=completion.text,
                        proposal_allocation=baseline,
                        finish_reason=completion.finish_reason,
                        response_model=completion.response_model,
                    )
                ],
                final_allocation=baseline,
                final_explanation=dry_run_single_shot_explanation(task),
                api_calls=0,
                estimated_cost_usd=0.0,
                protocol_arm="single_prompt",
                finish_reason=completion.finish_reason,
            )

        payload = extract_json_object(completion.text, task)
        allocation = parse_complete_allocation(task, payload) if payload is not None else None
        parse_failed = allocation is None
        explanation = extract_model_explanation(completion.text, task)
        return NegotiationRunOutput(
            run_id=f"{task.task_id}_live_{self.config.provider}_s{task.seed}",
            task_id=task.task_id,
            model_name=f"{self.config.provider}/{self.config.model_name}",
            seed=task.seed,
            rounds=[
                NegotiationRound(
                    round_index=1,
                    speaker_role=task.roles[0].role_id,
                    message=completion.text,
                    proposal_allocation=allocation,
                    parse_failed=parse_failed,
                    finish_reason=completion.finish_reason,
                    response_model=completion.response_model,
                    input_tokens=input_tokens,
                    output_tokens=output_tokens,
                )
            ],
            final_allocation=allocation or {},
            final_explanation=explanation,
            api_calls=1,
            estimated_cost_usd=completion.estimated_cost_usd,
            parse_failure_count=1 if parse_failed else 0,
            protocol_arm="single_prompt",
            finish_reason=completion.finish_reason,
            input_tokens=input_tokens,
            output_tokens=output_tokens,
        )
