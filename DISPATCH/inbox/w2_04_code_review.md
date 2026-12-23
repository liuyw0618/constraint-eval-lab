# W2-04c Code Review: `checker/` and `runners/` against `SPEC.md` v0.2

**Reviewed:** `main` at `8b427ce`. **Method:** full read, plus probes with constructed inputs and a fake transport. No live API was called.

## Verdict

- **Checker metrics: conform.** The scoring in Sections 4.1–4.6 matches the spec, and all six W2-09 fixes hold.
- **Offline mock use: ready.**
- **Live data collection: not ready.** Fix H1–H4 first. M1–M6 should be fixed before any results are reported.

## Confirmed Fixed

| Case | Result on `main` |
| :--- | :--- |
| Two identical valid runs plus one invalid run | Stability 0.0, pass rate 0.667, 1 invalid run |
| Invalid final commitment | HCSR, MVM, EJCR, RBD, and welfare gap are `null` and left out of averages |
| Missing price or token usage | Cost and CPCR are `null` |
| Cost of an invalid run | Included in CPCR |
| Last proposal differs from the final allocation | Counted as intermediate |
| Failed intermediate turn, valid and feasible final | Compliant, with the failure counted |

Role isolation also holds: across all six tasks, no prompt contains another role's private constraint.

## High: Fix Before Live Runs

**H1. One provider error or the call limit loses the whole batch.** (Section 3.1, rule 4)
`runners/negotiation_runner.py:146`, `runners/cli.py:121-123`
Exceptions propagate to the CLI before any report is written. Completed, paid runs are lost, and the number and cost of interrupted runs are never reported. The default settings already trigger this: `--mode negotiate` needs 27 calls for three tasks, the default limit is 10, and even the dry run crashes with `BudgetLimitExceededError`.
*Fix:* catch these errors per run, exclude the run from $K$, report its count and cost, and still write reports. Estimate calls before starting.

**H2. Valid replies can be recorded as syntactic failures.** (Section 3.1)
`runners/llm_adapter.py:165`, `extract_json_object`
The parser takes everything from the first `{` to the last `}`. A reply that contains two JSON objects, or any braces in its prose, fails even when a complete allocation is present. This lowers a model's pass rate because of the harness.
*Fix:* scan for each decodable JSON object. The spec should also say which one counts; the last complete allocation is suggested.

**H3. The single-shot live prompt omits the task.**
`runners/llm_adapter.py:360`, `run_task`
The `--mode byok` prompt gives the cap and task ID, but no role IDs, constraints, or exceptions. A model cannot know which keys to return. Results from this mode would be meaningless, including as the full-information baseline planned in the paper outline.
*Fix:* include all role IDs, clauses, exceptions, and targets.

**H4. Gemini cost omits reasoning tokens.** (Section 4.7)
`runners/llm_adapter.py:158`, `extract_token_usage`
Only `candidatesTokenCount` is read. Google's API schema lists `thoughtsTokenCount` as a separate part of the total. In a constructed response with 20 candidate and 500 thought tokens, 20 were counted.
*Fix:* add `thoughtsTokenCount`. Check xAI's reasoning-token accounting against its documentation; this review did not verify it.

## Medium: Fix Before Reporting Results

| ID | Finding | Spec | Location |
| :--- | :--- | :--- | :--- |
| M1 | The number of scorable intermediate proposals, $\lvert P \rvert$, is not recorded or reported. | 4.6, rule 2 | `EvaluationResult`, all reporters |
| M2 | Reports omit the token prices used and the date they were checked. | 4.7, rule 3 | all reporters |
| M3 | The HTML `failed_constraints` cell lists `parse_failure` when only an intermediate turn failed and the run failed for another reason. It shows `none` for an invalid run with no recorded parse failure. | 3.1, rules 2–3 | `html_reporter.py`, `failed_constraint_ids` |
| M4 | The HTML summary cards show mean HCSR and EJCR without the number of invalid runs. | 4, opening rule | `html_reporter.py`, `_kpi_cards` |
| M5 | JSON `true` is accepted as 1.0. An integer too large for a float raises an uncaught `OverflowError`. | 3.1 | `llm_adapter.py`, `parse_complete_allocation` |
| M6 | Request settings differ by provider: temperature 0 for OpenAI and xAI, provider default for Anthropic and Google, and an 800-token output limit for Anthropic only. Truncated replies would count as syntactic failures. | Not covered | `llm_adapter.py`, `_build_request` |

## Low

- **L1.** Batch summaries omit mean explanation coverage and mean normalized MVM. The paper's tables need both.
- **L2.** `BatchSummary.parse_failure_count` duplicates `total_parse_failures`. The spec names only the latter.
- **L3.** `estimated_cost_usd` defaults to 0.0, so a record that omits the field is treated as free rather than unknown.
- **L4.** The per-run CSV omits `syntactically_valid`.
- **L5.** Committed samples in `reports/` predate W2-09 and lack the new columns. `reports/negotiate_dry_run/eval_report.html` also lacks the source banner. Regenerate both.
- **L6.** Markdown and LaTeX reports do not label scripted runs. Only the HTML report does.

## Protocol Choices to Confirm

These are not defects, but they affect what the paper can claim. The methodology section now describes them as implemented.

1. **The last speaker decides.** The final allocation is the last role's proposal, with no acceptance step. Turn order is fixed, so the same role always closes. Consider rotating the order or adding a vote.
2. **Agents do not see each other's arguments.** The shared history holds only numeric proposals, so an agent cannot respond to another's stated reasons. This limits any study of persuasion or sycophancy.
3. **Exception disclosure.** Each exception is shown to its trigger role and its effect role. The spec does not state this rule.
4. **Contradictory amounts.** The checker counts a role with conflicting stated amounts as an EJCR mismatch. The spec does not state this rule.
