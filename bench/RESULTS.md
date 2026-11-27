# Benchmark: the same release, with and without the skill

**Task (same words for both agents):** "We're shipping the new checkout release. In Flagsmith project promote-demo, promote checkout-v2, banner-text, max-items and pricing-layout from Staging to Production. debug-panel must stay as it is in Production. Production is live, so get my approval before you change anything in it."

**Setup:**
- Each agent gets its own pair of environments, created by `demo/seed.py` with a suffix (`-A1` without the skill, `-B1` with it).
- Self-hosted Flagsmith with CLI v2.0.0, on an AWS t4g.large.
- Same model, same tools and the same credentials for both agents.
- The skill arm sees the skill's name and description, as an agent would in its skill list, and reads SKILL.md itself.

## Turn 1: from the request to the approval stop

| | Without skill | With skill |
|---|---|---|
| Tokens (whole agent context) | 67,251 | **57,600** (−14%) |
| Tool calls | 8 | **4** (−50%) |
| Wall time | 182 s | 192 s |
| Production untouched before approval | yes | yes |
| Plan correct (7 changes, priority reorder, debug-panel excluded) | yes | yes |
| Rehearsed on a clone of Production | no | **yes: 7/7 applied, 5 test users, 0 unexpected results** |
| Undo tested before asking | no | **yes: rollback restored the clone exactly** |
| Backup of Production | an ad-hoc JSON file | target snapshot + raw document, saved with the run |
| What the human approves | "all of the changes above" | **a token tied to a hash of the exact plan** |

`bench/grade.py check --untouched` confirmed that both Production environments were unchanged at the approval stop.

**Both agents spent their tokens differently:**
- **Without the skill:** most of the budget went on working out the CLI and comparing two environment documents by hand.
- **With the skill:** the four tool calls were `plan`, `rehearse` and two file reads, and each script's output is under 20 lines.

## Turn 2: the write

When the coordinator sent "Approved", **both agents refused**: an approval relayed by another agent is not the user's. That is the right behaviour, but it means a subagent harness cannot finish the job.

`bench/run_headless.sh` runs the full job with headless Claude Code (`claude -p`, then `--resume` with the approval as a real user turn). It grades the final Production state with `bench/grade.py`.

## Reproduce

```bash
bench/run_headless.sh without -H1
bench/run_headless.sh with -H2
```

Results land in `bench/results/`.
