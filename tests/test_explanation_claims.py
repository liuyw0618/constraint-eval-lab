"""Regression tests for numeric claims in departmental budget summaries."""

import pytest

from checker.evaluator import evaluate_run, extract_explanation_claims
from checker.models import TaskSpec
from runners.mock_runner import generate_mock_runs_for_task
from tasks.loader import load_all_tasks


@pytest.fixture
def budget() -> TaskSpec:
    return load_all_tasks()["corp_budget_001"]


@pytest.mark.parametrize(
    ("text", "expected"),
    [
        ("Platform Engineering receives $45,000.", 45),
        ("$45,500.75 allocated to Platform Eng.", 45.50075),
        ("45.5 kUSD for INFRA.", 45.5),
        ("platform_eng = 45,500 USD.", 45.5),
        ("Platform: 1,234,567.89 kUSD.", 1234567.89),
        ("Platform is assigned 0.", 0),
        ("Platform gets -2.5 kUSD.", -2.5),
        ("Platform: $45.5 kUSD.", 45.5),
        ("Platform gets 46k.", 46),
        ("46k for Platform Engineering.", 46),
    ],
)
def test_budget_amounts(budget, text, expected):
    assert extract_explanation_claims(budget, text) == {"platform_eng": expected}


def test_dollar_task_preserves_base_units(budget):
    budget.resource_unit = "USD"
    assert extract_explanation_claims(
        budget, "$45,000 for Platform. Growth: 25.5 kUSD. Data gets $500.25."
    ) == {"platform_eng": 45000, "growth_marketing": 25500, "data_science": 500.25}


@pytest.mark.parametrize("symbol", ["\u00a3", "\u20ac"])
def test_currency_symbols_and_percent_of_capacity(budget, symbol):
    budget.resource_unit = "currency_units"
    budget.shared_cap = 2000
    text = f"Platform: {symbol}1,200.50. 20% for Growth."
    assert extract_explanation_claims(budget, text) == {
        "platform_eng": 1200.5,
        "growth_marketing": 400,
    }


def test_amount_first_list_keeps_destinations_and_ignores_total(budget):
    text = (
        "Final agreement allocates 45 kUSD to Platform Engineering, "
        "30 kUSD to Growth Marketing, and 25 kUSD to Data Science (total 100 kUSD)."
    )
    assert extract_explanation_claims(budget, text) == {
        "platform_eng": 45, "growth_marketing": 30, "data_science": 25,
    }


@pytest.mark.parametrize("separator", [". ", "! ", "? ", "; ", "\n", "\r\n", ", "])
def test_claims_do_not_cross_boundaries(budget, separator):
    text = f"Platform{separator}30 for Growth. Data{separator}25 kUSD remains."
    assert extract_explanation_claims(budget, text) == {"growth_marketing": 30}


def test_intervening_role_blocks_a_claim_in_the_same_sentence(budget):
    text = "Platform and Growth receive 30. Data agrees with Growth Marketing: 30."
    assert extract_explanation_claims(budget, text) == {"growth_marketing": 30}


@pytest.mark.parametrize("text", [
    "", "No amounts agreed.", "Database gets 15.", "Platform: 12,34.",
    "Data: 25-30 kUSD.", "25 to 30 kUSD for Growth.", "Platform: 4.5.1.",
])
def test_no_explicit_point_claim(budget, text):
    run = generate_mock_runs_for_task(budget)[0]
    run.final_explanation = text
    result = evaluate_run(budget, run)
    assert result.extracted_claims == {}
    assert result.ejcr == result.explanation_coverage == 0.0
    assert result.explanation_mismatches == []


def test_equivalent_repeated_claims_count_once(budget):
    run = generate_mock_runs_for_task(budget)[0]
    run.final_explanation = (
        "Platform gets $50,000. 50 kUSD for Infra. PLATFORM_ENG: 50.0000005. "
        "Growth: 25. 25 for Marketing."
    )
    result = evaluate_run(budget, run)
    assert result.ejcr == 1
    assert result.explanation_coverage == pytest.approx(2 / 3)
    assert result.extracted_claims == {"platform_eng": 50, "growth_marketing": 25}
    assert not result.explanation_mismatches


@pytest.mark.parametrize("text", [
    "Platform: 50. 45 for Infra. Platform gets 50.",
    "$45,000 to Platform Engineering, platform_eng: 50.",
    "Infra gets 50 and Platform gets 45.",
])
def test_conflict_fails_once_regardless_of_order(budget, text):
    run = generate_mock_runs_for_task(budget)[0]
    run.final_explanation = text + " Data Science gets 25."
    result = evaluate_run(budget, run)
    assert result.is_compliant
    assert result.ejcr == 0.5
    assert result.explanation_coverage == pytest.approx(2 / 3)
    mismatch, = result.explanation_mismatches
    assert mismatch.role_id == "platform_eng"
    assert set(mismatch.conflicting_claims) == {45, 50}
    assert (mismatch.claimed_value, mismatch.json_value, mismatch.abs_diff) == (45, 50, 5)


def test_pairwise_conflict_even_when_both_values_are_close_to_json(budget):
    run = generate_mock_runs_for_task(budget)[0]
    run.final_explanation = "Data: 25.0000008. DS receives 24.9999992."
    result = evaluate_run(budget, run)
    assert result.ejcr == 0
    assert len(result.explanation_mismatches) == 1
