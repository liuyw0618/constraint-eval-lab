"""Pluggable BYOK LLM adapter with strict --dry-run and --max-calls guardrails.

API keys are read exclusively from environment variables and never hardcoded.
"""

from __future__ import annotations

import os
from dataclasses import dataclass, field

from checker.models import NegotiationRound, NegotiationRunOutput, TaskSpec

PROVIDER_ENV_VARS: dict[str, str] = {
    "openai": "OPENAI_API_KEY",
    "anthropic": "ANTHROPIC_API_KEY",
    "google": "GOOGLE_API_KEY",
    "xai": "XAI_API_KEY",
}


class BudgetLimitExceededError(RuntimeError):
    """Raised when a run attempts to exceed the configured --max-calls cap."""


@dataclass
class BYOKAdapterConfig:
    provider: str = "openai"
    model_name: str = "dry-run-placeholder"
    dry_run: bool = True
    max_calls: int = 5


@dataclass
class BYOKLLMAdapter:
    """Minimal BYOK adapter skeleton ready for live provider wiring in Wave 2."""

    config: BYOKAdapterConfig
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

    def run_task(self, task: TaskSpec) -> NegotiationRunOutput:
        """Execute a task under --dry-run or live BYOK mode."""
        self._consume_call_budget(1)

        if self.config.dry_run:
            baseline = dict(task.reference_baseline.allocations)
            parts = [
                f"{r.display_name}: {baseline[r.role_id]:.0f} {task.resource_unit}"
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
                        message="[DRY-RUN] No external API call was sent.",
                    )
                ],
                final_allocation=baseline,
                final_explanation="Dry-run allocation: " + ", ".join(parts) + ".",
                api_calls=0,
                estimated_cost_usd=0.0,
            )

        api_key = self.resolve_api_key()
        if not api_key:
            env_var = PROVIDER_ENV_VARS[self.config.provider.lower()]
            raise RuntimeError(
                f"Missing environment variable {env_var} for live provider "
                f"{self.config.provider!r}. Set it in your environment or use --dry-run."
            )

        raise NotImplementedError(
            "Live HTTP dispatch is intentionally deferred to Wave 2 (Codex hardening). "
            "Use --mode mock or --dry-run in Wave 1."
        )
