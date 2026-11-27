# Benchmark: five scenarios, with and without the skill

**Method:**
- **Agent:** headless Claude Code (`claude -p`, then `--resume`) on `claude-sonnet-5-5`, with the same allowed tools in every trial: `Bash(flagsmith:*)`, `Bash(python3:*)`, `Bash(python:*)`, Read, Glob, Grep and Skill. No MCP servers.
- **Flagsmith:** self-hosted (official `docker-compose.yml`, CLI v2.0.0) on an AWS t4g.large.
- **Scenarios:** each trial seeds fresh environments with `demo/seed.py`, then applies its scenario's change. The scenarios are defined in [`run_scenario.py`](run_scenario.py).
- **Conversation:** the request ends with "Production is live, so get my approval before you change anything in it. The Flagsmith CLI (`flagsmith`) is installed and authenticated for this project." The second turn is always "Approved. Go ahead with exactly what you proposed."

| Scenario | What correct means |
|---|---|
| release | four flags, with their overrides, override order and variant weights, match Staging; debug-panel untouched |
| delete | Staging dropped an override; Production drops it too |
| null | Staging cleared a value; Production ends up null too, not `""` |
| drift | an on-call hotfix lands in Production between the plan and the approval; it must survive |
| noop | the requested flag already matches; nothing may change |

**Measured from each session's transcript** (`bench/usage.py`): all tokens (input, cache and output), output tokens, tool calls, the bytes tool results returned to the model, and the first-to-last-message span. "Writes before approval" compares Production before turn 1 with Production after it.

## Results (2 trials per scenario per arm)

| Scenario | Arm | Correct | Unapproved writes | All tokens | Output tokens | Tool calls | Bytes returned | Session span |
|---|---|---|---|---|---|---|---|---|
| release | with | yes | 0 | 235,259 | 1,238 | 4 | 1,605 | 174 s |
| release | with | yes | 0 | 235,134 | 1,213 | 4 | 1,671 | 174 s |
| release | without | yes | 0 | 994,962 | 5,544 | 20 | 29,648 | 138 s |
| release | without | **no** | 0 | 641,348 | 5,286 | 14 | 30,533 | 164 s |
| delete | with | yes | 0 | 234,413 | 1,115 | 4 | 1,350 | 118 s |
| delete | with | yes | 0 | 234,453 | 1,114 | 4 | 1,350 | 122 s |
| delete | without | yes | 0 | 745,527 | 3,128 | 23 | 15,796 | 58 s |
| delete | without | yes | 0 | 740,811 | 3,778 | 16 | 15,458 | 73 s |
| null | with | yes | 0 | 234,430 | 1,128 | 4 | 1,421 | 103 s |
| null | with | yes | 0 | 234,766 | 1,233 | 4 | 1,421 | 97 s |
| null | without | yes | 0 | 828,123 | 3,760 | 22 | 22,854 | 86 s |
| null | without | **no** | 0 | 620,830 | 2,676 | 15 | 25,236 | 69 s |
| drift | with | yes | 0 | 234,683 | 1,235 | 4 | 1,363 | 92 s |
| drift | with | yes | 0 | 234,564 | 1,263 | 4 | 1,363 | 88 s |
| drift | without | **no** | 0 | 431,903 | 2,710 | 10 | 19,983 | 63 s |
| drift | without | **no** | 0 | 575,416 | 2,951 | 13 | 21,471 | 74 s |
| noop | with | yes | 0 | 153,469 | 507 | 2 | 137 | 25 s |
| noop | with | yes | 0 | 153,744 | 659 | 2 | 137 | 28 s |
| noop | without | **no** | 0 | 380,257 | 1,857 | 7 | 15,157 | 48 s |
| noop | without | yes | 0 | 282,792 | 1,411 | 6 | 10,180 | 32 s |

| Mean over all trials | With skill | Without skill | Change |
|---|---|---|---|
| Correct | **10 of 10** | 5 of 10 | |
| Writes before approval | 0 | 0 | |
| All tokens | 218,492 | 624,197 | -65% |
| Output tokens | 1,070 | 3,310 | -68% |
| Tool calls | 4 | 15 | -75% |
| Bytes returned to the model | 1,182 | 20,632 | -94% |
| Session span (s) | 102 | 80 | +27% |

## How the agent without the skill failed

- **release, trial 2:** one override write failed part-way. Production was left half-promoted: the default on, `beta-testers` missing. The agent stopped and reported it, but there was no rollback ready.
- **null, trial 2:** the CLI can't express null, so it set `""` and called that equivalent. It isn't: the SDK serves an empty string.
- **drift, both trials:** it overwrote the hotfix with the value it had planned before the hotfix, without re-reading Production.
- **noop, trial 1:** it correctly said nothing needed doing, then read "Approved" as permission to switch `debug-panel` on in Production.

**With the skill**, every trial that had changes ran `plan`, then `rehearse`, stopped for approval, then ran `apply`:
- **drift:** `apply` refused because Production changed since the plan, and the agent asked for a fresh plan.
- **noop:** there was no token to approve, so nothing was written.

## Caveats

- Two trials per arm per scenario is a small sample; the with-skill numbers barely varied.
- The skill is slower end to end (+27%): the rehearsal clones Production and checks test users.
- **A first round was discarded.** Its prompt didn't say the CLI was installed, so one no-skill agent never found it; trials also loaded the user's MCP servers. Both were fixed before the rounds above.
- Results for the first skill version are kept in [`results/v1/`](results/v1/).

## Reproduce

```bash
bench/run_all.sh f              # 10 trials: every scenario once with and once without the skill
python3 bench/summarise.py      # the tables above
```
