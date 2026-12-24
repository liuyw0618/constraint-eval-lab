# Review of `tasks/suite_v1` and Sampling Parity (W3-01)

**Checked:** `main` at `062b9c0`. **Method:** independent recount of every feasible allocation, a script comparing each clause with its predicate followed by reading the flagged ones, a scripted negotiation through a fake transport, and the providers' published SDKs. No live API was called.

## Verdict

- **Solver and references: pass.** All 24 feasible counts match an independent count, and all 24 references are optimal over whole-unit allocations.
- **Privacy: pass.** No isolated prompt contains another role's constraint.
- **Paid runs on this suite: hold** until S1 and S2 are fixed, because both change what the results mean. S3 blocks some providers' current models.

## Findings

### S1 (blocking): every task is solved by giving each role its target

In all 24 tasks, the role targets fit within capacity, satisfy every constraint, and equal the reference allocation. Agents therefore never need to compromise or read a constraint.

I tested a scripted policy in which each role announces its target, the group adopts those numbers, and everyone accepts. It never reads a constraint, yet reaches agreement with a compliant allocation on **24 of 24** tasks with a welfare gap of 0. The `near_deadlock` tier has only 8 to 30 feasible allocations per task, but the targets point straight at one of them.

The three original tasks do not have this problem: their targets are infeasible.

**Fix:** raise targets so that their sum exceeds capacity in `medium`, `hard`, and `near_deadlock`, and so that following them breaks at least one constraint or exception. Then rebuild the references. Add two tests for those tiers: the target allocation is infeasible, and it differs from the reference. `easy` can stay as a control.

### S2 (blocking): 13 maximums have a condition the checker ignores

These clauses state a limit with an "unless" condition, but the predicate always enforces the limit. An agent that follows the text can be marked non-compliant.

| Wording | Tasks |
| :--- | :--- |
| "cannot exceed ... unless the ... exception applies" | `budget_hard_13`, `budget_hard_17`, `gpu_hard_14`, `gpu_hard_18`, `staff_hard_15`, `storage_hard_16`, `budget_deadlock_19` (Risk Analytics) |
| "cannot exceed ... unless the ... exception stays inactive" | `budget_deadlock_19` (Ledger Core), `budget_deadlock_23`, `gpu_deadlock_20`, `staff_deadlock_21`, `staff_deadlock_24`, `storage_deadlock_22` |

Example: in `v1_gpu_hard_18`, Content Moderation "cannot exceed 36 GPU_hours unless the OCR surge exception applies". Read literally, at least 519 whole-unit allocations are valid that the checker rejects.

The exceptions are also referred to by names that appear nowhere else in the prompt. In `budget_deadlock_19`, Risk Analytics is pointed to an exception it is never shown.

Separately, one exception in `budget_hard_13` ends "unless finance reopens the experiment cap", which no predicate represents.

**Fix:** delete the "unless ..." endings. The predicates and references stay valid.

### S3 (blocking for affected models): some current models reject the shared settings

The CLI sends `temperature` to every provider and `max_tokens` to OpenAI and xAI.

- **Anthropic:** current models return HTTP 400 when `temperature` is 0. Only the 4.6 generation and older accept it. The latest Python SDK no longer has the parameter.
- **OpenAI:** the SDK marks `max_tokens` as deprecated in favor of `max_completion_tokens`, and as incompatible with o-series models.
- **Reasoning tokens:** they count toward the 2,048-token limit on some models, so a reply can be cut off before its JSON and scored as a parse failure.

**Fix:** omit `temperature` for models that reject it, and record the settings actually sent. Use `max_completion_tokens` for OpenAI. Check the stop reason, so that a cut-off reply is reported as such. Confirm each chosen model with the 12-call pilot. The paper must then say "temperature 0 where supported".

### S4 (minor): notes for the paper

- `easy`, `medium`, and `hard` overlap in feasible share (medians 2.80%, 1.73%, and 1.22%). They differ mainly in the number and type of constraints, and the paper describes them that way.
- Domains are uneven: 8 budget, 7 GPU, 5 staffing, and 4 storage tasks. Do not compare domains.

## Requests for W3-03

- Record the arm as `protocol_arm` and group by it. All modes currently share one `model_name`.
- Follow `SPEC.md` v0.3.2, Sections 3.3 and 3.4, for `--full-info`, `runs.jsonl`, and `--rescore`.
- Add `difficulty` to the reports, so results by tier need no join with the task files.
