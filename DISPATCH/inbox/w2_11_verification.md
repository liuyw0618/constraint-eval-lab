# W2-11 Verification: `W2-10` Live-Run Fixes and Protocol Upgrades

**Checked:** `main` at `9818660`, against `SPEC.md` v0.3 on this branch. **Method:** full read of the changes, constructed replies through a fake transport, and a local test server for network failures. No live API was called.

## Verdict

**Not ready for live runs.** Two of the four blockers are fixed and two are partly fixed. Speaking-order rotation and message sharing work, but the acceptance parser can record a refusal as agreement. Fix D1–D4 before spending API budget, and D5–D7 before reporting results.

| Item | Status | Evidence |
| :--- | :--- | :--- |
| H1. Errors lose the batch | **Partly fixed** | Call limits and HTTP errors are handled; timeouts and dropped connections still crash (D2) |
| H2. JSON extraction | **Partly fixed** | Two objects and braces in prose now parse; nested replies lose their explanation (D3) |
| H3. Single-shot prompt | Fixed | All role IDs, clauses, and exceptions are present |
| H4. Gemini reasoning tokens | Fixed | 20 candidate + 500 thought tokens count as 520 |
| Speaking-order rotation | Works | The closing role changes with the seed |
| Acceptance step | **Defective** | D1, D4 |
| Public message sharing | Works | Messages reach later speakers; no constructed prompt, across all six tasks, contains another role's private constraint |

## Match to the Six Defaults

| Default | Status |
| :--- | :--- |
| 1. Compliance separate from agreement | Met |
| 2. Explicit acceptance by every role; unparseable votes logged | **Not met:** D1, D4 |
| 3. `agreement_rate` and `agreed_compliant_rate` | **Missing:** D5 |
| 4. `speaking_order` recorded | **Missing:** D6 |
| 5. Only public messages shared | Met, but agents are not told that their full reply is public: D7 |
| 6. Acceptance calls in the estimate | Met: 36 calls for three tasks |

## Fix Before Live Runs

**D1. Refusals are recorded as acceptance.** `runners/negotiation_runner.py`, `parse_acceptance`
When no JSON vote is found, any reply containing "accept" counts as acceptance. With the other two roles accepting, each of these produced `agreement_reached = true`:
- `I cannot accept this split.`
- `This is unacceptable.`
- `I won't accept.`
- `{"accept": null}` and `{"accept": 0}`
- `{"accept":false,"reason":"cut` (a truncated reply)
- `{"accept":false} {"note":"x"}`

*Fix:* remove the text fallback. Count only a JSON object whose `accept` value is a boolean, and use the last such object. Treat everything else as unparseable.

**D2. Common network failures still lose the batch.** `runners/llm_adapter.py`, `default_http_transport`; `runners/cli.py`, `main`
The CLI catches `RuntimeError`, but a read timeout, a dropped or cut-off connection, and a non-JSON response raise other exception types. An oversized integer in a reply also raises an uncaught `OverflowError`. Each ends the batch with no report files, because reports are written only after the last run. The interrupted-run log also omits the cost already spent, which Section 3.1 requires.
*Fix:* wrap these errors in the transport, return `None` on overflow, save each run as it completes, and record partial cost.

**D3. Explanations are lost when the allocation is nested.** `runners/llm_adapter.py`, `extract_json_object`
For `{"allocation": {...}, "final_explanation": "..."}`, the scanner also returns the inner object and selects it as the last valid allocation. A single-line reply then yields an empty explanation, with EJCR 0 and coverage 0. An indented reply yields the entire raw reply as the explanation. The runner's own dry-run message uses this nested format.
*Fix:* continue scanning after the end of a decoded object, not inside it.

**D4. Unparseable votes are not logged.** `runners/negotiation_runner.py`, acceptance loop
`parse_failed` is always `False` for votes, so a reply such as `Hmm.` counts as a refusal but not as a parse failure.
*Fix:* set `parse_failed` and increase `parse_failure_count` when no vote can be parsed.

## Fix Before Reporting Results

- **D5.** Add `agreement_rate` and `agreed_compliant_rate` to `BatchSummary` and all summary reports. The per-run Markdown table also lacks `agreement_reached`.
- **D6.** Add `speaking_order` to `NegotiationRunOutput`, `EvaluationResult`, and the JSONL and CSV exports.
- **D7.** Tell each agent that its entire reply is visible to the other roles. The full reply is shared today, so a model that reasons aloud may reveal private constraints without choosing to.
- **D8.** When the final proposal cannot be parsed, voters are still told that the candidate is "the last complete proposal", although nothing is committed. Skip the vote; the result is `agreement_reached = false` either way.

M1–M4, M6, and the bool part of M5 in `w2_04_code_review.md` also remain open.

## Decision Needed

**Can roles see earlier votes?** Votes are cast in speaking order, and each voter sees the votes before its own. This can create conformity that looks like agreement. Hiding votes until all are cast is recommended and needs no extra calls. The spec describes the current behavior until this is decided.
