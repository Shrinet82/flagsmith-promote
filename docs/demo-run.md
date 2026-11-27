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
