# W3-08 Go/No-Go Verification

**Checked:** `main` at `cac2490`. **Method:** request bodies built for 35 model names, a local HTTP server returning errors, simulated live runs, and an independent recount of all 24 tasks. I made no live API calls.

## Verdict

**Go for the 12-call pilot on all four providers, with current model names and two flags:** `--no-temperature --max-output-tokens 8192`. Hold full data collection until R1 and R2 are fixed and each pilot passes.

| Provider | Pilot | Conditions |
| :--- | :--- | :--- |
| Anthropic | **Go** | Claude 5 and later, Opus 4.7, and Opus 4.8 are handled correctly |
| OpenAI | **Go**, GPT-5.x still in service or GPT-6 | The token flag is required for GPT-6 (R3). Avoid GPT-4o, GPT-4.1, and the o-series (see below) |
| Google | **Go** | The project owner reports that a 12-call smoke test passed. Its output is not in the repository, so I have not reviewed it. Use an exact version instead of `gemini-flash-lite-latest` |
| xAI | **Go with care** | No request has been tried yet. `max_tokens` is deprecated, and I could not confirm the temperature rules |

### Check model names first

I could not open the providers' own pages from this environment. These dates come from search results, so confirm them on each provider's deprecation page: `[VERIFY_OFFICIAL_PAGE]`.

- **GPT-4o and GPT-4.1:** reported to shut down on January 14, 2027. Results from them could not be reproduced afterwards. My `W3-06` review listed them as "Go", which no longer holds for paper runs.
- **o3-mini, o4-mini, o3, `gpt-5`, and `gpt-5-mini`:** reported as already shut down.
- **Gemini 2.5 Pro and Flash:** reported as shut down on December 1, 2026, with requests sent to newer models.
- **`grok-4` and `grok-3-mini`:** reported as retired. Some sources say retired names are silently redirected to a newer model.

## W3-07 Checks

| Item | Result |
| :--- | :--- |
| Temperature left out for Claude 5 and later, GPT-5, o-series, and unknown Claude or OpenAI names | Pass. Unknown Gemini and Grok names still get 0 unless `--no-temperature` is set |
| `--no-temperature` | Pass for all 35 names |
| Stop reason stored for each reply | Pass |
| Empty Gemini reply | Pass: recorded as a parse failure, not a provider error. Its cost is blank |
| 8,192-token default for reasoning models | Partial: GPT-6 and unknown OpenAI or Claude names get 2,048 (R3) |
| Retry on 429, 500, 502, 503, 504 | Pass: up to 3 retries, after 2, 4, and 8 seconds |
| No overwriting without `--overwrite` | Pass: stopped before any call, and every file was unchanged |
| Settings, prices, price date, and task hash archived | Pass |
| Rescoring stops on a changed task | Pass. `--accept-task-mismatch` continues with a warning |
| Rescoring reproduces the reports | Pass: byte-identical for all three arms |
| Constraint-blind policies fail on the 18 upper-tier tasks | Pass for all policies you listed. See the note below |
| References | Pass: all 24 optimal, one optimum each |

**Note on blind policies.** Cutting the excess from one role, cutting it equally from all three, equal shares, and exact proportional scaling all score 0 of 18. Two variants outside the agreed list still succeed sometimes:

- Splitting the cut between two roles solves at most 4 of 18.
- Proportional scaling rounded to whole units solves 1 of 18, `v1_budget_deadlock_19`, where it gives exactly the reference allocation. This is the task used in the smoke test.

I recommend keeping the suite as it is and reporting these scores as a baseline in the paper. The `easy` tier is a control, since most blind policies solve it.

## Remaining Issues

None of these block the pilot.

| ID | Issue | Fix | Needed before |
| :--- | :--- | :--- | :--- |
| R1 | Requests time out after 60 seconds. Timeouts, dropped connections, and HTTP 529 (Anthropic overload) are not retried, so one slow reply ends a 12-call run. The provider may still bill it | Raise the timeout to 600 seconds and retry these cases | Full collection |
| R2 | The archive stores the model name requested, not the version that answered. Aliases and redirected names cannot be traced | Store `model` (OpenAI, xAI, Anthropic) or `modelVersion` (Google) for each reply | Full collection |
| R3 | GPT-6 is not recognized as a reasoning model | Use 8,192 for every model not known to be non-reasoning | Not needed if the flag is always set |
| R4 | If a run stops during voting, votes already paid for are lost | Include received votes in the partial transcript | Full collection, preferably |
| R5 | A Gemini reply with reasoning only has a blank cost, although the token counts are present | Treat a missing `candidatesTokenCount` as 0 when `thoughtsTokenCount` is present | Full collection, preferably |

## Pilot Pass Criteria

1. All 12 calls complete and `interrupted_runs.json` is empty.
2. There are no parse failures, and no stop reason shows a cut-off or refused reply.
3. The cost is not blank and agrees with the provider's dashboard.
4. Rescoring reproduces the scores.
5. A person has read the transcript.

An infeasible or rejected allocation is a valid result, not a failed pilot.
