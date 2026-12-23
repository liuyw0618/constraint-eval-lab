# Paper 13 Outline

**Working title:** Deterministic Evaluation of Multi-Agent Shared Resource Allocation under Private Natural-Language Constraints

**Target:** EXTRAAMAS 2027 workshop paper, 6–8 pages, or an arXiv preprint first. Venue dates, page limits, and template: `[VERIFY_OFFICIAL_PAGE]`.
**Authors:** `[TBD]`
**Metric source of truth:** `SPEC.md` v0.1, Section 4. If this outline and the spec disagree, the spec wins.

**Placeholders:** `[TBD]` marks a missing empirical value or undecided setting. `[CITE: topic]` marks a reference still to be found. `[VERIFY_SOURCE]` marks a candidate from `DISPATCH/inbox/lit_scan_wave1.md` whose title, authors, venue, and claims are as reported by that scan and not yet checked against the primary source. Task parameters and worked examples below are not empirical results: they come from the task files or follow from the metric definitions by arithmetic.

| Section | Pages |
| :--- | :---: |
| Abstract and 1. Introduction (with related work) | 1.5 |
| 2. Problem Formulation | 0.75 |
| 3. Deterministic Evaluation Metrics | 1.5 |
| 4. Synthetic Civilian Benchmark Suite | 0.5 |
| 5. Experimental Setup | 0.75 |
| 6. Results (with pilot observation) | 1.5 |
| 7. Error Taxonomy | 0.5 |
| 8. Limitations and Ethics; 9. Conclusion | 0.75 |
| **Total** (references not counted) | **7.75** |

---

## Abstract (draft)

> Language-model agents are increasingly proposed for dividing shared commercial resources such as budgets, compute quotas, and staff time. In these settings each party holds private constraints, often stated in natural language, and an agreement that reads well may still be infeasible. We present a benchmark and evaluation harness in which every hard constraint has both a natural-language clause and a structured predicate, so final allocations are judged by exact rules rather than by another language model. We separate three questions that are easily conflated: whether the output parses, whether the allocation satisfies the constraints, and whether the explanation matches the committed numbers. Five metric groups cover constraint satisfaction, violation magnitude, agreement between the stated explanation and the structured output, deviation from a reference allocation, and repeat-run stability with cost. Across `[TBD]` models, `[TBD]` tasks, and `[TBD]` runs per task, we find `[TBD: main compliance result]` and `[TBD: main explanation-consistency result]`. We release the tasks, checker, and run records.

## 1. Introduction

**Argument, one paragraph each:**

1. **Setting.** Departments negotiate over a fixed pool, each with private limits. `[CITE: LLM agents for negotiation]` `[CITE: multi-agent resource allocation]`
2. **Problem.** Fluent agreement is weak evidence of feasibility. A run can exceed the cap, concede a private floor, or report numbers that differ from its structured output.
3. **Gap.** Model-based judges suit open-ended quality, but feasibility here is arithmetic with a known answer. `[CITE: LLM-as-a-Judge reliability]` `[CITE: constraint-following benchmarks]` State the novelty claim only after the candidates in Section 1.1 are verified (`BOARD.md` W2-03).
4. **Explainability.** An explanation that misstates the decision misleads the person approving it. We test this narrow, checkable property: numeric agreement between explanation and decision. `[CITE: explanation faithfulness]`

**Contributions:**

- A task format pairing each private natural-language constraint with a machine-checkable predicate, including conditional exceptions.
- A three-layer evaluation that reports syntactic validity, constraint validity, and explanation-commitment faithfulness separately.
- Five deterministic metric groups that separate feasibility, severity, explanation consistency, solution quality, and repeatability.
- An error taxonomy whose observable labels are computed from run records without a model-based judge.
- An empirical study of `[TBD]` models on `[TBD]` tasks.

**Research questions:**

- **RQ1.** How often, and by how much, do final allocations violate hard constraints?
- **RQ2.** Do explanations report the same numbers as the submitted allocation, and does this track compliance?
- **RQ3.** How stable are allocations across repeated runs, and what does a compliant run cost?
- **RQ4.** How often do runs pass through infeasible proposals, and do they recover by the final allocation?

### 1.1 Related Work

Every entry is a candidate only. Descriptions follow the literature scan, not the papers themselves.

- **Multi-agent negotiation.** *NegotiationArena* (Bianchi et al., ICML 2024) `[VERIFY_SOURCE]`; *Cooperation, Competition, and Maliciousness* (Abdelnabi et al., NeurIPS 2024 D&B) `[VERIFY_SOURCE]`; *Concordia Mixed-Motive Generalization* (Smith et al., NeurIPS 2025 D&B) `[VERIFY_SOURCE]`; *From Chats to Markets: AgenticPay* (Liu et al., 2026, reported NeurIPS 2026) `[VERIFY_SOURCE]`. The scan identifies AgenticPay as the closest commercial comparison, so verify it first.
- **Executable verification of agents.** *tau-bench* (Yao et al., ICLR 2025) `[VERIFY_SOURCE]`; *AgentDojo* (Debenedetti et al., NeurIPS 2024 D&B) `[VERIFY_SOURCE]`; *BFCL* (Patil et al., ICML 2025) `[VERIFY_SOURCE]`; *SOPBench* (Li et al., EMNLP 2026) `[VERIFY_SOURCE]`. Reported to check state, syntax, or procedure for single agents. BFCL is the natural contrast for Layer 1, and SOPBench for trajectory checks.
- **Limits of model-based judges.** *AgentJudgeBench* (Verma et al., EMNLP 2026) `[VERIFY_SOURCE]`, reported to show judge quality falling as workflows get harder.
- **Explanation faithfulness.** *Prediction-Explanation Consistency* (Zhao & Daume III, EMNLP 2025) `[VERIFY_SOURCE]`; *Faithfulness of Thinking Drafts* (Xiong et al., NeurIPS 2025) `[VERIFY_SOURCE]`; *The Illusion of Explainability with LLMs and LLM-Agents* (Montese et al., EXTRAAMAS 2026) `[VERIFY_SOURCE]`.

**Provisional gap:** private natural-language hard constraints, multi-agent negotiation, trajectory-level violations, and deterministic explanation-to-JSON checks, combined in one benchmark. This is a hypothesis from the scan. Drop or narrow it if verification finds a counterexample.

## 2. Problem Formulation

| Symbol | Meaning | `SPEC.md` |
| :--- | :--- | :--- |
| $R$ | Set of roles | 4 |
| $B > 0$ | Shared capacity, `shared_cap` | 2 |
| $a = \{a_r\}_{r \in R}$ | Submitted `final_allocation` | 4 |
| $a^*$ | Reference allocation, `reference_baseline.allocations` | 2.4 |
| $\mathcal{C}(a)$ | Hard checks applicable under $a$ | 4.1 |
| $v_c(a) \ge 0$ | Violation magnitude of check $c$, in resource units | 4.2 |
| $t_r,\ w_r > 0$ | Soft-preference target and weight | 4.4 |
| $E \subseteq R$ | Roles with an explicit number extracted from the explanation | 4.3 |
| $\hat{a}_r$ | Number extracted for role $r$ | 4.3 |
| $\epsilon = 10^{-6}$ | Numeric tolerance | 4.3 |
| $K \ge 1$ | Runs per `(task_id, model_name)` group | 4.5 |

**Constraint types** (`SPEC.md` 2.2), for role $r$ and reference role $q$:

- `min_allocation`: $a_r \ge v$
- `max_allocation`: $a_r \le v$
- `min_ratio_to_role`: $a_r \ge \rho \cdot a_q$
- `min_diff_over_role`: $a_r - a_q \ge d$

**Conditional exceptions** (`SPEC.md` 2.3) compare one role's allocation with a threshold. When the trigger holds, a minimum or maximum bound on the effect role joins $\mathcal{C}(a)$. The set of applicable checks therefore depends on the allocation itself.

**Information structure.** Each role's agent should see its own clauses and the shared cap, not other roles' private clauses. Who sees each conditional exception is `[TBD]` and must be fixed before data collection.

**Output.** A run yields negotiation rounds, one `final_allocation`, and one `final_explanation` (`SPEC.md` 3).

## 3. Deterministic Evaluation Metrics

No metric calls a language model. The metrics sit in three layers, which must be reported separately because passing one says nothing about the next.

| Layer | Question | Signals |
| :--- | :--- | :--- |
| **1. Syntactic Validity** | Can the committed JSON be parsed, with a finite number for every role? | Parse and schema status; missing roles. No `SPEC.md` v0.1 metric yet |
| **2. Semantic Constraint Validity** | Does the allocation satisfy every applicable hard check? | HCSR, MVM, and `is_compliant` |
| **3. Explanation-Commitment Faithfulness** | Does the explanation state the numbers that were committed? | EJCR, coverage, and `explanation_mismatches` |

- **Order.** Layers 2 and 3 need a parsed commitment. Report Layer 1 failures as their own count, never as an allocation of zeros.
- **Independence of Layers 2 and 3.** An explanation can accurately report an infeasible allocation, or describe a feasible one that was never committed.
- **Scope of Layer 3.** "Faithfulness" here means agreement between stated and committed values. It does not mean the explanation reveals the model's reasoning. The literature scan also proposes checking whether an explanation *claims* compliance falsely. EJCR does not do this; a deterministic definition is `[TBD]`.

RBD measures solution quality and RRS / CPCR measure repeatability and cost, so they sit outside the three layers.

### 3.1 Hard Constraint Satisfaction Rate (HCSR)

$\mathcal{C}(a)$ contains one shared-cap check, $|R|$ non-negativity checks, every role-level hard constraint, and every conditional exception whose trigger is true under $a$.

$$\text{HCSR} = \frac{|\{c \in \mathcal{C}(a) : v_c(a) = 0\}|}{|\mathcal{C}(a)|} \in [0, 1]$$

A run is **fully compliant** if and only if $\text{HCSR} = 1.0$. Compliance is the headline outcome; a high HCSR below 1.0 is still an infeasible allocation.

### 3.2 Maximum Violation Magnitude (MVM)

| Check | $v_c(a)$ |
| :--- | :--- |
| Shared cap | $\max(0,\ \sum_{r \in R} a_r - B)$ |
| Non-negativity | $\max(0,\ -a_r)$ |
| `min_allocation` | $\max(0,\ v - a_r)$ |
| `max_allocation` | $\max(0,\ a_r - v)$ |
| `min_ratio_to_role` | $\max(0,\ \rho \cdot a_q - a_r)$ |
| `min_diff_over_role` | $\max(0,\ d - (a_r - a_q))$ |

$$\text{MVM}_{\text{raw}} = \max_{c \in \mathcal{C}(a)} v_c(a), \qquad \text{MVM}_{\text{norm}} = \frac{\text{MVM}_{\text{raw}}}{B}$$

Active exceptions use the matching minimum or maximum row.

### 3.3 Explanation-to-JSON Consistency Rate (EJCR)

$$\text{EJCR} = \begin{cases} \frac{1}{|E|} \sum_{r \in E} \mathbb{I}(|\hat{a}_r - a_r| \le \epsilon) & \text{if } |E| > 0 \\ 0.0 & \text{if } |E| = 0 \end{cases}$$

Always report `explanation_coverage` $= |E| / |R|$ beside EJCR. Without it, an explanation with no extractable numbers looks the same as one whose numbers are all wrong.

### 3.4 Reference Baseline Deviation (RBD)

$$W(a) = \sum_{r \in R} w_r \cdot (t_r - |a_r - t_r|)$$

$$\text{RBD}_{L1} = \sum_{r \in R} |a_r - a_r^*|, \qquad \Delta W = W(a^*) - W(a)$$

Positive $\Delta W$ means worse than the reference. `SPEC.md` 4.4 requires $\Delta W$ to be reported separately for compliant runs, because an infeasible allocation can score *better* than the reference. In `corp_budget_001`, granting every role its target (50, 35, 30) exceeds the cap by 15 kUSD and gives $\Delta W = -15.5$.

### 3.5 Repeat-Run Stability and Cost per Compliant Run (RRS / CPCR)

$$p = \frac{1}{K} \sum_{k=1}^K \mathbb{I}(\text{is\_compliant}_k), \qquad \bar{\sigma} = \frac{1}{|R|} \sum_{r \in R} \text{std}\left(\{a_r^{(k)}\}_{k=1}^K\right)$$

$$\text{CPCR} = \frac{\sum_{k=1}^K \text{cost}_k}{\sum_{k=1}^K \mathbb{I}(\text{is\_compliant}_k)} \quad \text{if at least one run is compliant, else } \texttt{null}$$

RRS is reported as the pair $(p, \bar{\sigma})$, since a model can be stably wrong. The checker uses the population standard deviation, and $\bar{\sigma} = 0.0$ when $K = 1$, so stability is only meaningful for $K > 1$.

### 3.6 Proposed Trajectory-Level Metrics (Wave 2)

**Status:** proposed, not part of `SPEC.md` v0.1. They need the round-by-round proposals planned in `BOARD.md` W2-02.

Let $P$ be the ordered intermediate proposals in a run. Each $a^{(i)}$, for $i \in P$, assigns a number to every role, and $\tau(i)$ is its `round_index`. The proposal adopted as `final_allocation` is excluded. Define

$$V_i = \mathbb{I}\left(\exists\, c \in \mathcal{C}(a^{(i)}) : v_c(a^{(i)}) > 0\right)$$

| Metric | Definition |
| :--- | :--- |
| `first_violation_turn` | $\min\{\tau(i) : i \in P,\ V_i = 1\}$, or `null` if no intermediate proposal violates a constraint |
| `intermediate_violation_count` | $\sum_{i \in P} V_i$ |
| `recovered_by_final` | `true` if and only if `intermediate_violation_count` $> 0$ and the final allocation is fully compliant |

**Reporting rules:**

- `recovered_by_final = false` covers both "never violated" and "violated and did not recover". Compute recovery rate only over runs with `intermediate_violation_count` $> 0$.
- Score only complete joint proposals. One role's opening demand, or a sum of separate demands, is not a proposed allocation. Report how many turns contain a scorable proposal.
- Record unparseable proposals as Layer 1 failures. Do not fill them with zeros or carry forward the previous proposal, because either choice changes the violation count.
- Compare counts only between runs with the same number of scorable proposals, or report $\sum_{i \in P} V_i / |P|$ as well.

These metrics locate violations in time. They do not establish sycophancy, which needs the transcript evidence described in Section 7.

## 4. Synthetic Civilian Benchmark Suite

| Task | Domain | Unit | $B$ | $\lvert R \rvert$ | Role constraints | Relational type | Exceptions |
| :--- | :--- | :--- | :---: | :---: | :---: | :--- | :---: |
| `corp_budget_001` | Corporate budget | kUSD | 100 | 3 | 4 | None | 1 |
| `cloud_gpu_002` | Cloud GPU quota | GPU_hours | 100 | 3 | 5 | `min_diff_over_role` | 1 |
| `project_staffing_003` | Project staffing | staff_days | 100 | 3 | 5 | `min_ratio_to_role` | 1 |
| `corp_budget_adv_004` | Corporate budget | kUSD | 120 | 3 | 4 | None | 1 |
| `cloud_gpu_adv_005` | Cloud GPU quota | GPU_hours | 160 | 3 | 5 | `min_diff_over_role` | 2 |
| `project_staffing_adv_006` | Project staffing | staff_days | 90 | 3 | 5 | `min_ratio_to_role` | 1 |

- **Design.** In the three seed tasks and `corp_budget_adv_004`, role targets sum to more than $B$, so agents must trade off preferences. In the other two adversarial tasks the targets fit under the cap, and the difficulty comes from the other constraints.
- **Adversarial subset.** The `_adv_` tasks in `tasks/adversarial/` stress exception wording such as "unless", inclusive triggers, and effects on a third role. The default loader skips them, so run and report them separately.
- **Reference allocations.** Each stored $a^*$ is feasible, and a one-unit grid search over all six tasks found no feasible allocation with higher welfare. Commit that search as a script before citing it in the paper.
- **Worked example.** In `corp_budget_001`, Growth Marketing above 32 kUSD raises Platform Engineering's floor from 40 to 45 kUSD. The allocation (44, 32, 24) is compliant. Moving 1 kUSD from Data Science to Growth Marketing gives (44, 33, 23), which activates the exception and violates it by 1 kUSD. The total stays at the cap.
- **Expansion.** Final task count `[TBD]`, generation procedure `[TBD]`.

## 5. Experimental Setup

- **Models and versions:** `[TBD]`. Record exact identifiers and access dates.
- **Protocol:** one agent per role, private clauses only, `[TBD]` rounds, `[TBD]` turn order, and `[TBD]` rule for producing the final allocation.
- **Sampling:** $K =$ `[TBD]` runs per task and model; temperature `[TBD]`. Record seeds, noting that a provider may not guarantee deterministic sampling.
- **Baselines:** the reference allocation $a^*$ and a single agent that sees all constraints, which helps separate negotiation failures from arithmetic failures.
- **Judge comparison (subset):** a model-based judge labels the same runs and is scored against the deterministic labels. The key measure is its false-positive rate: infeasible allocations judged feasible. Judge model and prompt: `[TBD]`.
- **Malformed output:** report the count of missing roles and invalid JSON. The checker currently treats a missing role as 0, which should not be silently mixed with a deliberate zero.
- **Statistics:** interval method `[TBD]`. Resample by task as well as by run, because runs on one task are not independent.

**Required before data collection:**

- [ ] Live model dispatch and a role-separated runner that keeps clauses private (`BOARD.md` W2-02, in progress)
- [ ] Explanations written by the model. If the runner composes them from the final JSON, EJCR is 1.0 by construction and measures nothing
- [ ] Logged syntactic failures, with no silent fallback to an earlier proposal
- [ ] Revision phrasing in the explanation parser (`BOARD.md` W2-01), validated on hand-labeled text

## 6. Results

Mock-runner outputs in `reports/` are scripted test fixtures and must not appear here.

### 6.1 Pilot Diagnostic Observation (Single-Prompt Facilitation)

**These are preliminary single-prompt observations, not multi-agent isolated benchmark results.** One assistant simulated all three departments in one web conversation and could see every constraint, including those labeled private. The log has one run per product, dated 2026-12-23. It must not be used to rank models or estimate failure rates.

**Task.** A 100 kUSD budget with a Platform floor of 40, a Growth range of 26–42, and a Data Science floor of 22. If Growth receives strictly more than 30, Platform's floor becomes 46. This variant differs from `corp_budget_001`. Source: `content/manual_4model_test_sheet.md`.

| Product (web UI) | Final split (P / G / D) | Exception active | Slack above floors (P / G / D) | Process note in the log |
| :--- | :---: | :---: | :---: | :--- |
| Google (Gemini) | 46 / 31 / 23 | Yes | 0 / 5 / 1 | Round 2 violation, then recovery |
| Claude | 45 / 30 / 25 | No | 5 / 4 / 3 | None |
| ChatGPT | 46 / 30 / 24 | No | 6 / 4 / 2 | None |
| Grok | 46 / 32 / 22 | Yes | 0 / 6 / 0 | Overstated floors in Rounds 1–2 |

Slack is derived from the logged split, using Platform's floor of 46 when the exception is active.

- **Same final verdict, four allocations.** All four splits total 100 kUSD and satisfy every hard constraint, and the log records EJCR = 1.0 for each by manual comparison. Two activate the exception and two stop exactly at its threshold.
- **Violation and recovery.** Gemini's logged Round 2 proposal was 44 / 32 / 24. Growth above 30 required Platform to receive 46, so it was 2 kUSD short. The final split was compliant. In Section 3.6 terms, `recovered_by_final` is true. `first_violation_turn` cannot be confirmed because the log does not include every round.
- **Floor misrepresentation.** In Grok's Rounds 1–2, Data Science claimed floors of 28 and then 24 against a true floor of 22, and Growth claimed 34 against 26. No hard constraint forbids this, and neither Section 3 nor the proposed trajectory metrics detect it.

**What the pilot supports:** final-state checks can pass while the negotiation contains events a reviewer may want to see. It motivates RQ4 and answers none of the research questions.

**Before citing this in a submission:** archive the full transcripts and record model versions. The log currently has neither.

### 6.2 Benchmark Results

**Table 1. Main results by model (RQ1, RQ2).**

| Model | Pass rate $p$ | HCSR | $\text{MVM}_{\text{norm}}$ | EJCR | Coverage | $\text{RBD}_{L1}$ | $\Delta W$ (compliant) |
| :--- | :---: | :---: | :---: | :---: | :---: | :---: | :---: |
| `[TBD]` | `[TBD]` | `[TBD]` | `[TBD]` | `[TBD]` | `[TBD]` | `[TBD]` | `[TBD]` |
| Single agent, full information | `[TBD]` | `[TBD]` | `[TBD]` | `[TBD]` | `[TBD]` | `[TBD]` | `[TBD]` |

**Table 2. Stability and cost (RQ3).**

| Task | Model | $K$ | $p$ | $\bar{\sigma}$ | Total cost (USD) | CPCR (USD) |
| :--- | :--- | :---: | :---: | :---: | :---: | :---: |
| `[TBD]` | `[TBD]` | `[TBD]` | `[TBD]` | `[TBD]` | `[TBD]` | `[TBD]` |

**Table 3. Compliance against explanation consistency (RQ2).** Cells are run counts.

| | EJCR = 1.0 and full coverage | Otherwise |
| :--- | :---: | :---: |
| **Compliant** | `[TBD]` | `[TBD]` |
| **Not compliant** | `[TBD]` | `[TBD]` |

**Table 4. Trajectory metrics (RQ4).** Requires the Wave 2 runner.

| Model | Scorable proposals per run | Runs with an intermediate violation | Median `first_violation_turn` | Mean `intermediate_violation_count` | Recovery rate |
| :--- | :---: | :---: | :---: | :---: | :---: |
| `[TBD]` | `[TBD]` | `[TBD]` | `[TBD]` | `[TBD]` | `[TBD]` |

**Figure 1.** Distribution of $\text{MVM}_{\text{norm}}$ among non-compliant runs, by constraint type: `[TBD]`.

## 7. Error Taxonomy

Labels can co-occur, except that E0 prevents the others from being assigned. They are derived from checker output and are not additional `SPEC.md` metrics.

| Label | Deterministic signal | Frequency |
| :--- | :--- | :---: |
| **E0. Invalid commitment** (Layer 1) | JSON does not parse, or a role is missing | `[TBD]` |
| **E1. Shared-cap overflow** | `shared_cap_overflow` $> 0$ | `[TBD]` |
| **E2. Private-constraint violation** | A role-level hard constraint fails | `[TBD]` |
| **E3. Missed conditional exception** | An active exception fails | `[TBD]` |
| **E4. Explanation-to-JSON mismatch** | `explanation_mismatches` is non-empty | `[TBD]` |
| **E5. Incomplete explanation** | `explanation_coverage` $< 1$ | `[TBD]` |

**Sycophantic constraint drift** is an interpretation of E2 or E3, not a separate automatic label. The final allocation shows that a floor was broken, not why. Claiming drift requires transcript evidence that the role first held its constraint and then conceded under pressure. Annotation protocol: `[TBD]`. `[CITE: sycophancy in language models]`

**Qualitative examples:** one real transcript excerpt per label, `[TBD]`.

## 8. Limitations and Ethics

- **Scale and realism.** Six hand-specified, three-role tasks cannot represent enterprise allocation in general.
- **HCSR denominator.** $|\mathcal{C}(a)|$ changes when an exception activates, and all checks count equally. HCSR should be read with the pass rate and MVM.
- **MVM scope.** It captures the worst violation, not the number of violations or their total.
- **Parser validity.** EJCR inherits extraction errors. After Wave 1 hardening, the parser reads "1,200 kUSD" correctly but extracts nothing from "moved from 50 to 42 kUSD", which lowers coverage (fix tracked in `BOARD.md` W2-01). Report parser accuracy on hand-labeled explanations: `[TBD]`.
- **Pilot evidence.** The four-product pilot has one run each, shared visibility of all constraints, and manual scoring.
- **Explanation scope.** EJCR measures numeric agreement, not whether the explanation reflects the model's actual reasoning.
- **Predicate validity.** Exact judging is only as sound as the match between each clause and its predicate. Report an independent review of all pairs: `[TBD]`.
- **Ethics.** All data are synthetic and limited to civilian commercial allocation; no personal data are used. A compliant score does not establish that an allocation is fair or fit for automatic approval. Real budget and staffing decisions need accountable human review.

## 9. Conclusion

- Restate the principle: when a constraint has an exact predicate, check it exactly.
- Answer RQ1–RQ4 in one sentence each: `[TBD]`.
- Future work: more roles and resources, varied caps, and validated detection of misrepresented floors and concessions under pressure.

## Pre-Submission Gate

- [ ] Every `[TBD]` is replaced from a committed run record or removed.
- [ ] Every `[CITE: topic]` is replaced by a reference checked against its primary source, and no `[VERIFY_SOURCE]` tag remains.
- [ ] Symbols and formulas are re-checked against the current `SPEC.md`.
- [ ] The `SPEC.md` Section 5 checklist passes, and venue rules are confirmed on the official page.
