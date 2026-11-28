# Investigation log: flagsmith-promote (2026-11-27)

Everything found while building and reviewing the skill: what is wrong, what is unverified, what the competition does, and what changed because of it. The status column is updated as fixes land.

## 1. Discrepancies found by self-audit

| # | Finding | Evidence | Status |
|---|---|---|---|
| D1 | RESULTS.md claimed "agent time −24%" with the skill. Wrong: `usage.py` subtracted each session's longest gap, which in the with-skill runs was the rehearsal itself (120 s, 81 s). End-to-end spans are with 240 s / 160 s, without 163 s / 114 s, so the skill is **slower** wall-clock (it rehearses on a clone) | transcript timestamps | fixed: `usage.py` now reports the full first-to-last span; RESULTS rewritten |
| D2 | SKILL.md and the commands promote.py prints use `python`. Neither this machine nor the VM has `python`, only `python3` | `command -v python` | fixed: SKILL.md and every printed command use `python3` |
| D3 | `demo/seed.py` docstring says Production has a "Production-only safety override". The enterprise override exists in Staging too | seed.py lines 11, 80 | fixed |
| D4 | `docs/demo-run.md` says it contains seed output. It does not | demo-run.md line 3 | fixed: demo-run.md regenerated |
| D5 | SKILL.md gotchas never checked against real Flagsmith: null values can't be cleared; multivariate buckets hash per environment; change-request environments refused | no real-instance test | verified on real Flagsmith: nulls CAN be cleared on defaults via the feature-state API (now used); variant buckets differ per environment (6/12 users); change requests can't be enabled on self-hosted open source, so that refusal is tested on the fake CLI only (stated in README) |
| D6 | The identity-override count parses `identity_overrides[].identity_features`, a shape never seen in a real document (no identity overrides existed) | promote.py `identity_override_counts` | verified: real identity override shape matches the parser |
| D7 | `rollback` has no drift guard. A change made after `apply` would be silently overwritten | promote.py `cmd_rollback` | fixed: rollback refuses if the flags changed after the apply; `--force` to override |
| D8 | The skills downloaded this session (32) are still in the session's scratch folder, not in the project folder | `ls .claude/skills` | fixed: copied into the project's `.claude/skills` (gitignored) |
| D9 | LICENSE copyright name was inferred, not confirmed by the user | LICENSE | open (ask) |
| D10 | Only self-hosted Flagsmith tested; never Flagsmith Cloud | | open (needs the user's Cloud login) |
| OK | The probes really are transient: 0 `promote-probe%` identities in the VM's database | psql count | verified |

## 2. Code review of `skills/flagsmith-promote/` (two-axis, `code-review` skill)

### Standards (Agent Skills best practices, Fowler smell baseline)

| # | Finding | Kind | Status |
|---|---|---|---|
| S1 | SKILL.md says "run with the user's repo as working directory" but its commands use the relative `scripts/promote.py` | hard | fixed: `promote` alias defined as `python3 <this skill's folder>/scripts/promote.py` |
| S2 | Errors and diagnostics print to stdout, not stderr | hard | fixed: REFUSED/FAILED/usage errors go to stderr |
| S3 | `plan` prints "refuse: requires change requests", then exits 0 with "next: rehearse" | hard | fixed: plan exits 3 |
| S4 | The description says when, not what | judgement | fixed: the description says what, then when |
| S5 | Terminology drift: target/production, token/approval token/plan token; "probe check" is undefined | judgement | fixed: one vocabulary (target, token, test users) across SKILL.md and output |
| S6 | Bad input can surface a traceback (`cleanup` with no project, KeyError, JSONDecodeError) | judgement | fixed: missing project is a usage error; unexpected data is one FAILED line |
| S7 | `cleanup` has no dry run and deletes every `promote-rehearsal-*`, including one a concurrent rehearsal is using | judgement | fixed: cleanup deletes only clones older than 30 minutes; `--dry-run` |
| S8 | Unexplained constants: `MAX_PROBES = 8`, the 8-hex token | judgement | fixed: both constants explained in comments |
| S9 | Duplicated code: the probe loop in apply versus `compare_probes`; `normalise(cli(document))` ×7; the PASS/FAIL string ×4; the rollback command built ×3 (one hard-codes `promote.py`) | smell | fixed: one `probe_diffs`, `live()`, `verdict()`, `Run.command()` |
| S10 | Dead code: the `run_ops` allow-list always gets `{env}`; `guard(d, …)` ignores `d`; a dead `have is None` branch | smell | fixed: `Writer` enforces a per-step allow-list (now tested); dead code removed |
| S11 | Data clumps (`project`, `key`); positional `[name, key]`; probes as tuples | smell | partly fixed: environments are `{name, key}` dicts and probes are `{id, traits}`; plans stay plain JSON on disk |
| S12 | Mysterious names (`a`, `d`, `cr`, `reh`, `bad`, `wrong`, `left`, `back`) | smell | fixed: renamed |

### Spec (Track 04 brief and the skill's own promises)

| # | Finding | Status |
|---|---|---|
| P1 | **Bug:** rollback can't clear a value (`value_args(None)` → `[]`) or weights the target never had (`if want["weights"] and …`). The rehearsal's undo then fails for a flag that is null in the target and set in the source, which blocks apply | fixed and proven on real Flagsmith: default values clear through the feature-state API; weights roll back to 0. A segment override can't hold null via the CLI (a new one inherits the default): the plan warns and the rehearsal expects the real result |
| P2 | **Bug:** the write allow-list is a no-op. Clone create and delete and `cleanup` bypass it | fixed (`Writer`) |
| P3 | **Bug:** `apply` doesn't re-check change requests; it trusts plan time | fixed: apply re-reads the environment's change-request setting |
| P4 | The brief's `--jq` is unused; no git/gh/CI chaining | partly fixed: `--jq` for the environment list, settings, evaluations and ids. No git/CI chaining (out of scope for a promotion) |
| P5 | No token count recorded for the demo run inside the skill's own output | fixed: every command ends with `~N tokens of output` |
| P6 | Unprobeable segments and the 8-probe cap are dropped silently | fixed: plan prints `no test user for: …` and the cap |
| P7 | No record.md after a partial apply (only apply.json) | fixed: record.md is written with status PARTIAL |
| P8 | Reviewer doubts refuted by the spike: `flag reorder`, `update --segment` creating an override, clone copying overrides, `Error:` before `Usage:`, transient evaluate all confirmed on real CLI v2 | verified |

## 3. What the top Track 04 entries do (25 public repos, 24 distinct skills)

All 24 are Toggle Wars entrants (created 24–27 Nov). None promotes between environments.

| Entry | What it does better than us today |
|---|---|
| ULLAS-7/flagsmith-why | 32 headless Sonnet trials over 16 scenarios; counts "bytes returned to model" and "unapproved Flagsmith writes"; 41 unit + 5 live integration tests; pinned Flagsmith version |
| janitestkr-collab/flagsmith-incident-triage | Description says what then when; "do not read the script, use --help"; "reply in at most 5 lines"; CLI quirks in a reference file; 104 s demo video; real Cloud run |
| 0xvikram/ship-safely | One JSON line per command; CLI errors folded to one line; a with/without table showing the end state the baseline got wrong |
| vivekyarra/early-access | Per-command with/without token table |
| YashasviThakur/liftover | Migration plus per-user parity proof; measured harness total |

Their published efficiency numbers are measured in different ways; ours sit at or near the top on footprint and with/without deltas (see bench/RESULTS.md).

## 4. What other flag products do (docs/research/flag-products-agent-tooling.md)

The most relevant patterns:
- **PostHog** `copying-flags-across-projects`: a zero-write preflight, one confirmation, and safe defaults.
- **LaunchDarkly** copy API: an optimistic `currentVersion` lock; `includedActions`; no rules copied if a segment is missing; the approval skill never approves.
- **Harness** write-safety: before/after per environment, production last, re-read state before the write, an audit comment on every write, a read-only mode.
- **Unleash** import: a validate stage, then landing as a draft change request when CRs are on.
- **Datadog**: refuses production writes outright.
- **Everyone**: report what was not copied.
- **Flagsmith** itself ships no user-facing skills yet.

## 5. Judge's verdict before the fixes (honest)

Scored as a Flagsmith engineer judging Track 04:

| Criterion | Us now | Best competitor | Gap |
|---|---|---|---|
| Completes the whole job | strong (plan → rehearse → approve → apply → verify → record → rollback) | incident-triage is equal | none |
| Token efficiency | strong, but 4 trials only | flagsmith-why: 32 trials, 16 scenarios | evidence depth |
| Creative CLI use | good (document, clone, transient evaluate, reorder) | incident-triage also uses clone and history | `--jq` unused |
| Safety | strong design, but 3 real bugs (P1–P3), a no-op guard, and rollback without a drift check | incident-triage: drift check, rollback rehearsed, token bound to commands | bugs |
| Demo video (25% of the general score) | **none** | incident-triage has one | **missing** |
| Mergeable into the official repo | SKILL.md path broken, `python` vs `python3` | incident-triage reads clean | polish |
| Published | **not on GitHub** | all are public | **missing** |

**Verdict: not #1 today.** A unique job and a strong safety design put it in contention. But a Flagsmith engineer would find the rollback bug in minutes, the benchmark is thin next to flagsmith-why, and there is no demo video and no public repo. To be #1 it needs: the bugs fixed and proven on real Flagsmith, a multi-scenario benchmark that also counts unapproved writes and bytes, SKILL.md polished to the incident-triage standard, the borrowed safety patterns that fit Flagsmith, a demo video, and a public repo.

## 6. Changes made after this log

New findings about Flagsmith, discovered while fixing:
- **A freshly cloned environment's document still reports the source environment's feature-state ids.** The live id comes from `GET api/v1/environments/<key>/featurestates/?feature=<id>`. Clearing a value with the id from the document fails with "No FeatureState matches".
- **That list endpoint ignores a `feature_segment` filter** and returns only default states.
- **A new segment override takes the flag's default value**, so an override can never be set to null through the CLI.
- **`minimum_change_request_approvals` can't be set on self-hosted open source** (the PATCH is accepted, and the value stays null).

The benchmark was rebuilt to follow flagsmith-why's method: five scenarios (release, delete, null, drift, noop), counts of unapproved writes and of bytes returned to the model, and the full session span. See bench/RESULTS.md.

## 7. Judge's verdict after the fixes (honest)

| Criterion | Now | Evidence |
|---|---|---|
| Completes the whole job | yes, including drift, partial failure and rollback | demo-run.md; drift and noop scenarios |
| Token efficiency | 65% fewer tokens, 75% fewer tool calls, 94% fewer bytes returned, over 20 trials | bench/RESULTS.md |
| Creative CLI use | document, clone, transient evaluate, reorder, `flagsmith api` for nulls, `--jq` | README |
| Safety | 10/10 correct against 5/10 without; refuses drift; the allow-list is enforced and tested | bench, 27 tests |
| Mergeable | SKILL.md validates, 42 lines, stdlib only, MIT | CI |

**What still stands between this and a clear #1:**
1. **No demo video.** It is 25% of the general scorecard, and the top entries have one.
2. **Not published yet.** The repo is local only.
3. **No Flagsmith Cloud run** (needs the user's Cloud login).
4. **The change-request path is tested on the fake CLI only**, because self-hosted open source has no change requests.
5. **The LICENSE name is unconfirmed.**

With 1 and 2 done, this is a strong #1 candidate: the only environment-promotion skill, a benchmark at least as rigorous as the best entry's, and failure modes in the baseline that a Flagsmith engineer will recognise.

## 8. Scorecard check against the hackathon page (27 Nov, after the video)

The field is bigger now. A GitHub search for repos created since 15 Nov found about 80 Toggle Wars entries, about 20 of them Agent Skills. The 17 closest were audited (notes kept out of the public repo). The two biggest claims were checked against the repos by hand.

Flagsmith's own docs have no environment compare or copy feature. The nearest is **Release Pipelines** (closed beta), which "can automatically generate change requests when promoting flags to production" ([docs](https://docs.flagsmith.com/managing-flags/release-pipeline)).

### General scorecard

| Criterion | Where we stand | Best competitor on it | Gap |
|---|---|---|---|
| Use of Flagsmith | Top. The skill is only Flagsmith, and uses eight CLI features plus the feature-state API | incident-triage (Cloud run, version history) | No Cloud run |
| Impact | Strong. It does a job every team does, which Flagsmith only offers in a closed beta. Production stays safe | aoyamari/flag-preflight (baseline wrote to Production in 3 of 6 runs) | No Cloud run, and the change-request path only refuses |
| Creativity | Strong. Ours is the only environment-promotion skill. Clone rehearsal and state-bound tokens are shared with incident-triage, rollback-lab and flagsmith-why | incident-triage (rehearses the fix and its rollback on clones) | The mechanics are no longer unique, only the combination is |
| Demo video | Strong. 2:36, real sessions, architecture, benchmark | incident-triage (104 s, one unedited run) | No Flagsmith dashboard on screen; not uploaded or linked yet |

### Track 04

| Criterion | Where we stand | Best competitor on it | Gap |
|---|---|---|---|
| Completes the whole job | Top. Plan, rehearse, approve, apply, verify, record, rollback, plus drift, partial failure and no-op | incident-triage | none |
| Token efficiency | Strong. 20 graded trials with real writes; -65% tokens, -75% tool calls, -94% bytes | aoyamari: 30 trials (n=3 per cell), but every write is blocked by a shim; flagsmith-why: 32 trials | n=2 per cell is our thinnest number |
| Creative use of the CLI | Top. document, clone, transient evaluate, reorder, `api` PATCH for null, `--jq` | incident-triage (similar set) | none |
| Safety around production | Top. Read-only until a token bound to plan and state; clone rehearsal; drift refusal on apply and on rollback; per-step allow-list; runs once | incident-triage | Change requests are refused, not created |

### Fixes worth doing before the deadline (29 Nov, 8 PM IST), by value

1. **Upload the video and link it in the README.** Required. Needs the user's YouTube account.
2. **Run once on Flagsmith Cloud.** This closes the "no Cloud run" gap on Use of Flagsmith and Impact. Needs the user's Cloud account and API key.
3. **Add a third trial per scenario and arm (30 trials).** This answers n=2 directly. It costs about 10 more Sonnet sessions.
4. **Show the Flagsmith dashboard in the video** for 5 s, before and after apply. Needs the user to log in.
5. **Create a change request instead of refusing** on environments that need one. This is the one real feature gap, but it can only be tested on Cloud.

**Verdict:** a top-3 entry on every line, and #1 on job, completeness, CLI use and safety. aoyamari's headline (15/15 against 2/15) and incident-triage's Cloud run are the two things a judge could prefer. Fixes 1 to 3 remove most of that risk.

## 9. Impact, creativity and token efficiency: second pass (27 Nov)

### Impact: Flagsmith's own users have been asking for this job since 2021

- **[Flagsmith/flagsmith#542](https://github.com/Flagsmith/flagsmith/issues/542)** has been open since 2021-12-04, filed by a Flagsmith member (kyle-ssg). It is titled "Compare environments: Apply feature(s) from 1 environment to another", and asks to apply "the feature state value, the mv configuration, segment overrides". That is exactly what the skill applies. A user on it: "This would cut down on a lot of manual time (and source of potential user error) in our deployment and launch workflows." A hackathon participant posted dashboard mock-ups on 10 Nov and got no reply; there is no public repo.
- **[#1472](https://github.com/Flagsmith/flagsmith/issues/1472)** (open since 2022) asks to sync segment overrides across environments. A user was "preparing to write a script… that will copy over values for all features with the 'promote' tag from ENV A -> ENV B", and wanted "to see a diff before". A Flagsmith member suggested building on versioning: "Promote to live".
- **[#7072](https://github.com/Flagsmith/flagsmith/issues/7072)** (March 2026): "our developers are seriously struggling… moving that exact configuration to Production requires manually recreating… highly error-prone". The maintainer: it "doesn't fit into our short term roadmap".
- Flagsmith's own nearest feature, Release Pipelines, is in closed beta.

### Creativity: why incident-triage matters

[janitestkr-collab/flagsmith-incident-triage](https://github.com/janitestkr-collab/flagsmith-incident-triage) is another Track 04 entry. For a different job (killing a broken feature), it built the same safety mechanics: rehearsal on an `environment clone`, a hashed approval token, and a drift check before apply. It does not lower our score directly. A judge who reads both, though, will not count those mechanics as new for either of us, so our creativity has to come from what only promotion does. Two options come straight from the issues above:
- **Tags as the release manifest:** `--features tag:<name>` (the #1472 workflow). Tags are in the API, `api/v1/projects/<id>/tags/`, but not in the CLI's `feature list`.
- **Aspects:** apply only the enabled state, value, variant weights or segment overrides (the #542 member comment: "a list of checkboxes with - value - enabled state - mv rules - segment overrides").

A third option was checked and dropped. Creating a change request instead of refusing cannot be tested: open-source Flagsmith has no change requests, and they are a paid Cloud feature.

### Token efficiency: where the tokens go

In every v1.1 trial, all tokens ≈ API calls × ~36k. Each API call re-reads Claude Code's own context from cache; output tokens are under 1%. Each with-skill session made 6 API calls (216k cache reads of 218k). v1.2 therefore cuts round trips:
- `plan` rehearses in the same call.
- `apply` finds the run by its token.
- The approval block is one line.
- Test-user evaluations run in parallel, so plan plus rehearsal takes 86 s on the real instance against 105 s before, inside the agent's default 2-minute shell timeout.

v1.1 results are kept in `bench/results/v1.1/`.

### Token efficiency: result (v1.2, 30 trials)

15 of 15 correct with the skill against 8 of 15 without. All tokens: 191,756 against 627,782 (-69%). Output: -73%. Tool calls: 3 against 15 (-80%). Bytes returned: -95%. Against v1.1, the skill uses 12% fewer tokens, 16% fewer output tokens and one tool call fewer.

No other published Track 04 number is lower for a whole job:
- ship-safely: 379k all tokens and 1,638 output (n=1).
- flag-cleanup: 788k (n=1).
- prove-it-works: 1.19M (n=1).
- incident-triage: 1,679 output (n=1).

The jobs differ, so this compares cost per completed job, not like for like. On reductions against each entry's own baseline, ours (-69% tokens, -95% bytes) is the largest published: ship-safely -63%, flag-cleanup -46%, flagsmith-why -79% bytes.

### Creativity and impact: built (v1.3)

Both features from the Flagsmith issues were built test-first: four new end-to-end tests, 33 in total.
- **`--features tag:<label>`** reads `api/v1/projects/<id>/tags/` and `…/features/?page_size=999` through `flagsmith api`, because the CLI has no tag commands. It refuses an unknown tag, and refuses more than 999 features rather than paging silently. `demo/seed.py` now tags the release `release-42`.
- **`--only enabled,value,weights,overrides`** lays the source's chosen aspects over the target's own flags before diffing. With `--only`, production can't resolve like the source, so the rehearsal records what each test user got on the clone, and `apply` checks production against that. Without `--only`, apply still checks against the source.

Real runs on the self-hosted instance, each applied and rolled back with every check PASS, are in [demo-run.md](demo-run.md#tags-and-aspects-skill-v13):
- `tag:release-42`
- `--only enabled`
- `tag:release-42 --only overrides`

A sixth benchmark scenario, `tag`, asks for the release by its tag.

### Benchmark result (v1.3, 36 trials, six scenarios)

18 of 18 correct with the skill against 8 of 18 without. All tokens: -70%. Output: -75%. Tool calls: 3 against 15. Bytes returned: -95%.

In the new `tag` scenario the agent without the skill failed all three times. It found the tagged flags through the API, then copied only their default values: every segment override was missed, and in two trials so were the variant weights. It reported success each time. With the skill, the agent passed `--features tag:release-42` and every trial passed.

On the five original scenarios, the skill went from 218k tokens per job (v1.1) to 192k (v1.2) to 187k (v1.3).

## 10. Flagsmith Cloud (27 Nov)

The first Cloud attempt failed its rehearsal (`config FAIL`), and the skill refused to apply: the safety net worked. The cause was that Cloud's environment document is a cache that lags writes by more than a minute, and Cloud environments have v2 feature versioning on by default. The fix (v1.3.1) reads flag state live with `flag list`, `flag get` and `flag list --feature`. It was test-first: the fake CLI gained `FAKE_STALE_DOCUMENT`, and two tests pin it. Afterwards the full Cloud run passed: plan by tag, refusal, apply, rollback, `--only`. Two agent sessions (tag, drift) were recorded on Cloud for the video. The benchmark grader also had to switch to live reads: it first marked the Cloud tag session as failed while the skill's own live verification said PASS.

The gap "no Cloud run" (sections 7 and 8) is closed. Details: [cloud-run.md](cloud-run.md).

## 11. Closing the gaps the blind judges named (28 Nov, v1.4)

Two blind judges (Opus and Sonnet, README-level) ranked this entry first of 25, by 1 point each. Their stated weaknesses and the rivals that beat us on specific lines were checked against those rivals' READMEs, then fixed inside the skill (SKILL.md and `promote.py`), test-first (40 tests):
- **Safety (aoyamari/flag-preflight):**
  - `--confirm <target name>`: writing needs the name typed by the human.
  - An experiment guard: a flag in a running or paused experiment blocks the plan; `--experiment-ok "<reason>"` overrides it, and the reason goes in the record.
  - Secret and prompt-injection rules in SKILL.md.

  On a real experiment, the guard caught the plan about to delete the experiment's own `experiment-1-rollout` override.
- **Completeness (flag-retire):**
  - `promote status` compares every environment read-only: the "compare environments" half of #542.
  - A triggering eval: 20/20.
- **CLI use (incident-triage):** `evaluate`'s `reason` explains any unexpected test-user result.
- **Test users:** test users now cover NOT_EQUAL, CONTAINS, NOT_CONTAINS, number and semver comparisons, IS_SET, IS_NOT_SET and literal REGEX, each confirmed by `evaluate` on real Flagsmith.
- **Who changes:** the plan says which test users change, per flag.

Deliberately not copied:
- flag-retire's code edits and PRs: promotion is an environment-to-environment job;
- who-moves' SDK-version idea: a different job;
- a CI workflow: tooling outside the skill.

Benchmark v1.4: 42 trials, seven scenarios, 21/21 against 8/21, -73% tokens, 3 tool calls against 17. Sessions are slower (+52%) because state is read live. Real runs: [demo-run.md](demo-run.md) (self-hosted) and [cloud-run.md](cloud-run.md).
