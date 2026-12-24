"""Repeat-run metrics, reproducible exports and shared invocation budgets."""

import csv
import json
from statistics import mean, pstdev

import pytest

from checker.evaluator import evaluate_batch
from runners.cli import main
from runners.mock_runner import generate_mock_runs_for_task, run_mock_suite
from tasks.loader import load_all_tasks


def test_population_stability_and_cost_include_failed_attempts():
    tasks = load_all_tasks()
    task = tasks["corp_budget_001"]
    runs = []
    for seed, amount, cost in [(1, 50, 0.1), (2, 44, 0.2), (3, 56, 0.4)]:
        run = generate_mock_runs_for_task(task, seed)[0]
        run.final_allocation["platform_eng"] = amount
        run.estimated_cost_usd = cost
        runs.append(run)

    _, summaries = evaluate_batch(tasks, runs)
    summary, = summaries
    assert summary.num_runs == 3
    assert summary.pass_rate == pytest.approx(2 / 3)
    assert summary.allocation_stability_std == pytest.approx(pstdev([50, 44, 56]) / 3)
    assert summary.total_cost_usd == 0.7
    assert summary.cost_per_compliant_run == 0.35


def test_single_run_and_no_compliant_run():
    tasks = load_all_tasks()
    run = generate_mock_runs_for_task(tasks["corp_budget_001"])[1]
    run.estimated_cost_usd = 0.12
    _, summaries = evaluate_batch(tasks, [run])
    summary, = summaries
    assert summary.num_runs == 1
    assert summary.allocation_stability_std == 0
    assert summary.pass_rate == 0
    assert summary.total_cost_usd == 0.12
    assert summary.cost_per_compliant_run is None


def test_explicit_original_seed_reproduces_default_runs_with_unused_capacity():
    task = load_all_tasks()["corp_budget_001"]
    task.shared_cap += 20
    tasks = {task.task_id: task}
    runs = run_mock_suite(tasks)
    assert runs == run_mock_suite(tasks, [task.seed])
    assert sum(runs[1].final_allocation.values()) == task.shared_cap + 10


def test_cost_is_rounded_only_after_division():
    tasks = load_all_tasks()
    runs = [generate_mock_runs_for_task(tasks["corp_budget_001"], seed)[0] for seed in (1, 2)]
    for run in runs:
        run.estimated_cost_usd = 0.0000006
    _, summaries = evaluate_batch(tasks, runs)
    assert summaries[0].cost_per_compliant_run == 0.000001


def test_seeded_mock_exports_match_independent_statistics(tmp_path):
    tasks = load_all_tasks()
    seeds = [11, 22, 33]
    runs = run_mock_suite(tasks, seeds)
    args = ["--mode", "mock", "--reports-dir", str(tmp_path), "--seeds"]
    assert main([*args, "11,22,33"]) == 0
    files = {path.name: path.read_bytes() for path in tmp_path.iterdir()}
    assert main([*args, "11", "22", "33", "--overwrite"]) == 0
    assert files == {path.name: path.read_bytes() for path in tmp_path.iterdir()}

    records = [json.loads(line) for line in files["eval_results.jsonl"].splitlines()]
    assert len(records) == len(tasks) * len(seeds) * 3
    assert len({row["run_id"] for row in records}) == len(records)
    assert {row["seed"] for row in records} == set(seeds)
    assert all(row["ejcr"] == 1 for row in records if row["model_name"] == "mock-cap-overflow-v1")
    with (tmp_path / "eval_results.csv").open(newline="", encoding="utf-8") as stream:
        assert [row["run_id"] for row in csv.DictReader(stream)] == [r["run_id"] for r in records]

    with (tmp_path / "eval_summary.csv").open(newline="", encoding="utf-8") as stream:
        rows = list(csv.DictReader(stream))
    assert len(rows) == 3 * len(tasks)
    markdown = files["eval_report.md"].decode()
    latex = files["eval_table.tex"].decode()
    assert "CPCR (USD)" in markdown and "CPCR (USD)" in latex
    for row in rows:
        task_id, model = row["task_id"], row["model_name"]
        group = [r for r in runs if r.task_id == task_id and r.model_name == model]
        assert [r.seed for r in group] == seeds
        assert int(row["num_runs"]) == len(seeds)
        expected = mean(
            pstdev(r.final_allocation[role.role_id] for r in group)
            for role in tasks[task_id].roles
        )
        baseline = model == "mock-compliant-v1"
        assert (expected == 0) == baseline
        assert float(row["allocation_stability_std"]) == round(expected, 6)
        assert row["cost_per_compliant_run"] == ("0.0" if baseline else "")
        cost = "0.000000" if baseline else "N/A"
        assert f"| {expected:.6f} | {cost} |" in markdown
        assert f"& {expected:.6f} & {cost} " in latex


@pytest.mark.parametrize("seeds", [[], ["2,2"], ["3", "3"], ["1,,2"], ["1.5"]])
def test_invalid_seed_lists_are_rejected(seeds, tmp_path):
    with pytest.raises(SystemExit) as error:
        main(["--reports-dir", str(tmp_path), "--seeds", *seeds])
    assert error.value.code == 2
    assert not list(tmp_path.iterdir())


def test_dry_run_shares_budget_across_seeds(tmp_path):
    args = ["--mode", "byok", "--dry-run", "--seeds", "7", "8", "--reports-dir", str(tmp_path)]
    count = len(load_all_tasks()) * 2
    assert main([*args, "--max-calls", str(count - 1)]) == 0
    interrupted = json.loads((tmp_path / "interrupted_runs.json").read_text(encoding="utf-8"))
    assert interrupted
    completed = (tmp_path / "eval_results.jsonl").read_text(encoding="utf-8").splitlines()
    assert 0 < len(completed) < count
    assert main([*args, "--max-calls", str(count), "--overwrite"]) == 0
    lines = (tmp_path / "eval_results.jsonl").read_text(encoding="utf-8").splitlines()
    records = [json.loads(line) for line in lines]
    assert len(records) == len({r["run_id"] for r in records}) == count
    assert {r["seed"] for r in records} == {7, 8}
    assert all(r["api_calls"] == 0 and r["is_compliant"] for r in records)
