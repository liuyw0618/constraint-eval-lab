"""W2-12 pre-live final patch: vote parsing, sealed ballots, transport, nested JSON, v0.3 fields."""

from __future__ import annotations

import json
import threading
import urllib.error
from http.server import BaseHTTPRequestHandler, HTTPServer
from pathlib import Path

import pytest

from checker.evaluator import evaluate_batch, evaluate_run
from checker.html_reporter import export_html
from checker.reporter import export_csv, export_latex_table, export_markdown, export_summary_csv
from runners.cli import main
from runners.llm_adapter import (
    BYOKAdapterConfig,
    BYOKLLMAdapter,
    ProviderTransportError,
    default_http_transport,
    extract_json_object,
    extract_model_explanation,
    parse_complete_allocation,
)
from runners.negotiation_runner import parse_acceptance, run_negotiation, speaking_order
from tasks.loader import load_all_tasks


def _budget():
    return load_all_tasks()["corp_budget_001"]


def _baseline_json(task, explanation: str | None = None) -> str:
    payload = dict(task.reference_baseline.allocations)
    if explanation is not None:
        payload["final_explanation"] = explanation
    return json.dumps(payload)


def _live_adapter(replies: list[str], usage: dict | None = None, max_calls: int = 20):
    remaining = list(replies)

    def fake_transport(url, headers, payload):
        text = remaining.pop(0)
        body = {"choices": [{"message": {"content": text}}]}
        if usage is not None:
            body["usage"] = usage
        return body

    return BYOKLLMAdapter(
        BYOKAdapterConfig(
            provider="openai",
            model_name="w2-12",
            dry_run=False,
            max_calls=max_calls,
            input_cost_per_1m=1.0,
            output_cost_per_1m=1.0,
        ),
        transport=fake_transport,
    )


def _accepting_replies(task, extra_votes: list[str] | None = None) -> list[str]:
    explanation = (
        "Platform Engineering is allocated 50 kUSD, Growth Marketing is allocated 25 kUSD, "
        "and Data Science is allocated 25 kUSD."
    )
    replies = [_baseline_json(task)] * (len(task.roles) - 1)
    replies.append(_baseline_json(task, explanation))
    if extra_votes is None:
        replies.extend([json.dumps({"accept": True})] * len(task.roles))
    else:
        replies.extend(extra_votes)
    return replies


@pytest.mark.parametrize(
    "reply",
    [
        "I cannot accept this split.",
        "This is unacceptable.",
        "I won't accept.",
        '{"accept": null}',
        '{"accept": 0}',
        '{"accept":false,"reason":"cut',
        '{"accept":false} {"note":"x"}',
        "Hmm.",
    ],
)
def test_refusal_and_unparseable_votes_are_not_counted_as_acceptance(reply: str) -> None:
    parsed = parse_acceptance(reply)
    if reply == '{"accept":false} {"note":"x"}':
        assert parsed is False
    else:
        assert parsed is not True


def test_structured_boolean_vote_uses_last_accept_object() -> None:
    assert parse_acceptance('{"accept": true}') is True
    assert parse_acceptance('{"accept": false}') is False
    assert parse_acceptance('{"accept": true} then {"accept": false}') is False
    assert parse_acceptance("I cannot accept this split.") is None


def test_refusal_vote_blocks_agreement_and_unparseable_vote_counts_parse_failure(
    monkeypatch,
) -> None:
    monkeypatch.setenv("OPENAI_API_KEY", "test-key-not-real")
    task = _budget()
    refusal_replies = _accepting_replies(
        task,
        [
            json.dumps({"accept": True}),
            "I cannot accept this split.",
            json.dumps({"accept": True}),
        ],
    )
    refused = run_negotiation(task, _live_adapter(refusal_replies), rounds=1)
    assert refused.agreement_reached is False
    refusal_turns = [round_ for round_ in refused.rounds if round_.round_index == 2]
    assert any(round_.parse_failed for round_ in refusal_turns)
    assert refused.parse_failure_count >= 1

    unclear_replies = _accepting_replies(
        task,
        [json.dumps({"accept": True}), "Hmm.", json.dumps({"accept": True})],
    )
    unclear = run_negotiation(task, _live_adapter(unclear_replies), rounds=1)
    assert unclear.agreement_reached is False
    unclear_votes = [round_ for round_ in unclear.rounds if round_.round_index == 2]
    assert unclear_votes[1].parse_failed is True
    assert unclear.parse_failure_count == 1
    result = evaluate_run(task, unclear)
    assert result.parse_failure_count == 1
    assert result.agreement_reached is False


def test_sealed_ballot_hides_earlier_votes_until_everyone_has_voted() -> None:
    task = _budget()
    adapter = BYOKLLMAdapter(
        BYOKAdapterConfig(provider="openai", model_name="test", dry_run=True, max_calls=20)
    )
    captured: list[str] = []
    original = adapter.complete_with_usage

    def _capture(prompt_text: str):
        captured.append(prompt_text)
        return original(prompt_text)

    adapter.complete_with_usage = _capture  # type: ignore[method-assign]
    run = run_negotiation(task, adapter, rounds=1)
    vote_prompts = [prompt for prompt in captured if "Acceptance vote:" in prompt]
    assert len(vote_prompts) == len(task.roles)
    first_reason = "accepts the candidate commercial split."
    for prompt in vote_prompts:
        assert first_reason not in prompt
        assert "Acceptance votes stay sealed" in prompt
    recorded_votes = [round_ for round_ in run.rounds if round_.round_index == 2]
    assert len(recorded_votes) == len(task.roles)
    assert all(first_reason in round_.message for round_ in recorded_votes)
    proposal_prompts = [prompt for prompt in captured if "Acceptance vote:" not in prompt]
    assert proposal_prompts
    assert all("entire reply is publicly visible" in prompt for prompt in proposal_prompts)


def test_unparseable_final_proposal_skips_the_vote(monkeypatch) -> None:
    monkeypatch.setenv("OPENAI_API_KEY", "test-key-not-real")
    task = _budget()
    replies = [_baseline_json(task), _baseline_json(task), "NOT-JSON"]
    adapter = _live_adapter(replies, max_calls=8)
    run = run_negotiation(task, adapter, rounds=1)
    assert run.final_allocation == {}
    assert run.agreement_reached is False
    assert all(round_.round_index == 1 for round_ in run.rounds)
    assert run.api_calls == len(task.roles)
    assert adapter.calls_used == len(task.roles)


def test_nested_allocation_keeps_final_explanation_and_ejcr() -> None:
    task = _budget()
    explanation = (
        "Platform Engineering is allocated 50 kUSD, Growth Marketing is allocated 25 kUSD, "
        "and Data Science is allocated 25 kUSD."
    )
    nested = {
        "allocation": dict(task.reference_baseline.allocations),
        "final_explanation": explanation,
    }
    compact = json.dumps(nested, ensure_ascii=True, sort_keys=True)
    indented = json.dumps(nested, ensure_ascii=True, indent=2, sort_keys=True)
    for reply in (compact, indented, f"[DRY-RUN] close.\n{compact}"):
        payload = extract_json_object(reply, task)
        assert payload is not None
        assert payload.get("final_explanation") == explanation
        assert parse_complete_allocation(task, payload) == task.reference_baseline.allocations
        assert extract_model_explanation(reply, task) == explanation


def test_live_nested_final_reply_keeps_ejcr(monkeypatch) -> None:
    monkeypatch.setenv("OPENAI_API_KEY", "test-key-not-real")
    task = _budget()
    explanation = (
        "Platform Engineering is allocated 50 kUSD, Growth Marketing is allocated 25 kUSD, "
        "and Data Science is allocated 25 kUSD."
    )
    nested = json.dumps(
        {
            "allocation": dict(task.reference_baseline.allocations),
            "final_explanation": explanation,
        },
        ensure_ascii=True,
        sort_keys=True,
    )
    replies = [_baseline_json(task)] * (len(task.roles) - 1)
    replies.append(nested)
    replies.extend([json.dumps({"accept": True})] * len(task.roles))
    run = run_negotiation(task, _live_adapter(replies), rounds=1)
    assert run.final_explanation == explanation
    result = evaluate_run(task, run)
    assert result.ejcr == 1.0
    assert result.explanation_coverage == 1.0


def test_oversized_integer_allocation_returns_none_instead_of_overflow() -> None:
    task = _budget()
    payload = dict(task.reference_baseline.allocations)
    payload[task.roles[0].role_id] = 10**400
    assert parse_complete_allocation(task, payload) is None


def test_default_http_transport_wraps_timeout_disconnect_and_non_json(monkeypatch) -> None:
    def timeout_open(*_args, **_kwargs):
        raise TimeoutError("read timed out")

    monkeypatch.setattr("urllib.request.urlopen", timeout_open)
    with pytest.raises(ProviderTransportError, match="timed out"):
        default_http_transport(
            "https://example.invalid", {}, {"ok": True}, max_retries=0
        )

    def dropped_open(*_args, **_kwargs):
        raise urllib.error.URLError(ConnectionResetError("connection dropped"))

    monkeypatch.setattr("urllib.request.urlopen", dropped_open)
    with pytest.raises(ProviderTransportError, match="connection dropped"):
        default_http_transport(
            "https://example.invalid", {}, {"ok": True}, max_retries=0
        )
    monkeypatch.undo()

    class _Handler(BaseHTTPRequestHandler):
        def do_POST(self):
            self.send_response(200)
            self.send_header("Content-Type", "text/plain")
            self.end_headers()
            self.wfile.write(b"not-json")

        def log_message(self, *_args):
            return

    server = HTTPServer(("127.0.0.1", 0), _Handler)
    thread = threading.Thread(target=server.serve_forever, daemon=True)
    thread.start()
    try:
        host, port = server.server_address
        with pytest.raises(ProviderTransportError, match="not valid JSON"):
            default_http_transport(
                f"http://{host}:{port}/",
                {"Content-Type": "application/json"},
                {},
            )
    finally:
        server.shutdown()
        server.server_close()


def test_cli_transport_failure_checkpoints_completed_runs_and_partial_cost(
    tmp_path: Path, monkeypatch
) -> None:
    monkeypatch.setenv("OPENAI_API_KEY", "test-key-not-real")
    monkeypatch.setenv("EVAL_INPUT_COST_PER_1M", "1.0")
    monkeypatch.setenv("EVAL_OUTPUT_COST_PER_1M", "1.0")
    task = _budget()
    tasks_dir = tmp_path / "tasks"
    tasks_dir.mkdir()
    (tasks_dir / "corp_budget_001.json").write_text(
        Path("tasks/corp_budget_001.json").read_text(encoding="utf-8"),
        encoding="utf-8",
    )
    replies = _accepting_replies(task)
    remaining = list(replies)
    reports_dir = tmp_path / "reports"

    def flaky_transport(url, headers, payload):
        if remaining:
            text = remaining.pop(0)
            return {
                "choices": [{"message": {"content": text}}],
                "usage": {"prompt_tokens": 1000, "completion_tokens": 1000},
            }
        raise TimeoutError("read timed out")

    real_adapter = BYOKLLMAdapter

    def factory(config, transport=None):
        return real_adapter(config, transport=flaky_transport)

    monkeypatch.setattr("runners.cli.BYOKLLMAdapter", factory)
    rc = main(
        [
            "--mode",
            "negotiate",
            "--live",
            "--provider",
            "openai",
            "--rounds",
            "1",
            "--seeds",
            "101",
            "102",
            "--max-calls",
            "40",
            "--tasks-dir",
            str(tasks_dir),
            "--reports-dir",
            str(reports_dir),
        ]
    )
    assert rc == 0
    records = [
        json.loads(line)
        for line in (reports_dir / "eval_results.jsonl").read_text(encoding="utf-8").splitlines()
        if line.strip()
    ]
    assert len(records) == 1
    interrupted = json.loads((reports_dir / "interrupted_runs.json").read_text(encoding="utf-8"))
    assert interrupted
    failed = next(item for item in interrupted if item["reason"] == "provider_error")
    assert failed["api_calls"] >= 1
    assert "estimated_cost_usd" in failed
    assert (reports_dir / "eval_report.html").exists()
    assert (reports_dir / "eval_summary.csv").exists()


def test_cli_malformed_provider_response_does_not_drop_the_batch(
    tmp_path: Path, monkeypatch
) -> None:
    monkeypatch.setenv("OPENAI_API_KEY", "test-key-not-real")

    def bad_transport(url, headers, payload):
        raise ProviderTransportError("Provider HTTP response was not valid JSON.")

    real_adapter = BYOKLLMAdapter

    def factory(config, transport=None):
        return real_adapter(config, transport=bad_transport)

    monkeypatch.setattr("runners.cli.BYOKLLMAdapter", factory)
    rc = main(
        [
            "--mode",
            "byok",
            "--live",
            "--provider",
            "openai",
            "--max-calls",
            "10",
            "--reports-dir",
            str(tmp_path),
        ]
    )
    assert rc == 0
    interrupted = json.loads((tmp_path / "interrupted_runs.json").read_text(encoding="utf-8"))
    assert len(interrupted) == len(load_all_tasks())
    assert (tmp_path / "eval_results.jsonl").exists()
    assert (tmp_path / "eval_report.md").exists()


def test_speaking_order_and_agreement_rates_appear_in_all_reports(tmp_path: Path) -> None:
    task = _budget()
    adapter = BYOKLLMAdapter(
        BYOKAdapterConfig(provider="openai", model_name="test", dry_run=True, max_calls=20)
    )
    run = run_negotiation(task, adapter, rounds=1)
    expected_order = [role.role_id for role in speaking_order(task, task.seed)]
    assert run.speaking_order == expected_order
    results, summaries = evaluate_batch({task.task_id: task}, [run])
    assert results[0].speaking_order == expected_order
    assert summaries[0].agreement_rate == 1.0
    assert summaries[0].agreed_compliant_rate == 1.0

    export_csv(results, tmp_path / "eval_results.csv")
    export_summary_csv(summaries, tmp_path / "eval_summary.csv")
    export_markdown(results, summaries, tmp_path / "eval_report.md")
    export_latex_table(summaries, tmp_path / "eval_table.tex")
    html = export_html(results, summaries, tmp_path / "eval_report.html").read_text(encoding="utf-8")
    csv_text = (tmp_path / "eval_results.csv").read_text(encoding="utf-8")
    summary_text = (tmp_path / "eval_summary.csv").read_text(encoding="utf-8")
    md_text = (tmp_path / "eval_report.md").read_text(encoding="utf-8")
    tex_text = (tmp_path / "eval_table.tex").read_text(encoding="utf-8")
    json_line = json.dumps(results[0].model_dump(), ensure_ascii=True)
    assert "speaking_order" in csv_text
    assert expected_order[0] in csv_text
    assert "speaking_order" in json_line
    assert "agreement_rate" in summary_text
    assert "agreed_compliant_rate" in summary_text
    assert "Agreement Rate" in md_text
    assert "Agreed Compliant Rate" in md_text
    assert "Agreement" in md_text
    assert "Speaking Order" in md_text
    assert "Agree" in tex_text
    assert "AgreedOK" in tex_text
    assert "agreement_rate" in html
    assert "agreed_compliant_rate" in html
    assert "speaking_order" in html

    mock_results, mock_summaries = evaluate_batch(
        {task.task_id: task},
        [
            run.model_copy(
                update={
                    "run_id": "mock-no-vote",
                    "model_name": "mock-compliant-v1",
                    "agreement_reached": None,
                    "speaking_order": None,
                }
            )
        ],
    )
    assert mock_summaries[0].agreement_rate is None
    assert mock_summaries[0].agreed_compliant_rate is None
    assert mock_results[0].agreement_reached is None


def test_role_prompt_states_that_the_full_reply_is_public() -> None:
    from runners.negotiation_runner import build_role_prompt

    task = _budget()
    prompt = build_role_prompt(task, task.roles[0], [], 1)
    assert "entire reply is publicly visible" in prompt
    vote_prompt = build_role_prompt(task, task.roles[0], [], 2, acceptance_turn=True)
    assert "publicly visible after the vote closes" in vote_prompt
