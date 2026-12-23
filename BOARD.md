# Project Task Board — Week 1 (2026-12-23 to 2026-12-30)

Single civilian Python codebase driving four parallel tracks:
- **Track 1**: Local BYOK CLI deterministic evaluation harness (static HTML report optional later; no SaaS).
- **Track 3**: Spring AI Agent Evaluation / AI Technical PM internship portfolio & interview prep.
- **Track 4**: Technical teardown posts (starting from zero-cost 4-model manual web tests) + ANAC/SCML 2027 lightweight notes *(all deadlines/rules must be verified against official pages)*.
- **Track 5**: Standalone civilian Paper 13 (6–8 pages, targeting EXTRAAMAS 2027 or arXiv preprint first).

**Owner Tags**: `AG` (Antigravity) | `Codex` | `Grok` (Grok Build / SuperGrok) | `Claude` (Claude Code / Science / Design) | `ChatGPT` (Deep Research) | `Human`

---

## Done

| ID | Track | Task | Owner | Definition of Done (DoD) |
| :--- | :--- | :--- | :--- | :--- |
| W1-01 | All | Control plane (`BOARD.md`, `SPEC.md` v0.1, `DISPATCH/wave1_briefs.md`) | `AG` | All files 100% English, civilian-only, schema & 5 metrics frozen |
| W1-02 | Track 1 | Repo scaffold, `pyproject.toml`, `.env.example`, `.gitignore` | `AG` | Clean Python CLI layout, `local_zh/` and `.env` gitignored |
| W1-03 | Track 1 | 3 seeded civilian tasks + deterministic `checker/` + `mock_runner` + `llm_adapter` + CLI + `pytest` | `AG` | `pytest` passes 100%; mock CLI exports MD/CSV/LaTeX to `reports/` |
| W1-04 | Track 4 | Zero-cost 4-model manual deadlock test sheet | `AG` | English sheet in `content/manual_4model_test_sheet.md` ready to copy |

## Doing

| ID | Track | Task | Owner | Definition of Done (DoD) |
| :--- | :--- | :--- | :--- | :--- |
| W1-05 | Track 1 | Core hardening: multi-seed batch runner, stricter NL number parser, edge-case `pytest` coverage | `Codex` | Branch `feat/codex-core` merged; all new unit & regression tests green |
| W1-06 | Track 4 | Run zero-cost manual deadlock test across 4 web models & log failure cases | `Human` | Comparison table filled with exact quotes, JSON outputs, and violation notes |

## Review

| ID | Track | Task | Owner | Definition of Done (DoD) |
| :--- | :--- | :--- | :--- | :--- |
| W1-07 | Track 5 | 2026 novelty scan on multi-agent negotiation, constraint-aware eval & explanation faithfulness | `ChatGPT` | Structured notes saved in `DISPATCH/inbox/`; unverified citations tagged `[VERIFY_SOURCE]` |

## Todo

| ID | Track | Task | Owner | Definition of Done (DoD) |
| :--- | :--- | :--- | :--- | :--- |
| W1-08 | Track 1/4 | Red-team adversarial tasks with subtle NL exception clauses + community pain-point hooks | `Grok` | Branch `feat/grok-adversarial` adds >=2 adversarial cases + `content/` hook notes |
| W1-09 | Track 5 | Draft 6–8 page English workshop paper skeleton `paper13/outline.md` (metrics `[TBD]`, zero fabricated citations) | `Claude` | Branch `docs/claude-paper13` reviewed; matches `SPEC.md` v0.1 metrics |
| W1-10 | Track 3 | Draft English portfolio case study framing in `portfolio/` | `Claude` | Concise README highlighting deterministic judge vs. LLM-as-a-Judge |
| W1-11 | Track 4 | Draft lightweight ANAC/SCML 2027 rules & participation checklist in `anac_scml/` | `Grok` | Notes created with explicit `[VERIFY_OFFICIAL_PAGE]` tags for dates/rules |
| W1-12 | Track 1/5 | Wave 1 PR integration, compliance gate verification, and Week 1 summary | `AG` | All PRs merged, `pytest` green, zero non-English or prohibited terms in repo |
