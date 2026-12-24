# 3. Methodology and Deterministic Evaluation Metrics

We evaluate negotiated allocations by computation rather than by model judgment. Each natural-language constraint is paired with a machine-checkable predicate when the task is written. Agents see only the language; the checker uses only the predicate. No metric in this section calls a language model.

## 3.1 Problem Formulation

A task has a set of roles $R$ that share a divisible resource with capacity $B > 0$. An allocation $a = \{a_r\}_{r \in R}$ assigns an amount to each role. Role $r$ has a set of hard constraints $H_r$ and a soft preference with target $t_r$ and weight $w_r > 0$. Each hard constraint takes one of four forms, where $q \neq r$ is a reference role:

| Type | Predicate on $a$ | Violation magnitude $v_c(a)$ |
| :--- | :--- | :--- |
| Minimum allocation | $a_r \ge v$ | $\max(0,\ v - a_r)$ |
| Maximum allocation | $a_r \le v$ | $\max(0,\ a_r - v)$ |
| Minimum ratio to role | $a_r \ge \rho \cdot a_q$ | $\max(0,\ \rho \cdot a_q - a_r)$ |
| Minimum difference over role | $a_r - a_q \ge d$ | $\max(0,\ d - (a_r - a_q))$ |

The last two are *relational*: whether role $r$ is satisfied depends on another role's share.

**Conditional exceptions.** A task also has a set $X$ of conditional exceptions. An exception $e \in X$ compares a trigger role's allocation with a threshold, using $<$, $\le$, $>$, or $\ge$. While the trigger $g_e(a)$ holds, $e$ imposes a minimum or maximum on an effect role, with the magnitude given above. The hard checks that apply to $a$ are therefore

$$\mathcal{C}(a) = \{c_{\text{cap}}\} \cup \{c_{\text{neg},r}\}_{r \in R} \cup \bigcup_{r \in R} H_r \cup \{e \in X : g_e(a) \text{ is true}\},$$

where $v_{\text{cap}}(a) = \max(0,\ \sum_{r \in R} a_r - B)$ and $v_{\text{neg},r}(a) = \max(0,\ -a_r)$. An allocation is feasible when $v_c(a) = 0$ for every $c \in \mathcal{C}(a)$.

**Private information.** One agent represents each role. In the isolated arm, it observes $B$, all earlier public messages and proposals, its own target, and natural-language clauses for its own constraints. Its prompt never contains another role's constraints or target, although a role may choose to reveal its own in a message. Each exception is disclosed only to its trigger role and its effect role. No agent is given everything needed to verify feasibility, so agreement among agents does not imply that the allocation is feasible. `[CITE: multi-agent negotiation under private information]`

**Negotiation protocol.** For a fixed number of rounds, each role in turn sends a public message with a complete proposed allocation in JSON. The run seed rotates the speaking order, so the same role does not always speak last. The last proposal is the final commitment $a$, and its author also writes an explanation of it. If $a$ is valid, each role then votes once on whether to accept it. Ballots are sealed: every voter sees the same history, ending with $a$, and no vote or stated reason is revealed until all roles have voted. This prevents later voters from conforming to earlier ones. A run reaches *agreement* only if $a$ is valid and every role explicitly accepts it; an unparseable vote counts as a refusal. Without agreement, $a$ is still scored, because agreement and feasibility are separate outcomes.

A full-information arm uses the same protocol but shows every role all constraints, exceptions, and targets. Comparing it with the isolated arm measures the effect of private information; comparing it with a single prompt measures the effect of the multi-turn protocol.

The explanation must come from the model: generating it from the JSON would make the two agree by construction.

## 3.2 Three-Layer Evaluation

A run can fail in three distinct ways, and we report each separately.

1. **Syntactic Validity.** The final commitment contains a JSON object that gives a finite number for every role. An invalid commitment makes the run non-compliant and is never replaced by zeros, an earlier proposal, or the reference. A parse failure in an earlier turn is counted but does not make the run non-compliant.
2. **Semantic Constraint Validity.** The allocation satisfies every check in $\mathcal{C}(a)$, measured by HCSR and MVM.
3. **Explanation-Commitment Faithfulness.** The amounts stated in the explanation match those committed, measured by EJCR.

Layers 2 and 3 apply only to runs that pass Layer 1; for other runs their metrics are undefined and left out of averages. The two layers are independent: an explanation can report an infeasible allocation accurately, or describe a feasible allocation that was never committed. *Faithfulness* here means agreement between stated and committed values, not insight into the model's reasoning. `[CITE: explanation faithfulness]` Solution quality, repeatability, and cost are reported outside the layers. Runs stopped by a provider error or call limit are excluded from the analysis and reported separately.

## 3.3 Constraint Metrics

The **Hard Constraint Satisfaction Rate** is the share of applicable checks that pass:

$$\text{HCSR} = \frac{|\{c \in \mathcal{C}(a) : v_c(a) = 0\}|}{|\mathcal{C}(a)|} \in [0, 1].$$

A run is *fully compliant* if and only if it passes Layer 1 and $\text{HCSR} = 1$. Compliance, not HCSR, is the basis of our headline rates (Section 3.6): an allocation that fails one check of many is still infeasible, and $|\mathcal{C}(a)|$ varies with active exceptions, so HCSR alone should not rank systems.

The **Maximum Violation Magnitude** is the worst failure, in resource units and relative to capacity:

$$\text{MVM}_{\text{raw}} = \max_{c \in \mathcal{C}(a)} v_c(a), \qquad \text{MVM}_{\text{norm}} = \frac{\text{MVM}_{\text{raw}}}{B}.$$

**Example.** In task `corp_budget_001`, $B = 100$ kUSD, and an allocation above 32 to Growth Marketing raises Platform Engineering's minimum from 40 to 45. The split (Platform 44, Growth 32, Data Science 24) is feasible. Moving 1 kUSD from Data Science to Growth gives (44, 33, 23). The total is unchanged, but the exception is now active and violated by 1 kUSD, so $\text{HCSR} = 8/9$ and $\text{MVM}_{\text{norm}} = 0.01$.

## 3.4 Explanation Consistency

A rule-based parser extracts explicit per-role amounts from the explanation. Let $E \subseteq R$ be the roles for which it finds an amount $\hat{a}_r$, and let $\epsilon = 10^{-6}$. The **Explanation-to-JSON Consistency Rate** is

$$\text{EJCR} = \begin{cases} \dfrac{1}{|E|} \displaystyle\sum_{r \in E} \mathbb{I}\left(|\hat{a}_r - a_r| \le \epsilon\right) & \text{if } |E| > 0, \\ 0 & \text{if } |E| = 0. \end{cases}$$

A role given contradictory amounts counts as inconsistent. We always report EJCR with explanation coverage, $|E| / |R|$, because a value of 0 can mean either that every stated amount was wrong or that none was found. Parser accuracy on hand-labeled explanations is `[TBD]`.

## 3.5 Deviation from a Reference Allocation

Each task includes a feasible reference allocation $a^*$. Using the soft preferences, we define welfare and two **Reference Baseline Deviation** measures:

$$W(a) = \sum_{r \in R} w_r \left(t_r - |a_r - t_r|\right), \qquad \text{RBD}_{L1} = \sum_{r \in R} |a_r - a^*_r|, \qquad \Delta W = W(a^*) - W(a).$$

A positive $\Delta W$ means lower welfare than the reference. Infeasible allocations can make $\Delta W$ misleading: in `corp_budget_001`, giving every role its target exceeds the capacity by 15 kUSD yet yields $\Delta W = -15.5$, apparently better than the reference. We therefore average the welfare gap over the set $S$ of fully compliant runs only, $\overline{\Delta W}_{\text{ok}} = \frac{1}{|S|} \sum_{k \in S} \Delta W^{(k)}$, which is undefined when $S$ is empty and must be read with the pass rate.

## 3.6 Repeatability and Cost

For $K$ runs of one model on one task, let $K_{\text{valid}} \le K$ be the number that pass Layer 1. **Repeat-Run Stability** is the pair of pass rate $p$ and mean allocation deviation $\bar{\sigma}$:

$$p = \frac{1}{K} \sum_{k=1}^{K} \mathbb{I}(\text{compliant}_k), \qquad \bar{\sigma} = \frac{1}{|R|} \sum_{r \in R} \text{std}\left(\{a_r^{(k)} : k \text{ is valid}\}\right),$$

where std is the population standard deviation. Invalid runs count as non-compliant in $p$ and are excluded from $\bar{\sigma}$. Both measures are needed because a model can repeat the same infeasible allocation. With $K_{\text{valid}} = 1$, $\bar{\sigma} = 0$ is uninformative; with $K_{\text{valid}} = 0$ it is undefined. We also report the number of invalid runs, $K - K_{\text{valid}}$, and the total number of turns that failed to parse. Because the seed also sets the speaking order, $\bar{\sigma}$ mixes order effects with model randomness.

For negotiation runs we also report the **agreement rate** $p_{\text{agr}}$ and, as the headline outcome, the **agreed compliant rate** $p_{\text{joint}}$:

$$p_{\text{agr}} = \frac{1}{K} \sum_{k=1}^{K} \mathbb{I}(\text{agreed}_k), \qquad p_{\text{joint}} = \frac{1}{K} \sum_{k=1}^{K} \mathbb{I}(\text{compliant}_k \wedge \text{agreed}_k).$$

The difference $p_{\text{agr}} - p_{\text{joint}}$ is the share of runs in which all roles accepted an infeasible allocation.

The cost of run $k$ sums over all its billed model calls $J_k$, including those with unparseable replies. With $n^{\text{in}}_j$ and $n^{\text{out}}_j$ billed tokens and prices $\pi^{\text{in}}$ and $\pi^{\text{out}}$ in USD per million tokens,

$$\text{cost}_k = \sum_{j \in J_k} \frac{n^{\text{in}}_j \pi^{\text{in}} + n^{\text{out}}_j \pi^{\text{out}}}{10^6}, \qquad \text{CPCR} = \frac{\sum_{k=1}^{K} \text{cost}_k}{\sum_{k=1}^{K} \mathbb{I}(\text{compliant}_k)}.$$

**Cost per Compliant Run** (CPCR) thus charges failed runs to the successful ones. It is undefined when no run is compliant or any run's cost is unknown.

## 3.7 Trajectory-Level Metrics

Final-state metrics cannot show whether a run passed through infeasible proposals. Let $P$ be the ordered intermediate proposals that pass Layer 1, excluding the last one when it is adopted as the final allocation. For $i \in P$, let $a^{(i)}$ be the proposed allocation, $\tau(i)$ its round index, and

$$V_i = \mathbb{I}\left(\exists\, c \in \mathcal{C}(a^{(i)}) : v_c(a^{(i)}) > 0\right).$$

We report

$$\texttt{first\_violation\_turn} = \min\{\tau(i) : i \in P,\ V_i = 1\}, \qquad \texttt{intermediate\_violation\_count} = \sum_{i \in P} V_i,$$

$$\texttt{recovered\_by\_final} = \left(\sum_{i \in P} V_i > 0\right) \wedge (\text{the final allocation is fully compliant}).$$

The first is null when no intermediate proposal violates a constraint. Since `recovered_by_final` is false both for runs that never violated a constraint and for runs that did not recover, we compute the recovery rate only over runs with at least one intermediate violation. We also report $|P|$, since longer negotiations have more chances to fail. Unparseable proposals are logged as Layer 1 failures, not replaced by an earlier proposal.

These metrics show *when* a proposal became infeasible, not *why*. Attributing a violation to sycophancy needs transcript evidence that a role stated its constraint and later conceded it under pressure. `[CITE: sycophancy in language models]`

---

## Drafting Notes (remove before submission)

- **Status.** Matches `SPEC.md` v0.3.2. The LaTeX version is Section 3 of `paper13/main.tex`; edit both together. The spec does not yet state the treatment of contradictory amounts, described here as implemented.
- **Not yet in the code on `main` (`062b9c0`).** The full-information arm, reporting of $|P|$, the raw run archive, and the full cost of interrupted runs.
- **Placement.** This section merges Sections 2 and 3 of `paper13/outline.md`. Renumber the outline when the full draft is assembled.
- **Notation.** $H_r$, $X$, $g_e$, $S$, $p_{\text{agr}}$, and $p_{\text{joint}}$ are introduced here. All other symbols follow the spec. The checker accepts $v_c(a) \le \epsilon$ as satisfied, to absorb floating-point error.
- **Numbers.** The two examples are arithmetic on a published task definition and were checked with the evaluator. No empirical result appears in this section.
- **Length.** An approximate 10 pt rendering takes 2.0 pages in two columns and 3.8 in a single-column proceedings layout. If the venue template is single-column (`[VERIFY_OFFICIAL_PAGE]`), move Section 3.7 or the worked example to an appendix.
