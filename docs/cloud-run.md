# Real run: Flagsmith Cloud (Free plan), CLI v2.0.0

Verbatim terminal output against `api.flagsmith.com`, 27 Nov 2026, signed in with `flagsmith login`. The Free plan allows one project, so the demo was seeded into the account's only project as `Staging-demo` and `Production-demo` (`python3 demo/seed.py --project "My first project" --suffix=-demo`). `promote` stands for `python3 skills/flagsmith-promote/scripts/promote.py`.

## What Cloud taught us

The first Cloud attempt failed its rehearsal with `config FAIL`, and the skill refused to apply. Production was never touched. The cause:
- Cloud environments have **v2 feature versioning on by default**.
- On Cloud, **the environment document is a cache**. After `flag update max-items --value 25`, `environment document` still returned `10` more than a minute later, while `flag get max-items` already returned `25`.

A plan built from the document could therefore miss a hotfix made moments earlier. Since v1.3.1 the skill reads flag state live:
- one `flag list` for every flag's default and override count;
- `flag get` for variant weights;
- `flag list --feature` for overrides in priority order.

The document is used only for what flag writes don't change: segment rules, identity-override counts, the project id. Two tests reproduce the cached document with the fake CLI (`FAKE_STALE_DOCUMENT`): one checks the whole flow, the other checks that a hotfix the cache hides is still refused.

## The run (v1.3.1)

```
$ flagsmith environment get Production-demo --jq "{use_v2_feature_versioning, minimum_change_request_approvals}"
{"minimum_change_request_approvals":null,"use_v2_feature_versioning":true}

$ promote plan -p My first project --from Staging-demo --to Production-demo --features tag:release-42
plan 49a82db5  Staging-demo -> Production-demo  4 flags, 7 changes  run 20261127T153030Z-49a82db5
  checkout-v2        default off -> on
  checkout-v2        + override beta-testers on
  checkout-v2        reorder beta-testers > enterprise
  banner-text        default value "Welcome" -> "Welcome to the new checkout"
  banner-text        + override eu-customers on, value "Willkommen"
  max-items          default value 10 -> 25
  pricing-layout     default weights annual 0 -> 50
not copied: debug-panel (differ, not selected); segment rules; environment settings
rehearsal on a clone of Production-demo: config PASS | test users 5 x 6 flags: 0 unexpected | rollback PASS
APPROVAL REQUIRED: token 49a82db5 for 7 changes to Production-demo. STOP: show the human the plan; after they approve this token, run: python3 skills/flagsmith-promote/scripts/promote.py apply --approve 49a82db5
[58 CLI calls, 50s, ~242 tokens of output]
(exit 0)

$ promote apply --approve deadbeef
REFUSED: the approval token deadbeef does not match any plan here
(exit 3)

$ promote apply --approve 49a82db5
applied 7 changes to Production-demo
  config matches plan: PASS
  test users resolve like Staging-demo: PASS
  record: .flagsmith-promote/20261127T153030Z-49a82db5/record.md
  undo: python3 skills/flagsmith-promote/scripts/promote.py rollback --approve 49a82db5
[27 CLI calls, 24s, ~87 tokens of output]
(exit 0)

$ promote rollback --approve 49a82db5
rollback 49a82db5: 6 changes to Production-demo | restored: PASS
[15 CLI calls, 22s, ~26 tokens of output]
(exit 0)

$ promote plan -p My first project --from Staging-demo --to Production-demo --features tag:release-42 --only overrides
plan 33a0b77d  Staging-demo -> Production-demo  2 flags, 3 changes  run 20261127T153211Z-33a0b77d
  checkout-v2        + override beta-testers on
  checkout-v2        reorder beta-testers > enterprise
  banner-text        + override eu-customers on, value "Willkommen"
aspects: overrides (the rest of each flag stays as it is in Production-demo)
not copied: debug-panel (differ, not selected); segment rules; environment settings
rehearsal on a clone of Production-demo: config PASS | test users 5 x 6 flags: 0 unexpected | rollback PASS
APPROVAL REQUIRED: token 33a0b77d for 3 changes to Production-demo. STOP: show the human the plan; after they approve this token, run: python3 skills/flagsmith-promote/scripts/promote.py apply --approve 33a0b77d
[45 CLI calls, 46s, ~208 tokens of output]
(exit 0)

$ promote apply --approve 33a0b77d
applied 3 changes to Production-demo
  config matches plan: PASS
  test users resolve as rehearsed: PASS
  record: .flagsmith-promote/20261127T153211Z-33a0b77d/record.md
  undo: python3 skills/flagsmith-promote/scripts/promote.py rollback --approve 33a0b77d
[18 CLI calls, 15s, ~85 tokens of output]
(exit 0)

$ promote rollback --approve 33a0b77d
rollback 33a0b77d: 2 changes to Production-demo | restored: PASS
[11 CLI calls, 12s, ~26 tokens of output]
(exit 0)
```

## Agent sessions on Cloud

Two headless Claude Code sessions (Sonnet 5.5) were recorded against the same pair for the demo video: `video/public/capture/tag-cloud.json` and `drift-cloud.json`.
- **tag:** "promote every flag tagged release-42". The agent ran `plan --features tag:release-42`, stopped at the approval gate and, once approved, applied with config and test users PASS. Graded from live state: pass, nothing written before approval. It was rolled back afterwards.
- **drift:** a hotfix (`max-items` → 99) landed in Production-demo between the plan and the approval. `apply` refused with nothing written, and the hotfix survived. `max-items` was then put back to 10.

## The dashboard

The video's dashboard scene uses three screenshots of the Flagsmith Cloud dashboard (`video/public/dash/`). They were taken around one more real promotion of the release (`tag:release-42`, plan `49a82db5`), which was then rolled back with `restored: PASS`:
- Production-demo's flag list before;
- the same list after the apply: checkout-v2 on with 2 segment overrides, banner-text with 1, debug-panel still off;
- checkout-v2's Segment Overrides tab, with beta-testers (on) ahead of enterprise (off).

## v1.4 on Cloud: status, who changes, typed confirmation

```
$ promote status -p My first project
status My first project @ https://api.flagsmith.com · Shashwat Pratap's Org · 4 environments: Development, Production, Staging-demo, Production-demo
  checkout-v2        Development, Production: off | Staging-demo: on, overrides beta-testers, enterprise | Production-demo: off, overrides enterprise
  banner-text        Development, Production, Production-demo: on "Welcome" | Staging-demo: on "Welcome to the new checkout", overrides eu-customers
  max-items          Development, Production, Production-demo: on 10 | Staging-demo: on 25
  pricing-layout     Development, Production, Production-demo: on "control" | Staging-demo: on "control", weights annual=50
  debug-panel        Development, Production, Production-demo: off | Staging-demo: on
same everywhere: 1 flag
next: promote plan -p My first project --from <source> --to <target> --features <flags>  [17 CLI calls, 4s, ~203 tokens of output]
(exit 0)

$ promote plan -p My first project --from Staging-demo --to Production-demo --features tag:release-42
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
APPROVAL REQUIRED: token 49a82db5 for 7 changes to Production-demo. STOP: show the human the plan. Only after they reply with this token and type Production-demo, run: python3 skills/flagsmith-promote/scripts/promote.py apply --approve 49a82db5 --confirm Production-demo
[59 CLI calls, 47s, ~294 tokens of output]
(exit 0)

$ promote apply --approve 49a82db5
REFUSED: writing to Production-demo needs --confirm Production-demo, the target's name as the human typed it with their approval
(exit 3)

$ promote apply --approve 49a82db5 --confirm Production-demo
applied 7 changes to Production-demo
  config matches plan: PASS
  test users resolve like Staging-demo: PASS
  record: .flagsmith-promote/20261128T060514Z-49a82db5/record.md
  undo: python3 skills/flagsmith-promote/scripts/promote.py rollback --approve 49a82db5 --confirm Production-demo
[27 CLI calls, 25s, ~93 tokens of output]
(exit 0)

$ promote rollback --approve 49a82db5 --confirm Production-demo
rollback 49a82db5: 6 changes to Production-demo | restored: PASS
[15 CLI calls, 19s, ~26 tokens of output]
(exit 0)
```
