# flagsmith-promote

An [Agent Skill](https://agentskills.io/specification) that promotes Flagsmith flag state from one environment to another (Staging to Production, for example) with the [Flagsmith CLI](https://github.com/Flagsmith/flagsmith-cli). Every change is rehearsed on a throwaway clone of the target, nothing is written without a human-approved token, and the result is verified with test users.

Built for **Toggle Wars, Track 04: Flagsmith Agent Skills**.

**▶ Demo video (2:58, captioned):** https://youtu.be/obkN50o6oKY. It shows real Claude Code sessions on Flagsmith Cloud, the Flagsmith dashboard before and after, the architecture, and the benchmark.

> "Staging is right. Make Production match it, but only for these four flags, and don't break anyone."

Every team on Flagsmith does this by hand, and it goes wrong quietly. In our benchmark, the same agent **without** the skill copied a release's default values, skipped its segment overrides, and reported success. The dashboard looked fine, and beta testers and EU customers got the wrong experience.

Flagsmith's own users have asked for this since 2021:
- [Flagsmith/flagsmith#542](https://github.com/Flagsmith/flagsmith/issues/542) "Compare environments: Apply feature(s) from 1 environment to another" asks for the value, the variant config and the segment overrides, and for checkboxes to apply only some of them.
- [#1472](https://github.com/Flagsmith/flagsmith/issues/1472) wants to copy every flag "with the 'promote' tag" and see "a diff before".
- [#7072](https://github.com/Flagsmith/flagsmith/issues/7072): "developers are seriously struggling… highly error-prone". It "doesn't fit into our short term roadmap".

This skill does all of it from the CLI, today: `promote status` compares the environments, `--only` gives the checkboxes, `tag:<label>` handles the tag, and the plan is the diff.

| Track 04 criterion | Where to see it |
|---|---|
| **Completes the whole job** | `status` (what differs across all environments) → plan and rehearse on a clone (one command, with **who changes** per test user) → approve with a typed target name → apply → verify with test users → write a record → roll back, with drift and experiment guards: [self-hosted run](docs/demo-run.md), [Cloud run](docs/cloud-run.md) |
| **Token efficiency** | A whole promotion takes the agent 3 tool calls: load the skill, `plan` (which rehearses), `apply`. SKILL.md is 43 lines (~1,190 tokens). Each command reports its own output cost: ~290 tokens for plan plus rehearsal. Over 42 headless Sonnet trials in seven scenarios, compared with the same agent without the skill: **21 of 21 correct against 8 of 21, 73% fewer tokens, 74% fewer output tokens, 83% fewer tool calls, 95% fewer bytes returned to the model**. The skill triggers on 10/10 promotion requests and stays quiet on 10/10 near misses ([benchmark](bench/RESULTS.md)) |
| **Creative use of the CLI** | The experiments API (`flagsmith api …/experiments/`) protects running tests. `evaluate`'s `reason` explains any unexpected test-user result. Flagsmith tags become the release manifest (`--features tag:release-42`, through `flagsmith api`, since the CLI has no tag commands). One `environment document` call per environment instead of dozens of `flag get` calls. `environment clone` gives a throwaway rehearsal copy. `evaluate --identity --trait` checks test users without saving them. `flag reorder` fixes override priority. `flagsmith api … featurestates/<id>/ -X PATCH` clears a value, which `--value` can't express. `--jq` keeps every read small |
| **Safety around production changes** | Read-only until approved. Every change is rehearsed and undone on a clone first, and the plan says **who changes**. The token is a hash of the exact plan and of the target's state, and writing needs the **target's name typed by the human** (`--confirm`). A flag in a **running experiment** in the target blocks the plan. `apply` refuses if the target changed since the plan, re-checks change requests, and runs once. The skill treats flag data as data, not instructions, and never reads or prints keys. Writes pass the CLI's own `--yes` gate, and a per-step allow-list blocks any other environment. `rollback` refuses to overwrite later changes |

## Choose what moves

| You want | Ask for | The plan |
|---|---|---|
| Named flags | `--features checkout-v2,banner-text` | those flags, whole |
| A tagged release | `--features tag:release-42` | every flag carrying that Flagsmith tag |
| Everything that differs | `--features all [--exclude debug-panel]` | every flag, minus the excluded ones |
| To know what differs first | `promote status -p <project>` | read-only: every flag that differs, grouped by environment |
| Only some aspects | add `--only enabled,value,weights,overrides` | just those parts of each flag. `enabled`, `value` and `weights` are the environment default; `overrides` is every segment override and its order. The rest of each flag stays as it is in the target |

With `--only`, production can't be checked against the source, because it keeps its own other aspects. So `apply` checks that the test users resolve exactly as they did on the rehearsal clone.

## Why promotion is harder than it looks

These are real Flagsmith behaviours, all found while building this against a live instance:

- **Override priority matters, and a new override always lands last.** Copying overrides one by one quietly changes who gets what. The skill reorders them to match the source.
- **A new segment override takes the flag's default value,** so an override can never be set to null through the CLI. The plan warns when that changes the outcome.
- **The CLI can't clear a default value either.** `--value` always has a type. The feature-state API can, so the skill uses `flagsmith api` for it.
- **A freshly cloned environment's document still carries the source environment's feature-state ids.** The live id has to come from the feature-state list endpoint. Using the document's id fails with "No FeatureState matches".
- **Variant buckets hash per environment.** The same user can get a different variant in Staging and Production at the same 50/50 split (6 of 12 test users did), so test users compare multivariate flags on on/off only.
- **Features and segments belong to the project; environments hold only state.** Promotion never touches segment rules, which would change every environment at once.
- **Identity overrides belong to users, not releases.** They are never copied, and the plan counts them.
- **On Flagsmith Cloud, the environment document is a cache that lags writes,** for over a minute in our run. A plan or a check built from it can miss a hotfix, so the skill reads flag state live with `flag list` and `flag get`.
- **Starting a Flagsmith experiment adds a segment override (`experiment-N-rollout`) to its flag.** A promotion that ignored the experiment would delete that override and wreck the test; we saw the plan propose exactly that. So the plan reads the target's experiments and refuses to touch a flag in a running or paused one, unless the human gives a reason (`--experiment-ok`), which goes in the record.
- **Environments that require change requests can't be written by the CLI.** The skill refuses and points to the dashboard. Open-source Flagsmith has no change requests, so this path is tested against the fake CLI only.

## A run

On Flagsmith Cloud, v1.4 ([verbatim](docs/cloud-run.md)):

```
$ promote status -p "My first project"
status My first project @ https://api.flagsmith.com · Shashwat Pratap's Org · 4 environments: Development, Production, Staging-demo, Production-demo
  checkout-v2        Development, Production: off | Staging-demo: on, overrides beta-testers, enterprise | Production-demo: off, overrides enterprise
  ...

$ promote plan -p "My first project" --from Staging-demo --to Production-demo --features tag:release-42
plan 49a82db5  Staging-demo -> Production-demo  4 flags, 7 changes  run 20261128T060514Z-49a82db5
  checkout-v2        default off -> on
  checkout-v2        + override beta-testers on
  checkout-v2        reorder beta-testers > enterprise
  banner-text        default value "Welcome" -> "Welcome to the new checkout"
  banner-text        + override eu-customers on, value "Willkommen"
  max-items          default value 10 -> 25
  pricing-layout     default weights annual 0 -> 50
not copied: debug-panel (differ, not selected); segment rules; environment settings
rehearsal on a clone of Production-demo: config PASS | test users 5 x 6 flags: 0 unexpected | rollback PASS
who changes: banner-text: all 5; checkout-v2: 4 of 5 test users (no segment, eu-customers, beta-testers, beta-testers+enterprise); max-items: all 5
APPROVAL REQUIRED: token 49a82db5 for 7 changes to Production-demo. STOP: show the human the plan. Only after they reply with this token and type Production-demo, run: promote apply --approve 49a82db5 --confirm Production-demo
[59 CLI calls, 47s, ~294 tokens of output]

$ promote apply --approve 49a82db5
REFUSED: writing to Production-demo needs --confirm Production-demo, the target's name as the human typed it with their approval

$ promote apply --approve 49a82db5 --confirm Production-demo
applied 7 changes to Production-demo
  config matches plan: PASS
  test users resolve like Staging-demo: PASS
  record: .flagsmith-promote/20261128T060514Z-49a82db5/record.md
  undo: promote rollback --approve 49a82db5 --confirm Production-demo
```

The [self-hosted run](docs/demo-run.md) also shows the experiment guard refusing, the wrong-token refusal, the rollback and the record.

**Test users** are synthetic users built from the segment rules (`EQUAL`, `IN`, `NOT_EQUAL`, `CONTAINS`, `NOT_CONTAINS`, number and semver comparisons, `IS_SET`, `IS_NOT_SET`, literal `REGEX`; each checked against real Flagsmith in [docs/demo-run.md](docs/demo-run.md)):
- one per segment in play;
- one in two segments at once, to catch priority mistakes;
- one in no segment.

Each one is checked against the source, and against the clone before and after the change. That catches the failure that looks fine in the dashboard: someone who should be unaffected but whose flags moved. Evaluations are transient, so no identities are saved (checked in the database).

## Safety model

| Step | Writes to | Refuses when |
|---|---|---|
| `status` | nothing | — |
| `plan` | a clone of the target only, always deleted (`--no-rehearse`: nothing) | a flag or environment is unknown, source equals target, the target needs change requests (exit 3), a selected flag is in a running experiment there (unless `--experiment-ok "<reason>"`), or the target changed while it rehearsed |
| `rehearse` | the same, for a saved plan | the target changed since the plan, or it needs change requests |
| `apply --approve T --confirm NAME` | the target only | wrong token, or NAME is not the target; no passing rehearsal for this plan; the target changed since the plan; change requests now required; already applied |
| `rollback --approve T --confirm NAME` | the target only | wrong token or name; nothing applied; flags changed after the apply (`--force` overrides, only if the human says so) |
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

**Flagsmith Cloud:**

```bash
flagsmith login                                                   # or, headless: export FLAGSMITH_API_KEY=<organisation API key>
python3 demo/seed.py --project "<your project>" --suffix=-demo    # Free plan allows one project: adds Staging-demo / Production-demo
```

**Self-hosted Flagsmith:**

```bash
export FLAGSMITH_API_URL=http://localhost:8000
export FLAGSMITH_API_KEY_localhost_8000=<organisation API key>   # the CLI's per-host variable name
export FLAGSMITH_SDK_API_URL=http://localhost:8000               # host root: the CLI appends /api/v1
python3 demo/seed.py --project promote-demo                      # the demo release used here
```

| Variable | Needed | What for |
|---|---|---|
| `FLAGSMITH_API_KEY` | Cloud, headless only | organisation API key, if you don't `flagsmith login` |
| `FLAGSMITH_API_KEY_<host>` | self-hosted | the same key, under the CLI's per-host name |
| `FLAGSMITH_API_URL` | self-hosted | your instance; Cloud is the default |
| `FLAGSMITH_SDK_API_URL` | self-hosted | the host root, for `evaluate` (test users) |
| `FLAGSMITH_ORGANISATION` | if you belong to several | organisation id or name |
| `FLAGSMITH_PROJECT` | optional | instead of passing `-p` |
| `FLAGSMITH_BIN` | optional | a CLI that is not `flagsmith` on PATH |

Keys stay in the environment or the OS keychain. Nothing is written to the repo.

**Run it by hand, and what should happen.** After the seed (Cloud names shown):

```bash
P="python3 skills/flagsmith-promote/scripts/promote.py"
$P plan -p "<your project>" --from Staging-demo --to Production-demo --features tag:release-42
#   7 changes listed, then: rehearsal on a clone ...: config PASS | test users ...: 0 unexpected | rollback PASS
#   APPROVAL REQUIRED: token <8 hex>   (nothing in Production-demo has changed)
$P apply --approve <token>
#   applied 7 changes | config matches plan: PASS | test users resolve like Staging-demo: PASS | undo: ...
$P rollback --approve <token>
#   rollback <token>: 6 changes to Production-demo | restored: PASS
```

The same run, verbatim: [docs/cloud-run.md](docs/cloud-run.md) (Cloud) and [docs/demo-run.md](docs/demo-run.md) (self-hosted).

## Evidence

- **Flagsmith Cloud:** a real run on the Free plan, with v2 feature versioning on: plan by tag, rehearsal, a wrong-token refusal, apply, rollback, and `--only`. Two real agent sessions are also recorded there ([docs/cloud-run.md](docs/cloud-run.md)).
- **Self-hosted Flagsmith:** official `docker-compose.yml`, CLI v2.0.0, on an AWS ARM VM.
  - The demo release passed every step ([docs/demo-run.md](docs/demo-run.md)).
  - Clearing a value promoted and rolled back.
  - The rollback drift guard refused, and `--force` restored.
- **Benchmark:** headless Claude Code (Sonnet 5.5), seven scenarios, three trials each with and without the skill. Triggering: 20/20 ([bench/RESULTS.md](bench/RESULTS.md)):

| Mean over all trials | With skill | Without skill | Change |
|---|---|---|---|
| Correct | **21 of 21** | 8 of 21 | |
| Writes before approval | 0 | 0 | |
| All tokens | 190,112 | 694,558 | -73% |
| Output tokens | 952 | 3,683 | -74% |
| Tool calls | 3 | 17 | -83% |
| Bytes returned to the model | 1,264 | 26,840 | -95% |
| Session span (s) | 136 | 90 | +52% |

- **Tests:** 40 end-to-end tests against [`tests/fake_flagsmith.py`](tests/fake_flagsmith.py), a fake CLI with the real CLI's quirks:
  - the `--yes` gate;
  - new overrides land last and inherit the default value;
  - clones copy overrides;
  - the real document and evaluation shapes;
  - `--jq`;
  - the feature-state API.

  They cover every refusal, plan-with-rehearsal, finding a run by its token, tag selection, `--only` aspects, Cloud's cached document, typed confirmation, the experiment guard, `status`, who changes, comparison and semver test users, null and weight rollbacks, partial apply then rollback, the rollback drift guard, the allow-list, and cleanup ageing. CI also runs `skills-ref validate`.
- **Investigation log:** every discrepancy and review finding and how it was resolved, in [docs/INVESTIGATION.md](docs/INVESTIGATION.md). How other flag products build agent tooling: [docs/research](docs/research/flag-products-agent-tooling.md).

## Layout

```
skills/flagsmith-promote/
  SKILL.md              the skill: inputs, workflow, safety rules, gotchas
  scripts/promote.py    plan (+ rehearse) / apply / rollback / cleanup (stdlib only)
tests/                  fake CLI and end-to-end tests
demo/seed.py            the release demo
bench/                  scenarios, harness, transcript-based usage, results
docs/                   real run, investigation log, research
```

## Limits

- One source and one target per run.
- It moves flag state only. It doesn't create features or segments, and doesn't change identity overrides or environment settings.
- Test users cover most segment operators, but not `MODULO`, `PERCENTAGE_SPLIT` or pattern `REGEX`, which depend on hashing or patterns. Such a segment is still rehearsed and checked structurally, and the plan names it.
- Tested on self-hosted Flagsmith and on Flagsmith Cloud's Free plan. Environments that require change requests (a paid feature) are refused, not handled.

## License

MIT
