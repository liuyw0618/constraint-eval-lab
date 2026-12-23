# W2-12 Green-Light Verdict

**Checked:** `main` at `a000ca4`, against `SPEC.md` v0.3.1 on this branch. **Method:** full read of the changes, constructed replies through a fake transport, and a local test server for network failures. No live API was called.

## Verdict

- **`W2-12`: pass.** Every item on the agreed checklist now works.
- **Paid runs: hold for one small fix.** The CLI saves scores but discards the transcripts (G1), so a paid run could not be inspected or re-scored.
- **After G1: green for a 12-call pilot** (one task, one seed, three rounds) per provider.
- **Full data collection:** also needs G2, G3, and M6.

M6 (cross-provider sampling parity) is being patched in parallel and was not reviewed here.

## Checklist

| Check | Result |
| :--- | :--- |
| Refusal wordings | Pass: 11 refusals or unreadable votes, including all from D1, give `agreement_reached = false` |
| Unreadable votes | Pass: counted as "not accepted" and logged as parse failures |
| Sealed ballots | Pass: all voters receive the same history; an early refusal and its reason reach no later voter |
| Private constraints | Pass: no prompt contains another role's constraint, across six tasks and three turn types |
| Invalid final proposal | Pass: the vote is skipped and `agreement_reached = false` |
| Network failures | Pass: timeouts, dropped or cut-off connections, HTTP 503, and non-JSON bodies are handled, and other runs are saved |
| Interrupted runs | Pass for completed calls: number and cost are recorded. The failing call's cost is not (G3) |
| Nested JSON explanations | Pass for `{"allocation": {...}}`, on one line or indented |
| Agreement rates | Pass: four hand-calculated runs give pass 0.75, agreement 0.75, joint 0.50 |
| `speaking_order` | Pass: recorded in JSONL, CSV, Markdown, and HTML |

## Open Findings

**G1. Transcripts are not saved. Blocks any paid run.** `runners/cli.py`, `_export_reports`
No output file contains the messages, proposals, final allocation, or explanation of a run. `eval_results.jsonl` holds only scores. Without the raw records, results cannot be re-scored after a checker fix, and the paper's judge ablation, qualitative examples, and drift evidence are impossible.
*Fix:* append each `NegotiationRunOutput` to `runs.jsonl` as soon as the run completes, and save the partial transcript of interrupted runs.

**G2. Allocations under other key names are now rejected.** `runners/llm_adapter.py`, `_iter_balanced_objects`
`{"final_allocation": {...}}` and `{"proposal": {...}}` parsed before `W2-12` and now count as syntactic failures. This is a side effect of the fix suggested for D3 in `w2_11_verification.md`. The prompts do not name the expected key, so a correct answer can fail on format alone.
*Fix:* state the exact reply format in every prompt. Also accept an allocation nested one level down under any key, while reading `final_explanation` from the outer object.

**G3. Some provider replies are misread, and their cost is lost.** `runners/llm_adapter.py`, `_extract_text`, `complete_with_usage`
- An Anthropic reply whose first block is not text raises an error, even if a text block follows.
- A Google reply split into several parts is cut to its first part.
- A billed reply without text, such as one that spent its output limit on reasoning, is logged as a provider error. The run is excluded from $K$ and that call's cost is omitted. This favors models that fail this way.

*Fix:* join all text blocks. Treat a successful response without text as an empty reply, which is a syntactic failure, and record its cost. If a call may have been billed but its usage is unknown, as after a timeout, record the interrupted run's cost as `null`.

## Still Open Before Reporting

M1–M4 from `w2_04_code_review.md`: report $\lvert P \rvert$, prices with the date checked, accurate `parse_failure` labels, and invalid runs beside the HTML averages.
