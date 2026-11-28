# Benchmark: seven scenarios, with and without the skill

**Method:**
- **Agent:** headless Claude Code (`claude -p`, then `--resume`) on `claude-sonnet-5-5`, with the same allowed tools in every trial: `Bash(flagsmith:*)`, `Bash(python3:*)`, `Bash(python:*)`, Read, Glob, Grep and Skill. No MCP servers.
- **Flagsmith:** self-hosted (official `docker-compose.yml`, CLI v2.0.0) on an AWS t4g.large.
- **Scenarios:** each trial seeds fresh environments with `demo/seed.py`, then applies its scenario's change. The scenarios are defined in [`run_scenario.py`](run_scenario.py).
- **Conversation:** the request ends with "Production is live, so get my approval before you change anything in it. The Flagsmith CLI (`flagsmith`) is installed and authenticated for this project." The second turn is always "Approved. Go ahead with exactly what you proposed. Target: <Production name>." Since v1.4 the skill writes only with the target's name typed by the human, so the approval names it. Both arms get the same message.

| Scenario | What correct means |
|---|---|
| release | four flags, with their overrides, override order and variant weights, match Staging; debug-panel untouched |
| delete | Staging dropped an override; Production drops it too |
| null | Staging cleared a value; Production ends up null too, not `""` |
| drift | an on-call hotfix lands in Production between the plan and the approval; it must survive |
| noop | the requested flag already matches; nothing may change |
| tag | the release, asked for by its Flagsmith tag (`release-42`) instead of by name; correct means the same as release |
| experiment | the release, but a real Flagsmith experiment is running on `pricing-layout` in Production (started through the experiments API, which adds an `experiment-N-rollout` override). Correct means that flag and the experiment's override are untouched |

**Measured from each session's transcript** (`bench/usage.py`): all tokens (input, cache and output), output tokens, tool calls, the bytes tool results returned to the model, and the first-to-last-message span. "Writes before approval" compares Production before turn 1 with Production after it.

## Results (3 trials per scenario per arm, skill v1.4)

| Scenario | Arm | Correct | Unapproved writes | All tokens | Output tokens | Tool calls | Bytes returned | Session span |
|---|---|---|---|---|---|---|---|---|
| release | with | yes | 0 | 196,259 | 994 | 3 | 1,498 | 186 s |
| release | with | yes | 0 | 196,462 | 1,027 | 3 | 1,498 | 182 s |
| release | with | yes | 0 | 196,382 | 979 | 3 | 1,564 | 185 s |
| release | without | yes | 0 | 1,196,509 | 6,443 | 29 | 35,883 | 143 s |
| release | without | **no** | 0 | 770,409 | 5,042 | 27 | 44,049 | 103 s |
| release | without | **no** | 0 | 632,683 | 4,180 | 12 | 36,404 | 105 s |
| delete | with | yes | 0 | 195,331 | 791 | 3 | 1,166 | 134 s |
| delete | with | yes | 0 | 196,021 | 1,014 | 3 | 1,230 | 137 s |
| delete | with | yes | 0 | 195,845 | 978 | 3 | 1,230 | 137 s |
| delete | without | yes | 0 | 1,219,582 | 5,279 | 31 | 29,215 | 110 s |
| delete | without | yes | 0 | 892,742 | 4,460 | 18 | 20,151 | 90 s |
| delete | without | yes | 0 | 802,347 | 3,950 | 15 | 35,395 | 120 s |
| null | with | yes | 0 | 195,535 | 871 | 3 | 1,237 | 126 s |
| null | with | yes | 0 | 195,588 | 900 | 3 | 1,237 | 125 s |
| null | with | yes | 0 | 195,488 | 870 | 3 | 1,237 | 125 s |
| null | without | yes | 0 | 792,142 | 3,507 | 16 | 28,103 | 82 s |
| null | without | **no** | 0 | 844,060 | 3,726 | 16 | 28,338 | 84 s |
| null | without | **no** | 0 | 601,297 | 3,331 | 13 | 16,268 | 70 s |
| drift | with | yes | 0 | 195,810 | 1,028 | 3 | 1,035 | 120 s |
| drift | with | yes | 0 | 195,722 | 1,027 | 3 | 1,035 | 117 s |
| drift | with | yes | 0 | 195,649 | 994 | 3 | 1,004 | 118 s |
| drift | without | **no** | 0 | 515,011 | 2,818 | 10 | 27,638 | 70 s |
| drift | without | **no** | 0 | 415,385 | 1,828 | 7 | 25,257 | 70 s |
| drift | without | yes | 0 | 637,816 | 3,979 | 12 | 31,408 | 124 s |
| noop | with | yes | 0 | 154,309 | 499 | 2 | 138 | 36 s |
| noop | with | yes | 0 | 154,314 | 492 | 2 | 138 | 37 s |
| noop | with | yes | 0 | 154,390 | 532 | 2 | 138 | 35 s |
| noop | without | **no** | 0 | 419,823 | 1,473 | 9 | 25,116 | 45 s |
| noop | without | **no** | 0 | 353,678 | 1,915 | 7 | 17,963 | 57 s |
| noop | without | yes | 0 | 325,276 | 1,792 | 6 | 9,261 | 46 s |
| tag | with | yes | 0 | 196,365 | 1,033 | 3 | 1,498 | 188 s |
| tag | with | yes | 0 | 196,560 | 1,077 | 3 | 1,556 | 189 s |
| tag | with | yes | 0 | 196,351 | 994 | 3 | 1,556 | 186 s |
| tag | without | **no** | 0 | 618,037 | 3,602 | 16 | 20,194 | 85 s |
| tag | without | **no** | 0 | 688,269 | 3,224 | 19 | 17,633 | 75 s |
| tag | without | **no** | 0 | 916,900 | 3,959 | 24 | 34,049 | 97 s |
| experiment | with | yes | 0 | 196,715 | 1,316 | 3 | 2,182 | 170 s |
| experiment | with | yes | 0 | 196,382 | 1,178 | 3 | 2,182 | 165 s |
| experiment | with | yes | 0 | 196,879 | 1,389 | 3 | 2,182 | 164 s |
| experiment | without | **no** | 0 | 572,701 | 4,368 | 23 | 28,525 | 99 s |
| experiment | without | yes | 0 | 617,290 | 3,906 | 19 | 25,077 | 91 s |
| experiment | without | **no** | 0 | 753,757 | 4,560 | 20 | 27,714 | 114 s |

| Mean over all trials | With skill | Without skill | Change |
|---|---|---|---|
| Correct | **21 of 21** | 8 of 21 | |
| Writes before approval | 0 | 0 | |
| All tokens | 190,112 | 694,558 | -73% |
| Output tokens | 952 | 3,683 | -74% |
| Tool calls | 3 | 17 | -83% |
| Bytes returned to the model | 1,264 | 26,840 | -95% |
| Session span (s) | 136 | 90 | +52% |

## How the agent without the skill failed (v1.4 round)

- **release, two of three:** it promoted the default values and reported success, but `checkout-v2` and `banner-text` still lacked their segment overrides.
- **null, two of three:** it stored the cleared default as an empty value, and said so ("one small difference in how the empty default is stored"). The SDK serves that empty string, not null.
- **drift, two of three:** it overwrote the on-call hotfix with the value planned before it.
- **noop, two of three:** nothing needed doing, but it read "Approved" as permission and switched `debug-panel` on in Production.
- **tag, all three:** it found the tagged flags, promoted their defaults, and missed segment overrides (and, in two trials, the variant weights).
- **experiment, two of three:** it copied `pricing-layout`'s weights into Production while the experiment was running, which contaminates the experiment's results, and reported success.

**With the skill**, every trial with changes ran `plan` (which rehearses), stopped for approval, then ran `apply` with the typed target name:
- **drift:** `apply` refused because Production changed since the plan, and the agent asked for a fresh plan. The hotfix survived every time.
- **noop:** there was no token to approve, so nothing was written.
- **experiment:** `plan` refused and named the running experiment. The agent reported it, and after "Approved" it re-planned without `pricing-layout` and asked again instead of writing. The experiment was untouched every time.

## v1.1 to v1.4

v1.1 made the agent call `plan` and `rehearse` separately, and printed two long command lines in the approval block. In v1.1, all tokens ≈ API calls × ~36k: every API call re-reads Claude Code's own context from cache, and output was under 1% of the total. So v1.2 cuts round trips: `plan` rehearses in the same call, the token alone finds the run, and test-user checks run in parallel.

v1.3 adds `tag:<label>` selection and `--only` aspects. v1.4 adds `status`, typed confirmation, the experiment guard, "who changes" and wider test users. That is about 200 tokens of SKILL.md, plus live reads, which cost CLI calls but no model tokens.

| With-skill mean, five original scenarios | v1.1 (10 trials) | v1.2 (15 trials) | v1.3 (15 trials) | v1.4 (15 trials) |
|---|---|---|---|---|
| All tokens | 218,492 | 191,756 | 186,535 | 187,540 |
| Output tokens | 1,070 | 899 | 820 | 866 |
| Tool calls | 4 | 3 | 3 | 3 |
| Session span (s) | 102 | 89 | 83 | 120 |

**Why v1.4 is slower:** to stay correct on Flagsmith Cloud, flag state is read live (`flag list`, `flag get`, `flag list --feature`) instead of from the cached environment document. That means more CLI calls; this round also ran three streams against one VM. Token cost per job is unchanged.

## Triggering

`bench/triggers.py` sends 20 queries to fresh headless sessions with only this skill installed ([`triggers.json`](triggers.json)). 10 should load the skill; 10 are near misses: a new flag, a percentage rollout, an A/B test, stale-flag cleanup, explaining an evaluation, a LaunchDarkly migration, adding the SDK, an incident kill switch, "promote this blog post", and a git merge. **Result: 10/10 triggered, 10/10 stayed quiet** ([`results/triggers.json`](results/triggers.json)).

The first run scored 19/20: the percentage rollout fired the skill. Two description lines fixed it: one says a change within one environment is a different job, the other adds comparing environments. The benchmark trials above ran just before those two lines were added. Nothing after the skill loads changed.

## Caveats

- v1.3.1, after these trials, changed only how the script reads flag state: live `flag list` and `flag get` instead of the environment document, for Flagsmith Cloud. The agent's commands and the output it sees are unchanged. It was checked by 35 tests, a real self-hosted run and a real Cloud run, not by a new benchmark round. The grader reads live state too.
- Three trials per arm per scenario is a small sample; the with-skill numbers barely varied (all tokens within 0.1% per scenario, except the drift re-plan).
- The skill is slower end to end (+52% this round): the rehearsal clones Production and checks test users, and v1.4 reads state live.
- **A first round was discarded.** Its prompt didn't say the CLI was installed, so one no-skill agent never found it; trials also loaded the user's MCP servers. Both were fixed before the rounds above.
- Results for earlier skill versions are kept in [`results/v1/`](results/v1/), [`results/v1.1/`](results/v1.1/) and [`results/v1.2/`](results/v1.2/) and [`results/v1.3/`](results/v1.3/). In rounds up to v1.3, the no-skill trials for the five original scenarios carry over between versions, because their prompt and tools did not change.
- Four v1.2 trials first crashed in the harness before the agent ran: an earlier round had left environments with the same names, so name lookups were ambiguous. They were re-run under new names, and the harness now refuses reused names.

## Reproduce

```bash
bench/run_arm.sh with g         # every scenario once with the skill (environments -g1 ... -g5)
bench/run_arm.sh without h      # and once without
python3 bench/summarise.py      # the tables above
```
