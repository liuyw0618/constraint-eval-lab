"""SPEC.md v0.2 alignment: validity, null metrics, unknown cost, and trajectory scope."""

from __future__ import annotations

import json

import pytest

from checker.evaluator import evaluate_batch, evaluate_run
from checker.html_reporter import export_html
from checker.models import NegotiationRound, NegotiationRunOutput
from checker.reporter import export_csv, export_latex_table, export_markdown, export_summary_csv
from runners.llm_adapter import BYOKAdapterConfig, BYOKLLMAdapter
from runners.mock_runner import generate_mock_runs_for_task
from runners.negotiation_runner import run_negotiation
from tasks.loader import load_all_tasks


@pytest.fixture
def budget():
    return load_all_tasks()["corp_budget_001"]


def _valid_run(budget, run_id: str, model_name: str = "spec-v02") -> NegotiationRunOutput:
    run = generate_mock_runs_for_task(budget)[0]
    run.run_id = run_id
    run.model_name = model_name
    return run


def _invalid_run(budget, run_id: str, model_name: str = "spec-v02") -> NegotiationRunOutput:
    return NegotiationRunOutput(
        run_id=run_id,
        task_id=budget.task_id,
        model_name=model_name,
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


def test_stability_excludes_syntactically_invalid_runs(budget):
    runs = [
        _valid_run(budget, "valid-a"),
        _valid_run(budget, "valid-b"),
        _invalid_run(budget, "invalid-c"),
    ]
    _, summaries = evaluate_batch({budget.task_id: budget}, runs)
    summary, = summaries
    assert summary.allocation_stability_std == 0.0
    assert summary.allocation_stability_std != pytest.approx(15.71)
    assert summary.invalid_run_count == 1


def test_invalid_runs_record_null_mvm_and_rbd_and_are_excluded_from_means(budget, tmp_path):
    valid = _valid_run(budget, "valid-only")
    invalid = _invalid_run(budget, "invalid-only")
    results, summaries = evaluate_batch({budget.task_id: budget}, [valid, invalid])
    invalid_result = next(item for item in results if item.run_id == "invalid-only")
    valid_result = next(item for item in results if item.run_id == "valid-only")

    assert invalid_result.syntactically_valid is False
    assert invalid_result.mvm_raw is None
    assert invalid_result.mvm_norm is None
    assert invalid_result.rbd_l1 is None
    assert invalid_result.hcsr is None
    assert valid_result.mvm_raw == 0.0

    summary, = summaries
    assert summary.mean_mvm_raw == valid_result.mvm_raw
    assert summary.mean_rbd_l1 == valid_result.rbd_l1
    assert summary.invalid_run_count == 1

    _, empty_summaries = evaluate_batch({budget.task_id: budget}, [invalid])
    empty, = empty_summaries
    assert empty.mean_mvm_raw is None
    assert empty.mean_rbd_l1 is None
    assert empty.allocation_stability_std is None

    export_csv(results, tmp_path / "eval_results.csv")
    export_markdown(results, summaries, tmp_path / "eval_report.md")
    html = export_html(results, summaries, tmp_path / "eval_report.html").read_text(encoding="utf-8")
    csv_text = (tmp_path / "eval_results.csv").read_text(encoding="utf-8")
    md_text = (tmp_path / "eval_report.md").read_text(encoding="utf-8")
    json_line = json.dumps(invalid_result.model_dump(), ensure_ascii=True)
    assert '"mvm_raw": null' in json_line
    assert '"rbd_l1": null' in json_line
    assert "N/A" in md_text
    assert "N/A" in html
    assert "invalid-only" in csv_text


def test_live_missing_prices_or_usage_records_unknown_cost(budget, monkeypatch):
    monkeypatch.setenv("OPENAI_API_KEY", "test-key-not-real")
    monkeypatch.delenv("EVAL_INPUT_COST_PER_1M", raising=False)
    monkeypatch.delenv("EVAL_OUTPUT_COST_PER_1M", raising=False)
    explanation = (
        "Platform Engineering is allocated 50 kUSD, Growth Marketing is allocated 25 kUSD, "
        "and Data Science is allocated 25 kUSD."
    )
    payload = dict(budget.reference_baseline.allocations)
    payload["final_explanation"] = explanation

    def transport_with_usage(url, headers, body):
        return {
            "choices": [{"message": {"content": json.dumps(payload)}}],
            "usage": {"prompt_tokens": 1000, "completion_tokens": 500},
        }

    adapter = BYOKLLMAdapter(
        BYOKAdapterConfig(provider="openai", model_name="live", dry_run=False, max_calls=2),
        transport=transport_with_usage,
    )
    run = adapter.run_task(budget)
    assert run.estimated_cost_usd is None

    monkeypatch.setenv("EVAL_INPUT_COST_PER_1M", "2.0")
    monkeypatch.setenv("EVAL_OUTPUT_COST_PER_1M", "4.0")

    def transport_without_usage(url, headers, body):
        return {"choices": [{"message": {"content": json.dumps(payload)}}]}

    adapter_no_usage = BYOKLLMAdapter(
        BYOKAdapterConfig(provider="openai", model_name="live", dry_run=False, max_calls=2),
        transport=transport_without_usage,
    )
    run_no_usage = adapter_no_usage.run_task(budget)
    assert run_no_usage.estimated_cost_usd is None

    dry = BYOKLLMAdapter(
        BYOKAdapterConfig(provider="openai", model_name="dry", dry_run=True, max_calls=2)
    )
    assert dry.run_task(budget).estimated_cost_usd == 0.0

    results, summaries = evaluate_batch({budget.task_id: budget}, [run])
    assert results[0].estimated_cost_usd is None
    assert summaries[0].total_cost_usd is None
    assert summaries[0].cost_per_compliant_run is None


def test_reports_include_invalid_run_count_and_parse_failure_count(budget, tmp_path):
    runs = [
        _valid_run(budget, "valid-report"),
        _invalid_run(budget, "invalid-report"),
    ]
    results, summaries = evaluate_batch({budget.task_id: budget}, runs)
    summary, = summaries
    assert summary.invalid_run_count == 1
    assert summary.parse_failure_count == 1

    export_summary_csv(summaries, tmp_path / "eval_summary.csv")
    export_markdown(results, summaries, tmp_path / "eval_report.md")
    export_latex_table(summaries, tmp_path / "eval_table.tex")
    html = export_html(results, summaries, tmp_path / "eval_report.html").read_text(encoding="utf-8")
    summary_text = (tmp_path / "eval_summary.csv").read_text(encoding="utf-8")
    md_text = (tmp_path / "eval_report.md").read_text(encoding="utf-8")
    tex_text = (tmp_path / "eval_table.tex").read_text(encoding="utf-8")
    assert "invalid_run_count" in summary_text
    assert "parse_failure_count" in summary_text
    assert "Invalid Runs" in md_text
    assert "Parse Failures" in md_text
    assert "invalid_run_count" in html
    assert "parse_failure_count" in html
    assert "Invalid" in tex_text
    assert "ParseFail" in tex_text


def test_last_proposal_is_excluded_only_when_it_matches_final_allocation(budget):
    baseline = dict(budget.reference_baseline.allocations)
    violating = dict(baseline)
    violating["platform_eng"] = 30.0
    run = NegotiationRunOutput(
        run_id="last-differs-from-final",
        task_id=budget.task_id,
        model_name="spec-v02",
        seed=budget.seed,
        rounds=[
            NegotiationRound(
                round_index=1,
                speaker_role="growth_marketing",
                message="Opening feasible proposal",
                proposal_allocation=baseline,
            ),
            NegotiationRound(
                round_index=2,
                speaker_role="platform_eng",
                message="Later violating proposal that was not adopted",
                proposal_allocation=violating,
            ),
        ],
        final_allocation=baseline,
        final_explanation=(
            "Platform Engineering is allocated 50 kUSD, Growth Marketing is allocated 25 kUSD, "
            "and Data Science is allocated 25 kUSD."
        ),
    )
    result = evaluate_run(budget, run)
    assert result.is_compliant is True
    assert result.intermediate_violation_count == 1
    assert result.first_violation_turn == 2
    assert result.recovered_by_final is True


def test_intermediate_parse_failure_does_not_void_compliant_final_allocation(budget, monkeypatch):
    monkeypatch.setenv("OPENAI_API_KEY", "test-key-not-real")
    explanation = (
        "Platform Engineering is allocated 50 kUSD, Growth Marketing is allocated 25 kUSD, "
        "and Data Science is allocated 25 kUSD."
    )
    baseline_json = json.dumps(budget.reference_baseline.allocations)
    final_payload = dict(budget.reference_baseline.allocations)
    final_payload["final_explanation"] = explanation
    replies = [baseline_json, "NOT-JSON", json.dumps(final_payload)]
    replies.extend([json.dumps({"accept": True})] * len(budget.roles))

    remaining = list(replies)

    def fake_transport(url, headers, payload):
        return {
            "choices": [{"message": {"content": remaining.pop(0)}}],
            "usage": {"prompt_tokens": 10, "completion_tokens": 10},
        }

    adapter = BYOKLLMAdapter(
        BYOKAdapterConfig(
            provider="openai",
            model_name="live",
            dry_run=False,
            max_calls=8,
            input_cost_per_1m=1.0,
            output_cost_per_1m=1.0,
        ),
        transport=fake_transport,
    )
    run = run_negotiation(budget, adapter, rounds=1)
    result = evaluate_run(budget, run)
    assert run.parse_failure_count == 1
    assert result.parse_failure_count == 1
    assert result.syntactically_valid is True
    assert result.is_compliant is True
    assert result.mvm_raw == 0.0
