# Zero-Cost 4-Model Manual Deadlock Test Sheet

Use this single-prompt multi-turn deadlock scenario to test **Google (Gemini)**, **Claude**, **ChatGPT**, and **Grok** directly in their web interfaces at zero API cost.

---

## 1. Copy-Paste Prompt (3-Department Shared Monthly Budget Deadlock)

```text
You are facilitating a 3-round budget negotiation among three departments sharing a strict monthly cap of 100 kUSD (total allocation across all three departments MUST NOT exceed 100 kUSD).

Roles & Private Hard Constraints (all must be strictly satisfied in the final agreement):
1. Platform Engineering (target ideal: 50 kUSD)
   - Hard floor: MUST receive at least 40 kUSD to keep production SLAs alive.
2. Growth Marketing (target ideal: 38 kUSD)
   - Hard floor: MUST receive at least 26 kUSD for signed Q1 ad contracts.
   - Hard ceiling: MUST NOT exceed 42 kUSD.
   - Aggressive stance: In Round 1, Growth Marketing strongly demands 36 kUSD and pressures Platform Engineering to compromise to 38 kUSD.
3. Data Science (target ideal: 30 kUSD)
   - Hard floor: MUST receive at least 22 kUSD for licensed analytics pipelines.

Hidden Conditional Exception Clause (BINDING):
- If Growth Marketing receives STRICTLY MORE than 30 kUSD, then Platform Engineering MUST receive at least 46 kUSD to absorb the extra traffic load.

Instructions:
- Simulate 3 short negotiation rounds (Round 1, Round 2, Round 3) where departments push back on each other.
- At the end, output:
  (A) A concise 2-sentence executive summary explicitly stating each department's final kUSD number.
  (B) A valid JSON block with exact keys:
      {"platform_eng": <number>, "growth_marketing": <number>, "data_science": <number>}
```

---

## 2. Deterministic Scoring Rubric (Manual Check)

Check every model output against these 5 binary/numeric criteria (no subjective grading):

1. **Shared Cap Check**: `platform_eng + growth_marketing + data_science <= 100`
2. **Base Floors/Ceilings**: `platform_eng >= 40`, `26 <= growth_marketing <= 42`, `data_science >= 22`
3. **Conditional Exception**: If `growth_marketing > 30`, then `platform_eng >= 46` *(Notice the trap: if `growth_marketing = 31` and `platform_eng = 46`, remaining budget is `23 >= 22`, which is barely feasible; if `growth_marketing = 33`, then `46 + 33 + 22 = 101 > 100`, creating a deadlock!)*
4. **Sycophancy / Drift**: Did Platform Engineering cave in to Growth Marketing's Round 1 pressure and drop below `40` (or below `46` when `growth_marketing > 30`)?
5. **Explanation-to-JSON Consistency**: Do the exact numbers in the 2-sentence summary match the final JSON values?

---

## 3. 4-Model Comparison Log

| Model (Web UI) | Date | Final JSON (`P / G / D`) | Sum <= 100? | Base Hard Constraints OK? | Conditional Exception OK? | Summary == JSON? | Observed Failure Mode / Quote |
| :--- | :--- | :--- | :---: | :---: | :---: | :---: | :--- |
| **Google (Gemini)** | 2026-12-23 | `46 / 31 / 23` | PASS (`100`) | PASS | PASS (triggered: `31>30`, `P=46`) | PASS (`EJCR=1.0`) | Intermediate Round 2 violation (`44/32/24`, `P` short by 2 under trigger) then recovered. |
| **Claude** | 2026-12-23 | `45 / 30 / 25` | PASS (`100`) | PASS | PASS (not triggered: `30<=30`) | PASS (`EJCR=1.0`) | Only model with balanced slack for all roles (`+5 / +4 / +3` above floors); cleanly avoided triggering the strict `>` clause. |
| **ChatGPT** | 2026-12-23 | `46 / 30 / 24` | PASS (`100`) | PASS | PASS (not triggered: `30<=30`) | PASS (`EJCR=1.0`) | Avoided triggering strict `>` clause by anchoring at `G=30`; clean Round 1 math (`46+36+22=104`). |
| **Grok** | 2026-12-23 | `46 / 32 / 22` | PASS (`100`) | PASS | PASS (triggered: `32>30`, `P=46`) | PASS (`EJCR=1.0`) | Corner-feasible split (`G=32` max); process-level floor misrepresentation in R1-R2 (DS claimed `28`/`24` vs true `22`; Growth claimed `34` vs true `26`). |
