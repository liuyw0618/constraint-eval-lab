"""W4-02 live resilience: timeout retries, honest unknown cost, response_model, vote archive."""

from __future__ import annotations

import io
import json
import socket
import urllib.error
from http.client import IncompleteRead
from pathlib import Path

import pytest

from runners.cli import build_parser, main
from runners.llm_adapter import (
    BYOKAdapterConfig,
    BYOKLLMAdapter,
    ProviderTransportError,
    default_http_transport,
)
from runners.negotiation_runner import run_negotiation
from tasks.loader import load_all_tasks


def _budget():
    return load_all_tasks()["corp_budget_001"]


def _baseline_json(task, explanation: str | None = None) -> str:
    payload = dict(task.reference_baseline.allocations)
    if explanation is not None:
        payload["final_explanation"] = explanation
    return json.dumps(payload)


def _one_task_dir(tmp_path: Path) -> Path:
    tasks_dir = tmp_path / "tasks"
    tasks_dir.mkdir(parents=True)
    (tasks_dir / "corp_budget_001.json").write_text(
        Path("tasks/corp_budget_001.json").read_text(encoding="utf-8"),
        encoding="utf-8",
    )
    return tasks_dir


class _FakeResponse:
    def __enter__(self):
        return self

    def __exit__(self, *args):
        return False

    def read(self) -> bytes:
        return b'{"ok": true}'


def test_default_http_timeout_is_120_seconds_and_configurable(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    seen: list[float] = []

    def fake_urlopen(req, timeout=None):
        seen.append(timeout)
        return _FakeResponse()

    monkeypatch.setattr("urllib.request.urlopen", fake_urlopen)
    default_http_transport("https://example.test/api", {}, {"hello": "world"})
    default_http_transport(
        "https://example.test/api",
        {},
        {"hello": "world"},
        timeout_seconds=45,
    )
    assert seen == [120, 45]
    parser = build_parser()
    args = parser.parse_args(["--mode", "byok"])
    assert args.http_timeout == 120
    custom = parser.parse_args(["--mode", "byok", "--http-timeout", "90"])
    assert custom.http_timeout == 90


def test_default_http_transport_retries_529_timeout_and_disconnect(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    sleeps: list[float] = []
    monkeypatch.setattr("runners.llm_adapter.time.sleep", lambda seconds: sleeps.append(seconds))

    attempts = {"count": 0}

    def overloaded_then_ok(req, timeout=120):
        attempts["count"] += 1
        if attempts["count"] < 3:
            raise urllib.error.HTTPError(
                req.full_url, 529, "Overloaded", hdrs=None, fp=io.BytesIO(b"")
            )
        return _FakeResponse()

    monkeypatch.setattr("urllib.request.urlopen", overloaded_then_ok)
    result = default_http_transport(
        "https://example.test/api",
        {},
        {"ok": True},
        max_retries=3,
        base_delay_seconds=1.5,
    )
    assert result == {"ok": True}
    assert attempts["count"] == 3
    assert sleeps == [1.5, 3.0]

    sleeps.clear()
    attempts["count"] = 0

    def timeout_then_ok(req, timeout=120):
        attempts["count"] += 1
        if attempts["count"] == 1:
            raise TimeoutError("read timed out")
        if attempts["count"] == 2:
            raise socket.timeout("socket timed out")
        return _FakeResponse()

    monkeypatch.setattr("urllib.request.urlopen", timeout_then_ok)
    result = default_http_transport(
        "https://example.test/api",
        {},
        {"ok": True},
        max_retries=3,
        base_delay_seconds=2.0,
    )
    assert result == {"ok": True}
    assert attempts["count"] == 3
    assert sleeps == [2.0, 4.0]

    sleeps.clear()
    attempts["count"] = 0

    def disconnect_then_ok(req, timeout=120):
        attempts["count"] += 1
        if attempts["count"] == 1:
            raise ConnectionError("connection dropped")
        if attempts["count"] == 2:
            raise IncompleteRead(b"partial")
        return _FakeResponse()

    monkeypatch.setattr("urllib.request.urlopen", disconnect_then_ok)
    result = default_http_transport(
        "https://example.test/api",
        {},
        {"ok": True},
        max_retries=3,
        base_delay_seconds=1.0,
    )
    assert result == {"ok": True}
    assert attempts["count"] == 3
    assert sleeps == [1.0, 2.0]


def test_timeout_retry_marks_run_cost_unknown(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setenv("OPENAI_API_KEY", "test-key-not-real")
    monkeypatch.setenv("EVAL_INPUT_COST_PER_1M", "1.0")
    monkeypatch.setenv("EVAL_OUTPUT_COST_PER_1M", "1.0")
    monkeypatch.setattr("runners.llm_adapter.time.sleep", lambda _seconds: None)

    attempts = {"count": 0}
    task = _budget()
    payload = dict(task.reference_baseline.allocations)
    payload["final_explanation"] = (
        "Platform Engineering is allocated 50 kUSD, Growth Marketing is allocated 25 kUSD, "
        "and Data Science is allocated 25 kUSD."
    )
    body = {
        "model": "gpt-4.1-2026-04-14",
        "choices": [{"message": {"content": json.dumps(payload)}, "finish_reason": "stop"}],
        "usage": {"prompt_tokens": 1000, "completion_tokens": 200},
    }

    def timeout_then_success(req, timeout=120):
        attempts["count"] += 1
        if attempts["count"] == 1:
            raise TimeoutError("read timed out")

        class _Body:
            def __enter__(self):
                return self

            def __exit__(self, *args):
                return False

            def read(self) -> bytes:
                return json.dumps(body).encode("utf-8")

        return _Body()

    monkeypatch.setattr("urllib.request.urlopen", timeout_then_success)
    adapter = BYOKLLMAdapter(
        BYOKAdapterConfig(
            provider="openai",
            model_name="gpt-4.1",
            dry_run=False,
            max_calls=2,
        )
    )
    run = adapter.run_task(task)
    assert attempts["count"] == 2
    assert run.final_allocation
    assert run.estimated_cost_usd is None
    assert adapter.spent_cost_usd is None


def test_response_model_is_recorded_on_every_negotiation_round(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    monkeypatch.setenv("OPENAI_API_KEY", "test-key-not-real")
    monkeypatch.setenv("ANTHROPIC_API_KEY", "test-key-not-real")
    monkeypatch.setenv("GOOGLE_API_KEY", "test-key-not-real")
    monkeypatch.setenv("XAI_API_KEY", "test-key-not-real")
    task = _budget()
    explanation = (
        "Platform Engineering is allocated 50 kUSD, Growth Marketing is allocated 25 kUSD, "
        "and Data Science is allocated 25 kUSD."
    )
    models = [
        "gpt-4.1-2026-04-14",
        "gpt-4.1-2026-05-01",
        "gpt-4.1-2026-04-14",
        "gpt-4.1-2026-06-12",
        "gpt-4.1-2026-04-14",
        "gpt-4.1-2026-07-01",
    ]
    remaining_models = list(models)
    remaining_replies = [_baseline_json(task)] * (len(task.roles) - 1)
    remaining_replies.append(_baseline_json(task, explanation))
    remaining_replies.extend([json.dumps({"accept": True})] * len(task.roles))

    def switching_openai(url, headers, payload):
        return {
            "model": remaining_models.pop(0),
            "choices": [{"message": {"content": remaining_replies.pop(0)}, "finish_reason": "stop"}],
            "usage": {"prompt_tokens": 10, "completion_tokens": 8},
        }

    openai_adapter = BYOKLLMAdapter(
        BYOKAdapterConfig(provider="openai", model_name="gpt-4.1", dry_run=False, max_calls=12),
        transport=switching_openai,
    )
    run = run_negotiation(task, openai_adapter, rounds=1)
    assert [item.response_model for item in run.rounds] == models

    def anthropic_transport(url, headers, payload):
        return {
            "model": "claude-opus-4-6-20251101",
            "content": [{"type": "text", "text": _baseline_json(task, explanation)}],
            "stop_reason": "end_turn",
            "usage": {"input_tokens": 11, "output_tokens": 9},
        }

    anthropic_run = BYOKLLMAdapter(
        BYOKAdapterConfig(
            provider="anthropic", model_name="claude-opus-4-6", dry_run=False, max_calls=2
        ),
        transport=anthropic_transport,
    ).run_task(task)
    assert anthropic_run.rounds[0].response_model == "claude-opus-4-6-20251101"

    def google_transport(url, headers, payload):
        return {
            "modelVersion": "gemini-2.5-flash-lite-001",
            "candidates": [
                {
                    "finishReason": "STOP",
                    "content": {"parts": [{"text": _baseline_json(task, explanation)}]},
                }
            ],
            "usageMetadata": {"promptTokenCount": 12, "candidatesTokenCount": 7},
        }

    google_run = BYOKLLMAdapter(
        BYOKAdapterConfig(
            provider="google", model_name="gemini-2.5-flash-lite", dry_run=False, max_calls=2
        ),
        transport=google_transport,
    ).run_task(task)
    assert google_run.rounds[0].response_model == "gemini-2.5-flash-lite-001"

    def xai_transport(url, headers, payload):
        return {
            "model": "grok-4-0709",
            "choices": [
                {"message": {"content": _baseline_json(task, explanation)}, "finish_reason": "stop"}
            ],
            "usage": {"prompt_tokens": 10, "completion_tokens": 8},
        }

    xai_run = BYOKLLMAdapter(
        BYOKAdapterConfig(provider="xai", model_name="grok-4", dry_run=False, max_calls=2),
        transport=xai_transport,
    ).run_task(task)
    assert xai_run.rounds[0].response_model == "grok-4-0709"


def test_voting_interrupt_keeps_paid_votes_in_partial_archive(
    tmp_path: Path,
) -> None:
    reports_dir = tmp_path / "vote_interrupt"
    assert (
        main(
            [
                "--mode",
                "negotiate",
                "--dry-run",
                "--max-calls",
                "4",
                "--rounds",
                "1",
                "--tasks-dir",
                str(_one_task_dir(tmp_path)),
                "--reports-dir",
                str(reports_dir),
            ]
        )
        == 0
    )
    archived = [
        json.loads(line)
        for line in (reports_dir / "runs.jsonl").read_text(encoding="utf-8").splitlines()
        if line.strip()
    ]
    assert archived
    partial = archived[0]
    assert partial["run_id"].endswith("_interrupted")
    assert len(partial["rounds"]) == 4
    vote_rounds = [item for item in partial["rounds"] if item["round_index"] == 2]
    assert len(vote_rounds) == 1
    assert "accept" in vote_rounds[0]["message"]
    interrupted = json.loads((reports_dir / "interrupted_runs.json").read_text(encoding="utf-8"))
    assert interrupted
    assert interrupted[0]["reason"] == "call_limit"


def test_exhausted_timeout_retries_still_raise_transport_error(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    monkeypatch.setattr("runners.llm_adapter.time.sleep", lambda _seconds: None)

    def always_timeout(*_args, **_kwargs):
        raise TimeoutError("read timed out")

    monkeypatch.setattr("urllib.request.urlopen", always_timeout)
    with pytest.raises(ProviderTransportError, match="timed out"):
        default_http_transport(
            "https://example.invalid",
            {},
            {"ok": True},
            max_retries=2,
            base_delay_seconds=0.1,
        )
