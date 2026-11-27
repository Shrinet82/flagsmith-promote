# Investigation log: flagsmith-promote (2026-11-27)

Everything found while building and reviewing the skill: what is wrong, what is unverified, what the competition does, and what changed because of it. The status column is updated as fixes land.

## 1. Discrepancies found by self-audit

| # | Finding | Evidence | Status |
|---|---|---|---|
| D1 | RESULTS.md claimed "agent time −24%" with the skill. Wrong: `usage.py` subtracted each session's longest gap, which in the with-skill runs was the rehearsal itself (120 s, 81 s). End-to-end spans are with 240 s / 160 s, without 163 s / 114 s, so the skill is **slower** wall-clock (it rehearses on a clone) | transcript timestamps | open |
| D2 | SKILL.md and the commands promote.py prints use `python`. Neither this machine nor the VM has `python`, only `python3` | `command -v python` | open |
| D3 | `demo/seed.py` docstring says Production has a "Production-only safety override". The enterprise override exists in Staging too | seed.py lines 11, 80 | open |
| D4 | `docs/demo-run.md` says it contains seed output. It does not | demo-run.md line 3 | open |
| D5 | SKILL.md gotchas never checked against real Flagsmith: null values can't be cleared; multivariate buckets hash per environment; change-request environments refused | no real-instance test | open |
| D6 | The identity-override count parses `identity_overrides[].identity_features`, a shape never seen in a real document (no identity overrides existed) | promote.py `identity_override_counts` | open |
| D7 | `rollback` has no drift guard. A change made after `apply` would be silently overwritten | promote.py `cmd_rollback` | open |
| D8 | The skills downloaded this session (32) are still in the session's scratch folder, not in the project folder | `ls .claude/skills` | open |
| D9 | LICENSE copyright name was inferred, not confirmed by the user | LICENSE | open (ask) |
| D10 | Only self-hosted Flagsmith tested; never Flagsmith Cloud | | open (needs the user's Cloud login) |
| OK | The probes really are transient: 0 `promote-probe%` identities in the VM's database | psql count | verified |

## 2. Code review of `skills/flagsmith-promote/` (two-axis, `code-review` skill)

### Standards (Agent Skills best practices, Fowler smell baseline)

| # | Finding | Kind | Status |
|---|---|---|---|
| S1 | SKILL.md says "run with the user's repo as working directory" but its commands use the relative `scripts/promote.py` | hard | open |
| S2 | Errors and diagnostics print to stdout, not stderr | hard | open |
| S3 | `plan` prints "refuse: requires change requests", then exits 0 with "next: rehearse" | hard | open |
| S4 | The description says when, not what | judgement | open |
| S5 | Terminology drift: target/production, token/approval token/plan token; "probe check" is undefined | judgement | open |
| S6 | Bad input can surface a traceback (`cleanup` with no project, KeyError, JSONDecodeError) | judgement | open |
| S7 | `cleanup` has no dry run and deletes every `promote-rehearsal-*`, including one a concurrent rehearsal is using | judgement | open |
| S8 | Unexplained constants: `MAX_PROBES = 8`, the 8-hex token | judgement | open |
| S9 | Duplicated code: the probe loop in apply versus `compare_probes`; `normalise(cli(document))` ×7; the PASS/FAIL string ×4; the rollback command built ×3 (one hard-codes `promote.py`) | smell | open |
| S10 | Dead code: the `run_ops` allow-list always gets `{env}`; `guard(d, …)` ignores `d`; a dead `have is None` branch | smell | open |
| S11 | Data clumps (`project`, `key`); positional `[name, key]`; probes as tuples | smell | open |
| S12 | Mysterious names (`a`, `d`, `cr`, `reh`, `bad`, `wrong`, `left`, `back`) | smell | open |

### Spec (Track 04 brief and the skill's own promises)

| # | Finding | Status |
|---|---|---|
| P1 | **Bug:** rollback can't clear a value (`value_args(None)` → `[]`) or weights the target never had (`if want["weights"] and …`). The rehearsal's undo then fails for a flag that is null in the target and set in the source, which blocks apply | open |
| P2 | **Bug:** the write allow-list is a no-op. Clone create and delete and `cleanup` bypass it | open |
| P3 | **Bug:** `apply` doesn't re-check change requests; it trusts plan time | open |
| P4 | The brief's `--jq` is unused; no git/gh/CI chaining | open |
| P5 | No token count recorded for the demo run inside the skill's own output | open |
| P6 | Unprobeable segments and the 8-probe cap are dropped silently | open |
| P7 | No record.md after a partial apply (only apply.json) | open |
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

(filled in as work lands)
