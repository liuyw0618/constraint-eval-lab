"""End-to-end tests for the offline mock CLI and report exporters."""

from __future__ import annotations

from pathlib import Path

from runners.cli import main


def test_cli_mock_mode_exports_all_reports(tmp_path: Path) -> None:
    rc = main(["--mode", "mock", "--reports-dir", str(tmp_path)])
    assert rc == 0

    jsonl_file = tmp_path / "eval_results.jsonl"
    csv_file = tmp_path / "eval_results.csv"
    md_file = tmp_path / "eval_report.md"
    tex_file = tmp_path / "eval_table.tex"

    for f in (jsonl_file, csv_file, md_file, tex_file):
        assert f.exists(), f"Missing expected report file: {f}"
        assert f.stat().st_size > 0

    jsonl_lines = jsonl_file.read_text(encoding="utf-8").strip().splitlines()
    assert len(jsonl_lines) == 9  # 3 tasks * 3 mock profiles

    md_text = md_file.read_text(encoding="utf-8")
    assert "mock-compliant-v1" in md_text
    assert "mock-cap-overflow-v1" in md_text
    assert "mock-sycophant-drift-v1" in md_text

    tex_text = tex_file.read_text(encoding="utf-8")
    assert r"\begin{table}" in tex_text
    assert r"\end{table}" in tex_text


def test_cli_byok_dry_run_respects_max_calls(tmp_path: Path) -> None:
    rc = main(
        [
            "--mode",
            "byok",
            "--provider",
            "openai",
            "--dry-run",
            "--max-calls",
            "5",
            "--reports-dir",
            str(tmp_path),
        ]
    )
    assert rc == 0
    assert (tmp_path / "eval_report.md").exists()
