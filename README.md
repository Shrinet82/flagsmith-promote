# flagsmith-promote

An [Agent Skill](https://agentskills.io/specification) that promotes Flagsmith flag settings from one environment to another, for example Staging to Production. It uses the [Flagsmith CLI](https://github.com/Flagsmith/flagsmith-cli) and never edits Production without a rehearsal and a human-approved token.

Built for **Toggle Wars, Track 04: Flagsmith Agent Skills**.

> "Staging is right. Make Production match it, but only for these four flags, and don't break anyone."

That's a job every team using Flagsmith does by hand, and it is easy to get subtly wrong. This skill turns it into one rehearsed, approved, verified run.

| Track 04 criterion | Where to see it |
|---|---|
| **Completes the whole job** | Plan, rehearse on a clone, approve, apply, verify with test users, write a record, roll back if needed: [real run log](docs/demo-run.md) |
| **Token efficiency** | SKILL.md is 44 lines (~850 tokens), and the whole job reads ~1,350 tokens of skill and script output. In headless Claude Code runs of the same release: **58% fewer tokens, 73% fewer output tokens and 82% fewer tool calls** than the same agent without the skill, which also got the release wrong in 1 of 2 runs ([benchmark](bench/RESULTS.md)) |
| **Creative use of the CLI** | One `environment document` call per environment replaces dozens of `flag get`s. `environment clone` makes a throwaway copy of Production for rehearsals. `evaluate --identity --trait` runs read-only, without saving the test users. `flag reorder` restores override priority. `--json` with short summaries keeps the output small |
| **Safety around production changes** | Read-only until approved. Every change is rehearsed and undone on a clone first. The approval token is a hash of the exact plan and of Production's state. `apply` refuses if Production changed since the plan. Every write passes the CLI's own `--yes` gate. A snapshot is saved before any change, the result is verified afterwards, and `rollback` puts back the snapshot |

## Why promoting flags is harder than it looks

These are real behaviours of Flagsmith and its CLI, found while building this on a self-hosted instance:

- **Segment overrides have an order.** A new override always lands at the lowest priority, so copying overrides one by one quietly changes who gets what. The skill re-orders them to match the source.
- **Features and segments belong to the project; environments only hold state.** So promotion must never edit a segment's rules, because that would change every environment at once.
- **Identity overrides belong to users, not releases.** The skill never copies them and reports how many it left alone.
- **Multivariate weights are per environment.** A 50/50 test in Staging is `annual=0` in Production until you move it.
- **The CLI can't set a value back to null.** The plan warns instead of pretending it can.
- **Environments that need change requests (4-eyes approval) can't be written by the CLI.** The skill refuses and points to the dashboard.

## What a run looks like

```
$ promote.py plan -p promote-demo --from Staging --to Production --features all --exclude debug-panel
plan cd25a59e  Staging -> Production  4 features, 7 changes
  checkout-v2        default off -> on
  checkout-v2        + override beta-testers on
  checkout-v2        reorder beta-testers > enterprise
  banner-text        default value "Welcome" -> "Welcome to the new checkout"
  banner-text        + override eu-customers on, value "Willkommen"
  max-items          default value 10 -> 25
  pricing-layout     default weights annual 0 -> 50
not selected: debug-panel (also differ, left alone)

$ promote.py rehearse
rehearse cd25a59e on clone promote-rehearsal-cd25a59e-1795761225 of Production
  apply 7/7 ok | config matches plan: PASS
  probes 5 users x 5 flags: 0 unexpected
  rollback 6/6 ok | clone back to snapshot: PASS
  clone deleted
APPROVAL REQUIRED: write 7 changes (banner-text, checkout-v2, max-items, pricing-layout) to Production
STOP: show the plan and this block to the human. Run apply only after they approve this token.

$ promote.py apply --approve cd25a59e
applied 7/7 changes to Production
  production matches plan: PASS
  probes 5 users resolve like Staging: PASS
  record: .flagsmith-promote/20261127T063344Z-cd25a59e/record.md
```

[Full verbatim run, and the record it wrote](docs/demo-run.md).

**Test users (probes):** these are made-up users built from the segment rules: one user per segment involved, a user in two segments at once to check priority order, and a user in no segment. Each is checked against the source, the clone before the change and the clone after it. That catches the mistake that looks fine in the dashboard: a user who should be unaffected but whose flags moved.

## How it keeps Production safe

| Step | Writes to | Refuses when |
|---|---|---|
| `plan` | nothing | an unknown feature or environment is named, or source and target are the same |
| `rehearse` | a throwaway clone of the target, always deleted afterwards | the target needs change requests; the clone doesn't match the plan's snapshot; any check fails |
| `apply --approve T` | the target only (writes are allow-listed per run) | the token is wrong; there's no passing rehearsal for this plan; the target changed since the plan |
| `rollback --approve T` | the target only | the token is wrong |

Exit codes: `0` ok, `1` the CLI or a check failed, `2` bad usage, `3` refused for safety. If `apply` fails part-way, it stops and prints the exact `rollback` command.

## Use it

1. Install and sign in to the Flagsmith CLI ([docs](https://docs.flagsmith.com/integrating-with-flagsmith/CLI)):
   - Flagsmith Cloud: run `flagsmith login`.
   - Headless or self-hosted: see [Self-hosted](#self-hosted).
2. Put the skill where your agent looks for skills:
   ```bash
   cp -r skills/flagsmith-promote ~/.claude/skills/        # Claude Code (personal)
   cp -r skills/flagsmith-promote .claude/skills/          # Claude Code (this repo)
   ```
   Any agent that supports the Agent Skills format works the same way: the skill is a folder with `SKILL.md` and `scripts/promote.py`.
3. Ask: *"Promote checkout-v2 and banner-text from Staging to Production."*

The script runs on its own too, with Python 3.9+ and no packages to install:

```bash
python skills/flagsmith-promote/scripts/promote.py --help
```

### Self-hosted

```bash
export FLAGSMITH_API_URL=http://localhost:8000
export FLAGSMITH_API_KEY_localhost_8000=<organisation API key>   # per-host name: the CLI's rule
export FLAGSMITH_SDK_API_URL=http://localhost:8000               # host root: the CLI appends /api/v1
```

`demo/seed.py` builds the demo project used throughout this README:

```bash
python demo/seed.py --project promote-demo
```

## Tests

```bash
python -m unittest discover -s tests -v
```

The suite has 16 end-to-end tests, run against [`tests/fake_flagsmith.py`](tests/fake_flagsmith.py), a fake CLI that mimics the real one's behaviour:
- writes refuse without `--yes`;
- new overrides land at the lowest priority;
- clones copy overrides;
- the document and evaluation output have the real shapes.

The tests cover:
- the drift refusal and token checks;
- a failure part-way through apply, followed by rollback;
- override deletion and priority-only changes;
- leaving unselected flags alone;
- cleanup of rehearsal clones.

CI also checks the skill with `skills-ref validate`.

The same commands were then run against real self-hosted Flagsmith (official `docker-compose.yml`, CLI v2.0.0): see [docs/demo-run.md](docs/demo-run.md).

## Layout

```
skills/flagsmith-promote/
  SKILL.md              the skill: job steps, rules, gotchas
  scripts/promote.py    plan / rehearse / apply / rollback / cleanup (stdlib only)
tests/                  fake CLI + end-to-end tests
demo/seed.py            the release demo
bench/                  with/without benchmark, grader, results
docs/demo-run.md        verbatim run against real Flagsmith
```

## Limits

- One source and one target per run.
- Promotes flag state only. It doesn't create features or segments, and doesn't touch identity overrides or environment settings.
- Test users are built from the `EQUAL` and `IN` segment conditions. Segments that use other operators are still rehearsed and checked structurally, just not with test users.

## License

MIT
