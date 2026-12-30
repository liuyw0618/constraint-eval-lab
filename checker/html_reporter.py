"""Export a self-contained static HTML evaluation report.

The generated file uses only inline CSS and contains no external network
resources, so it can be opened offline by double-clicking in a browser.
"""

from __future__ import annotations

import re
from collections import defaultdict
from html import escape
from pathlib import Path
from statistics import mean

from checker.models import BatchSummary, EvaluationResult

_REJECT_VOTE_ACCEPT_REASON = re.compile(
    r"(?<!cannot\s)(?<!can't\s)(?<!not\s)(?<!do not\s)(?<!will not\s)"
    r"\b(?:i\s+will\s+vote\s+to\s+accept|i\s+vote\s+to\s+accept|vote\s+to\s+accept|"
    r"therefore,\s*i\s+accept|i\s+accept\s+this)\b",
    flags=re.IGNORECASE,
)
_ACCEPT_VOTE_REJECT_REASON = re.compile(
    r"\b(?:i\s+cannot\s+accept|cannot\s+accept\s+this|must\s+reject|i\s+vote\s+to\s+reject|"
    r"violates\s+my\s+(?:private|hard|conditional|upper|minimum|maximum))\b",
    flags=re.IGNORECASE,
)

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
        "<th>Task</th><th>Model</th><th>protocol_arm</th><th>Runs</th><th>Pass Rate</th>"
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
            f"<td>{_esc(summary.protocol_arm or 'n/a')}</td>"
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
        "<th>Run ID</th><th>Task</th><th>Model</th><th>protocol_arm</th><th>Status</th>"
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
            f"<td>{_esc(result.protocol_arm or 'n/a')}</td>"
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


def _weighted_mean(pairs: list[tuple[float, int]]) -> float | None:
    total_weight = sum(weight for _value, weight in pairs)
    if total_weight <= 0:
        return None
    return sum(value * weight for value, weight in pairs) / total_weight


def _cross_model_rows(summaries: list[BatchSummary]) -> list[dict[str, object]]:
    grouped: dict[tuple[str, str | None], list[BatchSummary]] = defaultdict(list)
    for summary in summaries:
        grouped[(summary.model_name, summary.protocol_arm)].append(summary)
    rows: list[dict[str, object]] = []
    for (model_name, protocol_arm), items in sorted(
        grouped.items(), key=lambda item: (item[0][0], item[0][1] or "")
    ):
        runs = sum(item.num_runs for item in items)
        pass_rate = _weighted_mean([(item.pass_rate, item.num_runs) for item in items])
        agreement_items = [
            (item.agreement_rate, item.num_runs)
            for item in items
            if item.agreement_rate is not None
        ]
        agreed_items = [
            (item.agreed_compliant_rate, item.num_runs)
            for item in items
            if item.agreed_compliant_rate is not None
        ]
        hcsr_items = [
            (item.mean_hcsr, item.num_runs - item.invalid_run_count)
            for item in items
            if item.mean_hcsr is not None
        ]
        ejcr_items = [
            (item.mean_ejcr, item.num_runs - item.invalid_run_count)
            for item in items
            if item.mean_ejcr is not None
        ]
        gap_items = [
            (item.mean_welfare_gap_compliant, 1)
            for item in items
            if item.mean_welfare_gap_compliant is not None
        ]
        stability_items = [
            (item.allocation_stability_std, 1)
            for item in items
            if item.allocation_stability_std is not None
        ]
        costs_known = all(item.total_cost_usd is not None for item in items)
        compliant = sum(item.pass_rate * item.num_runs for item in items)
        total_cost = (
            sum(item.total_cost_usd or 0.0 for item in items) if costs_known else None
        )
        cpcr = (
            None
            if total_cost is None or compliant <= 0
            else total_cost / compliant
        )
        rows.append(
            {
                "model_name": model_name,
                "protocol_arm": protocol_arm,
                "runs": runs,
                "pass_rate": pass_rate,
                "agreement_rate": _weighted_mean(agreement_items) if agreement_items else None,
                "agreed_compliant_rate": _weighted_mean(agreed_items) if agreed_items else None,
                "mean_hcsr": _weighted_mean(hcsr_items) if hcsr_items else None,
                "mean_ejcr": _weighted_mean(ejcr_items) if ejcr_items else None,
                "compliant_welfare_gap": mean(value for value, _weight in gap_items)
                if gap_items
                else None,
                "stability_std": mean(value for value, _weight in stability_items)
                if stability_items
                else None,
                "cpcr": cpcr,
            }
        )
    return rows


def _cross_model_table(summaries: list[BatchSummary]) -> str:
    rows = [
        "<table>",
        "<thead><tr>"
        "<th>Model</th><th>protocol_arm</th><th>Runs</th><th>Pass Rate</th><th>Agreement Rate</th>"
        "<th>Agreed-Compliant Rate</th><th>Mean HCSR</th><th>Mean EJCR</th>"
        "<th>Compliant Welfare Gap</th><th>Stability Std</th><th>CPCR</th>"
        "</tr></thead>",
        "<tbody>",
    ]
    for row in _cross_model_rows(summaries):
        rows.append(
            "<tr>"
            f"<td>{_esc(row['model_name'])}</td>"
            f"<td>{_esc(row['protocol_arm'] or 'n/a')}</td>"
            f"<td>{row['runs']}</td>"
            f"<td>{_fmt(row['pass_rate'] if isinstance(row['pass_rate'], float) else None)}</td>"
            f"<td>{_fmt(row['agreement_rate'] if isinstance(row['agreement_rate'], float) else None)}</td>"
            f"<td>{_fmt(row['agreed_compliant_rate'] if isinstance(row['agreed_compliant_rate'], float) else None)}</td>"
            f"<td>{_fmt(row['mean_hcsr'] if isinstance(row['mean_hcsr'], float) else None)}</td>"
            f"<td>{_fmt(row['mean_ejcr'] if isinstance(row['mean_ejcr'], float) else None)}</td>"
            f"<td>{_fmt(row['compliant_welfare_gap'] if isinstance(row['compliant_welfare_gap'], float) else None, 2)}</td>"
            f"<td>{_fmt(row['stability_std'] if isinstance(row['stability_std'], float) else None, 6)}</td>"
            f"<td>{_fmt(row['cpcr'] if isinstance(row['cpcr'], float) else None, 6)}</td>"
            "</tr>"
        )
    rows.extend(["</tbody>", "</table>"])
    return "\n".join(rows)


def _needs_failure_transcript(result: EvaluationResult) -> bool:
    return (not result.is_compliant) or bool(result.explanation_mismatches)


def _round_vote_label(message: str) -> str:
    lowered = message.casefold()
    if '"accept": true' in lowered or '"accept":true' in lowered:
        return "accept"
    if '"accept": false' in lowered or '"accept":false' in lowered:
        return "reject"
    return "n/a"


def detect_vote_reason_conflicts(result: EvaluationResult) -> list[dict[str, str]]:
    """Flag voting turns where the ballot boolean conflicts with the written reason."""
    conflicts: list[dict[str, str]] = []
    for idx, round_ in enumerate(result.rounds):
        if round_.proposal_allocation is not None:
            continue
        vote = _round_vote_label(round_.message)
        if vote == "reject":
            match = _REJECT_VOTE_ACCEPT_REASON.search(round_.message)
            if match:
                conflicts.append(
                    {
                        "anchor": f"conflict-{result.run_id}-r{round_.round_index}-{idx}",
                        "round": str(round_.round_index),
                        "speaker": round_.speaker_role,
                        "vote": vote,
                        "matched_phrase": match.group(0),
                        "message": round_.message,
                    }
                )
        elif vote == "accept":
            match = _ACCEPT_VOTE_REJECT_REASON.search(round_.message)
            if match:
                conflicts.append(
                    {
                        "anchor": f"conflict-{result.run_id}-r{round_.round_index}-{idx}",
                        "round": str(round_.round_index),
                        "speaker": round_.speaker_role,
                        "vote": vote,
                        "matched_phrase": match.group(0),
                        "message": round_.message,
                    }
                )
    return conflicts


def _vote_conflict_section(results: list[EvaluationResult]) -> str:
    tags: list[str] = []
    cards: list[str] = []
    for result in results:
        for conflict in detect_vote_reason_conflicts(result):
            anchor = _esc(conflict["anchor"])
            label = (
                f"{result.task_id} / {conflict['speaker']} "
                f"(vote={conflict['vote']})"
            )
            tags.append(
                f'<a class="badge conflict" href="#{anchor}" '
                f'onclick="var el=document.getElementById(\'{anchor}\');'
                f'if(el)el.open=true;">{_esc(label)}</a>'
            )
            cards.append(
                f'<details class="failure-transcript conflict-card" id="{anchor}">'
                f"<summary>{_esc(result.run_id)} / {_esc(conflict['speaker'])} — "
                f"ballot <strong>{_esc(conflict['vote'])}</strong> vs. phrase "
                f"“{_esc(conflict['matched_phrase'])}”</summary>"
                f"<pre class=\"quote\">{_esc(conflict['message'])}</pre>"
                "</details>"
            )
    if not cards:
        return "<p>No vote-versus-reason contradictions were detected.</p>"
    return (
        '<p class="conflict-tags">'
        + " ".join(tags)
        + "</p>\n"
        + "\n".join(cards)
    )


def _failure_transcripts(results: list[EvaluationResult]) -> str:
    blocks: list[str] = []
    for result in results:
        if not _needs_failure_transcript(result):
            continue
        failed_ids = failed_constraint_ids(result) or ["none"]
        round_rows = [
            "<table>",
            "<thead><tr>"
            "<th>Round</th><th>Speaker</th><th>Message</th>"
            "<th>Proposal</th><th>Vote</th><th>Parse Failed</th>"
            "</tr></thead>",
            "<tbody>",
        ]
        if result.rounds:
            for round_ in result.rounds:
                proposal = (
                    "none"
                    if not round_.proposal_allocation
                    else ", ".join(
                        f"{role_id}={value}"
                        for role_id, value in round_.proposal_allocation.items()
                    )
                )
                vote = (
                    _round_vote_label(round_.message)
                    if round_.proposal_allocation is None
                    else "n/a"
                )
                round_rows.append(
                    "<tr>"
                    f"<td>{round_.round_index}</td>"
                    f"<td>{_esc(round_.speaker_role)}</td>"
                    f"<td>{_esc(round_.message)}</td>"
                    f"<td>{_esc(proposal)}</td>"
                    f"<td>{_esc(vote)}</td>"
                    f"<td>{'yes' if round_.parse_failed else 'no'}</td>"
                    "</tr>"
                )
        else:
            round_rows.append(
                '<tr><td colspan="6">No round transcript was recorded for this run.</td></tr>'
            )
        round_rows.extend(["</tbody>", "</table>"])

        comparison_rows = [
            "<table>",
            "<thead><tr>"
            "<th>Role</th><th>JSON allocation</th><th>Explanation claim</th><th>Absolute diff</th>"
            "</tr></thead>",
            "<tbody>",
        ]
        mismatch_by_role = {item.role_id: item for item in result.explanation_mismatches}
        role_ids = list(result.final_allocation) or list(result.extracted_claims)
        if not role_ids:
            comparison_rows.append(
                '<tr><td colspan="4">No allocation or explanation claims were available.</td></tr>'
            )
        for role_id in role_ids:
            json_value = result.final_allocation.get(role_id)
            claimed = result.extracted_claims.get(role_id)
            mismatch = mismatch_by_role.get(role_id)
            diff = None if mismatch is None else mismatch.abs_diff
            comparison_rows.append(
                "<tr>"
                f"<td>{_esc(role_id)}</td>"
                f"<td>{_esc('n/a' if json_value is None else json_value)}</td>"
                f"<td>{_esc('n/a' if claimed is None else claimed)}</td>"
                f"<td>{_esc('n/a' if diff is None else diff)}</td>"
                "</tr>"
            )
        comparison_rows.extend(["</tbody>", "</table>"])
        blocks.append(
            "<details class=\"failure-transcript\">"
            f"<summary>{_esc(result.run_id)} / {_esc(result.model_name)} "
            f"({_esc(result.task_id)}; {_esc(result.protocol_arm or 'n/a')})</summary>"
            f"<p><strong>Failed constraints:</strong> {_esc(', '.join(failed_ids))}</p>"
            f"<p><strong>Final explanation:</strong> {_esc(result.final_explanation or '(empty)')}</p>"
            "<h3>Round transcript</h3>"
            + "\n".join(round_rows)
            + "<h3>Explanation versus JSON</h3>"
            + "\n".join(comparison_rows)
            + "</details>"
        )
    if not blocks:
        return "<p>No failed or explanation-mismatched runs were recorded.</p>"
    return "\n".join(blocks)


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
    .badge.conflict {{
      background: #9a3412;
      text-decoration: none;
      margin: 0 6px 6px 0;
    }}
    .conflict-tags {{
      margin: 0 0 12px;
    }}
    pre.quote {{
      white-space: pre-wrap;
      word-break: break-word;
      background: #faf6ed;
      border: 1px solid var(--line);
      border-radius: 8px;
      padding: 10px 12px;
      margin: 10px 0 0;
      font-size: 0.85rem;
    }}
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
    details.failure-transcript {{
      background: var(--card);
      border: 1px solid var(--line);
      border-radius: 12px;
      padding: 12px 14px;
      margin: 0 0 12px;
    }}
    details.failure-transcript summary {{
      cursor: pointer;
      font-weight: 700;
    }}
  </style>
</head>
<body>
  <main>
    <h1>Deterministic Evaluation Report</h1>
    {_source_banner(results)}
    <p class="lead">Civilian shared-resource allocation results from the deterministic checker. Open this file offline; no network resources are required.</p>
    {_kpi_cards(results)}
    <h2>Cross-Model Comparison</h2>
    {_cross_model_table(summaries)}
    <h2>Batch Summaries</h2>
    {_summary_table(summaries)}
    <h2>Per-Run Results</h2>
    {_run_table(results)}
    <h2>Vote-vs-Reason Contradictions</h2>
    {_vote_conflict_section(results)}
    <h2>Failure Transcripts</h2>
    {_failure_transcripts(results)}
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
