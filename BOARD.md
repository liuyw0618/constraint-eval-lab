# Project Task Board — Week 1 (2026-12-23 to 2026-12-30)

Single civilian Python codebase driving four parallel tracks:
- **Track 1**: Local BYOK CLI deterministic evaluation harness (static HTML report optional later; no SaaS).
- **Track 3**: Spring AI Agent Evaluation / AI Technical PM internship portfolio & interview prep.
- **Track 4**: Technical teardown posts (starting from zero-cost 4-model manual web tests) + ANAC/SCML 2027 lightweight notes *(all deadlines/rules must be verified against official pages)*.
- **Track 5**: Standalone civilian Paper 13 (6–8 pages, targeting EXTRAAMAS 2027 or arXiv preprint first).

**Owner Tags**: `AG` (Antigravity) | `Grok` (Grok Build / SuperGrok — primary Wave 2 engineering & red-team) | `Claude` (Claude Code / Science / Design — primary Wave 2 paper, review & portfolio) | `Codex` (standby / surgical patches) | `ChatGPT` (Deep Research) | `Human`

---

## Done (Wave 1 Complete & Merged to `main`)

| ID | Track | Task | Owner | Definition of Done (DoD) |
| :--- | :--- | :--- | :--- | :--- |
| W1-01 | All | Control plane (`BOARD.md`, `SPEC.md` v0.1, `DISPATCH/wave1_briefs.md`) | `AG` | All files 100% English, civilian-only, schema & 5 metrics frozen |
| W1-02 | Track 1 | Repo scaffold, `pyproject.toml`, `.env.example`, `.gitignore` | `AG` | Clean Python CLI layout, `local_zh/` and `.env` gitignored |
| W1-03 | Track 1 | 3 seeded civilian tasks + deterministic `checker/` + `mock_runner` + `llm_adapter` + CLI + `pytest` | `AG` | `pytest` passes 100%; mock CLI exports MD/CSV/LaTeX to `reports/` |
| W1-04 | Track 4 | Zero-cost 4-model manual deadlock test sheet | `AG` | English sheet in `content/manual_4model_test_sheet.md` ready to copy |
| W1-05 | Track 1 | Core hardening: hardened NL numeric parser, multi-seed batch runner, 64 new `pytest` cases | `Codex` | Branch `feat/codex-core` merged (`72 passed`); CSV/MD/LaTeX batch exports verified |
| W1-07 | Track 5 | 2026 novelty scan on multi-agent negotiation, constraint-aware eval & explanation faithfulness | `ChatGPT` | English summary saved in `DISPATCH/inbox/lit_scan_wave1.md` with `[VERIFY_SOURCE]` tags |
| W1-08 | Track 1/4 | 3 adversarial tasks in `tasks/adversarial/` + community pain points + SCML 2027 checklist | `Grok` | Branch `feat/grok-adversarial` merged; all dates/rules tagged `[VERIFY_OFFICIAL_PAGE]` |
| W1-09 | Track 5 | Draft 6–8 page English workshop paper skeleton `paper13/outline.md` + `content/teardown_angles.md` | `Claude` | PR #1 (`docs/claude-paper13`) merged; 5 audit findings logged & SPEC 4.2/4.4 patched |
| W1-10 | Track 3 | Draft English portfolio case study framing in `portfolio/case_study_outline.md` | `Claude` | Merged via PR #1 |
| W1-06 | Track 4 | Run zero-cost manual deadlock test across 4 web models & log failure cases | `Human` | All 4 models logged (Gemini, Claude, ChatGPT, Grok); 4 distinct feasible splits & trajectory behaviors captured |
| W1-12 | Track 1/5 | Wave 1 PR integration, compliance gate verification, and `main` push | `AG` | All 3 branches merged cleanly; `pytest` green; zero CJK or prohibited terms |
| W2-01 | Track 1 | Handle revision phrasing (`"moved from 50 to 42 kUSD"`) + compliant-only welfare gap reporting | `Grok` | Merged via `feat/grok-wave2-runner` (`4c6808b`); unit tests green |
| W2-02 | Track 1 | Multi-turn private-constraint negotiation runner + trajectory drift metrics + live BYOK HTTP dispatch (`--dry-run` / `--max-calls`) | `Grok` | Merged via `feat/grok-wave2-runner` (`4c6808b`); `87 passed` |
| W2-05a | Track 1/3 | Self-contained static HTML evaluation report generator (`checker/html_reporter.py`) | `Grok` | Merged via `feat/grok-static-html` (`607f072`); `92 passed`; zero external CDN links |
| W2-06 | Track 1 | Fix negotiation runner issues found in review (model-authored explanation, explicit `parse_failed`, intermediate-violation alignment, live token cost) | `Grok` | Merged via `feat/grok-w2-06-fixes` (`163dc62`); `103 passed` |
| W2-04a | Track 3/5 | Draft `paper13/sections/03_methodology_and_metrics.md` + HTML demo walkthrough in `portfolio/case_study_outline.md` | `Claude` | Merged via PR #3 (`docs/claude-paper13-method`) |
| W2-08 | Track 1/3 | Label scripted mock vs. live runs on static HTML report & display failed constraint IDs per failed row | `Grok` | Merged via `feat/grok-html-polish` (`f57ab0d`); `105 passed` |
| W2-04b | Track 5 | Draft `SPEC.md` v0.2 additions (trajectory metrics, syntactic-failure & cost-accounting rules) | `Claude` | Merged via `docs/claude-spec-v02` |
| W2-09 | Track 1 | Align `checker/`, `runners/`, and reporters strictly to `SPEC.md` v0.2 (6 discrepancies fixed) | `Grok` | Merged via `feat/grok-spec-v02-align` (`e4aa50f`); `111 passed` |
| W2-04c | Track 5 | Full one-pass code review of merged `W2-09` against `SPEC.md` v0.2 & `paper13/sections/03_methodology_and_metrics.md` | `Claude` | Merged via PR #4; checker verified 100% v0.2 compliant; 4 live-run blockers logged in `DISPATCH/inbox/w2_04_code_review.md` |
| W2-10 | Track 1 | Pre-live hardening from `DISPATCH/inbox/w2_04_code_review.md` (4 critical live-run bugs + acceptance & public-argument protocol upgrades) | `Grok` | Merged via `feat/grok-w2-10-prelive` (`1cd60b5`); `117 passed`; default negotiate CLI auto-estimates 36 calls |
| W2-11 | Track 5 | Re-verify W2-10 live-run fixes & protocol upgrades; sync `SPEC.md` v0.3 and `paper13/sections/03_methodology_and_metrics.md` | `Claude` | Merged via PR #5; 4 remaining pre-live defects + missing fields logged in `DISPATCH/inbox/w2_11_verification.md` |
| W2-12 | Track 1 | Final pre-live patch from `DISPATCH/inbox/w2_11_verification.md` (strict vote parser, sealed ballots, transport resilience + interrupted cost logging, nested-JSON explanation fix, `agreement_rate`/`agreed_compliant_rate`/`speaking_order`) | `Grok` | Merged via `feat/grok-w2-12-prelive-final` (`cf96716`); `137 passed` |
| W3-01 | Track 1/4/5 | Exact baseline solver (`checker/solver.py`), 24-task 4-tier civilian `tasks/suite_v1/`, upgraded HTML report (cross-model comparison + collapsible failure transcripts), and M6 cross-provider sampling parity | `Grok` | Merged via `feat/grok-wave3-benchmark-suite` (`8c77d5e`); `147 passed`; 24-task HTML report exported |
| W3-02 | Track 3/5 | Final W2-12 green-light verdict + `SPEC.md` v0.3.1 + compilable `paper13/main.tex` (arXiv 7p / LNCS 8.6p) + `references.bib` + `reproduce.md` + `portfolio/prd_and_interview_plan.md` | `Claude` | Merged via PR #6; 1 remaining paid-run blocker (`runs.jsonl` raw transcript archival) logged in `DISPATCH/inbox/w2_12_greenlight.md` |
| W3-03 | Track 1/4/5 | Archive raw `NegotiationRunOutput` transcripts (`runs.jsonl`) + `--rescore` + `final_allocation` wrapper & empty-text billing fixes + `--full-info` 3rd ablation arm + `anac_scml/agent_skeleton.py` | `Grok` | Merged via `feat/grok-w3-03-archive-and-arms` (`83ce234`) |
| W3-04 | Track 5 | `SPEC.md` v0.3.2 (3 arms + `runs.jsonl`/`--rescore`) + 8-page LNCS `paper13/main.tex` + `suite_v1` benchmark & SDK audit (`DISPATCH/inbox/w3_suite_v1_review.md`) | `Claude` | Merged via PR #7; caught target-feasibility trap, 13 "unless" wording mismatches, and Anthropic/OpenAI SDK parameter issues |
| W3-05 | Track 1/5 | Fix all 3 `DISPATCH/inbox/w3_suite_v1_review.md` blockers (0/24 trivial-target pass rate, 13 `"unless"` wording fixes + `budget_hard_13`, Anthropic/OpenAI SDK compatibility) | `Grok` | Merged via `feat/grok-w3-05-suite-fix` (`2104ab9`); `159 passed`; `reports/suite_v1_mock/` regenerated with `runs.jsonl` |
| W3-06 | Track 1/5 | Final 5-point verification of `W3-03` + `W3-05` + sync `paper13/reproduce.md`, `SPEC.md` v0.3.3 & 8-page LNCS `paper13/main.tex` | `Claude` | Merged via PR #8; all 24 baselines unique/optimal with 0 ties; 5 final pre-full-data fixes logged in `DISPATCH/inbox/w3_06_final_check.md` |
| W3-07 | Track 1/5 | Apply all 5 final fixes in `DISPATCH/inbox/w3_06_final_check.md` (0/18 blind-policy targets on non-easy tasks, Claude 5+/GPT-5 temperature guard, `8192` reasoning budget + `finish_reason`, no-clobber `runs.jsonl`, `task_sha256` & archive metadata) | `Grok` | Merged via `feat/grok-w3-07-final-hardening` (`bb6e6a2`); `164 passed` |
| W3-08 | Track 1/5 | Final go/no-go verification of `W3-07` + 429/5xx retry + `SPEC.md` v0.3.4 + clean 8-page LNCS `paper13/main.tex` | `Claude` | Merged via PR #9; **GREEN LIGHT for 12-call pilot on all 4 providers** (`--no-temperature --max-output-tokens 8192`); 1st live smoke test passed (`google/gemini-flash-lite-latest`, `$0.0033`) |
| W4-02 | Track 1 | Pre-full-collection resilience polish from `DISPATCH/inbox/w3_08_greenlight.md` (120s `--http-timeout`, HTTP 529/timeout/connection retries with unknown-cost integrity, per-round `response_model`, vote archival on interruption) | `Grok` | Merged via `feat/grok-w4-02-live-resilience` (`34d127c`); `171 passed` |
| W4-03 | Track 1 | Per-reply and run-level `input_tokens`/`output_tokens` archival (`--rescore` cost recomputation) + restrict bare `k` suffix to `kUSD`/`USD` tasks | `Grok` | Merged via `feat/grok-w4-03-token-archive` (`1633fdf`); `180 passed` |

## Doing

| ID | Track | Task | Owner | Definition of Done (DoD) |
| :--- | :--- | :--- | :--- | :--- |
| W4-01 | Track 1/4/5 | Run 12-call live pilot on `gemini-3.5-flash-lite` (`v1_budget_hard_13`) + 2nd provider pilot, then begin full 24-task multi-seed collection & draft Track 4 first real teardown post | `Human` / `AG` | Verified cross-model real HTML reports & transcripts in `local_zh/` |
| W4-04 | Track 5 | Sync `SPEC.md` and `paper13/reproduce.md` in one PR to document `W4-02` + `W4-03` (120s `--http-timeout`, 529/timeout retry, `response_model`, token archival) | `Claude` | Single clean PR passes compliance; docs match `main` 100% |

## Todo (Wave 2 Queue — Quota-Balanced: Grok + Claude Primary)

| ID | Track | Task | Owner | Definition of Done (DoD) |
| :--- | :--- | :--- | :--- | :--- |
| W2-07 | Track 4/5 | Save full transcripts and model versions for the 4-model pilot before publishing the teardown post or citing the pilot | `Human` | Transcripts stored in `local_zh/`, versions logged in `content/manual_4model_test_sheet.md` |
| W2-03 | Track 5 | Verify primary PDFs for `lit_scan_wave1.md` & integrate verified citations into `paper13/` | `Human` / `Claude` | Remove `[VERIFY_SOURCE]` only after primary-source confirmation |
