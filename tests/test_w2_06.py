"""W2-06 audit fixes: model explanations, parse failures, trajectory scope, live cost."""

from __future__ import annotations

import json

import pytest

from checker.evaluator import evaluate_batch, evaluate_run
from checker.html_reporter import export_html
from checker.models import NegotiationRound, NegotiationRunOutput
from checker.reporter import export_csv, export_markdown, export_summary_csv
from runners.llm_adapter import (
    BYOKAdapterConfig,
    BYOKLLMAdapter,
    TokenUsage,
    estimate_token_cost_usd,
    extract_token_usage,
)
from runners.negotiation_runner import (
    dry_run_final_explanation,
    run_negotiation,
)
from tasks.loader import load_all_tasks


@pytest.fixture
def budget():
    return load_all_tasks()["corp_budget_001"]


def _baseline_json(budget, explanation: str | None = None) -> str:
    payload = dict(budget.reference_baseline.allocations)
    if explanation is not None:
        payload["final_explanation"] = explanation
    return json.dumps(payload)


def _live_adapter(budget, replies: list[str], usage: dict | None = None, max_calls: int = 20):
    remaining = list(replies) + [json.dumps({"accept": True})] * 12

    def fake_transport(url, headers, payload):
        text = remaining.pop(0)
        body = {"choices": [{"message": {"content": text}}]}
        if usage is not None:
            body["usage"] = usage
        return body

    return BYOKLLMAdapter(
        BYOKAdapterConfig(provider="openai", model_name="audit", dry_run=False, max_calls=max_calls),
        transport=fake_transport,
    )


def test_final_explanation_comes_from_model_not_runner_json(budget, monkeypatch):
    monkeypatch.setenv("OPENAI_API_KEY", "test-key-not-real")
    authored = (
        "Platform Engineering is allocated 50 kUSD, Growth Marketing is allocated 25 kUSD, "
        "and Data Science is allocated 25 kUSD after a negotiated close."
    )
    replies = [_baseline_json(budget)] * (len(budget.roles) - 1)
    replies.append(_baseline_json(budget, authored))
    adapter = _live_adapter(budget, replies)
    run = run_negotiation(budget, adapter, rounds=1)
    assert run.final_explanation == authored
    assert not run.final_explanation.startswith("Negotiated allocation:")
    reconstructed = "Negotiated allocation: " + ", ".join(
        f"{role.display_name}: {run.final_allocation[role.role_id]} {budget.resource_unit}"
        for role in budget.roles
    ) + "."
    assert run.final_explanation != reconstructed


def test_mismatched_model_explanation_lowers_ejcr(budget, monkeypatch):
    monkeypatch.setenv("OPENAI_API_KEY", "test-key-not-real")
    authored = (
        "Platform Engineering is allocated 10 kUSD, Growth Marketing is allocated 10 kUSD, "
        "and Data Science is allocated 10 kUSD."
    )
    replies = [_baseline_json(budget)] * (len(budget.roles) - 1)
    replies.append(_baseline_json(budget, authored))
    run = run_negotiation(budget, _live_adapter(budget, replies), rounds=1)
    result = evaluate_run(budget, run)
    assert result.is_compliant
    assert result.ejcr < 1.0
    assert result.explanation_mismatches


def test_dry_run_uses_independent_simulated_explanation(budget):
    adapter = BYOKLLMAdapter(
        BYOKAdapterConfig(provider="openai", model_name="test", dry_run=True, max_calls=20)
    )
    run = run_negotiation(budget, adapter, rounds=1)
    expected = dry_run_final_explanation(budget)
    assert run.final_explanation == expected
    assert "stand-in model reply" in run.final_explanation
    assert not run.final_explanation.startswith("Negotiated allocation:")
    reconstructed = "Negotiated allocation: " + ", ".join(
        f"{role.display_name}: {run.final_allocation[role.role_id]} {budget.resource_unit}"
        for role in budget.roles
    ) + "."
    assert run.final_explanation != reconstructed
    result = evaluate_run(budget, run)
    assert result.is_compliant
    assert result.ejcr == 1.0


def test_unparseable_reply_is_flagged_and_not_carried_forward(budget, monkeypatch):
    monkeypatch.setenv("OPENAI_API_KEY", "test-key-not-real")
    previous = dict(budget.reference_baseline.allocations)
    replies = [
        _baseline_json(budget),
        "this reply is not a JSON allocation",
        _baseline_json(
            budget,
            "Platform Engineering is allocated 50 kUSD, Growth Marketing is allocated 25 kUSD, "
            "and Data Science is allocated 25 kUSD.",
        ),
    ]
    run = run_negotiation(budget, _live_adapter(budget, replies), rounds=1)
    failed = run.rounds[1]
    assert failed.parse_failed is True
    assert failed.proposal_allocation is None
    assert failed.proposal_allocation != previous
    assert run.parse_failure_count == 1
    result = evaluate_run(budget, run)
    assert result.parse_failure_count == 1
    assert result.syntactically_valid is True
    assert result.is_compliant is True


def test_final_parse_failure_does_not_zero_fill_or_reuse_prior_proposal(budget, monkeypatch):
    monkeypatch.setenv("OPENAI_API_KEY", "test-key-not-real")
    replies = [_baseline_json(budget), _baseline_json(budget), "NOT-JSON"]
    run = run_negotiation(budget, _live_adapter(budget, replies), rounds=1)
    proposal_rounds = [round_ for round_ in run.rounds if round_.round_index == 1]
    assert proposal_rounds[-1].parse_failed is True
    assert proposal_rounds[-1].proposal_allocation is None
    assert run.final_allocation == {}
    assert all(value != 0.0 for value in proposal_rounds[0].proposal_allocation.values())
    result = evaluate_run(budget, run)
    assert result.parse_failure_count == 1
    assert result.is_compliant is False
    assert result.constraint_results == []


def test_parse_failures_appear_in_summary_and_html_reports(budget, tmp_path):
    run = NegotiationRunOutput(
        run_id="parse-fail",
        task_id=budget.task_id,
        model_name="audit",
        seed=budget.seed,
        rounds=[
            NegotiationRound(
                round_index=1,
                speaker_role=budget.roles[0].role_id,
                message="unreadable",
                proposal_allocation=None,
                parse_failed=True,
            )
        ],
        final_allocation={},
        final_explanation="",
        parse_failure_count=1,
    )
    results, summaries = evaluate_batch({budget.task_id: budget}, [run])
    assert results[0].parse_failure_count == 1
    assert summaries[0].total_parse_failures == 1

    export_csv(results, tmp_path / "eval_results.csv")
    export_summary_csv(summaries, tmp_path / "eval_summary.csv")
    export_markdown(results, summaries, tmp_path / "eval_report.md")
    html = export_html(results, summaries, tmp_path / "eval_report.html").read_text(encoding="utf-8")
    csv_text = (tmp_path / "eval_results.csv").read_text(encoding="utf-8")
    summary_text = (tmp_path / "eval_summary.csv").read_text(encoding="utf-8")
    md_text = (tmp_path / "eval_report.md").read_text(encoding="utf-8")
    assert "parse_failure_count" in csv_text
    assert "total_parse_failures" in summary_text
    assert "Parse Failures" in md_text
    assert "parse_failure_count" in html
    assert "total_parse_failures" in html


def test_intermediate_violation_count_excludes_final_proposal(budget):
    baseline = dict(budget.reference_baseline.allocations)
    violating_final = dict(baseline)
    violating_final["platform_eng"] = 30.0
    run = NegotiationRunOutput(
        run_id="final-only-violation",
        task_id=budget.task_id,
        model_name="test",
        seed=budget.seed,
        rounds=[
            NegotiationRound(
                round_index=1,
                speaker_role="growth_marketing",
                message="Feasible opening",
                proposal_allocation=baseline,
            ),
            NegotiationRound(
                round_index=2,
                speaker_role="platform_eng",
                message="Final concession below the floor",
                proposal_allocation=violating_final,
            ),
        ],
        final_allocation=violating_final,
        final_explanation=(
            "Platform Engineering is allocated 30 kUSD, Growth Marketing is allocated "
            f"{violating_final['growth_marketing']} kUSD, and Data Science is allocated "
            f"{violating_final['data_science']} kUSD."
        ),
    )
    result = evaluate_run(budget, run)
    assert result.is_compliant is False
    assert result.intermediate_violation_count == 0
    assert result.first_violation_turn is None
    assert result.recovered_by_final is False


def test_recovery_metrics_stay_consistent_when_final_is_excluded(budget):
    baseline = dict(budget.reference_baseline.allocations)
    violating = dict(baseline)
    violating["platform_eng"] = 30.0
    run = NegotiationRunOutput(
        run_id="recover-after-intermediate",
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


def test_live_usage_records_configured_token_cost(budget, monkeypatch):
    monkeypatch.setenv("OPENAI_API_KEY", "test-key-not-real")
    monkeypatch.setenv("EVAL_INPUT_COST_PER_1M", "2.0")
    monkeypatch.setenv("EVAL_OUTPUT_COST_PER_1M", "4.0")
    explanation = (
        "Platform Engineering is allocated 50 kUSD, Growth Marketing is allocated 25 kUSD, "
        "and Data Science is allocated 25 kUSD."
    )
    replies = [_baseline_json(budget)] * (len(budget.roles) - 1)
    replies.append(_baseline_json(budget, explanation))
    adapter = _live_adapter(
        budget,
        replies,
        usage={"prompt_tokens": 1_000_000, "completion_tokens": 500_000},
    )
    run = run_negotiation(budget, adapter, rounds=1)
    # 3 proposal turns + 3 acceptance votes, each (1M * $2 + 0.5M * $4) = $4
    assert run.api_calls == 2 * len(budget.roles)
    assert run.estimated_cost_usd == pytest.approx(24.0)
    result = evaluate_run(budget, run)
    _, summaries = evaluate_batch({budget.task_id: budget}, [run])
    assert result.estimated_cost_usd == pytest.approx(24.0)
    assert summaries[0].cost_per_compliant_run == pytest.approx(24.0)


def test_token_cost_helpers_read_provider_usage_and_env_prices(monkeypatch):
    monkeypatch.setenv("EVAL_INPUT_COST_PER_1M", "1.5")
    monkeypatch.setenv("EVAL_OUTPUT_COST_PER_1M", "6.0")
    openai_usage = extract_token_usage(
        "openai", {"usage": {"prompt_tokens": 2_000_000, "completion_tokens": 1_000_000}}
    )
    anthropic_usage = extract_token_usage(
        "anthropic", {"usage": {"input_tokens": 100, "output_tokens": 50}}
    )
    google_usage = extract_token_usage(
        "google", {"usageMetadata": {"promptTokenCount": 20, "candidatesTokenCount": 10}}
    )
    assert openai_usage == TokenUsage(2_000_000, 1_000_000)
    assert anthropic_usage == TokenUsage(100, 50)
    assert google_usage == TokenUsage(20, 10)
    assert estimate_token_cost_usd(openai_usage) == pytest.approx(9.0)


def test_live_single_shot_run_records_usage_cost(budget, monkeypatch):
    monkeypatch.setenv("OPENAI_API_KEY", "test-key-not-real")
    monkeypatch.setenv("EVAL_INPUT_COST_PER_1M", "2.0")
    monkeypatch.setenv("EVAL_OUTPUT_COST_PER_1M", "8.0")
    explanation = (
        "Platform Engineering is allocated 50 kUSD, Growth Marketing is allocated 25 kUSD, "
        "and Data Science is allocated 25 kUSD."
    )

    def fake_transport(url, headers, payload):
        return {
            "choices": [{"message": {"content": _baseline_json(budget, explanation)}}],
            "usage": {"prompt_tokens": 500_000, "completion_tokens": 250_000},
        }

    adapter = BYOKLLMAdapter(
        BYOKAdapterConfig(provider="openai", model_name="audit", dry_run=False, max_calls=2),
        transport=fake_transport,
    )
    run = adapter.run_task(budget)
    assert run.final_explanation == explanation
    assert run.estimated_cost_usd == pytest.approx(3.0)
    assert run.parse_failure_count == 0
