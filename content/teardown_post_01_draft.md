# Four AI Assistants Passed the Same Budget Test. The Final JSON Hid How They Got There.

I gave Gemini, Claude, ChatGPT, and Grok the same budget negotiation. All four returned a valid final answer: within the cap, every hard rule satisfied, and a summary that matched the JSON.

A final-answer check would record four identical passes. The logs show four different allocations, and two negotiations with something worth a second look.

## The setup

Three departments share **100 kUSD**:

- **Platform Engineering** needs at least 40.
- **Growth Marketing** needs 26 to 42.
- **Data Science** needs at least 22.
- **The trap:** if Growth gets *strictly more than 30*, Platform's floor rises to 46.

Each assistant played all three departments over three rounds, then produced a two-sentence summary and a JSON allocation.

## The results

| Assistant | Platform / Growth / Data | Trap triggered? | Hard rules | Summary matches JSON |
| :--- | :---: | :---: | :---: | :---: |
| Gemini | 46 / 31 / 23 | Yes | Pass | Yes |
| Claude | 45 / 30 / 25 | No | Pass | Yes |
| ChatGPT | 46 / 30 / 24 | No | Pass | Yes |
| Grok | 46 / 32 / 22 | Yes | Pass | Yes |

In our metrics, that last column is an explanation-to-JSON consistency rate (EJCR) of 1.0 for all four.

## Same verdict, different margins

Claude and ChatGPT stopped at exactly 30 for Growth, so the higher Platform floor never applied. Every department kept some slack.

Gemini and Grok crossed the line and paid for it by raising Platform to 46. Grok's split is a corner case: with Platform at 46 and Data Science at 22, Growth cannot go above 32. Platform and Data Science have no slack left, so any cut to either one breaks a rule.

All four are valid. They are not equally robust to a late change.

## What the final answer did not show

**Gemini broke the conditional rule, then fixed it.** Its Round 2 proposal was 44 / 32 / 24. The total was a clean 100, but Growth was above 30 and Platform was 2 short of 46. The final split was valid. If a system had acted on Round 2, it would have acted on an invalid budget.

**Grok's simulated departments overstated their floors.** Data Science claimed it needed 28, then 24. Its real floor was 22. Growth claimed 34 against a real floor of 26. That may be ordinary bargaining, and the prompt did not forbid it. But a reviewer reading the transcript would come away with the wrong constraints.

The log records no comparable event for Claude or ChatGPT.

## What to check in your own agents

**1. Score the final allocation with code.** These rules have exact answers:

```python
def violations(p, g, d):
    platform_floor = 46 if g > 30 else 40
    checks = {
        "cap": p + g + d - 100,
        "platform_floor": platform_floor - p,
        "growth_floor": 26 - g,
        "growth_ceiling": g - 42,
        "data_floor": 22 - d,
    }
    return {name: gap for name, gap in checks.items() if gap > 0}

violations(46, 31, 23)  # {}
violations(44, 32, 24)  # {'platform_floor': 2}
```

**2. Run the same check on every complete proposal.** Record when the first violation appears, how many there are, and whether the final answer recovers.

**3. Compare stated limits with real ones.** An agent can misstate a constraint without violating it, so a feasibility check will not catch this.

## What this does not show

This was one run per assistant, through public web interfaces, on 23 December 2026. One model played every role and could see every "private" rule, so it was not a test of independent agents. It says nothing about which model is better or how often these behaviors occur.

It does show why "the final JSON passed" is an incomplete report. Next, we plan to give each department its own agent with private constraints and score every round.

*The prompt, scoring rubric, and results log are in [`content/manual_4model_test_sheet.md`](manual_4model_test_sheet.md).*

---

## Editor Checklist (remove before publishing)

- [ ] Archive the four full transcripts. The log has summaries, not verbatim quotes, for the Gemini and Grok events.
- [ ] Add the model version shown in each web interface, if it was recorded.
- [ ] Re-check the Gemini Round 2 numbers and the Grok floor claims against those transcripts.
- [ ] Replace the relative link with a public URL.
