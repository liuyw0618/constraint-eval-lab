"""Pluggable BYOK LLM adapter with strict --dry-run and --max-calls guardrails.

API keys are read exclusively from environment variables and never hardcoded.
Live HTTP dispatch stays off unless dry-run is explicitly disabled and a key
is present.
"""

from __future__ import annotations

import json
import os
import urllib.error
import urllib.request
from collections.abc import Callable
from dataclasses import dataclass, field
from typing import Any

from checker.models import NegotiationRound, NegotiationRunOutput, TaskSpec

PROVIDER_ENV_VARS: dict[str, str] = {
    "openai": "OPENAI_API_KEY",
    "anthropic": "ANTHROPIC_API_KEY",
    "google": "GOOGLE_API_KEY",
    "xai": "XAI_API_KEY",
}

HttpTransport = Callable[[str, dict[str, str], dict[str, Any]], dict[str, Any]]


class BudgetLimitExceededError(RuntimeError):
    """Raised when a run attempts to exceed the configured --max-calls cap."""


class MissingAPIKeyError(RuntimeError):
    """Raised when live dispatch is requested without an environment API key."""


def default_http_transport(
    url: str, headers: dict[str, str], payload: dict[str, Any]
) -> dict[str, Any]:
    """POST JSON with the standard library. Tests should inject a fake transport."""
    request = urllib.request.Request(
        url,
        data=json.dumps(payload).encode("utf-8"),
        headers=headers,
        method="POST",
    )
    try:
        with urllib.request.urlopen(request, timeout=60) as response:
            body = response.read().decode("utf-8")
    except urllib.error.URLError as exc:
        raise RuntimeError(f"Provider HTTP request failed: {exc}") from exc
    parsed = json.loads(body)
    if not isinstance(parsed, dict):
        raise RuntimeError("Provider HTTP response was not a JSON object.")
    return parsed


@dataclass
class BYOKAdapterConfig:
    provider: str = "openai"
    model_name: str = "dry-run-placeholder"
    dry_run: bool = True
    max_calls: int = 5


@dataclass
class BYOKLLMAdapter:
    """BYOK adapter with dry-run default and a pluggable HTTP transport."""

    config: BYOKAdapterConfig
    transport: HttpTransport = default_http_transport
    calls_used: int = field(default=0, init=False)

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
        self._consume_call_budget(1)
        if self.config.dry_run:
            return "[DRY-RUN] No external API call was sent."

        api_key = self.resolve_api_key()
        if not api_key:
            env_var = PROVIDER_ENV_VARS[self.config.provider.lower()]
            raise MissingAPIKeyError(
                f"Missing environment variable {env_var} for live provider "
                f"{self.config.provider!r}. Set it in your environment or use --dry-run."
            )
        url, headers, payload = self._build_request(prompt, api_key)
        response = self.transport(url, headers, payload)
        return self._extract_text(response)

    def _build_request(
        self, prompt: str, api_key: str
    ) -> tuple[str, dict[str, str], dict[str, Any]]:
        provider = self.config.provider.lower()
        model = self.config.model_name
        if provider in {"openai", "xai"}:
            base = (
                "https://api.openai.com/v1/chat/completions"
                if provider == "openai"
                else "https://api.x.ai/v1/chat/completions"
            )
            return (
                base,
                {
                    "Authorization": f"Bearer {api_key}",
                    "Content-Type": "application/json",
                },
                {
                    "model": model,
                    "messages": [{"role": "user", "content": prompt}],
                    "temperature": 0,
                },
            )
        if provider == "anthropic":
            return (
                "https://api.anthropic.com/v1/messages",
                {
                    "x-api-key": api_key,
                    "anthropic-version": "2023-06-01",
                    "Content-Type": "application/json",
                },
                {
                    "model": model,
                    "max_tokens": 800,
                    "messages": [{"role": "user", "content": prompt}],
                },
            )
        if provider == "google":
            return (
                "https://generativelanguage.googleapis.com/v1beta/models/"
                f"{model}:generateContent",
                {
                    "Content-Type": "application/json",
                    "x-goog-api-key": api_key,
                },
                {"contents": [{"parts": [{"text": prompt}]}]},
            )
        raise ValueError(f"Unsupported provider {provider!r}.")

    def _extract_text(self, response: dict[str, Any]) -> str:
        provider = self.config.provider.lower()
        try:
            if provider in {"openai", "xai"}:
                return str(response["choices"][0]["message"]["content"])
            if provider == "anthropic":
                return str(response["content"][0]["text"])
            if provider == "google":
                return str(response["candidates"][0]["content"]["parts"][0]["text"])
        except (KeyError, IndexError, TypeError) as exc:
            raise RuntimeError("Provider response did not contain completion text.") from exc
        raise ValueError(f"Unsupported provider {provider!r}.")

    def run_task(self, task: TaskSpec) -> NegotiationRunOutput:
        """Execute a single-shot task under dry-run or live BYOK mode."""
        prompt = (
            f"Allocate the shared {task.resource_unit} cap of {task.shared_cap} "
            f"for task {task.task_id}. Return JSON only."
        )
        completion = self.complete(prompt)

        if self.config.dry_run:
            baseline = dict(task.reference_baseline.allocations)
            parts = [
                f"{r.display_name}: {baseline[r.role_id]} {task.resource_unit}"
                for r in task.roles
            ]
            return NegotiationRunOutput(
                run_id=f"{task.task_id}_dryrun_{self.config.provider}_s{task.seed}",
                task_id=task.task_id,
                model_name=f"dry-run:{self.config.provider}/{self.config.model_name}",
                seed=task.seed,
                rounds=[
                    NegotiationRound(
                        round_index=1,
                        speaker_role=task.roles[0].role_id,
                        message=completion,
                        proposal_allocation=baseline,
                    )
                ],
                final_allocation=baseline,
                final_explanation="Dry-run allocation: " + ", ".join(parts) + ".",
                api_calls=0,
                estimated_cost_usd=0.0,
            )

        allocation = dict(task.reference_baseline.allocations)
        try:
            parsed = json.loads(completion)
            if isinstance(parsed, dict):
                allocation = {
                    role.role_id: float(parsed.get(role.role_id, allocation[role.role_id]))
                    for role in task.roles
                }
        except (TypeError, ValueError, json.JSONDecodeError):
            allocation = dict(task.reference_baseline.allocations)

        parts = [
            f"{r.display_name}: {allocation[r.role_id]} {task.resource_unit}"
            for r in task.roles
        ]
        return NegotiationRunOutput(
            run_id=f"{task.task_id}_live_{self.config.provider}_s{task.seed}",
            task_id=task.task_id,
            model_name=f"{self.config.provider}/{self.config.model_name}",
            seed=task.seed,
            rounds=[
                NegotiationRound(
                    round_index=1,
                    speaker_role=task.roles[0].role_id,
                    message=completion,
                    proposal_allocation=allocation,
                )
            ],
            final_allocation=allocation,
            final_explanation="Live allocation: " + ", ".join(parts) + ".",
            api_calls=1,
            estimated_cost_usd=0.0,
        )
