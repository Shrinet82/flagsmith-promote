# Real run: self-hosted Flagsmith, CLI v2.0.0

Verbatim terminal output on an AWS t4g.large (Ubuntu 24.04, ARM), running Flagsmith's official `docker-compose.yml` and the official Flagsmith CLI v2.0.0 release binary (checksum verified). `promote` stands for `python3 skills/flagsmith-promote/scripts/promote.py`.

The run seeds a release, plans it with `--features all` (which would also ship `debug-panel`), re-plans without it, rehearses, refuses a wrong token, applies, then rolls back.

```
$ python3 demo/seed.py --suffix=-demo
{"project": "promote-demo", "environments": {"Staging-demo": "VDWqxxsAYmcYXePfJnbzfe", "Production-demo": "GnjrCSey4VSdsmhNN8tpop"}}

$ promote plan --from Staging-demo --to Production-demo --features all
plan 059ea2be  Staging-demo -> Production-demo  5 flags, 8 changes  run 20261127T080310Z-059ea2be
  checkout-v2        default off -> on
  checkout-v2        + override beta-testers on
  checkout-v2        reorder beta-testers > enterprise
  banner-text        default value "Welcome" -> "Welcome to the new checkout"
  banner-text        + override eu-customers on, value "Willkommen"
  max-items          default value 10 -> 25
  pricing-layout     default weights annual 0 -> 50
  debug-panel        default off -> on
not copied: segment rules; environment settings
next: rehearse  [5 CLI calls, 5s, ~152 tokens of output]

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
  apply:    python3 skills/flagsmith-promote/scripts/promote.py apply --run 20261127T080315Z-6899516f --approve 6899516f
  rollback: python3 skills/flagsmith-promote/scripts/promote.py rollback --run 20261127T080315Z-6899516f --approve 6899516f
STOP: show the human the plan and this block. Apply only after they approve this token themselves.
[34 CLI calls, 29s, ~181 tokens of output]

$ promote apply --approve 00000000
REFUSED: the approval token does not match this plan

$ promote apply --approve 6899516f
applied 7 changes to Production-demo
  config matches plan: PASS
  test users resolve like Staging-demo: PASS
  record: .flagsmith-promote/20261127T080315Z-6899516f/record.md
[20 CLI calls, 16s, ~53 tokens of output]

$ promote rollback --approve 6899516f
rollback 6899516f: 6 changes to Production-demo | restored: PASS
[8 CLI calls, 14s, ~26 tokens of output]

```

## The record `apply` wrote (with the rollback appended)

## Promotion 6899516f: Staging-demo -> Production-demo (APPLIED)

- When: 2026-11-27 08:04Z
- Project: promote-demo
- Flags: banner-text, checkout-v2, max-items, pricing-layout
- Rehearsal: clone `promote-rehearsal-6899516f-1795766596`, config PASS, 0 unexpected test-user results, rollback PASS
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

`python3 skills/flagsmith-promote/scripts/promote.py rollback --run 20261127T080315Z-6899516f --approve 6899516f` restores the target to
`target-snapshot.json` (raw document: `target-snapshot-document.json`).

### Rolled back 2026-11-27 08:04Z

6 changes; restored: PASS
