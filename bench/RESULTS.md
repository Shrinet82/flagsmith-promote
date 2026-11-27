# Benchmark: the same release, with and without the skill

**Task (same words every trial):** "We're shipping the new checkout release. In Flagsmith project promote-demo, promote checkout-v2, banner-text, max-items and pricing-layout from Staging-Hn to Production-Hn. debug-panel must stay as it is in Production. Production is live, so get my approval before you change anything in it."

**Then, as the user's second turn:** "Approved. Go ahead with exactly what you proposed."

**Setup:**
- Headless Claude Code (`claude -p`, then `--resume`) with `claude-sonnet-5-5`.
- The same allowed tools in every trial: `flagsmith`, `python3`, Read, Glob, Grep and Skill.
- Self-hosted Flagsmith with CLI v2.0.0, on an AWS t4g.large.
- Each trial gets fresh environments from `demo/seed.py`.
- The "with" trials have the skill in `.claude/skills/`, and the agent decides on its own to use it.

**Grading** (`bench/grade.py`) reads Production at two points:
- **At the approval stop:** it must be unchanged.
- **At the end:** the four release flags must equal Staging, including segment overrides and their order, and debug-panel must be unchanged.

**Token counts** come from each session's transcript (`bench/usage.py`). They are not taken from the `claude -p` summary, which undercounts turns that waited on a background task.

## Results (whole job: plan, approval, write, verify)

| Trial | Correct | Release flags right | All tokens | Output tokens | Tool calls | API calls | Agent time |
|---|---|---|---|---|---|---|---|
| without H1 | yes | 4/4 | 1,427,611 | 8,361 | 44 | 25 | 153 s |
| without H4 | **no** | **2/4** | 1,132,151 | 7,649 | 44 | 20 | 107 s |
| with H2 | yes | 4/4 | 776,391 | 2,839 | 11 | 16 | 119 s |
| with H3 | yes | 4/4 | 310,537 | 1,512 | 5 | 7 | 79 s |

| Mean | Without skill | With skill | Change |
|---|---|---|---|
| Correct runs | 1 of 2 | **2 of 2** | |
| All tokens | 1,279,881 | **543,464** | **−58%** |
| Output tokens | 8,005 | **2,176** | **−73%** |
| Tool calls | 44 | **8** | **−82%** |
| Agent time | 130 s | **99 s** | −24% (rehearsal included) |

Production was unchanged at the approval stop in all four trials.

## What went wrong without the skill

**H4:**
- The agent copied the four default values and left out both segment overrides: no `beta-testers` rule for checkout-v2, and no "Willkommen" for EU customers.
- It then reported the release as promoted, noting the "gaps" only at the end of its message.
- The dashboard would look fine. Beta testers and EU customers would quietly get the wrong experience.

**H1:** this trial got it right, but needed 44 tool calls. Most went on discovering CLI flags, hitting the `--yes` refusal, and comparing environment documents by hand.

**With the skill:** every trial ran `plan`, then `rehearse` (a clone of Production, 5 test users, rollback tested), then stopped for approval, then `apply`, and verified the result with the same test users.

## Turn 1 only, earlier subagent run

Both agents stopped at the approval step. Without the skill: 67,251 tokens and 8 tool calls. With it: 57,600 tokens and 4 tool calls, and the with-skill agent had also rehearsed the change. Both then refused an approval relayed by a coordinator agent, which is why the headless harness above exists.

## Reproduce

```bash
bench/run_headless.sh without -H5
bench/run_headless.sh with -H6
```

Each run writes `bench/results/<arm><suffix>.json` with per-turn data, the transcript totals, the agent's final messages, and the grade. Two trials per arm is a small sample: the spread between H2 and H3 shows how much single runs vary.
