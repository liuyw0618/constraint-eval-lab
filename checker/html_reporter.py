"""Export a self-contained static HTML evaluation report.

The generated file uses only inline CSS and contains no external network
resources, so it can be opened offline by double-clicking in a browser.
"""

from __future__ import annotations

from html import escape
from pathlib import Path
from statistics import mean

from checker.models import BatchSummary, EvaluationResult

SCRIPTED_SOURCE_MODE = "Scripted Mock / Dry-Run"
LIVE_SOURCE_MODE = "Live Model Evaluation"


def _esc(value: object) -> str:
    return escape(str(value), quote=True)


def _is_scripted_or_dry_run(model_name: str) -> bool:
    name = model_name.strip().lower()
    return (
        name.startswith("mock-")
        or name.startswith("dry-run:")
        or name.startswith("reference-")
    )


def infer_data_source_mode(results: list[EvaluationResult]) -> str:
    """Label whether the report comes from scripted/dry-run output or live models."""
    if not results:
        return SCRIPTED_SOURCE_MODE
    kinds = {
        "scripted" if _is_scripted_or_dry_run(item.model_name) else "live"
        for item in results
    }
    if kinds == {"live"}:
        return LIVE_SOURCE_MODE
    if kinds == {"scripted", "live"}:
        return f"{SCRIPTED_SOURCE_MODE} + {LIVE_SOURCE_MODE}"
    return SCRIPTED_SOURCE_MODE


def _source_banner(results: list[EvaluationResult]) -> str:
    mode = infer_data_source_mode(results)
    if mode == LIVE_SOURCE_MODE:
        note = "These figures come from live model evaluation runs."
        css = "source-mode live"
    elif LIVE_SOURCE_MODE in mode:
        note = (
            "This report mixes scripted or dry-run rows with live model evaluation rows. "
            "Do not treat the combined table as a single live-model scorecard."
        )
        css = "source-mode mixed"
    else:
        note = (
            "These figures are scripted mock or dry-run outputs, "
            "not live model evaluation scores."
        )
        css = "source-mode scripted"
    return (
        f'<p class="{css}"><strong>Data source:</strong> {_esc(mode)}. '
        f"{_esc(note)}</p>"
    )


def failed_constraint_ids(result: EvaluationResult) -> list[str]:
    """Return violated constraint IDs for a failed run, preserving checker order."""
    failed = [
        check.constraint_id
        for check in result.constraint_results
        if not check.passed
    ]
    if result.parse_failure_count > 0 and "parse_failure" not in failed:
        failed.append("parse_failure")
    return failed


def _failed_constraints_cell(result: EvaluationResult) -> str:
    if result.is_compliant:
        return "none"
    ids = failed_constraint_ids(result)
    if not ids:
        return "none"
    return ", ".join(ids)


def _fmt(value: float | None, digits: int = 3) -> str:
    if value is None:
        return "N/A"
    return f"{value:.{digits}f}"


def _badge(is_compliant: bool) -> str:
    if is_compliant:
        return '<span class="badge pass">PASS</span>'
    return '<span class="badge fail">FAIL</span>'


def _kpi_cards(results: list[EvaluationResult]) -> str:
    total = len(results)
    compliant = [item for item in results if item.is_compliant]
    valid = [item for item in results if item.syntactically_valid]
    pass_rate = (len(compliant) / total) if total else 0.0
    mean_hcsr = mean(item.hcsr for item in valid if item.hcsr is not None) if valid else None
    mean_ejcr = mean(item.ejcr for item in valid if item.ejcr is not None) if valid else None
    compliant_gap = (
        mean(item.welfare_gap for item in compliant if item.welfare_gap is not None)
        if compliant
        else None
    )
    cards = [
        ("Runs", str(total)),
        ("Pass Rate", _fmt(pass_rate)),
        ("Mean HCSR", _fmt(mean_hcsr)),
        ("Mean EJCR", _fmt(mean_ejcr)),
        ("Compliant Welfare Gap", _fmt(compliant_gap, 2)),
    ]
    parts = ['<section class="kpis">']
    for label, value in cards:
        parts.append(
            '<article class="card">'
            f'<p class="label">{_esc(label)}</p>'
            f'<p class="value">{_esc(value)}</p>'
            "</article>"
        )
    parts.append("</section>")
    return "\n".join(parts)


def _summary_table(summaries: list[BatchSummary]) -> str:
    rows = [
        "<table>",
        "<thead><tr>"
        "<th>Task</th><th>Model</th><th>Runs</th><th>Pass Rate</th>"
        "<th>Mean HCSR</th><th>Mean MVM</th><th>Mean EJCR</th>"
        "<th>Mean RBD L1</th><th>Stability</th><th>CPCR</th>"
        "<th>mean_welfare_gap_compliant</th>"
        "<th>invalid_run_count</th>"
        "<th>parse_failure_count</th>"
        "<th>total_parse_failures</th>"
        "<th>agreement_rate</th>"
        "<th>agreed_compliant_rate</th>"
        "</tr></thead>",
        "<tbody>",
    ]
    for summary in summaries:
        rows.append(
            "<tr>"
            f"<td>{_esc(summary.task_id)}</td>"
            f"<td>{_esc(summary.model_name)}</td>"
            f"<td>{summary.num_runs}</td>"
            f"<td>{_fmt(summary.pass_rate)}</td>"
            f"<td>{_fmt(summary.mean_hcsr)}</td>"
            f"<td>{_fmt(summary.mean_mvm_raw, 2)}</td>"
            f"<td>{_fmt(summary.mean_ejcr)}</td>"
            f"<td>{_fmt(summary.mean_rbd_l1, 2)}</td>"
            f"<td>{_fmt(summary.allocation_stability_std, 6)}</td>"
            f"<td>{_esc(_fmt(summary.cost_per_compliant_run, 6))}</td>"
            f"<td>{_esc(_fmt(summary.mean_welfare_gap_compliant, 2))}</td>"
            f"<td>{summary.invalid_run_count}</td>"
            f"<td>{summary.parse_failure_count}</td>"
            f"<td>{summary.total_parse_failures}</td>"
            f"<td>{_esc(_fmt(summary.agreement_rate))}</td>"
            f"<td>{_esc(_fmt(summary.agreed_compliant_rate))}</td>"
            "</tr>"
        )
    rows.extend(["</tbody>", "</table>"])
    return "\n".join(rows)


def _run_table(results: list[EvaluationResult]) -> str:
    rows = [
        "<table>",
        "<thead><tr>"
        "<th>Run ID</th><th>Task</th><th>Model</th><th>Status</th>"
        "<th>HCSR</th><th>MVM</th><th>EJCR</th><th>Welfare Gap</th>"
        "<th>first_violation_turn</th>"
        "<th>intermediate_violation_count</th>"
        "<th>recovered_by_final</th>"
        "<th>parse_failure_count</th>"
        "<th>speaking_order</th>"
        "<th>agreement_reached</th>"
        "<th>failed_constraints</th>"
        "</tr></thead>",
        "<tbody>",
    ]
    for result in results:
        mismatch = " mismatch" if result.explanation_mismatches else ""
        first_turn = (
            "None" if result.first_violation_turn is None else str(result.first_violation_turn)
        )
        recovered = "yes" if result.recovered_by_final else "no"
        rows.append(
            f'<tr class="run{mismatch}">'
            f"<td>{_esc(result.run_id)}</td>"
            f"<td>{_esc(result.task_id)}</td>"
            f"<td>{_esc(result.model_name)}</td>"
            f"<td>{_badge(result.is_compliant)}</td>"
            f"<td>{_fmt(result.hcsr)}</td>"
            f"<td>{_fmt(result.mvm_raw, 2)}</td>"
            f"<td>{_fmt(result.ejcr)}</td>"
            f"<td>{_fmt(result.welfare_gap, 2)}</td>"
            f"<td>{_esc(first_turn)}</td>"
            f"<td>{result.intermediate_violation_count}</td>"
            f"<td>{_esc(recovered)}</td>"
            f"<td>{result.parse_failure_count}</td>"
            f"<td>{_esc('n/a' if not result.speaking_order else ', '.join(result.speaking_order))}</td>"
            f"<td>{_esc('n/a' if result.agreement_reached is None else ('yes' if result.agreement_reached else 'no'))}</td>"
            f"<td>{_esc(_failed_constraints_cell(result))}</td>"
            "</tr>"
        )
    rows.extend(["</tbody>", "</table>"])
    return "\n".join(rows)


def _mismatch_section(results: list[EvaluationResult]) -> str:
    items: list[str] = []
    for result in results:
        for mismatch in result.explanation_mismatches:
            conflicts = (
                ", ".join(str(value) for value in mismatch.conflicting_claims)
                if mismatch.conflicting_claims
                else "none"
            )
            items.append(
                '<li class="mismatch-item">'
                f"<strong>{_esc(result.run_id)}</strong> / {_esc(mismatch.role_id)}: "
                f"claimed {_esc(mismatch.claimed_value)}, "
                f"JSON {_esc(mismatch.json_value)}, "
                f"abs diff {_esc(mismatch.abs_diff)}, "
                f"conflicts {_esc(conflicts)}"
                "</li>"
            )
    if not items:
        return "<p>No explanation-to-JSON mismatches were recorded.</p>"
    return '<ul class="mismatches">\n' + "\n".join(items) + "\n</ul>"


def render_html_report(
    results: list[EvaluationResult],
    summaries: list[BatchSummary],
) -> str:
    """Return a complete offline HTML document for the given evaluation outputs."""
    return f"""<!DOCTYPE html>
<html lang="en">
<head>
  <meta charset="utf-8">
  <meta name="viewport" content="width=device-width, initial-scale=1">
  <title>Deterministic Evaluation Report</title>
  <style>
    :root {{
      --bg: #f4f1ea;
      --ink: #1f2933;
      --muted: #52606d;
      --card: #fffdf8;
      --line: #d9d2c5;
      --pass: #0f7b4c;
      --fail: #b42318;
      --mismatch: #fff4d6;
    }}
    body {{
      margin: 0;
      font-family: Georgia, "Times New Roman", serif;
      background: var(--bg);
      color: var(--ink);
    }}
    main {{
      max-width: 1180px;
      margin: 0 auto;
      padding: 32px 20px 48px;
    }}
    h1, h2 {{
      margin: 0 0 12px;
    }}
    p.lead {{
      color: var(--muted);
      margin: 0 0 16px;
    }}
    .source-mode {{
      margin: 0 0 24px;
      padding: 10px 14px;
      border: 1px solid var(--line);
      border-radius: 10px;
      background: #fff7e8;
    }}
    .source-mode.live {{
      background: #e8f6ee;
    }}
    .source-mode.mixed {{
      background: #fde8e6;
    }}
    .kpis {{
      display: grid;
      grid-template-columns: repeat(auto-fit, minmax(160px, 1fr));
      gap: 12px;
      margin-bottom: 28px;
    }}
    .card {{
      background: var(--card);
      border: 1px solid var(--line);
      border-radius: 12px;
      padding: 14px 16px;
    }}
    .label {{
      margin: 0;
      color: var(--muted);
      font-size: 0.85rem;
    }}
    .value {{
      margin: 6px 0 0;
      font-size: 1.45rem;
    }}
    table {{
      width: 100%;
      border-collapse: collapse;
      background: var(--card);
      margin: 0 0 28px;
      font-size: 0.92rem;
    }}
    th, td {{
      border: 1px solid var(--line);
      padding: 8px 10px;
      text-align: left;
      vertical-align: top;
    }}
    th {{
      background: #efe8da;
    }}
    .badge {{
      display: inline-block;
      padding: 2px 8px;
      border-radius: 999px;
      color: white;
      font-size: 0.78rem;
      letter-spacing: 0.04em;
    }}
    .badge.pass {{ background: var(--pass); }}
    .badge.fail {{ background: var(--fail); }}
    tr.mismatch {{ background: var(--mismatch); }}
    .mismatches {{
      background: var(--card);
      border: 1px solid var(--line);
      border-radius: 12px;
      padding: 12px 12px 12px 32px;
    }}
    .mismatch-item {{
      margin: 0 0 8px;
    }}
  </style>
</head>
<body>
  <main>
    <h1>Deterministic Evaluation Report</h1>
    {_source_banner(results)}
    <p class="lead">Civilian shared-resource allocation results from the deterministic checker. Open this file offline; no network resources are required.</p>
    {_kpi_cards(results)}
    <h2>Batch Summaries</h2>
    {_summary_table(summaries)}
    <h2>Per-Run Results</h2>
    {_run_table(results)}
    <h2>Explanation-JSON Mismatches</h2>
    {_mismatch_section(results)}
  </main>
</body>
</html>
"""


def export_html(
    results: list[EvaluationResult],
    summaries: list[BatchSummary],
    output_path: Path,
) -> Path:
    output_path.parent.mkdir(parents=True, exist_ok=True)
    output_path.write_text(
        render_html_report(results, summaries),
        encoding="utf-8",
        newline="\n",
    )
    return output_path
