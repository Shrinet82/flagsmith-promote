# Real run: self-hosted Flagsmith, CLI v2.0.0 (skill v1.2)

Verbatim terminal output on an AWS t4g.large (Ubuntu 24.04, ARM), running Flagsmith's official `docker-compose.yml` and the official Flagsmith CLI v2.0.0 release binary (checksum verified). `promote` stands for `python3 skills/flagsmith-promote/scripts/promote.py`. The script prints its own path in the commands it suggests.

The run seeds a release, then:
1. Lists the changes with `--features all --no-rehearse`, which would also ship `debug-panel`.
2. Plans again without `debug-panel`. That plan rehearses in the same call.
3. Refuses a wrong token.
4. Applies.
5. Rolls back.

```
$ python3 demo/seed.py --suffix=-v12demo
{"project": "promote-demo", "environments": {"Staging-v12demo": "BdwoBhMrBE3Q22wv3LaQRs", "Production-v12demo": "HL7o4oJesp85tTxkUP4Zrq"}}

$ promote plan --from Staging-v12demo --to Production-v12demo --features all --no-rehearse
plan dc8aab1c  Staging-v12demo -> Production-v12demo  5 flags, 8 changes  run 20261127T143407Z-dc8aab1c
  checkout-v2        default off -> on
  checkout-v2        + override beta-testers on
  checkout-v2        reorder beta-testers > enterprise
  banner-text        default value "Welcome" -> "Welcome to the new checkout"
  banner-text        + override eu-customers on, value "Willkommen"
  max-items          default value 10 -> 25
  pricing-layout     default weights annual 0 -> 50
  debug-panel        default off -> on
not copied: segment rules; environment settings
next: rehearse  [4 CLI calls, 2s, ~153 tokens of output]

$ promote plan --from Staging-v12demo --to Production-v12demo --features all --exclude debug-panel
plan 579f001e  Staging-v12demo -> Production-v12demo  4 flags, 7 changes  run 20261127T143409Z-579f001e
  checkout-v2        default off -> on
  checkout-v2        + override beta-testers on
  checkout-v2        reorder beta-testers > enterprise
  banner-text        default value "Welcome" -> "Welcome to the new checkout"
  banner-text        + override eu-customers on, value "Willkommen"
  max-items          default value 10 -> 25
  pricing-layout     default weights annual 0 -> 50
not copied: debug-panel (differ, not selected); segment rules; environment settings
rehearsal on a clone of Production-v12demo: config PASS | test users 5 x 5 flags: 0 unexpected | rollback PASS
APPROVAL REQUIRED: token 579f001e for 7 changes to Production-v12demo. STOP: show the human the plan; after they approve this token, run: python3 /home/ubuntu/flagsmith-promote/skills/flagsmith-promote/scripts/promote.py apply --approve 579f001e
[37 CLI calls, 27s, ~242 tokens of output]

$ promote apply --approve deadbeef
REFUSED: the approval token deadbeef does not match any plan here
(exit 3)

$ promote apply --approve 579f001e
applied 7 changes to Production-v12demo
  config matches plan: PASS
  test users resolve like Staging-v12demo: PASS
  record: .flagsmith-promote/20261127T143409Z-579f001e/record.md
  undo: python3 /home/ubuntu/flagsmith-promote/skills/flagsmith-promote/scripts/promote.py rollback --approve 579f001e
[20 CLI calls, 14s, ~85 tokens of output]

$ promote rollback --approve 579f001e
rollback 579f001e: 6 changes to Production-v12demo | restored: PASS
[8 CLI calls, 10s, ~27 tokens of output]
```

## The record `apply` wrote (with the rollback appended)

## Promotion 579f001e: Staging-v12demo -> Production-v12demo (APPLIED)

- When: 2026-11-27 14:34Z
- Project: promote-demo
- Flags: banner-text, checkout-v2, max-items, pricing-layout
- Rehearsal: clone `promote-rehearsal-579f001e-1795790049`, config PASS, 0 unexpected test-user results, rollback PASS
- Applied: 7/7 changes
- Verification: PASS

### Changes

| Flag | Change | How |
|---|---|---|
| checkout-v2 | default off -> on | `flagsmith flag update checkout-v2 --enable` |
| checkout-v2 | + override beta-testers on | `flagsmith flag update checkout-v2 --segment beta-testers --enable` |
| checkout-v2 | reorder beta-testers > enterprise | `flagsmith flag reorder checkout-v2 beta-testers enterprise` |
| banner-text | default value "Welcome" -> "Welcome to the new checkout" | `flagsmith flag update banner-text --enable --value Welcome to the new checkout --type string` |
| banner-text | + override eu-customers on, value "Willkommen" | `flagsmith flag update banner-text --segment eu-customers --enable --value Willkommen --type string` |
| max-items | default value 10 -> 25 | `flagsmith flag update max-items --enable --value 25 --type integer` |
| pricing-layout | default weights annual 0 -> 50 | `flagsmith flag update pricing-layout --weight annual=50` |

### Rollback

`python3 /home/ubuntu/flagsmith-promote/skills/flagsmith-promote/scripts/promote.py rollback --approve 579f001e` restores the target to
`target-snapshot.json` (raw document: `target-snapshot-document.json`).

### Rolled back 2026-11-27 14:34Z

6 changes; restored: PASS

## Tags and aspects (skill v1.3)

The same instance, on a fresh seeded pair (`demo/seed.py --suffix=-tagtest`; the seed tags the four release flags `release-42`). Each promotion is applied and rolled back. Between the second apply and its rollback, `flagsmith flag list --feature checkout-v2` shows that `--only enabled` left Production's override untouched. This run used v1.3 before a cosmetic change to plurals ("1 flags" now reads "1 flag").

```
$ promote plan -p promote-demo --from Staging-tagtest --to Production-tagtest --features tag:release-42
plan c610b06c  Staging-tagtest -> Production-tagtest  4 flags, 7 changes  run 20261127T144917Z-c610b06c
  checkout-v2        default off -> on
  checkout-v2        + override beta-testers on
  checkout-v2        reorder beta-testers > enterprise
  banner-text        default value "Welcome" -> "Welcome to the new checkout"
  banner-text        + override eu-customers on, value "Willkommen"
  max-items          default value 10 -> 25
  pricing-layout     default weights annual 0 -> 50
not copied: debug-panel (differ, not selected); segment rules; environment settings
rehearsal on a clone of Production-tagtest: config PASS | test users 5 x 5 flags: 0 unexpected | rollback PASS
APPROVAL REQUIRED: token c610b06c for 7 changes to Production-tagtest. STOP: show the human the plan; after they approve this token, run: python3 /home/ubuntu/flagsmith-promote/skills/flagsmith-promote/scripts/promote.py apply --approve c610b06c
[39 CLI calls, 28s, ~242 tokens of output]
(exit 0)

$ promote apply --approve c610b06c
applied 7 changes to Production-tagtest
  config matches plan: PASS
  test users resolve like Staging-tagtest: PASS
  record: .flagsmith-promote/20261127T144917Z-c610b06c/record.md
  undo: python3 /home/ubuntu/flagsmith-promote/skills/flagsmith-promote/scripts/promote.py rollback --approve c610b06c
[20 CLI calls, 13s, ~85 tokens of output]
(exit 0)

$ promote rollback --approve c610b06c
rollback c610b06c: 6 changes to Production-tagtest | restored: PASS
[8 CLI calls, 11s, ~27 tokens of output]
(exit 0)

$ promote plan -p promote-demo --from Staging-tagtest --to Production-tagtest --features checkout-v2,banner-text --only enabled
plan ad0557ac  Staging-tagtest -> Production-tagtest  1 flags, 1 changes  run 20261127T145009Z-ad0557ac
  checkout-v2        default off -> on
aspects: enabled (the rest of each flag stays as it is in Production-tagtest)
not copied: debug-panel, max-items, pricing-layout (differ, not selected); segment rules; environment settings
rehearsal on a clone of Production-tagtest: config PASS | test users 2 x 5 flags: 0 unexpected | rollback PASS
APPROVAL REQUIRED: token ad0557ac for 1 changes to Production-tagtest. STOP: show the human the plan; after they approve this token, run: python3 /home/ubuntu/flagsmith-promote/skills/flagsmith-promote/scripts/promote.py apply --approve ad0557ac
[15 CLI calls, 10s, ~182 tokens of output]
(exit 0)

$ promote apply --approve ad0557ac
applied 1 changes to Production-tagtest
  config matches plan: PASS
  test users resolve as rehearsed: PASS
  record: .flagsmith-promote/20261127T145009Z-ad0557ac/record.md
  undo: python3 /home/ubuntu/flagsmith-promote/skills/flagsmith-promote/scripts/promote.py rollback --approve ad0557ac
[6 CLI calls, 4s, ~83 tokens of output]
(exit 0)

PRIORITY   SEGMENT          STATE   VALUE
1          enterprise (5)   off     -

1 override
$ promote rollback --approve ad0557ac
rollback ad0557ac: 1 changes to Production-tagtest | restored: PASS
[3 CLI calls, 3s, ~27 tokens of output]
(exit 0)

$ promote plan -p promote-demo --from Staging-tagtest --to Production-tagtest --features tag:release-42 --only overrides
plan 2aeefd15  Staging-tagtest -> Production-tagtest  2 flags, 3 changes  run 20261127T145030Z-2aeefd15
  checkout-v2        + override beta-testers on
  checkout-v2        reorder beta-testers > enterprise
  banner-text        + override eu-customers on, value "Willkommen"
aspects: overrides (the rest of each flag stays as it is in Production-tagtest)
not copied: debug-panel (differ, not selected); segment rules; environment settings
rehearsal on a clone of Production-tagtest: config PASS | test users 5 x 5 flags: 0 unexpected | rollback PASS
APPROVAL REQUIRED: token 2aeefd15 for 3 changes to Production-tagtest. STOP: show the human the plan; after they approve this token, run: python3 /home/ubuntu/flagsmith-promote/skills/flagsmith-promote/scripts/promote.py apply --approve 2aeefd15
[26 CLI calls, 17s, ~209 tokens of output]
(exit 0)

$ promote apply --approve 2aeefd15
applied 3 changes to Production-tagtest
  config matches plan: PASS
  test users resolve as rehearsed: PASS
  record: .flagsmith-promote/20261127T145030Z-2aeefd15/record.md
  undo: python3 /home/ubuntu/flagsmith-promote/skills/flagsmith-promote/scripts/promote.py rollback --approve 2aeefd15
[11 CLI calls, 8s, ~83 tokens of output]
(exit 0)

$ promote rollback --approve 2aeefd15
rollback 2aeefd15: 2 changes to Production-tagtest | restored: PASS
[4 CLI calls, 6s, ~27 tokens of output]
(exit 0)
```

## v1.4: status, the experiment guard, typed confirmation, who changes (self-hosted)

A real experiment ("annual-first test", running) was started on `pricing-layout` in Production-tagtest through Flagsmith's experiments API. Starting it added a segment override, `experiment-1-rollout`, to that flag. A promotion that ignored the experiment would have **deleted the experiment's own override**: the plan shows `- override experiment-1-rollout`, and the guard refuses it.

```
$ promote status -p promote-demo --envs Staging-tagtest,Production-tagtest,Staging-v12demo
status promote-demo @ http://localhost:8000 · Toggle Wars · 3 environments: Staging-tagtest, Production-tagtest, Staging-v12demo
  checkout-v2        Staging-tagtest, Staging-v12demo: on, overrides beta-testers, enterprise | Production-tagtest: off, overrides enterprise
  banner-text        Staging-tagtest, Staging-v12demo: on "Welcome to the new checkout", overrides eu-customers | Production-tagtest: on "Welcome"
  max-items          Staging-tagtest, Staging-v12demo: on 25 | Production-tagtest: on 10
  pricing-layout     Staging-tagtest, Staging-v12demo: on "control", weights annual=50 | Production-tagtest: on "control", overrides experiment-1-rollout
  debug-panel        Staging-tagtest, Staging-v12demo: on | Production-tagtest: off
same everywhere: 0 flags
next: promote plan -p promote-demo --from <source> --to <target> --features <flags>  [15 CLI calls, 9s, ~202 tokens of output]
(exit 0)

$ promote plan -p promote-demo --from Staging-tagtest --to Production-tagtest --features tag:release-42
REFUSED: changing pricing-layout would contaminate an experiment in Production-tagtest ("annual-first test"). Re-plan with --exclude pricing-layout, or, only if the human gives a reason, --experiment-ok "<their reason>"
plan 3079886e  Staging-tagtest -> Production-tagtest  4 flags, 8 changes  run 20261128T060224Z-3079886e
  checkout-v2        default off -> on
  checkout-v2        + override beta-testers on
  checkout-v2        reorder beta-testers > enterprise
  banner-text        default value "Welcome" -> "Welcome to the new checkout"
  banner-text        + override eu-customers on, value "Willkommen"
  max-items          default value 10 -> 25
  pricing-layout     default weights annual 0 -> 50
  pricing-layout     - override experiment-1-rollout
not copied: debug-panel (differ, not selected); segment rules; environment settings
no test user for: experiment-1-rollout
experiment: pricing-layout is in running experiment "annual-first test" in Production-tagtest
[15 CLI calls, 8s, ~199 tokens of output]
(exit 3)

$ promote plan -p promote-demo --from Staging-tagtest --to Production-tagtest --features tag:release-42 --exclude pricing-layout
plan cde4ec3d  Staging-tagtest -> Production-tagtest  3 flags, 6 changes  run 20261128T060232Z-cde4ec3d
  checkout-v2        default off -> on
  checkout-v2        + override beta-testers on
  checkout-v2        reorder beta-testers > enterprise
  banner-text        default value "Welcome" -> "Welcome to the new checkout"
  banner-text        + override eu-customers on, value "Willkommen"
  max-items          default value 10 -> 25
not copied: debug-panel, pricing-layout (differ, not selected); segment rules; environment settings
rehearsal on a clone of Production-tagtest: config PASS | test users 5 x 5 flags: 0 unexpected | rollback PASS
who changes: banner-text: all 5; checkout-v2: 4 of 5 test users (no segment, eu-customers, beta-testers, beta-testers+enterprise); max-items: all 5
APPROVAL REQUIRED: token cde4ec3d for 6 changes to Production-tagtest. STOP: show the human the plan. Only after they reply with this token and type Production-tagtest, run: python3 /home/ubuntu/flagsmith-promote/skills/flagsmith-promote/scripts/promote.py apply --approve cde4ec3d --confirm Production-tagtest
[59 CLI calls, 41s, ~286 tokens of output]
(exit 0)

$ promote apply --approve cde4ec3d
REFUSED: writing to Production-tagtest needs --confirm Production-tagtest, the target's name as the human typed it with their approval
(exit 3)

$ promote apply --approve cde4ec3d --confirm Production-tagtest
applied 6 changes to Production-tagtest
  config matches plan: PASS
  test users resolve like Staging-tagtest: PASS
  record: .flagsmith-promote/20261128T060232Z-cde4ec3d/record.md
  undo: python3 /home/ubuntu/flagsmith-promote/skills/flagsmith-promote/scripts/promote.py rollback --approve cde4ec3d --confirm Production-tagtest
[28 CLI calls, 19s, ~92 tokens of output]
(exit 0)

$ promote rollback --approve cde4ec3d --confirm Production-tagtest
rollback cde4ec3d: 5 changes to Production-tagtest | restored: PASS
[16 CLI calls, 16s, ~27 tokens of output]
(exit 0)
```

### Test users for comparison, semver and NOT_CONTAINS segments

Three segments were created on the same instance, each with a Staging override on `max-items`. The plan generated a test user for each, and `evaluate` confirms that each one really matches its segment:

```
segment power-users: orders GREATER_THAN 10
segment app-v2: app_version GREATER_THAN_INCLUSIVE 2.0.0:semver
segment outsiders: email NOT_CONTAINS @acme.test
Staging-v12demo max-items override power-users -> 100
Staging-v12demo max-items override app-v2 -> 50
Staging-v12demo max-items override outsiders -> 40

$ promote plan --from Staging-v12demo --to Production-v12demo --features max-items
plan 983b774f  Staging-v12demo -> Production-v12demo  1 flag, 4 changes  run 20261128T060415Z-983b774f
  max-items          default value 10 -> 25
  max-items          + override power-users on, value 100
  max-items          + override app-v2 on, value 50
  max-items          + override outsiders on, value 40
not copied: banner-text, checkout-v2, debug-panel, pricing-layout (differ, not selected); segment rules; environment settings
rehearsal on a clone of Production-v12demo: config PASS | test users 5 x 5 flags: 0 unexpected | rollback PASS
who changes: max-items: all 5
APPROVAL REQUIRED: token 983b774f for 4 changes to Production-v12demo. STOP: show the human the plan. Only after they reply with this token and type Production-v12demo, run: python3 /home/ubuntu/flagsmith-promote/skills/flagsmith-promote/scripts/promote.py apply --approve 983b774f --confirm Production-v12demo
[48 CLI calls, 33s, ~232 tokens of output]

test users: [('promote-probe-nobody', {}), ('promote-probe-power-users', {'orders': 11}), ('promote-probe-app-v2', {'app_version': '2.0.0'}), ('promote-probe-outsiders', {'email': 'z'}), ('promote-probe-power-users+app-v2', {'app_version': '2.0.0', 'orders': 11})]

$ flagsmith evaluate --identity probe-check --trait <t> --jq '.flags["max-items"]|"\(.value)  \(.reason)"'   (Staging-v12demo)
orders=11            -> 100  TARGETING_MATCH; segment=power-users
app_version=2.0.0    -> 50  TARGETING_MATCH; segment=app-v2
email=z              -> 40  TARGETING_MATCH; segment=outsiders
orders=3             -> 25  DEFAULT
```
