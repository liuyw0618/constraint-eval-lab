# Wave 1 Dispatch Briefs

Copy and paste each brief directly to its target agent or research tool. All outputs entering this repository must be in English and strictly civilian commercial domain.

---

## Brief A — ChatGPT Deep Research (2026 Literature & Novelty Boundary Check)

**Copy-paste prompt:**

> Conduct a focused literature novelty check (2024–2026, emphasizing 2025–2026 venues such as AAMAS, EXTRAAMAS, NeurIPS, ICML, ICLR, ACL, EMNLP, AAAI, IJCAI) on:
> 1. Multi-agent LLM negotiation and shared resource allocation under private natural-language constraints.
> 2. Deterministic/solver-based evaluation of hard constraint violations and multi-turn sycophancy/drift in LLM agents (contrasted with LLM-as-a-Judge).
> 3. Explanation-to-action or explanation-to-JSON faithfulness in multi-agent decision making.
>
> **Strict requirements:**
> - Cover civilian/commercial/general benchmark papers only.
> - Return a compact Markdown table with columns: `Title | Authors & Year | Venue | Core Metric/Judge Type | Gap vs. Our Benchmark`.
> - For any paper whose full text, exact metrics, or venue you cannot directly verify from primary sources, append `[VERIFY_SOURCE]` next to the title. Do NOT invent DOIs, arXiv IDs, or benchmark numbers.
> - Conclude with 3 sharp positioning bullets explaining how a 6–8 page workshop paper (targeting EXTRAAMAS 2027 or arXiv) can differentiate cleanly from existing work.

---

## Brief B — SuperGrok / Grok Build (Community Pain Points & Adversarial Exception Red-Teaming)

**Copy-paste prompt:**

> You are acting as the Adversarial Red-Team & Community Signal Analyst for `constraint-eval-lab` (a civilian multi-agent shared resource allocation benchmark with a deterministic Python checker).
>
> Deliver two concise sections in English:
> 1. **Community Pain Points (for short technical teardown posts)**: Summarize 5 concrete, recurring failure modes developers report when deploying LLM agents on budget/quota/resource allocation tasks (e.g., silent cap overflow, sycophantic concessions across turns, numeric mismatch between prose summary and structured JSON). Keep each bullet sharp and practical.
> 2. **Adversarial Natural-Language Exception Clauses**: Propose 3 tricky, strictly civilian conditional exception rules (for corporate budget, cloud GPU quota, or shared engineering staffing) designed to expose weaknesses in naive LLM negotiators and stress-test our deterministic checker (`SPEC.md` v0.1). For each rule, provide:
>    - Natural-language clause,
>    - Exact structured trigger & effect predicate,
>    - Why LLMs typically fail it (e.g., hidden trigger activation, sycophantic drift, or explanation-JSON mismatch).
>
> Stay strictly within civilian commercial scenarios. Do not modify `checker/` core code yet; save proposals for `feat/grok-adversarial`.

---

## Brief C — Claude Code / Claude Science (Paper 13 Skeleton & Portfolio Framing)

**Copy-paste prompt:**

> Working on branch `docs/claude-paper13` in `constraint-eval-lab`, read `SPEC.md` (v0.1) and deliver two concise English documents:
>
> 1. `paper13/outline.md`: A 6–8 page workshop paper skeleton targeting EXTRAAMAS 2027 (or an initial arXiv preprint) titled around deterministic evaluation of multi-agent shared resource allocation under private natural-language constraints.
>    - Include section-by-section structure (Abstract, Introduction, Problem Formulation, Deterministic Evaluation Metrics, Synthetic Civilian Benchmark Suite, Experimental Setup, Results Tables `[TBD]`, Error Taxonomy, Limitations & Ethics, Conclusion).
>    - Align every symbol and metric definition strictly with `SPEC.md` v0.1 (HCSR, MVM, EJCR, RBD, RRS/CPCR).
>    - Leave all empirical numbers as `[TBD]`. Do NOT fabricate citations, author names, or experimental results. Use `[CITE: topic]` placeholders where literature references will be inserted after verification.
> 2. `content/teardown_angles.md`: 3 concise technical teardown angles derived from our deterministic failure taxonomy (cap overflow, sycophantic constraint drift, explanation-JSON numeric mismatch) suitable for engineering blog posts or short technical threads.
>
> Keep all content strictly in English and limited to civilian commercial resource allocation.

---

## Brief D — Codex (Wave 1 Engineering Hardening & Extension)

**Copy-paste prompt:**

> Working on branch `feat/codex-core` on top of the minimal runnable base in `constraint-eval-lab`:
> 1. Review `SPEC.md` v0.1, `checker/evaluator.py`, `runners/llm_adapter.py`, and `runners/cli.py`.
> 2. Harden the natural-language explanation numeric parser in `checker/evaluator.py` to handle edge cases (currencies, commas, percentages, ranges, multiple mentions per role, and conflicting claims for the same role).
> 3. Add a multi-seed batch evaluation mode to `runners/cli.py` that computes Repeat-Run Stability (RRS) and Cost per Compliant Run (CPCR) across $K$ seeds and exports clean CSV + LaTeX tables to `reports/`.
> 4. Add comprehensive `pytest` edge-case tests in `tests/` while keeping all existing tests and the compliance gate green.
>
> Strict boundaries: pure Python CLI + `pytest` + static reports only (no web server, DB, or frontend); never hardcode API keys; enforce `--dry-run` and `--max-calls`; keep all files 100% English and civilian-only.
