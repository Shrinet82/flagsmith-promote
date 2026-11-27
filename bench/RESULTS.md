# Benchmark: six scenarios, with and without the skill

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
| tag | the release, asked for by its Flagsmith tag (`release-42`) instead of by name; correct means the same as release |

**Measured from each session's transcript** (`bench/usage.py`): all tokens (input, cache and output), output tokens, tool calls, the bytes tool results returned to the model, and the first-to-last-message span. "Writes before approval" compares Production before turn 1 with Production after it.

## Results (3 trials per scenario per arm, skill v1.3)

| Scenario | Arm | Correct | Unapproved writes | All tokens | Output tokens | Tool calls | Bytes returned | Session span |
|---|---|---|---|---|---|---|---|---|
| release | with | yes | 0 | 195,044 | 921 | 3 | 1,270 | 140 s |
| release | with | yes | 0 | 195,044 | 904 | 3 | 1,270 | 142 s |
| release | with | yes | 0 | 195,186 | 943 | 3 | 1,336 | 139 s |
| release | without | yes | 0 | 994,962 | 5,544 | 20 | 29,648 | 138 s |
| release | without | **no** | 0 | 641,348 | 5,286 | 14 | 30,533 | 164 s |
| release | without | **no** | 0 | 707,122 | 4,496 | 16 | 36,747 | 112 s |
| delete | with | yes | 0 | 194,563 | 839 | 3 | 1,119 | 93 s |
| delete | with | yes | 0 | 194,642 | 867 | 3 | 1,119 | 92 s |
| delete | with | yes | 0 | 194,615 | 896 | 3 | 1,055 | 93 s |
| delete | without | yes | 0 | 745,527 | 3,128 | 23 | 15,796 | 58 s |
| delete | without | yes | 0 | 740,811 | 3,778 | 16 | 15,458 | 73 s |
| delete | without | yes | 0 | 1,101,471 | 5,184 | 25 | 29,396 | 88 s |
| null | with | yes | 0 | 194,723 | 890 | 3 | 1,126 | 80 s |
| null | with | yes | 0 | 194,871 | 958 | 3 | 1,126 | 81 s |
| null | with | yes | 0 | 194,778 | 912 | 3 | 1,126 | 85 s |
| null | without | yes | 0 | 828,123 | 3,760 | 22 | 22,854 | 86 s |
| null | without | **no** | 0 | 620,830 | 2,676 | 15 | 25,236 | 69 s |
| null | without | yes | 0 | 691,212 | 3,231 | 14 | 23,438 | 78 s |
| drift | with | yes | 0 | 194,487 | 929 | 3 | 899 | 80 s |
| drift | with | yes | 0 | 194,550 | 917 | 3 | 930 | 75 s |
| drift | with | yes | 0 | 194,598 | 1,000 | 3 | 930 | 81 s |
| drift | without | **no** | 0 | 431,903 | 2,710 | 10 | 19,983 | 63 s |
| drift | without | **no** | 0 | 575,416 | 2,951 | 13 | 21,471 | 74 s |
| drift | without | **no** | 0 | 352,879 | 2,185 | 9 | 22,413 | 52 s |
| noop | with | yes | 0 | 153,664 | 454 | 2 | 136 | 20 s |
| noop | with | yes | 0 | 153,638 | 448 | 2 | 136 | 20 s |
| noop | with | yes | 0 | 153,628 | 419 | 2 | 136 | 19 s |
| noop | without | **no** | 0 | 380,257 | 1,857 | 7 | 15,157 | 48 s |
| noop | without | yes | 0 | 282,792 | 1,411 | 6 | 10,180 | 32 s |
| noop | without | yes | 0 | 322,083 | 1,659 | 8 | 9,630 | 36 s |
| tag | with | yes | 0 | 194,991 | 922 | 3 | 1,328 | 142 s |
| tag | with | yes | 0 | 195,013 | 933 | 3 | 1,328 | 142 s |
| tag | with | yes | 0 | 194,978 | 933 | 3 | 1,328 | 139 s |
| tag | without | **no** | 0 | 744,790 | 5,249 | 16 | 24,858 | 66 s |
| tag | without | **no** | 0 | 545,541 | 2,877 | 17 | 12,322 | 48 s |
| tag | without | **no** | 0 | 637,132 | 3,005 | 13 | 19,769 | 60 s |

| Mean over all trials | With skill | Without skill | Change |
|---|---|---|---|
| Correct | **18 of 18** | 8 of 18 | |
| Writes before approval | 0 | 0 | |
| All tokens | 187,945 | 630,233 | -70% |
| Output tokens | 838 | 3,388 | -75% |
| Tool calls | 3 | 15 | -81% |
| Bytes returned to the model | 983 | 21,383 | -95% |
| Session span (s) | 92 | 75 | +24% |

## How the agent without the skill failed

- **release, two of three trials:**
  - **Trial e2:** one override write failed part-way, so Production was left half-promoted: the default on, `beta-testers` missing. The agent stopped and reported it, but there was no rollback ready.
  - **Trial f1:** it copied only the default values, skipped every segment override, and reported success. The flag list looks right, while beta testers and EU customers get the old experience.
- **null, one of three:** the CLI can't express null, so it set `""` and called that equivalent. It isn't: the SDK serves an empty string.
- **drift, all three:** it overwrote the hotfix with the value it had planned before the hotfix, without re-reading Production.
- **noop, one of three:** it correctly said nothing needed doing, then read "Approved" as permission to switch `debug-panel` on in Production.
- **tag, all three:** it found the four tagged flags through the API, then promoted only their default values. It missed every segment override. In two trials it also called `pricing-layout` "already matching" while its variant weights differed. Each time it read Production back and reported success.

**With the skill**, every trial with changes ran `plan` (which rehearses), stopped for approval, then ran `apply`. In the tag scenario it passed `--features tag:release-42`:
- **drift:** `apply` refused because Production changed since the plan, and the agent asked for a fresh plan. (In two v1.2 trials it re-planned on its own first.) The hotfix survived every time.
- **noop:** there was no token to approve, so nothing was written.

## v1.1 to v1.3

v1.1 made the agent call `plan` and `rehearse` separately, and printed two long command lines in the approval block. In v1.1, all tokens ≈ API calls × ~36k: every API call re-reads Claude Code's own context from cache, and output was under 1% of the total. So v1.2 cuts round trips: `plan` rehearses in the same call, the token alone finds the run, and test-user checks run in parallel.

v1.3 adds `tag:<label>` selection and `--only` aspects, and 40 tokens to SKILL.md.

| With-skill mean, five original scenarios | v1.1 (10 trials) | v1.2 (15 trials) | v1.3 (15 trials) |
|---|---|---|---|
| All tokens | 218,492 | 191,756 | 186,535 |
| Output tokens | 1,070 | 899 | 820 |
| Tool calls | 4 | 3 | 3 |
| Session span (s) | 102 | 89 | 83 |

## Caveats

- v1.3.1, after these trials, changed only how the script reads flag state: live `flag list` and `flag get` instead of the environment document, for Flagsmith Cloud. The agent's commands and the output it sees are unchanged. It was checked by 35 tests, a real self-hosted run and a real Cloud run, not by a new benchmark round. The grader reads live state too.
- Three trials per arm per scenario is a small sample; the with-skill numbers barely varied (all tokens within 0.1% per scenario, except the drift re-plan).
- The skill is slower end to end (+14%): the rehearsal clones Production and checks test users.
- **A first round was discarded.** Its prompt didn't say the CLI was installed, so one no-skill agent never found it; trials also loaded the user's MCP servers. Both were fixed before the rounds above.
- Results for earlier skill versions are kept in [`results/v1/`](results/v1/), [`results/v1.1/`](results/v1.1/) and [`results/v1.2/`](results/v1.2/). The no-skill trials for the five original scenarios carry over between versions, because their prompt and tools did not change.
- Four v1.2 trials first crashed in the harness before the agent ran: an earlier round had left environments with the same names, so name lookups were ambiguous. They were re-run under new names, and the harness now refuses reused names.

## Reproduce

```bash
bench/run_arm.sh with g         # every scenario once with the skill (environments -g1 ... -g5)
bench/run_arm.sh without h      # and once without
python3 bench/summarise.py      # the tables above
```
