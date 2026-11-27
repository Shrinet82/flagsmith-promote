# flagsmith-promote

An [Agent Skill](https://agentskills.io/specification) that promotes Flagsmith flag state from one environment to another (Staging to Production, for example) with the [Flagsmith CLI](https://github.com/Flagsmith/flagsmith-cli). Every change is rehearsed on a throwaway clone of the target, nothing is written without a human-approved token, and the result is verified with test users.

Built for **Toggle Wars, Track 04: Flagsmith Agent Skills**.

> "Staging is right. Make Production match it, but only for these four flags, and don't break anyone."

Every team on Flagsmith does this by hand, and it goes wrong quietly. In our benchmark, the same agent **without** the skill copied a release's default values, skipped its segment overrides, and reported success. The dashboard looked fine, and beta testers and EU customers got the wrong experience.

| Track 04 criterion | Where to see it |
|---|---|
| **Completes the whole job** | plan → rehearse on a clone → approve → apply → verify with test users → write a record → roll back, with a drift guard: [real run](docs/demo-run.md) |
| **Token efficiency** | SKILL.md is 42 lines (~950 tokens), and each command reports its own output cost (~150 tokens for a plan). Over 20 headless Sonnet trials in five scenarios, compared with the same agent without the skill: **10 of 10 correct against 5 of 10, 65% fewer tokens, 75% fewer tool calls, 94% fewer bytes returned to the model** ([benchmark](bench/RESULTS.md)) |
| **Creative use of the CLI** | One `environment document` call per environment instead of dozens of `flag get` calls. `environment clone` gives a throwaway rehearsal copy. `evaluate --identity --trait` checks test users without saving them. `flag reorder` fixes override priority. `flagsmith api … featurestates/<id>/ -X PATCH` clears a value, which `--value` can't express. `--jq` keeps every read small |
| **Safety around production changes** | Read-only until approved. Every change is rehearsed and undone on a clone first. The token is a hash of the exact plan and of the target's state. `apply` refuses if the target changed since the plan, re-checks change requests, and runs once. Writes pass the CLI's own `--yes` gate, and a per-step allow-list blocks any other environment. `rollback` refuses to overwrite later changes |

## Why promotion is harder than it looks

These are real Flagsmith behaviours, all found while building this against a live instance:

- **Override priority matters, and a new override always lands last.** Copying overrides one by one quietly changes who gets what. The skill reorders them to match the source.
- **A new segment override takes the flag's default value,** so an override can never be set to null through the CLI. The plan warns when that changes the outcome.
- **The CLI can't clear a default value either.** `--value` always has a type. The feature-state API can, so the skill uses `flagsmith api` for it.
- **A freshly cloned environment's document still carries the source environment's feature-state ids.** The live id has to come from the feature-state list endpoint. Using the document's id fails with "No FeatureState matches".
- **Variant buckets hash per environment.** The same user can get a different variant in Staging and Production at the same 50/50 split (6 of 12 test users did), so test users compare multivariate flags on on/off only.
- **Features and segments belong to the project; environments hold only state.** Promotion never touches segment rules, which would change every environment at once.
- **Identity overrides belong to users, not releases.** They are never copied, and the plan counts them.
- **Environments that require change requests can't be written by the CLI.** The skill refuses and points to the dashboard. Open-source Flagsmith has no change requests, so this path is tested against the fake CLI only.

## A run

```
$ promote plan --from Staging-demo --to Production-demo --features all --exclude debug-panel
plan 6899516f  Staging-demo -> Production-demo  4 flags, 7 changes  run 20261127T080315Z-6899516f
  checkout-v2        default off -> on
  checkout-v2        + override beta-testers on
  checkout-v2        reorder beta-testers > enterprise
  banner-text        default value "Welcome" -> "Welcome to the new checkout"
  banner-text        + override eu-customers on, value "Willkommen"
  max-items          default value 10 -> 25
  pricing-layout     default weights annual 0 -> 50
not copied: debug-panel (differ, not selected); segment rules; environment settings
next: rehearse  [5 CLI calls, 5s, ~151 tokens of output]

$ promote rehearse
rehearse 6899516f on promote-rehearsal-6899516f-1795766596, a clone of Production-demo
  apply 7 changes | config matches plan: PASS
  test users 5 x 5 flags: 0 unexpected
  rollback 6 changes | clone back to snapshot: PASS
  clone deleted
APPROVAL REQUIRED: 7 changes to Production-demo (banner-text, checkout-v2, max-items, pricing-layout)
STOP: show the human the plan and this block. Apply only after they approve this token themselves.

$ promote apply --approve 6899516f
applied 7 changes to Production-demo
  config matches plan: PASS
  test users resolve like Staging-demo: PASS
  record: .flagsmith-promote/20261127T080315Z-6899516f/record.md
```

The [full verbatim run](docs/demo-run.md) also shows the wrong-token refusal, the rollback and the record.

**Test users** are synthetic users built from the segment rules:
- one per segment in play;
- one in two segments at once, to catch priority mistakes;
- one in no segment.

Each one is checked against the source, and against the clone before and after the change. That catches the failure that looks fine in the dashboard: someone who should be unaffected but whose flags moved. Evaluations are transient, so no identities are saved (checked in the database).

## Safety model

| Step | Writes to | Refuses when |
|---|---|---|
| `plan` | nothing | a flag or environment is unknown, source equals target, or the target needs change requests (exit 3) |
| `rehearse` | a clone of the target only, always deleted | the target changed since the plan, or it needs change requests |
| `apply --approve T` | the target only | wrong token; no passing rehearsal for this plan; the target changed since the plan; change requests now required; already applied |
| `rollback --approve T` | the target only | wrong token; nothing applied; flags changed after the apply (`--force` overrides, only if the human says so) |
| `cleanup [--dry-run]` | stale clones only (older than 30 minutes) | — |

Exit codes: `0` ok, `1` the CLI or a check failed, `2` bad usage, `3` refused. Results go to stdout and errors to stderr. Every command ends with its CLI call count, its time and the token cost of its own output.

## Use it

1. Install and authenticate the Flagsmith CLI ([docs](https://docs.flagsmith.com/integrating-with-flagsmith/CLI)).
2. Copy the skill to where your agent reads skills:
   ```bash
   cp -r skills/flagsmith-promote ~/.claude/skills/
   ```
   Any agent that reads Agent Skills works the same way. The skill is a folder holding `SKILL.md` and `scripts/promote.py`.
3. Ask: *"Promote checkout-v2 and banner-text from Staging to Production."*

The script needs only Python 3.10+, with no packages: `python3 skills/flagsmith-promote/scripts/promote.py --help`.

**Self-hosted Flagsmith:**

```bash
export FLAGSMITH_API_URL=http://localhost:8000
export FLAGSMITH_API_KEY_localhost_8000=<organisation API key>   # the CLI's per-host variable name
export FLAGSMITH_SDK_API_URL=http://localhost:8000               # host root: the CLI appends /api/v1
python3 demo/seed.py --project promote-demo                      # the demo release used here
```

## Evidence

- **Real Flagsmith:** official `docker-compose.yml`, CLI v2.0.0, on an AWS ARM VM.
  - The demo release passed every step ([docs/demo-run.md](docs/demo-run.md)).
  - Clearing a value promoted and rolled back.
  - The rollback drift guard refused, and `--force` restored.
- **Benchmark:** headless Claude Code (Sonnet 5.5), five scenarios, each with and without the skill ([bench/RESULTS.md](bench/RESULTS.md)):

| Mean over all trials | With skill | Without skill | Change |
|---|---|---|---|
| Correct | **10 of 10** | 5 of 10 | |
| Writes before approval | 0 | 0 | |
| All tokens | 218,492 | 624,197 | -65% |
| Output tokens | 1,070 | 3,310 | -68% |
| Tool calls | 4 | 15 | -75% |
| Bytes returned to the model | 1,182 | 20,632 | -94% |
| Session span (s) | 102 | 80 | +27% |

- **Tests:** 27 end-to-end tests against [`tests/fake_flagsmith.py`](tests/fake_flagsmith.py), a fake CLI with the real CLI's quirks:
  - the `--yes` gate;
  - new overrides land last and inherit the default value;
  - clones copy overrides;
  - the real document and evaluation shapes;
  - `--jq`;
  - the feature-state API.

  They cover every refusal, null and weight rollbacks, partial apply then rollback, the rollback drift guard, the allow-list, and cleanup ageing. CI also runs `skills-ref validate`.
- **Investigation log:** every discrepancy and review finding and how it was resolved, in [docs/INVESTIGATION.md](docs/INVESTIGATION.md). How other flag products build agent tooling: [docs/research](docs/research/flag-products-agent-tooling.md).

## Layout

```
skills/flagsmith-promote/
  SKILL.md              the skill: inputs, workflow, safety rules, gotchas
  scripts/promote.py    plan / rehearse / apply / rollback / cleanup (stdlib only)
tests/                  fake CLI and end-to-end tests
demo/seed.py            the release demo
bench/                  scenarios, harness, transcript-based usage, results
docs/                   real run, investigation log, research
```

## Limits

- One source and one target per run.
- It moves flag state only. It doesn't create features or segments, and doesn't change identity overrides or environment settings.
- Test users come from `EQUAL` and `IN` conditions. A segment without one is still rehearsed and checked structurally, and the plan names it.
- Tested on self-hosted Flagsmith. Flagsmith Cloud uses the same CLI and API, but no Cloud run is recorded here.

## License

MIT
