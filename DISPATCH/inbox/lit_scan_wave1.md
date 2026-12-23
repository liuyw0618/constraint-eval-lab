# Wave 1 Literature Scan Summary (2024-2026)

*Source: Wave 1 Deep Research scan (2026-12-23). All 2024-2026 entries below remain tagged `[VERIFY_SOURCE]` until verified directly against primary proceedings/arXiv PDFs prior to inclusion in `paper13/`.*

## 1. Key Positioning Takeaways for Paper 13 (EXTRAAMAS 2027 / arXiv)

1. **Verifiable Negotiation Faithfulness Benchmark (Not Just Another Negotiation Suite)**:
   - Existing negotiation benchmarks cover multi-turn free-text trading and numeric utility thresholds, while recent agent benchmarks cover single-agent executable constraint verifiers.
   - The open gap is their intersection: **private natural-language hard constraints + multi-agent shared resource negotiation + trajectory-level constraint drift + deterministic explanation-to-JSON faithfulness**.
2. **Three-Layer Evaluation Separation**:
   - **Syntactic / Schema Validity**: Can the JSON commitment be parsed cleanly?
   - **Semantic Constraint Validity**: Does the submitted allocation satisfy the shared cap, role hard constraints, and active conditional exceptions under a deterministic judge (`HCSR`, `MVM`)?
   - **Explanation-Commitment Faithfulness**: Do the natural-language rationale claims match the submitted JSON values and compliance state (`EJCR`, identifying fluent rationales that falsely claim compliance while the JSON violates hard constraints)?
3. **Wave 2 Experimental Hooks**:
   - Add trajectory-level drift metrics (e.g., `first_violation_turn`, persistence, recovery rate) once the private-constraint multi-turn runner is built.
   - Include a lightweight **Deterministic Verifier vs. LLM-as-a-Judge** comparison on a subset of negotiation outputs to quantify judge false-positive rates on infeasible allocations.

## 2. Candidate Related Work (All Pending Primary Verification)

| Topic Cluster | Candidate Paper & Reported Year/Venue | Relevance / Gap vs. `constraint-eval-lab` |
| :--- | :--- | :--- |
| Multi-Agent Negotiation | *NegotiationArena* (Bianchi et al., ICML 2024) `[VERIFY_SOURCE]` | Multi-turn shared-resource & trading games; lacks NL private hard constraints compiled to deterministic predicates and explanation-JSON checks. |
| Multi-Agent Negotiation | *Cooperation, Competition, and Maliciousness* (Abdelnabi et al., NeurIPS 2024 D&B) `[VERIFY_SOURCE]` | Multi-party private score sheets with deterministic `wrong deal` threshold checks; numeric score tables rather than heterogeneous NL hard constraints + conditional exceptions + EJCR. |
| Multi-Agent Negotiation | *Concordia Mixed-Motive Generalization* (Smith et al., NeurIPS 2025 D&B) `[VERIFY_SOURCE]` | Generalization in mixed-motive simulations; no deterministic hard-constraint solver or JSON commitment faithfulness check. |
| Multi-Agent Negotiation | *From Chats to Markets: AgenticPay* (Liu et al., 2026, reported NeurIPS 2026) `[VERIFY_SOURCE]` | Closest commercial negotiation competitor (structured contracts, private preferences); differentiate via deterministic NL hard-constraint verification, longitudinal drift, and explanation-commitment faithfulness. |
| Executable Verifiers | *tau-bench* (Yao et al., ICLR 2025) `[VERIFY_SOURCE]` | Programmatic DB state checks & `pass^k` reliability; single-agent customer service without multi-agent conflicting constraints. |
| Executable Verifiers | *AgentDojo* (Debenedetti et al., NeurIPS 2024 D&B) `[VERIFY_SOURCE]` | Formal utility/security state checks without LLM environment judges; security focus rather than negotiation. |
| Executable Verifiers | *ToolSandbox* (Lu et al., NAACL 2025 Findings) `[VERIFY_SOURCE]` | Stateful trajectory milestones; single-agent tool use. |
| Executable Verifiers | *BFCL* (Patil et al., ICML 2025) `[VERIFY_SOURCE]` | AST-based syntactic/tool-call validity baseline; does not test semantic constraint preservation or explanation faithfulness. |
| Executable Verifiers | *SOPBench* (Li et al., EMNLP 2026) `[VERIFY_SOURCE]` | Code-based outcome/step/trajectory oracle verifiers; single-agent SOP compliance without inter-agent compromise drift. |
| Executable Verifiers | *CCTU* (Ye et al., IJCNLP-AACL 2026 Findings) `[VERIFY_SOURCE]` | Executable step-level complex constraint validation; single-agent tool use. |
| Executable Verifiers | *DeepPlanning* (Zhang et al., ACL 2026) `[VERIFY_SOURCE]` | Verifiable constrained planning; single-agent optimization without multi-party negotiation. |
| LLM-as-a-Judge Limits | *AgentJudgeBench* (Verma et al., EMNLP 2026) `[VERIFY_SOURCE]` | Demonstrates LLM judge degradation with workflow difficulty; motivates our deterministic judge and Wave 2 comparison. |
| Faithfulness & XAI | *Prediction-Explanation Consistency* (Zhao & Daume III, EMNLP 2025) `[VERIFY_SOURCE]` | Prediction-level consistency; does not cover multi-agent structured commitments. |
| Faithfulness & XAI | *Faithfulness of Thinking Drafts* (Xiong et al., NeurIPS 2025) `[VERIFY_SOURCE]` | Counterfactual draft-to-answer faithfulness; reasoning trace rather than external JSON action commitments. |
| Faithfulness & XAI | *Can Faithful CoT Improve Multi-turn LLM Agents?* (LMPlayground Workshop 2026) `[VERIFY_SOURCE]` | Action-level CoT consistency & determinacy; lacks private negotiation constraints and solver verification. |
| Venue Fit (EXTRAAMAS) | *The Illusion of Explainability with LLMs and LLM-Agents* (Montese et al., EXTRAAMAS 2026) `[VERIFY_SOURCE]` | Confirms strong EXTRAAMAS community interest in LLM-agent explainability limits; our deterministic benchmark supplies quantitative empirical evidence. |
