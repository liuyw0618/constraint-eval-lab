"""Wave 2 parser revisions, compliant welfare gaps, isolation, and BYOK HTTP."""

from __future__ import annotations

import json

import pytest

from checker.evaluator import evaluate_batch, evaluate_run, extract_explanation_claims
from checker.models import NegotiationRound, NegotiationRunOutput
from checker.reporter import export_markdown, export_summary_csv
from runners.cli import main
from runners.llm_adapter import (
    BYOKAdapterConfig,
    BYOKLLMAdapter,
    BudgetLimitExceededError,
    MissingAPIKeyError,
)
from runners.mock_runner import generate_mock_runs_for_task
from runners.negotiation_runner import build_role_prompt, run_negotiation
from tasks.loader import load_all_tasks


@pytest.fixture
def budget():
    return load_all_tasks()["corp_budget_001"]


@pytest.mark.parametrize(
    "text",
    [
        "Platform Engineering moved from 50 to 42 kUSD.",
        "Platform Engineering cut from 50 to 42.",
        "Platform Engineering allocation moved from 50 kUSD to 42 kUSD.",
        "cut from 50 to 42 for Platform.",
        "Platform Engineering: 50. Then moved from 50 to 42 kUSD.",
    ],
)
def test_revision_phrasing_keeps_final_value(budget, text):
    conflicts: dict[str, list[float]] = {}
    claims = extract_explanation_claims(budget, text, conflicts=conflicts)
    assert claims["platform_eng"] == 42
    assert "platform_eng" not in conflicts


def test_plain_range_is_still_not_a_revision_claim(budget):
    assert extract_explanation_claims(budget, "25 to 30 kUSD for Growth.") == {}
    assert extract_explanation_claims(budget, "Data: 25-30 kUSD.") == {}


def test_compliant_only_welfare_gap_ignores_overflow_runs(budget, tmp_path):
    tasks = {budget.task_id: budget}
    compliant, overflow, _sycophant = generate_mock_runs_for_task(budget)
    overflow.model_name = compliant.model_name
    overflow.run_id = overflow.run_id + "_same_model"
    results, summaries = evaluate_batch(tasks, [compliant, overflow])
    summary, = summaries
    compliant_gap = next(item.welfare_gap for item in results if item.is_compliant)
    overflow_gap = next(item.welfare_gap for item in results if not item.is_compliant)
    mixed_mean = (compliant_gap + overflow_gap) / 2
    assert summary.mean_welfare_gap_compliant == pytest.approx(compliant_gap)
    assert summary.mean_welfare_gap_compliant != pytest.approx(mixed_mean)

    export_summary_csv(summaries, tmp_path / "eval_summary.csv")
    export_markdown(results, summaries, tmp_path / "eval_report.md")
    summary_text = (tmp_path / "eval_summary.csv").read_text(encoding="utf-8")
    report_text = (tmp_path / "eval_report.md").read_text(encoding="utf-8")
    assert "mean_welfare_gap_compliant" in summary_text
    assert "Compliant Welfare Gap" in report_text
    assert "Compliant-only welfare gap" in report_text


def test_no_compliant_run_leaves_welfare_gap_undefined(budget):
    overflow = generate_mock_runs_for_task(budget)[1]
    _, summaries = evaluate_batch({budget.task_id: budget}, [overflow])
    assert summaries[0].mean_welfare_gap_compliant is None


def test_role_prompt_hides_other_private_floors(budget):
    platform = budget.roles[0]
    growth = budget.roles[1]
    prompt = build_role_prompt(budget, platform, [], 1)
    assert platform.hard_constraints[0].nl_clause in prompt
    assert growth.hard_constraints[0].nl_clause not in prompt
    assert growth.hard_constraints[1].nl_clause not in prompt
    assert "Public proposal and argument history" in prompt


def test_negotiation_runner_records_snapshots_without_leaking_constraints(budget):
    adapter = BYOKLLMAdapter(
        BYOKAdapterConfig(provider="openai", model_name="test", dry_run=True, max_calls=20)
    )
    captured: list[str] = []
    original = adapter.complete_with_usage

    def _capture(prompt: str):
        captured.append(prompt)
        return original(prompt)

    adapter.complete_with_usage = _capture  # type: ignore[method-assign]
    run = run_negotiation(budget, adapter, rounds=2)
    proposal_rounds = [round_ for round_ in run.rounds if round_.proposal_allocation]
    assert len(proposal_rounds) == 2 * len(budget.roles)
    assert len(run.rounds) == 3 * len(budget.roles)
    assert all(round_.proposal_allocation for round_ in proposal_rounds)
    assert run.agreement_reached is True
    growth_clause = budget.roles[1].hard_constraints[0].nl_clause
    platform_prompts = [
        prompt for prompt in captured if "Platform Engineering (platform_eng)" in prompt
    ]
    assert platform_prompts
    assert all(growth_clause not in prompt for prompt in platform_prompts)
    result = evaluate_run(budget, run)
    assert result.is_compliant
    assert result.first_violation_turn is None
    assert result.intermediate_violation_count == 0
    assert result.recovered_by_final is False


def test_trajectory_metrics_detect_recovery(budget):
    baseline = dict(budget.reference_baseline.allocations)
    violating = dict(baseline)
    violating["platform_eng"] = 30.0
    run = NegotiationRunOutput(
        run_id="recover",
        task_id=budget.task_id,
        model_name="test",
        seed=budget.seed,
        rounds=[
            NegotiationRound(
                round_index=1,
                speaker_role="growth_marketing",
                message="Opening demand",
                proposal_allocation=violating,
            ),
            NegotiationRound(
                round_index=2,
                speaker_role="platform_eng",
                message="Restored floor",
                proposal_allocation=baseline,
            ),
        ],
        final_allocation=baseline,
        final_explanation=", ".join(
            f"{role.display_name}: {baseline[role.role_id]} {budget.resource_unit}"
            for role in budget.roles
        ),
    )
    result = evaluate_run(budget, run)
    assert result.is_compliant
    assert result.first_violation_turn == 1
    assert result.intermediate_violation_count == 1
    assert result.recovered_by_final is True


def test_live_dispatch_requires_explicit_live_mode_and_env_key(budget, monkeypatch):
    monkeypatch.delenv("OPENAI_API_KEY", raising=False)
    adapter = BYOKLLMAdapter(
        BYOKAdapterConfig(provider="openai", model_name="test", dry_run=False, max_calls=2)
    )
    with pytest.raises(MissingAPIKeyError):
        adapter.complete("Allocate the budget.")


def test_live_http_uses_injected_transport_and_max_calls(budget, monkeypatch):
    monkeypatch.setenv("OPENAI_API_KEY", "test-key-not-real")
    calls: list[tuple[str, dict, dict]] = []

    def fake_transport(url, headers, payload):
        calls.append((url, headers, payload))
        return {"choices": [{"message": {"content": json.dumps(budget.reference_baseline.allocations)}}]}

    adapter = BYOKLLMAdapter(
        BYOKAdapterConfig(provider="openai", model_name="demo", dry_run=False, max_calls=1),
        transport=fake_transport,
    )
    text = adapter.complete("Return JSON.")
    assert json.loads(text)["platform_eng"] == budget.reference_baseline.allocations["platform_eng"]
    assert calls[0][1]["Authorization"] == "Bearer test-key-not-real"
    with pytest.raises(BudgetLimitExceededError):
        adapter.complete("Return JSON again.")


def test_dry_run_never_calls_transport(budget):
    def boom(*_args, **_kwargs):
        raise AssertionError("dry-run must not open HTTP")

    adapter = BYOKLLMAdapter(
        BYOKAdapterConfig(provider="openai", model_name="demo", dry_run=True, max_calls=2),
        transport=boom,
    )
    run = adapter.run_task(budget)
    assert run.api_calls == 0
    assert run.final_allocation == budget.reference_baseline.allocations


def test_cli_defaults_to_dry_run_for_byok(tmp_path):
    assert main(["--mode", "byok", "--max-calls", "3", "--reports-dir", str(tmp_path)]) == 0
    records = [
        json.loads(line)
        for line in (tmp_path / "eval_results.jsonl").read_text(encoding="utf-8").splitlines()
    ]
    assert records
    assert all(row["api_calls"] == 0 and row["is_compliant"] for row in records)
