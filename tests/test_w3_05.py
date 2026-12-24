"""W3-05 suite target lift, unless-clause cleanup, and provider parameter compatibility."""

from __future__ import annotations

from runners.llm_adapter import (
    BYOKAdapterConfig,
    BYOKLLMAdapter,
    anthropic_supports_temperature,
    openai_supports_temperature,
    should_send_temperature,
)


def _payload(provider: str, model_name: str, temperature: float | None = 0.0) -> dict:
    adapter = BYOKLLMAdapter(
        BYOKAdapterConfig(
            provider=provider,
            model_name=model_name,
            dry_run=True,
            max_calls=1,
            temperature=temperature,
            max_output_tokens=2048,
        )
    )
    _url, _headers, payload = adapter._build_request("Allocate the shared commercial budget.", "test-key")
    return payload


def test_anthropic_omits_temperature_for_current_models_and_placeholders() -> None:
    assert anthropic_supports_temperature("claude-sonnet-4-6") is True
    assert anthropic_supports_temperature("claude-opus-4-6") is True
    assert anthropic_supports_temperature("claude-3-5-sonnet-20241022") is True
    assert anthropic_supports_temperature("claude-opus-4-7") is False
    assert anthropic_supports_temperature("claude-sonnet-4-7") is False
    assert anthropic_supports_temperature("claude-opus-5.6") is False
    assert anthropic_supports_temperature("dry-run-placeholder") is False
    current = _payload("anthropic", "claude-opus-4-7")
    assert "temperature" not in current
    assert current["max_tokens"] == 2048
    older = _payload("anthropic", "claude-sonnet-4-6")
    assert older["temperature"] == 0.0
    omitted = _payload("anthropic", "claude-sonnet-4-6", temperature=None)
    assert "temperature" not in omitted


def test_openai_uses_max_completion_tokens_for_gpt_and_o_series() -> None:
    gpt = _payload("openai", "gpt-4.1")
    assert gpt["max_completion_tokens"] == 2048
    assert "max_tokens" not in gpt
    assert gpt["temperature"] == 0.0
    assert openai_supports_temperature("gpt-4.1") is True
    assert openai_supports_temperature("gpt-5") is False
    assert openai_supports_temperature("gpt-5.2") is False
    reasoning = _payload("openai", "o3-mini")
    assert reasoning["max_completion_tokens"] == 2048
    assert "max_tokens" not in reasoning
    assert "temperature" not in reasoning
    assert openai_supports_temperature("o3-mini") is False
    assert should_send_temperature("openai", "o4-mini", 0.0) is False
    assert should_send_temperature("openai", "gpt-4o", 0.0) is True
    assert should_send_temperature("anthropic", "claude-opus-4-7", 0.0) is False
    assert should_send_temperature("anthropic", "claude-opus-4-6", None) is False
