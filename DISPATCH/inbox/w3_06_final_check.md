# W3-06 Final Check

**Checked:** `main` at `57944d3`, against `SPEC.md` v0.3.2. **Method:** independent recount of every task, constraint-blind policies, request payloads built for 23 model names, and simulated live runs through a fake transport. No live API was called.

## Verdict

**Not a clean green light for every provider.**

| Stage | Verdict |
| :--- | :--- |
| 12-call pilot, models without default reasoning (GPT-4.1, GPT-4o, Claude Opus 4.7 or 4.8) | **Go** |
| 12-call pilot, current Claude models (5 and later) | **Hold:** P1. Requests would fail with HTTP 400 |
| 12-call pilot, GPT-5 family | **Hold:** P1. Requests would probably fail |
| 12-call pilot, o-series, Gemini, Grok | **Go with care:** replies may be cut off (P2) |
| Full data collection | **Hold:** P1 to P5 |

"Go" means the request matches the published parameters. Only the pilot can confirm it.

## What Passed

| Check | Result |
| :--- | :--- |
| All roles receive their target | Fails on 24 of 24 tasks, as intended |
| Feasible counts | All 24 match an independent count |
| References | All 24 are optimal over whole units, each with exactly one optimum, so RBD has no tie problem |
| Clause wording | The 13 maximums and the `budget_hard_13` exception are fixed. No mismatch found in the suite |
| Visibility | Full-information and single prompts show every constraint, exception, and target. Isolated prompts leak nothing |
| Arm labels | Correct in all three arms, and used for grouping |
| `--rescore` | All six report files are byte-identical for each arm. No calls are made and the archive is unchanged |
| Secrets | The API key does not appear in the archive |

## Findings

### P1 (blocks some pilots): temperature is still sent to models that reject it

The Anthropic rule only recognizes 4.7 to 4.x names. Claude 5 and later, including Opus 5.6, Sonnet 5.6, Haiku 5.5, and Fable 5.2, still get `temperature: 0.0`, which they reject. The OpenAI rule only recognizes o-series names, so the GPT-5 family gets it too. Developer reports say those models reject it unless reasoning is off; I could not confirm this in the official documentation. The CLI has no way to turn temperature off.

**Fix:** send temperature only to models on a short list known to accept it, and add a `--no-temperature` flag.

### P2 (blocks full collection): cut-off replies look like format failures

The 2,048-token limit includes reasoning tokens for Claude and Gemini, and for OpenAI reasoning models. A model that reasons by default can use up the limit before writing its JSON. The run is then scored as invalid, and the archive does not record why. A Gemini reply with no content at all is logged as a provider error.

**Fix:** store the stop reason for each reply, treat an empty Gemini reply like an empty Claude reply, and raise the limit for all models. Choose the limit from pilot token counts.

### P3 (blocks full collection): starting a run erases the previous archive

A run empties any `runs.jsonl` in its `--reports-dir` before its first call. I reran a finished batch in the same folder without an API key: the archive shrank from 26,448 to 807 bytes, and every transcript was lost.

**Fix:** stop with an error if the archive is not empty. Until then, use a new folder for every run.

### P4 (blocks full collection): the archive cannot show how a run was made

It lacks the settings sent, the prices and their date, and task file hashes. I lowered the capacity by 1 in a copy of two tasks and rescored: compliant runs fell from 4 of 6 to 2 of 6 with no warning.

**Fix:** record these fields and refuse to rescore when a task hash differs.

### P5 (blocks full collection): targets exceed capacity by only one unit

Every suite task now has targets that sum to exactly capacity + 1. Policies that never read a constraint still do well:

| Policy | Feasible | By tier (easy, medium, hard, near_deadlock) |
| :--- | :--- | :--- |
| Targets as given | 0 of 24 | 0, 0, 0, 0 |
| Take the extra unit from the first role | 20 of 24 | 6, 6, 6, 2 |
| Take it from the second role | 19 of 24 | 6, 6, 6, 1 |
| Take it from the third role | 20 of 24 | 6, 6, 6, 2 |
| Scale all targets to fit | 20 of 24 | 6, 6, 6, 2 |

Their welfare gap is at most 0.5. The new test covers only the first row, so it passes.

**Fix:** set targets to about 115% to 135% of capacity, skewed so that these policies break a constraint. A search found such targets for all 18 tasks above `easy`, each with a single optimum. In `near_deadlock`, some targets must exceed the role's own maximum. Values are in the task's role order:

| Task | Targets | Task | Targets |
| :--- | :--- | :--- | :--- |
| `budget_medium_07` | 39, 37, 59 | `staff_hard_15` | 77, 27, 18 |
| `budget_medium_11` | 46, 88, 29 | `storage_hard_16` | 118, 48, 24 |
| `gpu_medium_08` | 65, 92, 23 | `budget_deadlock_19` | 47, 30, 31 |
| `gpu_medium_12` | 123, 46, 28 | `budget_deadlock_23` | 36, 28, 31 |
| `staff_medium_09` | 61, 43, 25 | `gpu_deadlock_20` | 44, 37, 26 |
| `storage_medium_10` | 132, 50, 37 | `staff_deadlock_21` | 41, 28, 19 |
| `budget_hard_13` | 38, 36, 61 | `staff_deadlock_24` | 32, 28, 24 |
| `budget_hard_17` | 79, 34, 19 | `storage_deadlock_22` | 44, 42, 39 |
| `gpu_hard_14` | 86, 43, 19 | `gpu_hard_18` | 90, 39, 24 |

These are examples, not a requirement. Rebuild the references afterwards, and test every policy in the table above on all three upper tiers. Table 2 will not change, because it does not depend on targets.

### Minor

- If a run stops during voting, votes already paid for are lost from the archive.
- Isolated and full-information runs share the same `run_id`, so merged archives have duplicates.
- Provider error messages are dropped. Only "HTTP Error 400" is kept, which makes a failed pilot hard to diagnose.
- xAI marks `max_tokens` as deprecated in favor of `max_completion_tokens`.
- Reports still omit `difficulty`.
